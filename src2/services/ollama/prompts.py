from typing import Any, Dict, List
from pathlib import Path
import json
from json import JSONDecodeError
import re

from pydantic import ValidationError

from src2.schemas.ollama import RAGResponse


class RAGPromptBuilder:
    
    def __init__(self):
        self.prompts_dir = Path(__file__).parent/"prompts"
        self.system_prompt = self._load_system_prompt()
        
    def _load_system_prompt(self):
        
        prompt_file = self.prompts_dir / "rag_system.txt"
        if not prompt_file.exists():
            return (
                """
                You are an AI assistant specialized in answering questions about academic papers from arXiv.
                Your answer MUST be based on the provided papers parts.
                """
            )
        return prompt_file.read_text().strip()
    
    def create_rag_prompt(self, query: str, chunks: List[Dict[str, Any]]) -> str:
        
        prompt = f"{self.system_prompt}\n\n"
        prompt += "### Context From Papers:\n\n"
        
        for i, chunk in enumerate(chunks, 1):
            
            chunk_text = chunk.get("chunk_text", chunk.get("content", ""))
            arxiv_id = chunk.get("arxiv_id")
            
            prompt += f"[{i}. arXiv:{arxiv_id}]\n"
            prompt += f"{chunk_text}\n\n"
            
        prompt += f"### Question:\n{query}\n\n"
        prompt += f"### Answer (cite sources using [arxiv:id] format):\n"
        
        return prompt
    
    def create_structured_prompt(self, query: str, chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
        
        prompt_text = self.create_rag_prompt(query=query, chunks=chunks)
        return {
            "prompt": prompt_text,
            "format": RAGResponse.model_json_schema
        }
        
        
class ResponseParser:
    
    @staticmethod
    def parse_structured_response(response: str) -> Dict[str, Any]:
        
        try:
            parsed_json = json.loads(response)
            validated_response = RAGResponse(**parsed_json)
            return validated_response.model_dump()
        except (ValidationError, JSONDecodeError):
            return ResponseParser._extract_json_fallback(response)
        
            
    @staticmethod
    def _extract_json_fallback(response: str) -> Dict[str, Any]:
        
        json_part = re.search(r"\{.*\}", response, re.DOTALL)
        if json_part:
            try:
                parsed = json.loads(json_part.group())
                validated = RAGResponse(**parsed)
                return validated.model_dump()
            except (ValidationError, JSONDecodeError):
                pass
        
        return {
            "answer": response,
            "sources": [],
            "confidence": "low",
            "citations": []
        }