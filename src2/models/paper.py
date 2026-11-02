import uuid
from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy import BOOLEAN, TEXT, String, JSON, DateTime, Text, Column

from src2.db.interfaces.postgesql import Base

class Paper(Base):
    __tablename__ = "papers"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    arxiv_id = Column(String, nullable=False, Unique=True, index=True)
    title = Column(String, nullable=False)
    authors = Column(JSON, nullable=False)
    abstract = Column(Text, nullable=False)
    categories = Column(JSON, nullable=False)
    published_date = Column(DateTime, nullable=False)
    pdf_url = Column(String, nullable=False)
    
    creaed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default= lambda: datetime.now(timezone.utc))
    
    #  parsed PDF content
    raw_text = Column(Text, nullable=True)
    sections = Column(JSON, nullable=True)
    refrences = Column(JSON, nullable=True)
    
    # PDF processing metadata
    parser_used = Column(String, nullable=True)
    parser_metadata = Column(JSON, nullable=True)
    pdf_processing_data = Column(DateTime, nullable=True)
    pdf_processed = Column(BOOLEAN, nullable=False, default=False)
    
    