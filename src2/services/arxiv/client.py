import logging
import asyncio
import httpx
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from urllib.parse import urlencode, quote
from functools import cached_property
from xml.etree.ElementTree import ET

from src2.config import ArxivSettings
from src2.exceptions import ArxivAPIException, ArxivAPITimeoutError, ArxivParseError, PDFDownloadException, PDFDownloadTimeoutError
from src2.schemas.arxiv.paper import ArxivPaper



logger = logging.getLogger(__name__)


class ArxivClient:
    """client for fetching papers from arxiv API"""
    
    def __init__(self, settings: ArxivSettings):
        self._settings = settings
        self._last_request_time: Optional[float] = None
        
    @cached_property
    def pdf_cache_dir(self) -> Path:
        cache_dir = Path(self._settings.pdf_cache_dir)
        cache_dir.mkdir(exist_ok=True, parents=True)
        return cache_dir
    
    @property
    def base_url(self) -> str:
        return self._settings.base_url
    
    @property
    def namespaces(self) -> dict:
        return self._settings.namespaces
    
    @property
    def rate_limit_delay(self) -> float:
        return self._settings.rate_limit_delay
    
    @property
    def timeout_seconds(self) -> int:
        return self._settings.timeout_seconds
    
    @property
    def max_results(self) -> int:
        return self._settings.max_results
    
    @property
    def search_category(self) -> str:
        return self._settings.search_category
    
    
    async def fetch_papers(
        self,
        max_results: Optional[int] = None,
        start: int = 0,
        sort_by: str = "submittedDate",
        sort_order: str = "descending",
        from_date: Optional[str] = None,
        to_date: Optional[str] = None
    ) -> List[ArxivPaper]:
        """fetch papers from arxiv based on configured category

        Args:
            max_results (Optional[int], optional): maximum number of papers to fetch. Defaults to None.
            start (int, optional): pagination starting index. Defaults to 0.
            sort_by (str, optional): sorting criteria (e.g submittedDate, relevance, lastUpdatedDate). Defaults to "submittedDate".
            sort_order (str, optional): sort order (ascending or descending). Defaults to "descending".
            from_date (Optional[str], optional): filter papers submitted after this date (YYYYMMDD). Defaults to None.
            to_date (Optional[str], optional): filter papers submitted before this date (YYYYMMDD). Defaults to None.

        Returns:
            List[ArxivPaper]: list of papers matched to the configured category
        """
        
        if max_results is None:
            max_results = self.max_results
            
        search_query = f"cat:{self.search_category}"
        
        if from_date or to_date:
            date_from = f"{from_date}0000" if from_date else "*"
            date_to = f"{to_date}2359" if to_date else "*"
            
            search_query += f"AND submittedDate:[{date_from}+TO+{date_to}]"
            
        parameters = {
            "search_query": search_query,
            "start": start,
            "max_results": max_results,
            "sortBy": sort_by,
            "sortOrder": sort_order
        }
    
        safe_chars = ":+[]*"
        url = f"{self.base_url}?{urlencode(parameters, quote_via=quote, safe=safe_chars)}"
    
        try:
            # add rate limiting delay
            if self._last_request_time is not None:
                delta = time.time() - self._last_request_time
                if delta < self.rate_limit_delay:
                    sleep_time = self.rate_limit_delay - delta
                    await asyncio.sleep(sleep_time)
    
    
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(url)
                response.raise_for_status()
                xml_data = response.text
            
            papers = self._parse_response(xml_data=xml_data)
            logger.info(f"search based on query returned {len(papers)} papers")
            return papers
    
        except httpx.TimeoutException as e:
            logger.error(f"arxiv API timeout fetching papers: {str(e)}")
            raise ArxivAPITimeoutError(f"arxiv API timeout fetching query papers: {str(e)}")
        except httpx.HTTPStatusError as e:
            logger.error(f"arxiv API returned error fetching query papers: {str(e)}")
            raise ArxivAPIException(f"arxiv API returned error fetching papers: {str(e.response.status_code)}")
        except Exception as e:
                logger.error(f"unexpected error fetching papers: {str(e)}")
                raise ArxivAPIException(f"unexpected error fetching papers: {str(e)}")
                    

    
    async def fetch_papers_with_query(
        self,
        search_query: str,
        max_results: Optional[int] = None,
        start: int = 0,
        sort_by: str = "submittedDate",
        sort_order: str = "descending"
    ) -> List[ArxivPaper]:
        """fetch papers from arxiv using search query

        Args:
            search_query (str): custom search query
            max_results (Optional[int], optional): maximum number of papers to fetch. Defaults to None.
            start (int, optional): pagination starting index. Defaults to 0.
            sort_by (str, optional): sorting criteria (e.g submittedDate, relevance, lastUpdatedDate). Defaults to "submittedDate".
            sort_order (str, optional): sort order (ascending or descending). Defaults to "descending".

        Returns:
            List[ArxivPaper]: list of papers matched to the query
        """
        
        if max_results is None:
            max_results = self.max_results
            
        parameters = {
            "search_query": search_query,
            "max_results": max_results,
            "start": start,
            "sortBy": sort_by,
            "sortOrder": sort_order
        }   
        
        safe_chars = ":+[]*"
        url = f"{self.base_url}?{urlencode(parameters, quote_via=quote, safe=safe_chars)}"
    
        try:
            # add rate limiting delay
            if self._last_request_time is not None:
                delta = time.time() - self._last_request_time
                if delta < self.rate_limit_delay:
                    sleep_time = self.rate_limit_delay - delta
                    await asyncio.sleep(sleep_time)
    
    
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(url)
                response.raise_for_status()
                xml_data = response.text
            
            papers = self._parse_response(xml_data=xml_data)
            logger.info(f"search based on query returned {len(papers)} papers")
            return papers
    
        except httpx.TimeoutException as e:
            logger.error(f"arxiv API timeout fetching query: {search_query}: {str(e)}")
            raise ArxivAPITimeoutError(f"arxiv API timeout fetching query: {search_query}: {str(e)}")
        except httpx.HTTPStatusError as e:
            logger.error(f"arxiv API returned error fetching query: {search_query}: {str(e)}")
            raise ArxivAPIException(f"arxiv API returned error fetching query: {search_query}: {str(e.response.status_code)}")
        except Exception as e:
                logger.error(f"unexpected error fetching query: {search_query}: {str(e)}")
                raise ArxivAPIException(f"unexpected error fetching query: {search_query}: {str(e)}")
                    
    
    
    
    async def fetch_paper_by_id(self, arxiv_id: str) -> Optional[ArxivPaper]:
        """fetch a paper by arxiv id

        Args:
            arxiv_id (str): id of a specific paper

        Returns:
            Optional[ArxivPaper]: ArxivPaper or None
        """

        # remove version
        clean_id = arxiv_id.split("v") if "v" in arxiv_id else arxiv_id
        parameters = {"id_list": clean_id, "max_results": 1}
        
        safe_chars = ":+[]*"
        url = f"{self.base_url}?{urlencode(parameters, quote_via=quote, safe=safe_chars)}"
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(url)
                response.raise_for_status()
                xml_data = response.text
            
            papers = self._parse_response(xml_data)
            if papers:
                return papers[0]
            else:
                logger.warning(f"paper {arxiv_id} not found")
                return None
        
        except httpx.TimeoutException as e:
            logger.error(f"arxiv API timeout for paper {arxiv_id}: {str(e)}")
            raise ArxivAPITimeoutError(f"arxiv API timeout for paper {arxiv_id}: {str(e)}")
        except httpx.HTTPStatusError as e:
            logger.error(f"arxiv API returned error for paper {arxiv_id}: {str(e)}")
            raise ArxivAPIException(f"arxiv API returned error for paper {arxiv_id}: {str(e.response.status_code)}")
        except Exception as e:
                logger.error(f"unexpected error fetching paper {arxiv_id}: {str(e)}")
                raise ArxivAPIException(f"unexpected error fetching paper {arxiv_id}: {str(e)}")
                

    
    
    def _parse_response(self, xml_data: str) -> List[ArxivPaper]:
        """parse arxiv API xml into list of ArxivPaper

        Args:
            xml_data (str): raw xml response

        Returns:
            List[ArxivPaper]: list of parsed ArxivPaper objects
        """
    
        try:
            root = ET.fromstring(xml_data)
            entries = root.findall("atom:entry", self.namespaces)
            
            papers = []
            for entry in entries:
                paper = self._parse_single_entry(entry)
                if paper:
                    papers.append(paper)
            return papers
        
        except ET.ParseError as e:
            logger.error(f"parsing arxiv XML response failed: {str(e)}")
            raise ArxivParseError(f"parsing arxiv XML response failed: {str(e)}")
                
        except Exception as e:
            logger.error(f"unexpected error parsing arxiv XML response: {str(e)}")
            raise ArxivParseError(f"unexpected error parsing arxiv XML response: {str(e)}")
                           
    
    
    
    def _parse_single_entry(self, entry: ET.Element) -> Optional[ArxivPaper]:
        """parse a single entry from arxiv xml response

        Args:
            entry (ET.Element): XML entry element

        Returns:
            Optional[ArxivPaper]: ArxivPaper object or None
        """

        try:
            arxiv_id = self._get_arxiv_id(entry)
            if not arxiv_id:
                return None
            
            title = self._get_text(entry, "atom:title", clean_newlines=True)
            authors = self._get_authors(entry)
            abstract = self._get_text(entry, "atom:summary", clean_newlines=False)
            published_date = self._get_text(entry, "atom:published")
            categories = self._get_categories(entry)
            pdf_url = self._get_pdf_url(entry)
            
            return ArxivPaper(
                arxiv_id=arxiv_id,
                title=title,
                authors=authors,
                abstract=abstract,
                published_date=published_date,
                categories=categories,
                pdf_url=pdf_url, 
            )
        except Exception as e:
            logger.error(f"parsing entry failed: {str(e)}")
            return None
    
    
    def _get_text(self, element: ET.Element, path: str, clean_newlines: bool = False) -> str:
        """extract text from XML element

        Args:
            element (ET.Element): XML element
            path (str): XPath to find the text element
            clean_newlines (bool, optional): whether to replace newlines with spaces or not. Defaults to False.

        Returns:
            str: extracted text or empty string
        """

        term = element.find(path, self.namespaces)
        if term is None or term.text is None:
            return ""
        
        text = term.text.strip()
        if clean_newlines:
            return text.replace("\n", " ")
        else:
            return text
    
     
    
    def _get_arxiv_id(self, entry: ET.Element) -> Optional[str]:
        """extract arxiv id from entry

        Args:
            entry (ET.Element): XML entry element

        Returns:
            Optional[str]: arxiv id or None
        """

        id_term = entry.find("atom:id", self.namespaces)
        if id_term is None or id_term.text is None:
            return None
        return id_term.text.split("/")[-1]
    
   
    
    def _get_authors(self, entry: ET.Element) -> list[str]:
        """extract authors from entry

        Args:
            entry (ET.Element): XML entry element

        Returns:
            list[str]: list of authors
        """

        authors = []
        
        for author in entry.findall("atom:author", self.namespaces):
            name = self._get_text(author, "atom:name")
            if name:
                authors.append(name)
        return authors
    
    
    
    def _get_categories(self, entry: ET.Element) -> List[str]:
        """extract categories from entry

        Args:
            entry (ET.Element): XML entry element

        Returns:
            List[str]: list of categories
        """
    
        categories = []
        
        for category in entry.findall("atom:category", self.namespaces):
            term = category.get("term")
            if term:
                categories.append(term)
        return categories
    
    
    
    def _get_pdf_url(self, entry: ET.Element) -> str:
        """extract pdf url from entry links

        Args:
            entry (ET.Element): XML entry element

        Returns:
            str: PDF url or empty string
        """

        for link in entry.findall("atom:link", self.namespaces):
            if link.get("type") == "application/pdf":
                url = link.get("href", "")
                if url.startswith("http://arxiv.org/"):
                    url = url.replace("http://arxiv.org/", "https://arxiv.org/")
                return url
        return ""
    

    
    async def download_pdf(self, paper: ArxivPaper, force_download: bool = False) -> Optional[Path]:
        """download the PDF of the paper in local cache

        Args:
            paper (ArxivPaper): the given paper
            force_download (bool, optional): force to re-download even if the file exists. Defaults to False.

        Returns:
            Optional[Path]: path of the downloaded file or None
        """
    
        if not paper.pdf_url:
            logger.error(f"no pdf url for the paper: {paper.arxiv_id}")
            return None
        
        pdf_path = self._get_pdf_path(paper.arxiv_id)
        
        if pdf_path.exists() and not force_download:
            logger.info(f"PDF exists in cache: {pdf_path.name}")
            return pdf_path
        
        if await self._download_with_retry(paper.pdf_url, pdf_path):
            return pdf_path
        else:
            return None
    
    
    def _get_pdf_path(self, arxiv_id: str) -> Path:
        """get local path of a pdf file

        Args:
            arxiv_id (str): arxiv paper id

        Returns:
            Path: path of pdf file
        """
        file_name = arxiv_id.replace("/", "_") + ".pdf"
        return self.pdf_cache_dir / file_name
  
    
    async def _download_with_retry(self, url: str, path: Path, max_retries: int = 3) -> bool:
        """download a pdf with retry

        Args:
            url (str): URL of the PDF
            path (Path): path to save file
            max_retries (int, optional): max retry attempts. Defaults to 3.

        Returns:
            bool: whether the file was downloaded successfully or not
        """
        
        await asyncio.sleep(self.rate_limit_delay)
        
        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient() as client:
                    async with client.stream("GET", url) as response:
                        response.raise_for_status()
                        with open(path, "wb") as file:
                            async for chunk in response.aiter_bytes()
                                file.write(chunk)
                                
                logger.info(f"file successfully downloaded to {path}")
                return True
            
            except httpx.TimeoutException as e:
                if attempt < max_retries -1:
                    wait = 5 * (attempt + 1)
                    logger.warning(f"PDF download timeout for attempt {attempt+1}/{max_retries}: {str(e)}")
                    logger.info(f"retrying in {wait} seconds")
                    await asyncio.sleep(wait)
                else:
                    logger.error(f"PDF download failed after {max_retries} attempts due to timeout: {e}")
                    raise PDFDownloadTimeoutError(f"PDF download failed after {max_retries} attempts due to timeout: {e}")
            
            except httpx.HTTPError as e:
                if attempt < max_retries -1:
                    wait = 5 * (attempt + 1)
                    logger.warning(f"PDF download failed for attempt {attempt+1}/{max_retries}: {str(e)}")
                    logger.info(f"retrying in {wait} seconds")
                    await asyncio.sleep(wait)
                else:
                    logger.error(f"PDF download failed after {max_retries} attempts: {e}")
                    raise PDFDownloadTimeoutError(f"PDF download failed after {max_retries} attempts: {e}")
                
            except Exception as e:
                logger.error(f"unexpected download error: {str(e)}")
                raise PDFDownloadException(f"unexpected download error: {str(e)}")   
                    
        
        if path.exists():
            path.unlink()
        
        return False    