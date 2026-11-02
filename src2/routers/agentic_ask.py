from fastapi import APIRouter, HTTPException

from src.dependencies import LangfuseDep, AgenticRAGDep
from src.schemas.api.ask import AgenticAskResponse, AskRequest, FeedbackRequest, FeedbackResponse


router = APIRouter(prefix="/api/v1", tags=["agentic-rag"])

@router.post("/ask-agentic", response_model=AgenticAskResponse)
async def ask_agentic(
    request: AskRequest,
    agentic_rag: AgenticRAGDep,
) -> AgenticAskResponse:
    
    
    try:
        result = agentic_rag.ask(
            query=request.query
        )
        
        return AgenticAskResponse(
            query=result["query"],
            answer=result["answer"],
            sources=result.get("sources", []),
            chunks_used=request.top_k,
            search_mode="hybrid" if request.use_hybrid else "bm25",
            reasoning_steps=result.get("reasoning_steps", []),
            retrieval_attempts=result.get("retrieval_attempts", 0),
            trace_id=result.get("trace_id"),
        )
        
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"error processing question: {str(e)}")
    
    
@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(
    request: FeedbackRequest,
    langfuse_tracer: LangfuseDep
) -> FeedbackResponse:
        
        try:
            if not langfuse_tracer:
                raise HTTPException(status_code=503, detail="langfuse is disabled. can not submit feedback")
            
            result = langfuse_tracer.submit_feedback(
                trace_id=request.trace_id,
                score=request.score,
                comment=request.comment
            )
            
            if result:
                langfuse_tracer.flush()
                return  FeedbackResponse(
                    success=True,
                    message="feedback recorded"
                )
            else:
                raise HTTPException(status_code=500, detail="submitting feedback to langfuse failure")
            
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"error submitting feedback: {str(e)}"
            )