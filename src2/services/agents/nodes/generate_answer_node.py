import logging
from typing import List, Dict, Any
import time

from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime

from src2.services.agents.nodes.utils import get_latest_query, get_latest_context
from src2.services.agents.state import AgentState
from src2.services.agents.context import Context
from src2.services.agents.prompts import GENERATE_ANSWER_PROMPT


logger = logging.getLogger(__name__)


async def ainvoke_generate_answer_step(
    state: AgentState,
    runtime: Runtime[Context]
) -> Dict[str, List[AIMessage]]:
    
    logger.info("NODE: generate_answer")
    start_time = time.time()
    
    query = get_latest_query(state["messages"])
    context = get_latest_context(state["messages"])
    
    sources_count = len(state.get("relevant_sources", []))
    
    if not context:
        context = "no relevant documents found"
        logger.warning(f"no context available for generating answer")
     
    logger.debug(f"generating answer for query: {query} using {sources_count} sources")
    
    chunks_preview = []
    if context:
        context_preview = context[:500] if len(context) > 500 else context 
        chunks_preview = [{
            "text_preview": context_preview,
            "length": len(context)
        }]  
        
    span = None
    if runtime.context.langfuse_enabled and runtime.context.trace:
        try:
            span = runtime.context.langfuse_tracer.create_span(
                trace=runtime.context.trace,
                name="answer_generation",
                input_data={
                    "query": query,
                    "context_length": len(context),
                    "sources_count": sources_count,
                    "chunks_used": chunks_preview
                },
                metadata={
                    "node": "generate_answer",
                    "model": runtime.context.model_name,
                    "temperature": runtime.context.temperature
                }
            )
            logger.debug(f"langfuse span for generate-answer created")
        except Exception as e:
            logger.warning(f"creating span for -answer generation failure: {str(e)}")
            
        
    try:
        generate_answer_prompt = GENERATE_ANSWER_PROMPT.format(
            question=query,
            context=context
        )
        llm = runtime.context.ollama_client.get_langchain_model(
            model=runtime.context.model_name,
            temperature=runtime.context.temperature
        )
        
        logger.info(f"invoking LLM for generating answer")
        response = await llm.ainvoke(generate_answer_prompt)

        answer = response.content if hasattr(response, "content") else str (response)
        logger.info(f"answer generated with length: {len(answer)} chars")
        
        if span:
            execution_time = (time.time() - start_time) * 1000
            runtime.context.langfuse_tracer.end_span(
                span=span,
                output={
                    "answer_length": len(answer),
                    "sources_used": sources_count
                },
                metadata={
                    "executio_time_ms": execution_time,
                    "context_length": len(context)
                }
            )
    except Exception as e:
        logger.error(f"failure in LLM answer generation: {str(e)}, falling back to error message")
        answer = f"I apologyze, but I encountered an error while generating the answer: '{str(e)}'. please try again or rephrase your question"
        
        if span:
            execution_time = (time.time() - start_time) * 1000
            runtime.context.langfuse_tracer.update_span(
                span=span,
                output={
                    "error": str(e),
                    "fallback": True
                },
                metadata={
                    "execution_time_ms": execution_time
                },
                level="ERROR"
            )
            runtime.context.langfuse_tracer.end_span(span=span)
            
    
    return {"messages": [AIMessage(content=answer)]}