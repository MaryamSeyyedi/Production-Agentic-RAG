import logging
import asyncio
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime

from dateutil import parser as date_parser

from sqlalchemy.orm import Session

from src2.config import Settings, get_settings
from src2.exceptions import MetadataFetchingException, PipelineException
from src2.repositories.paper import PaperRepository
from src2.schemas.arxiv.paper import ArxivPaper, PaperCreate
from src2.schemas.pdf_parser.models import ArxivMetadata, ParsedPaper, PdfContent
from src2.services.arxiv.client import ArxivClient
from src2.services.pdf_parser.parser import PDFParserService
from src2.services.opensearch.client import OpenSearchClient

logger = logging.getLogger(__name__)


class MetadataFetcher:
    """service for fetching arxiv papers, PDF processing and db storage
    Pipeline:
    1. fetch paper metadata from arxiv API
    2. download PDFs with caching
    3. parse PDFs with Docling parser
    4. store paper data in PostgreSQL,
    5. index paper data in OpenSearch
    """
    
    def __init__(
        self,
        arxiv_client: ArxivClient,
        pdf_parser: PDFParserService,
        opensearch_client: Optional[OpenSearchClient] = None,
        pdf_cache_dir: Optional[Path] = None,
        max_concurrent_downloads: int = 5,
        max_concurrent_parsing: int = 3,
        settings: Optional[Settings] = None,
    ) -> None:
        
        self.arxiv_client = arxiv_client
        self.pdf_parser = pdf_parser
        self.opensearch_client = opensearch_client
        self.pdf_cache_dir = pdf_cache_dir or self.arxiv_client.pdf_cache_dir
        self.max_concurrent_downloads = max_concurrent_downloads
        self.max_concurrent_parsing = max_concurrent_parsing
        self.settings = settings or get_settings()
        
    async def fetch_and_process_papers(
        self,
        max_results: Optional[int] = None,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        process_pdfs: bool = True,
        store_to_db: bool = True,
        db_session: Optional[Session] = None,
        index_to_opensearch: bool = False
    ) -> Dict[str, Any]: 
        
        results = {
            "papers_fetched": 0,
            "papers_downloaded": 0,
            "pdfs_parsed": 0,
            "papers_stored": 0,
            "processing_time": 0,
            "errors": []
        }
        
        start_time = datetime.now()
        
        try:
            # 1. fetch paper metadata from archiv
            papers = await self.arxiv_client.fetch_papers(
                max_results=max_results,
                from_date=from_date,
                to_date=to_date,
                sort_by="submittedDate",
                sort_order="descending"
            )
            results['papers_fetched'] = len(papers)
            
            if not papers:
                logger.warning(f"no papers fetched")
                return results
        
            # 2. process PDFs
            processed = {}
            if process_pdfs:
                processed = await self._process_pdfs_batch(papers)
                results['papers_downloaded'] = processed['downloaded']
                results['pdfs_parsed'] = processed['parsed']
                results['errors'] = processed['errors']
                
            # 3. store to db
            if store_to_db and db_session:
                stored_count = self._store_papers_to_db(papers, processed.get("parsed_papers", {}), db_session)
                results['papers_stored'] = stored_count
                logger.info(f"storing papers to DB")
            elif store_to_db:
                logger.warning(f"no session provided for db storage")
                results["errors"].append("db session not provided for storage")
                
            # 4. index to opensearch
            if index_to_opensearch and self.opensearch_client:
                logger.info(f"indexing papers to opensearch")
                indexed_count =  self._index_papers_to_opensearch(papers, processed.get("parsed_papers", {}))
                results["indexed_count"] = indexed_count
            elif index_to_opensearch and not self.opensearch_client:
                logger.warning(f"opensearch indexing requested. but no client provided")
                results["errors"].append(f"opensearch client not provided for indexing")
                      
            
            end_time = datetime.now()
            processing_time = (end_time - start_time).total_seconds()
            results["processing_time"] = processing_time
            
            logger.info(f"fetching - processing - storing - indexing pipeline completed in {processing_time} seconds. {results['papers_fetched']} papers fetched. {results['papers_downloaded']} papers downloaded. {results['pdfs_parsed']} papers parsed. {results['papers_stored']} papers stored in DB. with {len(results['errors'])} errors")
            
            if results['errors']:
                logger.warning(f"errors summary:")
                for i, error in enumerate(results['errors'][:5], 1):
                    logger.warning(f"{i}, {error}")
                if len(results["errors"]) > 5:
                    logger.warning(f"... and {len(results['errors']) - 5} other errors")
    

            return results
        
        except Exception as e:
            logger.error(f"pipeline error: {str(e)}")
            results["errors"].append(f"pipeline error: {str(e)}")
            raise PipelineException(f"pipeline error: {str(e)}") from e
        
    
    def _index_papers_to_opensearch(self, papers: List[ArxivPaper], parsed_papers: Dict[str, ParsedPaper]) -> int:
        
        indexed_count = 0
        for paper in papers:
            try:
                parsed_paper = parsed_papers.get(paper.arxiv_id)

                opensearch_data = {
                    "arxiv_id": paper.arxiv_id,
                    "title": paper.title,
                    "abstract": paper.abstract,
                    "authors": paper.authors if isinstance(paper.authors, str) else " ,".join(paper.authors),
                    "pdf_url": paper.pdf_url,
                    "categories": paper.categories,
                    "published_at": paper.published_date.isoformat() if hasattr(paper.published_date, "isoformat") else str(paper.published_date)
                }
                
                if parsed_paper and parsed_paper.pdf_content:
                    max_text_size = self.settings.opensearch.max_text_size
                    opensearch_data["raw_text"] = parsed_paper.pdf_content.raw_text[:max_text_size]
                else:
                    opensearch_data["raw_text"] = ""
                    
                if self.opensearch_client.index_paper(opensearch_data):
                    indexed_count += 1
                    logger.debug(f"paper {paper.arxiv_id} indexed to opensearch")
                else:
                    logger.warning(f"failed to index paper {paper.arxiv_id} to opensearch")
            
            except Exception as e:
                logger.error(f"error indexing paper {paper.arxiv_id} to opensearch: {str(e)}")
                
        logger.info(f"indexed {indexed_count}/{len(papers)} papers to opensearch")
        return indexed_count
        
        
        
    async def _process_pdfs_batch(self, papers: List[ArxivPaper]) -> Dict[str, Any]:
        
        results = {
            "downloaded":0,
            "parsed": 0,
            "errors": [],
            "parsed_papers": {},
            "download_failures": [],
            "parse_failures": []
        }
        
        logger.info(f"starting async pipeline for {len(papers)} papers..")
        logger.info(f"concurrent downloads: {self.max_concurrent_downloads}")
        logger.info(f"concurrent parsing: {self.max_concurrent_parsing}")
        
        download_semaphore = asyncio.Semaphore(self.max_concurrent_downloads)
        parse_semaphore = asyncio.Semaphore(self.max_concurrent_parsing)
        
        pipeline_tasks = [self._download_and_parse_pipeline(paper, download_semaphore, parse_semaphore) for paper in papers]
        pipeline_results = await asyncio.gather(*pipeline_tasks, return_exceptions=True)
        
        for paper, result in zip(papers, pipeline_results):
            if isinstance(result, Exception):
                error_msg = f"pipeline error for {paper.arxiv_id}: {str(result)}"
                logger.error(error_msg)
                results["errors"].append(error_msg)
            elif result:
                download_success, parsed_paper = result
                if download_success:
                    results["downloaded"] += 1
                    
                    if parsed_paper:
                        results["parsed"] += 1
                        results["parsed_papers"][paper.arxiv_id] = parsed_paper
                    else:
                        results["parse_failures"].append(paper.arxiv_id)
                
                else:
                    results["download_failures"].append(paper.arxiv_id)
            else:
                results["download_failures"].append(paper.arxiv_id)
                
        logger.info(f"pdf processing: {results['downloaded']} / {len(papers)} downloaded, {results['parsed']} parsed.")
        if results['download_failures']:
            logger.warning(f"download failures: {len(results['download_failures'])}")
        if results['parse_failures']:
            logger.warning(f"parse failures: {len(results['parse_failures'])}")
        
        return results
        
        
    async def _download_and_parse_pipeline(self,
                                           paper: ArxivPaper,
                                           download_semaphore: asyncio.Semaphore,
                                           parse_semaphore: asyncio.Semaphore) -> tuple:
        
        
        download_success = False
        parsed_paper = None
        
        try:
            # 1, download PDF with download concurrency control
            async with download_semaphore:
                logger.debug(f"starting download {paper.arxiv_id}")
                pdf_path = await self.arxiv_client.download_pdf(paper, False)
                
                if pdf_path:
                    logger.debug(f"download completed: {paper.arxiv_id}")
                    download_success = True
                else:
                    logger.error(f"download failed: {paper.arxiv_id}")
                    return (False, None)
                
            # 2. parse PDF with parse concurrency control
            async with parse_semaphore:
                logger.debug(f"starting parse: {paper.arxiv_id}")
                pdf_content = self.pdf_parser.parse_pdf(pdf_path=pdf_path)
                
                if pdf_content:
                    arxiv_metadata = ArxivMetadata(
                        title=paper.title,
                        authors=paper.authors,
                        abstract=paper.abstract,
                        arxiv_id=paper.arxiv_id,
                        categories=paper.categories,
                        pdf_url=paper.pdf_url,
                        published_date=paper.published_date 
                    )
                    logger.debug(f"parse complete: {paper.arxiv_id}")
                else:
                    logger.warning(f"parse failed: {paper.arxiv_id}. continuing with metadata only")
        
        except Exception as e:
            logger.error(f"pipeline error for paper: {paper.arxiv_id}")
            raise MetadataFetchingException(f"pipeline error for paper: {paper.arxiv_id}")   
        
        return (download_success, parsed_paper)
        
    
    def _serialize_parsed_content(self, parsed_paper: ParsedPaper) -> Dict[str, Any]:
        
        try:
            pdf_content = parsed_paper.pdf_content
            
            sections = [
                {
                    "title": section.title,
                    "content": section.content
                }
                for section in pdf_content.sections
            ]
            refrences = list(pdf_content.refrences)
            
            return {
                "raw_text": pdf_content.raw_text,
                "sections": pdf_content.sections,
                "refrences": refrences,
                "parser_used": pdf_content.parser_used.value if pdf_content.parser_used else None,
                "parser_metadata": pdf_content.metadata or {},
                "pdf_processed": True,
                "pdf_processing_date": datetime.now()
            }
    
        except Exception as e:
            logger.error(f"failed serializing parsed content: {str(e)}")
            return {"pdf_processed": False, "parser_metadata": {"error": {str(e)}}}
    
    def _store_papers_to_db(self, papers: List[ArxivPaper], parsed_papers: Dict[str, ParsedPaper], db_session: Session) -> int:
        
        paper_repo = PaperRepository(session=db_session)
        stored_count = 0
        
        for paper in papers:
            try:
                published_date = (
                    date_parser.parse(paper.published_date) if isinstance(paper.published_date, str) else paper.published_date
                )
                paper_data = {
                    "arxiv_id": paper.arxiv_id,
                    "title": paper.title,
                    "authors": paper.authors,
                    "abstract": paper.abstract,
                    "categories": paper.categories,
                    "published_date": published_date,
                    "pdf_url": paper.pdf_url,
                }
                parsed_paper = parsed_papers.get(paper.arxiv_id)
                if parsed_paper:
                    parsed_content = self._serialize_parsed_content(parsed_paper)
                    paper_data.update(parsed_content)
                    logger.debug(f"storing paper {paper.arxiv_id} with parsed content")
                else:
                    paper_data.update(
                        {
                            "pdf_processed": False,
                            "parser_metadata": {"note": "PDF processing not available or failed"}
                        }
                    )
                    logger.debug(f"storing paper {paper.arxiv_id} with metadata only")
                    
                paper_create = PaperCreate(**paper_data)
                stored_paper = paper_repo.upsert(paper_create)
                
                if stored_paper:
                    stored_count += 1
                    content_info = "with parsed content" if parsed_paper else " with metadata only"
                    logger.debug(f"stored paper {paper.arxiv_id} to database {content_info}")
            
            except Exception as e:
                logger.error(f"failed to store paper {paper.arxiv_id} to db: {str(e)}")
                
        try:
            db_session.commit()
            logger.info(f"commited {stored_count} papers to db with full content")
        except Exception as e:
            logger.error(f"failed to commit papers to db: {str(e)}")
            db_session.rollback()
            stored_count = 0

        return stored_count
        
        
                      
def make_metadata_fetcher(
    arxiv_client: ArxivClient,
    pdf_parser: PDFParserService,
    opensearch_client: Optional[OpenSearchClient] = None,
    pdf_cache_dir: Optional[Path] = None,
    settings: Optional[Settings] = None,
) -> MetadataFetcher:
    
    if settings is None:
       settings =  get_settings()
       
    return MetadataFetcher(
        arxiv_client=arxiv_client,
        pdf_parser=pdf_parser,
        pdf_cache_dir=pdf_cache_dir,
        opensearch_client=opensearch_client
        max_concurrent_downloads=5,
        max_concurrent_parsing=1,
        settings=settings
    )