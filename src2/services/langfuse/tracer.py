import time
from typing import List, Dict, Any, Optional
from contextlib import contextmanager

from src2.services.langfuse.client import LangfuseTracer


class RAGTracer:
    
    def __init__(
        self,
        tracer: LangfuseTracer
    ):
        self.tracer = tracer
        
    @contextmanager
    def trace_request(self, user_id: str, query: str):
        
        with self.tracer.trace_rag_request(
            query=query,
            user_id=user_id,
            session_id=f"session_{user_id}",
            metadata={"simplified_tracing": True}
        ) as trace:
            try:
                yield trace
            finally:
                if trace:
                    self.tracer.flush()
                    
                    
    @contextmanager
    def trace_embedding(self, trace, query: str):
        
        start_time = time.time()
        span = self.tracer.create_span(
            trace=trace,
            name="query_embedding",
            input_data={"query": query, "query_length": len(query)},   
        )
        
        try:
            yield span
        finally:
            duration = time.time() - start_time
            if span:
                self.tracer.update_span(span=span, output={"embedding_duration_ms": round(duration * 1000, 2), "success": True})
                span.end()
                
    @contextmanager
    def trace_search(self, trace, query: str, top_k: int):
        
        span = self.tracer.create_span(
            trace=trace,
            name="search_retrieval",
            input_data={"query": query, "top_k": top_k}
        )
        try:
            yield span
        finally:
            if span:
                span.end()
                
                
    def end_search(self, span, chunks: List[Dict], arxiv_ids: List[str], total_hits: int):
        
        if not span:
            return
        
        self.tracer.update_span(
            span=span,
            output={
               "chunks_returned": len(chunks),
                "unique_papers": len(set(arxiv_ids)),
                "total_hits": total_hits,
                "arxiv_ids": list(set(arxiv_ids)), 
            }
        )
        
    @contextmanager
    def trace_prompt_construction(self, trace, chunks: List[Dict]):
        span = self.tracer.create_span(
            trace=trace,
            name="prompt_construction",
            input_data={"chunks_count": len(chunks)}
        )
        try:
            yield span
        finally:
            if span:
                span.end()
                
    
    def end_prompt(self, span, prompt: str):
        if not span:
            return
        
        self.tracer.update_span(
            span=span,
            output={
                "prompt_length": len(prompt),
                "prompt_preview": prompt[:200] + "..." if len(prompt) > 200 else prompt, 
            }
        )
        
    @contextmanager
    def trace_generation(self, trace, model: str, prompt: str):
        span = self.tracer.create_span(
            trace=trace,
            name="llm_generation",
            input_data={"model": model, "prompt_length": len(prompt), "prompt": prompt}
        )
        try:
            yield span
        finally:
            if span:
                span.end()
                
    def end_generation(self, span, response: str, model: str):
        if not span:
            return
        
        self.tracer.update_span(
            span=span,
            output={
                "response": response,
                "response_length": len(response),
                "model_used": model
            }
        )
        
    def end_request(self, trace, response: str, total_duration: float):
        if not trace:
            return
        
        try:
            trace.update(output={"answer": response, "total_duration_seconds": round(total_duration, 2), "response_length": len(response)})
            
        except Exception as e:
            pass   