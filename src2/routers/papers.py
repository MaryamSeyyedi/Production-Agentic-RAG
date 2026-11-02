from fastapi import APIRouter, Depends, Path, HTTPException, Query, HTTPException
from sqlalchemy.orm import Session

from src2.dependencies import SessionDep
from src2.repositories.paper import PaperRepository
from src2.schemas.arxiv.paper import PaperResponse, PaperSerachResponse


router = APIRouter(prefix="/papers", tags=["papers"])

@router.get("/{arxiv_id}", response_model=PaperResponse)
def get_paper_details(
    db: SessionDep, 
    arxiv_id: str = Path(..., description="arxiv paper id", regex=r"^\d{4}\.\d{4,5}(v\d+)?$"
)
    ) -> PaperResponse:
    """get details of a specific paper by arxiv id"""
    
    paper_repo = PaperRepository(db)
    paper = paper_repo.get_by_arxiv_id(arxiv_id)
    
    if not paper:
        raise HTTPException(status_code=404, detail="paper not found")
    return PaperResponse.model_validate(paper)

@router.get("/", response_model=PaperSerachResponse)
def list_papers(db: SessionDep, 
                limit: int = Query(default=10, le=100, ge=1, description="number of papers to return"),
                offset: int = Query(default=0, ge=0, description="number of papers to skip")
                ) -> PaperSerachResponse:
    """get a list of papers with pagination"""
    
    paper_repo = PaperRepository(db)
    papers = paper_repo.get_all(limit=limit, offset=offset)
    total_count = paper_repo.get_count()
    
    return PaperSerachResponse(
        papers=[PaperResponse.model_validate(paper) for paper in papers],
        total=total_count
    )