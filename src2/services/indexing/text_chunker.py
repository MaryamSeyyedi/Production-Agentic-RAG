import logging
from typing import List, Dict, Optional, Union
import json
import re

from src2.schemas.indexing.models import ChunkMetadata, TextChunk

logger = logging.getLogger(__name__)


class TextChunker:
    
    def __init__(
        self,
        chunk_size: int = 500,
        overlap_size: int = 100,
        min_chunk_size: int = 100
    ):
        self.chunk_size = chunk_size
        self.overlap_size = overlap_size
        self.min_chunk_size = min_chunk_size
        
        if overlap_size >= chunk_size:
            raise ValueError(f"overlap size must be less than chunk size")
        
        logger.info(f"text chunker initialized with:\nchunk size: {chunk_size}\noverlap size: {overlap_size}\nmin chunk size: {min_chunk_size}")
        
        
    def _split_into_words(self, text: str) -> List[str]:
          
        #   words = text.split(" ")
        words = re.findall("\S+", text)
        return words
    
    def _reconstruct_text(self, words: List[str]) -> str:
        
        text = " ".join(words)
        return text
    
    def _create_section_chunk(
        self,
        chunk_text: str,
        section_title: str,
        chunk_index: int,
        arxiv_id: str,
        paper_id: str
    ) -> TextChunk:
        
        return TextChunk(
            text=chunk_text,
            arxiv_id=arxiv_id,
            paper_id=paper_id,
            metadata=ChunkMetadata(
                chunk_index=chunk_index,
                start_char=0,
                end_char=len(chunk_text),
                word_count=len(chunk_text.split()),
                overlap_with_previous=0,
                overlap_with_next=0,
                section_title=section_title
            )
        )
        
    def _is_metadata_content(self, content: str) -> bool:
        
        lower_content = content.lower()
        word_count = len(lower_content.split())
        metadata_patterns = [
            "@",  
            "arxiv:",  
            "university",
            "institute",
            "department",
            "college",
            "gmail.com",
            "edu",
            "ac.uk",
            "preprint",
        ]
        
        if word_count < 30:
            metadata_word_count = sum(1 for pattern in metadata_patterns if pattern in lower_content)
            if metadata_word_count >= 2:
                return True
        return False        
    
    def _is_duplicate_abstract(self, content: str, abstract: str, abstract_words: set) -> bool:
        
        abstract_lower = abstract.lower().strip()
        content_lower = content.lower().strip()
        
        if content_lower in abstract_lower or abstract_lower in content_lower:
            return True
        
        content_words = set(content_lower.split())
        
        if len(abstract_words) > 10:
            overlap = len(abstract_words.intersection(content_words))
            if (overlap / len(abstract_words)) >= 0.8:
                return True
        return False     
        
    def _is_metadata_section(self, section_title: str) -> bool:
        
        title_lower = section_title.lower()
        
        metadata_patterns = [
            "content",
            "header",
            "authors",
            "author",
            "affiliation",
            "email",
            "arxiv",
            "preprint",
            "submitted",
            "received",
            "accepted",
        ]
        
        if title_lower in metadata_patterns or len(title_lower) < 5:
            return True
        
        for pattern in metadata_patterns:
            if pattern in title_lower and len(title_lower) < 20:
                return True
            
        return False
    
    def _split_large_section(self,
                             full_section_text: str,
                             header: str,
                             section_title: str,
                             base_chunk_index: int,
                             arxiv_id: str,
                             paper_id: str) -> List[TextChunk]:
        
        section_without_header = full_section_text[len(header):]
        
        traditional_chunks = self.chunk_text(section_without_header, arxiv_id, paper_id)
        
        chunks_with_headers = []
        
        for i, chunk in enumerate(traditional_chunks):
            
            text_with_header = f"{header} {chunk.text}"
            chunk_with_header = TextChunk(
                text=text_with_header,
                arxiv_id=arxiv_id,
                paper_id=paper_id,
                metadata=ChunkMetadata(
                    chunk_index=base_chunk_index + i,
                    start_char=chunk.metadata.start_char,
                    end_char=chunk.metadata.endchar + len(header),
                    word_count=len(text_with_header.split()),
                    overlap_with_previous=chunk.metadata.overlap_with_previous,
                    overlap_with_next=chunk.metadata.overlap_with_next,
                    section_title=f"{section_title} (Part {i+1})"
                )
            )
            
            chunks_with_headers.append(chunk_with_header)
            
        return chunks_with_headers
      
    def _create_combined_chunk(self,
                               header: str,
                               small_sections: List,
                               existing_chunks: List,
                               arxiv_id: str,
                               paper_id: str) -> List[TextChunk]:
        
        if not small_sections:
            return []
        
        combined_content = []
        total_words = 0
        
        for title, content, word_count in small_sections:
            combined_content.append(
                f"Section: {title}\n\n{content}"
            )
            total_words += word_count
            
        combined_text = f"{header} {'\\n\\n'.join(combined_content)}"
        
        if len(header.split()) + total_words < 200 and existing_chunks:
            
            prev_chunk = existing_chunks[-1]
            merged_text = f"{prev_chunk.text}\\n\\n{'\\n\\n'.join(combined_content)}"

            existing_chunks[-1] = TextChunk(
                text=merged_text,
                arxiv_id=arxiv_id,
                paper_id=paper_id,
                metadata=ChunkMetadata(
                    chunk_index=prev_chunk.metadata.chunk_index,
                    start_char=0,
                    end_char=len(merged_text),
                    word_count=len(merged_text.split()),
                    overlap_with_previous=0,
                    overlap_with_next=0,
                    section_title=f"{prev_chunk.metadata.section_title} + Combined"
                )
            )
            return []
        
        sections_titles = [title for title, _, _ in small_sections]
        combined_title = " + ".join(sections_titles[:3])
        if len(sections_titles) > 3:
            combined_title += f" + {len(sections_titles) -3} more"
        
        chunk = self._create_section_chunk(
            combined_text,
            combined_title,
            len(existing_chunks),
            arxiv_id,
            paper_id
        )
        
        return [chunk]
    
    def _filter_sections(
        self,
        sections_dict: Dict[str, str],
        abstract: str
    ) -> Dict[str, str]:
        
        filtered = {}
        abstract_words = set(abstract.lower().split())
        
        for section_title, section_content in sections_dict.items():
            
            content = str(section_content).strip()
            if not content:
                continue
            
            if self._is_metadata_section(section_title):
                continue
            
            if self._is_duplicate_abstract(content, abstract, abstract_words):
                continue
            
            if len(content.split()) < 20 and self._is_metadata_content(content):
                continue
            
            filtered[section_title] = content
        
        return filtered
                      
    def _parse_sections(
        self,
        sections: Union[Dict[str, str], str, List]
    ) -> Dict[str, str]:
        
        if isinstance(sections, dict):
            return sections
        
        elif isinstance(sections, list):
            result = {}
            for i, section in enumerate(sections):
                if isinstance(section, dict):
                    title = section.get("title", section.get("heading", f"Section {i + 1}"))
                    content = section.get("content", section.get("text", ""))
                    result[title] = content
                else:
                    result[f"Section {i+1}"] = str(section)
            return result
        
        elif isinstance(sections, str):
            try:
                parsed_sections = json.loads(sections)   
                if isinstance(parsed_sections, dict):
                    return parsed_sections
                elif isinstance(parsed_sections, list):
                    result = {}
                    for i, section in enumerate(parsed_sections):
                        if isinstance(section, dict):
                            title = section.get("title", section.get("heading", f"Section {i + 1}"))
                            content = section.get("content", section.get("text", ""))
                            result[title] = content
                        else:
                            result[f"Section {i+1}"] = str(section)
                    return result
            except json.JSONDecodeError:
                logger.warning(f"failed to parse sections")
        return {}
     
    def chunk_paper(
        self,
        title: str,
        abstract: str,
        full_text: str,
        arxiv_id: str,
        paper_id: str,
        sections: Optional[Union[Dict[str, str], str, List]] = None
    ) -> List[TextChunk]:
        
        if sections:
            try:
                section_chunks = self._chunk_by_sections(
                    title,
                    abstract,
                    arxiv_id,
                    paper_id,
                    sections
                )
                if section_chunks:
                    logger.info(f"{len(section_chunks)} section-based chunks created for arxiv id: {arxiv_id}")
                    return section_chunks
            except Exception as e:
                logger.warning(f"section-based chunking failed: {str(e)}")
                
            
        logger.info(f"using traditional word-based chunking for arxiv id: {arxiv_id}")
        return self.chunk_text(full_text, arxiv_id, paper_id)
    
    def chunk_text(
        self,
        text: str,
        arxiv_id: str,
        paper_id: str
    ) -> List[TextChunk]:
        
        if not text or not text.strip():
            logger.warning(f"paper {arxiv_id} has no text")
            return []
        
        words = self._split_into_words(text)
        if len(words) < self.min_chunk_size:
            logger.warning(f"paper {arxiv_id} has only {len(words)} words which is less than min chunk size")
            if words:
                return [
                    TextChunk(
                        text=self._reconstruct_text(words, text),
                        arxiv_id=arxiv_id,
                        paper_id=paper_id,
                        metadata=ChunkMetadata(
                            chunk_index=0,
                            start_char=0, 
                            end_char=len(text),
                            word_count=len(words),
                            overlap_with_next=0,
                            overlap_with_previous=0
                        )
                    )
                ]
            return []
        
        chunks = []
        chunk_index = 0
        current_position = 0
        
        while current_position < len(words):
            
            chunk_start = current_position
            chunk_end = min(len(words), current_position + self.chunk_size)        
            chunk_words = words[chunk_start:chunk_end]
            chunk_text = self._reconstruct_text(chunk_words)
            
            start_char = len(" ".join(words[:chunk_start])) if chunk_start > 0 else 0
            end_char = len(" ".join(words[:chunk_end]))
        
            overlap_with_previous = min(self.overlap_size, chunk_start) if chunk_start > 0 else 0
            overlap_with_next = self.overlap_size if chunk_end < len(words) else 0

            chunk = TextChunk(
                text=chunk_text,
                metadata=ChunkMetadata(
                    chunk_index=chunk_index,
                    start_char=start_char,
                    end_char=end_char,
                    word_count=len(chunk_words),
                    overlap_with_previous=overlap_with_previous,
                    overlap_with_next=overlap_with_next,
                    section_title=None,  
                ),
                arxiv_id=arxiv_id,
                paper_id=paper_id,
            )
            chunks.append(chunk)
            
            current_position += self.chunk_size - self.overlap_size
            chunk_index += 1

            if chunk_end >= len(words):
                break
        logger.info(f" paper {arxiv_id} chunked with {len(words)} words, {len(chunks)} chunks")

        return chunks
    
    def _chunk_by_sections(
        self,
        title: str,
        abstract: str,
        arxiv_id: str,
        paper_id: str,
        sections: Union[Dict[str, str], str, List]
    ) -> List[TextChunk]:
        
        sections_dict = self._parse_sections(sections=sections)
        if not sections_dict:
            return []
        
        sections_dict = self._filter_sections(sections_dict, abstract)
        if not sections_dict:
            logger.warning(f"no sections found after filtering for arxiv id: {arxiv_id}")
            return []
        
        header = f"{title}\n\nAbstract: {abstract}\n\n"
        chunks = []
        small_sections = []
        sections_items = list(sections_dict.items())
        
        for i, (section_title, section_content) in enumerate(sections_items):
            content_str = str(section_content) if section_content else ""
            section_words_count = len(content_str.split())
            
            if section_words_count < 100:
                small_sections.append((section_title, content_str, section_words_count))
                
                if i == len(sections_items) -1 or len(str(sections_items[i+1][1]).split()) >= 100:
                    chunks.extend(self._create_combined_chunk(header, small_sections, chunks, arxiv_id, paper_id))
                    small_sections = []
                    
                elif 100 <= section_words_count <= 800:
                    chunk_text = f"{header}Section: {section_title}\n\n{content_str}"
                    chunk = self._create_section_chunk(chunk_text, section_title, len(chunks), arxiv_id, paper_id)
                    chunks.append(chunk)
                
                else:
                    section_text = f"Section: {section_title}\n\n{content_str}"
                    full_section_text = f"{header}{section_text}"
                    section_chunks = self._split_large_section(
                        full_section_text, header, section_title, len(chunks), arxiv_id, paper_id
                    )
                    chunks.extend(section_chunks)

        return chunks