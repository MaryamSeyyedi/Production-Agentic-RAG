import logging
import time
from typing import Literal, Dict

from langgraph.runtime import Runtime

from src2.services.agents.context import Context
from src2.services.agents.state import AgentState
from src2.services.agents.prompts import GUARDRAIL_PROMPT
from src2.services.agents.models import GuardrailScoring
from src2.services.agents.nodes.utils import get_latest_query


logger = logging.getLogger(__name__)

def continue_after_guardrail(
    state: AgentState,
    runtime: Runtime[Context]
) -> Literal["out_of_scope", "continue"]:
    
    guardrail_result = state.get("guardrail_result")
    if not guardrail_result:
        logger.warning(f"guardrail result not found, defaulting to continue")
        return "continue"

    score = guardrail_result.score
    threshold = runtime.context.guardrail_threshold
    
    logger.info(f"guardrail score: {score}, threshold: {threshold}")
    
    return "continue" if score >= threshold else "out_of_scope"


async def ainvoke_guardrail_step(
    state: AgentState,
    runtime: Runtime[Context]
) -> Dict[str, GuardrailScoring]:
    
    logger.info(f"NODE: guardrail_validation")
    start_time = time.time()
    
    query = get_latest_query(state["messages"])
    logger.debug(f"evaluating query: {query}")
    
    span = None
    if runtime.context.langfuse_enabled and runtime.context.trace:
        try:
            span = runtime.context.langfuse_tracer.create_span(
                trace=runtime.context.trace,
                name="guardrail_validation",
                input_data={
                    "query": query,
                    "threshold": runtime.context.guardrail_threshold
                },
                metadata={
                    "node": "guardrail",
                    "model": runtime.context.model_name
                }
            )
            logger.debug(f"langfuse span for guardrail validation created")
        except Exception as e:
            logger.warning(f"creating span for guardrail validation failure: {str(e)}")
            
    try:
        guardrail_prompt = GUARDRAIL_PROMPT.format(question=query)
        llm = runtime.context.ollama_client.get_langchain_model(
            model=runtime.context.model_name,
            temperature=runtime.context.temperature
        )
        structured_llm = llm.with_structured_output(GuardrailScoring)
        
        logger.info(f"invoking LLM for guardrail validation")
        response = await structured_llm.ainvoke(guardrail_prompt)
        logger.info(f"guardrail result: {response.score}, reason: {response.reason}")
        
        if span:
            execution_time = (time.time() - start_time) * 1000
            runtime.context.langfuse_tracer.end_span(
                span=span,
                output={
                    "score": response.score,
                    "reason": response.reason,
                    "decision": "continue" if response.score >= runtime.context.guardrail_threshold else "out_of scope"
                },
                metadata={
                    "execution_time_ms": execution_time,
                    "threshold": runtime.context.guardrail_threshold
                }
            )
            
    except Exception as e:
        logger.error(f"LLM guardrail validation failure: {str(e)}, falling back to default")
        
        response = GuardrailScoring(
            score=50,
            reason=f"LLm validation failure, using conservative default: {str(e)}"
        )
        
        
        if span:
            execution_time = (time.time() - start_time) * 1000
            runtime.context.langfuse_tracer.update_span(
                span=span,
                output={
                    "score": response.score,
                    "reason": response.reason,
                    "error": str(e)
                },
                metadata={
                    "execution_time_ms": execution_time,
                    "fallback": True
                }
            )
            runtime.context.langfuse_tracer.end_span(span)
            
    return {"guardrail_result": response}
                                                     
                                                    
    