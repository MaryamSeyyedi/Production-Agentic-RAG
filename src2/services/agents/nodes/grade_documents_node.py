import time
import logging
from typing import List, Dict, Any

from langgraph.runtime import Runtime

from src2.services.agents.state import AgentState
from src2.services.agents.context import Context
from src2.services.agents.nodes.utils import get_latest_query, get_latest_context
from src2.services.agents.prompts import GRADE_DOCUMENTS_PROMPT
from src2.services.agents.models import GradeDocuments, GradingResult

logger = logging.getLogger(__name__)

async def ainvoke_grade_documents_step(
    state: AgentState,
    runtime: Runtime[Context]
) -> Dict[str, str | list]:
    
    logger.info(f"NODE: grade_documents")
    start_time = time.time()
    
    query = get_latest_query(state["messages"])
    context = get_latest_context(state["messages"])
    
    chunks_preview = []
    if context:
        context_preview = context[:500] if len(context) > 500 else context
        chunks_preview = [{"text_preview": context_preview, "length": len(context)}]
        
    span = None
    if runtime.context.langfuse_enabled and runtime.context.trace:
        try:
            span = runtime.context.langfuse_tracer.create_span(
                name="document_grading",
                trace=runtime.context.trace,
                input_data={
                    "query": query,
                    "context_length": len(context) if context else 0,
                    "has_context": context is not None,
                    "chunks_received": chunks_preview
                },
                metadata={
                    "node": "grade_documents",
                    "model": runtime.context.model_name
                }
            )
            logger.debug(f"langfuse span for grading documents created")
        except Exception as e:
            logger.warning(F"creating span for grading documents failure: {str(e)}")
            
            
    if not context:
        logger.warning(f"no related papers found. routing to re-write query")
        if span:
            execution_time = (time.time() - start_time) * 1000
            runtime.context.langfuse_tracer.end_span(
                span=span,
                output={
                    "routing_decision":"rewrite_query", 
                    "reason": "no_context",
                },
                metadata={
                    "execution_time_ms": execution_time
                }
            )
            return {"routing_decision": "rewrite_query", "grading_results":[]}
        
    try:
        grading_prompt = GRADE_DOCUMENTS_PROMPT.format(
            question=query,
            context=context
        )
        llm = runtime.context.ollama_client.get_langchain_model(
            model=runtime.context.model_name,
            temperature=0.0
        )
        structured_llm = llm.with_structured_output(GradeDocuments)
        
        logger.info(f"invoking LLM for grading documents")
        grading_response = await structured_llm.ainvoke(grading_prompt)
        
        is_relevant = True if grading_response.binary_score == 1 else False
        score = 1 if is_relevant == "yes" else 0.0
        
        logger.info(f"LLM grading score: {grading_response.binary_score}, reason: {grading_response.reasoning}")
        
        grading_result = GradingResult(
            document_id="retrieved_docs",
            is_relevant=is_relevant,
            score=score,
            reasoning=grading_response.reasoning
        )
    
    except Exception as e:
        logger.error(f"LLM grading documents failure, falling back to huristic")
        is_relevant = len(context.strip()) > 50
        grading_result = GradingResult(
                        document_id="retrieved_docs",
                        is_relevant= is_relevant,
                        score= 1.0 if is_relevant else 0.0,
                        reasoning=f"LLM failed => falling back to huristic: {'sufficient content' if is_relevant else 'insufficient content'}"
                    )
        
    route = "generate_answer" if is_relevant else "rewrite_query"
    logger.info(f"grading document node result: {'relevant' if is_relevant else 'not relevant', routing to {route}}")
    
    if span:
        execution_time = (time.time() - start_time) * 1000
        runtime.context.langfuse_tracer.end_span(
            span=span,
            output={
                "routing_decision": route,
                "is_relevant": is_relevant,
                "score": score,
                "reasoning": grading_result.reasoning
            },
            metadata={
                "execution_time_ms": execution_time,
                "context_length": len(context)
            }
        )
        
    return {
        "routing_decision": route,
        "grading_results": [grading_result]
    }