from uuid import UUID
from typing import Optional, List
from datetime import datetime

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from src2.models.paper import Paper
from src2.schemas.arxiv.paper import PaperCreate


class PaperRepository:
    def __init__(self, session: Session):
        self.session = session
        
    def create(self, paper: PaperCreate) -> Paper:
        db_paper = Paper(**paper.model_dump())
        self.session.add(db_paper)
        self.session.commit()
        self.session.refresh(db_paper)
        return db_paper
    
    def get_by_arxiv_id(self, arxiv_id: str) -> Optional[Paper]:
        # return self.session.query(Paper).filter(Paper.arxiv_id==arxiv_id).first()
        temp = select(Paper).where(Paper.arxiv_id == arxiv_id)
        return self.session.scalar(temp)
    
    def get_by_id(self, paper_id: UUID) -> Optional[Paper]:
        # return self.session.query(Paper).filter(Paper.id==paper_id).first()
        temp = select(Paper).where(Paper.id == paper_id)
        return self.session.scalar(temp)
    
    def get_all(self, limit: int=100, offset: int=0) -> List[Paper]:
        # return self.session.query(Paper).order_by(Paper.published_date.desc()).limit(limit).offset(offset).all()
        temp = select(Paper).order_by(Paper.published_date.desc()).limit(limit).offset(offset)
        return list(self.session.scalars(temp))
    
    def get_count(self) -> int:
        temp = select(func.count(Paper.id))
        return self.session.scalar(temp) or 0
     
    def get_processed_papers(self, limit: int = 100, offset: int = 0) -> List[Paper]:
        temp = (
            select(Paper).
            where(Paper.pdf_processed == True).
            order_by(Paper.pdf_processing_data.desc()).
            limit(limit).
            offset(offset)
        )
        return list(self.session.scalars(temp))
        
    def get_unprocessed_papers(self, limit: int = 100, offset: int = 0) -> List[Paper]:
        temp = (
            select(Paper).
            where(Paper.pdf_processed == False).
            order_by(Paper.published_date.desc()).
            limit(limit).
            offset(offset)
        ) 
        return list(self.session.scalars(temp))  
        
    def get_papers_with_raw_text(self, limit: int = 100, offset: int = 0) -> List[Paper]:
       temp = (
           select(Paper).
           where(Paper.raw_text != None).
           order_by(Paper.pdf_processed).
           limit(limit).
           offset(offset)
       )  
       return list(self.session.scalars(temp))
    
    def get_processing_stats(self) -> dict:
        """return statistics about pdf processing status"""
        
        total_papers = self.get_count()
        
        # processed_papers
        processed_temp = select(func.count(Paper.id)).where(Paper.pdf_processed == True)  
        processed = self.session.scalars(processed_temp) or 0
        
        # papers with text
        text_temp = select(func.count(Paper.id)).where(Paper.raw_text != None)
        papers_with_raw_text = self.session.scalars(text_temp) or 0
        
        return {
            "total_papers": total_papers,
            "processed_papers": processed,
            "papers_with_text": papers_with_raw_text,
            "processing_rate": (processed / total_papers * 100) if total_papers > 0 else 0,
            "text_extraction_rate": (papers_with_raw_text / processed * 100) if processed > 0 else 0
        }
        
        
    def update(self, paper: Paper) -> Paper:
        self.session.add(paper)   
        self.session.commit()
        self.session.refresh(paper)
        return paper
        
    def upsert(self, paper_create: PaperCreate) -> Paper:
        existing_paper = self.get_by_arxiv_id(paper_create.arxiv_id)
        if existing_paper:
            for key, value in paper_create.model_dump(exclude_unset=True).items():
                setattr(existing_paper, key, value)
            return self.update(existing_paper)
        else:
            return self.create(paper_create)