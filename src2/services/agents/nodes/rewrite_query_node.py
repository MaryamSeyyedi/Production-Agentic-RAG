import logging
import time
from typing import List, Dict, Any

from langgraph.runtime import Runtime
from langchain_core.messages import HumanMessage

from src2.services.agents.context import Context
from src2.services.agents.prompts import REWRITE_PROMPT
from src2.services.agents.state import AgentState
from src2.services.agents.models import QueryRewriteOutput


logger = logging.getLogger(__name__)


async def ainvoke_rewrite_query_step(
    state: AgentState,
    runtime: Runtime[Context]
) -> Dict[str, str| List]:
    
    logger.info(f"NODE: rewrite_query")
    start_time = time.time()
    
    
    original_query = state.get("original_query") or state["messages"][0].content
    current_attempt = state.get("retrieval_attempts", 0)
    
    logger.debug(f"rewriting query using LLM: {original_question[:100]}")
    
    span = None
    if runtime.context.langfuse_enabled and runtime.context.trace:
        try:
            span = runtime.context.langfuse_tracer.create_span(
                name="query_rewriting",
                trace=runtime.context.trace
                input_data={
                    "original_query": original_query,
                    "attempt": current_attempt
                },
                metadata={
                    "node": "rewrite_query",
                    "strategy": "llm_based_expansion",
                    "model": runtime.context.model_name
                }
            )
            logger.debug(f"langfuse span for rewriting query created")
        except Exception as e:
            logger.warning(f"creating span for rewriting query failed")
            
    try:
        rewrite_prompt = REWRITE_PROMPT.format(question=original_query)
        llm = runtime.context.ollama_client.get_langchain_model(
            model=runtime.context.model_name,
            temperature=runtime.context.temperature
        )
        structured_llm = llm.with_structured_output(QueryRewriteOutput)

        logger.debug(f"invoking the LLM for rewriting the query: {original_query}")
        
        result: QueryRewriteOutput = await structured_llm.ainvoke(rewrite_prompt)
        rewriten_query = result.rewrited_query.strip()
        reasoning = result.reasoning
        
        if not result or not result.rewrited_query:
            raise ValueError(f"rewriting query using LLM failed")
        
        end_time = time.time()
        llm_execution_time = start_time - end_time
        
        logger.info(f"LLM re-writing query completed in {llm_execution_time:.2f} seconds")
        logger.info(f"original query: {original_query[:100]}\nnew query: {rewriten_query[:100]}")
        logger.debug(f"rewritung reson: {reasoning}")
    
    except Exception as e:
        logger.error(f"LLm rewriting query failure: {str(e)}")
        logger.warning(f"falling back to simple keyword expansion")
        rewriten_query =  f"{original_query} research paper arxiv machine learning"
        reasoning = "fallback: simple keyword expansion due to LLM error"
        
    if span:
        execution_time = (time.time() - start_time) * 1000
        runtime.context.langfuse_tracer.end_span(
            span=span,
            output={
                "rewritten_quey": rewriten_query,
                "reasoning": reasoning,
                "original_query": original_query
            },
            metadata={
                "execution_time_ms": execution_time,
                "original_length": len(original_query),
                "rewritten_length": len(rewriten_query),
                "llm_duration_seconds": llm_execution_time if "llm_execution_time" in locals() else None
                 
            }
        )
        
    return {
        "messages": [HumanMessage(content=rewriten_query)],
        "rewritten_query": rewriten_query
    }
        