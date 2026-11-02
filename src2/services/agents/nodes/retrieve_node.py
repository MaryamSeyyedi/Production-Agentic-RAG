import logging
from typing import List, Dict, Any, Union
import time

from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime

from src2.services.agents.state import AgentState
from src2.services.agents.context import Context
from src2.services.agents.nodes.utils import get_latest_query


logger = logging.getLogger(__name__)


async def ainvoke_retrieve_step(
    state: AgentState,
    runtime: Runtime[Context]
) -> Dict[str, Union[int, str, list]]:
    
    logger.info(f"NODE: retrieve")
    start_time = time.time()
    
    messages = state["messages"]
    query = get_latest_query(messages=messages)
    current_attempts = state.get("retrieval_attempts", 0)
    max_attempts = runtime.context.max_retrieval_attempts
    updates = {}
    
    if state.get("original_query") is None:
        updates["original_query"] = query
        logger.debug(f"original query stored: {query[:100]}")

    
    span = None
    if runtime.context.langfuse_enabled and runtime.context.trace:
        try:
            span = runtime.context.langfuse_tracer.create_span(
                trace=runtime.context.trace,
                name="document-retrieval_initiation",
                input_data={
                    "query": query,
                    "attempts": current_attempts + 1,
                    "max_attempts": max_attempts
                },
                metadata={
                    "node": "retrieve",
                    "top_k": runtime.context.top_k
                }
            )
            logger.debug(f"langfuse span for retrieval number {current_attempts + 1} generated")
        except Exception as e:
            logger.warning(f"creating span for retrieval node failure: {str(e)}")
            
        
    if current_attempts >= max_attempts:
        logger.warning(f"max retrieval attempts = {max_attempts} reached")
        fallback_message = f"""
        I apologyze but I was not able to find relevant papers after {max_attempts} attempts.
        this can happen when:
            - there is no relevant paper in arxiv
            - the query terms do not match the indexed content
        please retry rephrase your query with specific terms and try again"""
        
        if span:
            execution_time = (time.time() - start_time) * 1000
            runtime.context.langfuse_tracer.end_span(
                span=span,
                output={
                    "status": "max_attempts_reached",
                    "fallback": True
                },
                metadata={
                    "execution_time_ms": execution_time
                }
            )
            
        return {**updates, "messages": [AIMessage(content=fallback_message)]}
    
    new_attempts_count = current_attempts + 1
    updates["retrieval_attempts"] = new_attempts_count
    logger.info(f"retrieval attempt number {new_attempts_count} / {max_attempts}")
    
    
    updates["messages"] = [
        AIMessage(
            content="",
            tool_calls=[{
                "id": f"retrieve_{new_attempts_count}",
                "name": "retrieve_papers",
                "args": {"query": query}
            }]
        )
    ]
    
    logger.debug(f"tool call for query '{query}' created.")
    
    if span:
        execution_time = (time.time() - start_time) * 1000
        runtime.context.langfuse_tracer.end_span(
            span=span,
            output={
                "status": "tool_call_created",
                "query": query,
                "attempts": new_attempts_count
            },
            metadata={
                "execution_time_ms": execution_time
            }
        )
        
    return updates
        