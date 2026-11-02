import logging
import json
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from src2.schemas.api.ask import AskRequest, AskResponse
from src2.dependencies import OllamaDep, OpenSearchDep, CacheDep, LangfuseDep, EmbeddingsDep
from src2.services.langfuse.tracer import RAGTracer
from src2.services.ollama.prompts import RAGPromptBuilder


logger = logging.getLogger(__name__)

ask_router = APIRouter(tags=["ask"])
stream_router = APIRouter(tags=["stream"])




async def prepare_chunks_and_sources(
    request: AskRequest,
    opensearch_client: OpenSearchDep,
    embedding_service: EmbeddingsDep,
    rag_tracer: RAGTracer,
    trace=None
):
    
    search_mode = "bm25"
    query_embedding = None
    query = request.query
    top_k = request.top_k
    
    if request.use_hybrid:
        with rag_tracer.trace_embedding(trace=trace, query=query) as embedding_span:
            try:
                query_embedding = await embedding_service.embed_query(query=query)
                search_mode = "hybrid"
                logger.info(f"query embedded for hybrid search")
            except Exception as e:
                logger.warning(f"generating embedding for query failed, rolling back to bm25 search mode")
                query_embedding = None
                search_mode="bm25"
                if embedding_span:
                    rag_tracer.tracer.update_span(span=embedding_span, output={"success": False, "error": str(e)})
                
    logger.info(f"retrieving top {request.top_k} chunks for query: {query}")
    
    with rag_tracer.trace_search(trace=trace, query=query, top_k=top_k) as search_span:
        search_results = opensearch_client.search_unified(
            query=query,
            query_embedding=query_embedding,
            size=request.top_k,
            categories=request.categories,
            use_hybrid=request.use_hybrid and query_embedding is not None,
            min_score=0.0,
            from_=0
        )
    
        chunks = []
        sources_set = set()
        arxiv_ids = []
        
        for hit in search_results.get("hits", []):
            
            arxiv_id = hit.get("arxiv_id", "")
            chunk_data = {
                "arxiv_id": arxiv_id,
                "chunk_text": hit.get("chunk_text", hit.get("abstract", ""))
            }
            chunks.append(chunk_data)
            
            if arxiv_id:
                arxiv_ids.append(arxiv_id)
                clean_arxiv_id = arxiv_id.split("v")[0] if "v" in arxiv_id else arxiv_id
                pdf_url = f"https://arxiv.org/pdf/{clean_arxiv_id}.pdf"
                sources_set.add(pdf_url)
        
    rag_tracer.end_search(span=search_span, chunks=chunks, arxiv_ids=arxiv_ids, total_hits=search_results.get("total", 0))
    sources = list(sources_set)
    return chunks, sources, search_mode


@ask_router.post("/ask", response_model=AskResponse)
async def ask_question(
    request: AskRequest,
    opensearch_client: OpenSearchDep,
    embeddings_service: EmbeddingsDep,
    ollama_client: OllamaDep,
    langfuse_tracer: LangfuseDep,
    cache_client: CacheDep
) -> AskResponse:
    
    rag_tracer = RAGTracer(langfuse_tracer)
    start_time = time.time()
    
    with rag_tracer.trace_request(user_id="api_user", query=request.query) as trace:
        
        try:
            if not opensearch_client.health_check():
                raise HTTPException(status_code=503, detail="search service is unavailable")      
            try:
                await ollama_client.health_chech()
            except Exception as e:
                raise HTTPException(status_code=503, detail="LLM (ollama) service is unavailable")
            
            cached_response = None
            if cache_client:
                try:
                    cached_response = await cache_client.find_cached_response(request=request)
                    if cached_response:
                        logger.info(f"returning cached response")
                        return cached_response
                except Exception as e:
                    logger.warning(f"cach checking failure, proceeding normal flow: {str(e)}")
                    
                    
            chunks, sources, search_mode = await prepare_chunks_and_sources(
                request=request,
                opensearch_client=opensearch_client,
                embedding_service=embeddings_service,
                rag_tracer=rag_tracer,
                trace=trace
            )
            
            if not chunks:
                response = AskResponse(
                    query=request.query,
                    answer="I could not find any relevant information in papers to your question",
                    sources=[],
                    chunks_used=0,
                    search_mode=search_mode                
                )
                rag_tracer.end_request(trace=trace, response=response.answer, total_duration=time.time() - start_time)
                return response
                
           
            with rag_tracer.trace_prompt_construction(trace=trace, chunks=chunks) as prompt_span:
                
                prompt_builder = RAGPromptBuilder()
                try:
                    prompt_data = prompt_builder.create_structured_prompt(
                        query=request.query,
                        chunks=chunks
                    )
                    prompt = prompt_data["prompt"]
                except Exception as e:
                    prompt = prompt_builder.create_rag_prompt(
                        query=request.query,
                        chunks=chunks
                    ) 
                rag_tracer.end_prompt(span=prompt_span, prompt=prompt)
                
            
            with rag_tracer.trace_generation(trace=trace, model=request.model, prompt=prompt) as generation_span:
                 
                rag_response = await ollama_client.generate_rag_answer(
                    query=request.query,
                    chunks=chunks,
                    model=request.model
                )
                answer = rag_response.get("answer", "not able to generate answer related to question")
                rag_tracer.end_generation(span=generation_span, response=answer, model=request.model)
                
                
                response = AskResponse(
                    query=request.query,
                    answer=answer,
                    sources=sources,
                    chunks_used=len(chunks),
                    search_mode=search_mode
                )
                rag_tracer.end_request(trace=trace, response=answer, total_duration=time.time()- start_time)
                
                if cache_client:
                    try:
                        await cache_client.store_response(request=request, response=response)
                    except Exception as e:
                        logger.warning(f"storing response in cache failure")
            return response
        
        except HTTPException as e:
            raise
        except Exception as e:
            logger.error(f"error in ask endpoint: {str(e)}")
            raise HTTPException(status_code=500, detail=f"processing question failure: {str(e)}")
            
        
        
@stream_router.post("/stream")
async def ask_question_stream(
    request: AskRequest,
    opensearch_client: OpenSearchDep,
    embeddings_service: EmbeddingsDep,
    ollama_client: OllamaDep,
    langfuse_tracer: LangfuseDep,
    cache_client: CacheDep
) -> StreamingResponse:
    
    async def generate_stream():
        
        rag_tracer = RAGTracer(langfuse_tracer)
        start_time = time.time()
        
        with rag_tracer.trace_request(user_id="api_user", query=request.query) as trace:
            try:
                if cache_client:
                    try:
                        cached_response = cache_client.find_cached_response(request=request)
                        if cached_response:
                            logger.info(f"returning cached response")

                            metadata_response = {
                                "sources": cached_response.sources,
                                "chunks_used": cached_response.chunks_used,
                                "search_mode": cached_response.search_mode
                            }
                            yield f"data: {json.dumps(metadata_response)}\n\n"
                            
                            for chunk in cached_response.answer.split():
                                yield f"data: {json.dumps({"chunk": chunk + " "})}\n\n"
                
                            yield f"data: {json.dumps({"answer": cached_response.answer, "done": True})}\n\n"
                            return
                    except Exception as e:
                        logger.warning(f"checking cache failure, proceeding normally: {str(e)}")
                          
                
                if not opensearch_client.health_check():
                    yield f"data: {json.dumps({"error": "search service is unavailable"})}\n\n"
                    return
                
                await ollama_client.health_chech()
                
                chunks, sources, search_mode = await prepare_chunks_and_sources(
                            request=request,
                            opensearch_client=opensearch_client,
                            embedding_service=embeddings_service,
                            rag_tracer=rag_tracer,
                            trace=trace
                        )
                        
                if not chunks: 
                    yield f"data: {json.dumps({"answer": "no relevant information found", "sources": [], "done": True})}\n\n" 
                    return
                
                metadata_response = {
                    "sources": sources,
                    "chunks_used": len(chunks),
                    "search_mode": search_mode
                }
                yield f"data: {json.dumps(metadata_response)}\n\n"
                
                with rag_tracer.trace_prompt_construction(trace=trace, chunks=chunks) as prompt_span:
                    
                    prompt_builder = RAGPromptBuilder()
                    prompt = prompt_builder.create_rag_prompt(query=request.query, chunks=chunks)
                    rag_tracer.end_prompt(span=prompt_span, prompt=prompt)
                    
                with rag_tracer.trace_generation(trace=trace, model=request.model, prompt=prompt) as generation_span:
                
                    full_response = ""
                    async for chunk in ollama_client.generate_rag_answer_stream(
                        query=request.query, chunks=chunks, model=request.model
                    ):
                        if chunk.get("response"):
                            chunk_text = chunk.get("response")
                            full_response += chunk_text
                            yield f"data: {json.dumps({"chunk": chunk_text})}\n\n"
                            
                        if chunk.get("done", False):
                            rag_tracer.end_generation(span=generation_span, response=full_response, model=request.model)
                            yield f"data: {json.dumps({'answer': full_response, 'done': True})}\n\n"
                            break
                    
                rag_tracer.end_request(trace=trace, response=full_response, total_duration=time.time()-start_time)
                
                if cache_client and full_response:
                    try:
                        response = AskResponse(
                            query=request.query,
                            answer=full_response,
                            sources=sources,
                            chunks_used=len(chunks),
                            search_mode=search_mode
                        )
                        await cache_client.store_response(request=request, response=response)
                    except Exception as e:
                        logger.warning(f"storing response in cache failure: {str(e)}")
                        
            except Exception as e:
                logger.error(f"streaming answer failure: {str(e)}")
                yield f"data: {json.dumps({"error": str(e)})}\n\n"
        
    return StreamingResponse(
        generate_stream(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive"
        }
    )