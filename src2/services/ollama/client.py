import logging
import httpx
from typing import Dict, List, Any, Optional
import json
from json import JSONDecodeError

from src2.config import Settings
from src2.exceptions import OllamaConnectionError, OllamaException, OllamaTimeoutError
from src2.services.ollama.prompts import ResponseParser, RAGPromptBuilder
from src2.schemas.ollama import RAGResponse

logger = logging.getLogger(__name__)


# class OllamaClient:
#     """Ollama client"""
    
#     def __init__(self, settings:Settings):
#         self.base_url = settings.ollama_host
#         self.timeout = httpx.Timeout(30.0)
        
#     async def health_check(self) -> Dict[str, str]:
#         try:
#             async with httpx.AsyncClient(timeout=5.0) as client:
#                 response = await client.get(f"{self.base_url}/api/version")
#                 if response.status_code == 200:
#                     version_data = response.json()
#                     return {
#                         "status": "healthy",
#                         "message": "Ollama service is running",
#                         "version": version_data.get("version", "unknown")
#                     }
#                 else:
#                     raise OllamaException(f"Ollama returned status: {response.status_code}")
                
#         except httpx.ConnectError as e:
#             raise OllamaConnectionError(f"can not connect to ollama server: {str(e)}")
#         except httpx.TimeoutException as e:
#             raise OllamaTimeoutError(f"Olama service timeout: {str(e)}")
#         except Exception as e:
#             raise OllamaException(f"Ollama health check failed: {str(e)}")
        
#     async def list_models(self) -> List[Dict[str, Any]]:
#         """list all available models

#         Returns:
#             List[Dict[str, Any]]: list of avilable models info
#         """
        
#         try:
#             async with httpx.AsyncClient(timeout=self.timeout) as client:
#                 response = await client.get(f"{self.base_url}/api/tags")
#                 if response.status_code == 200:
#                     data = response.json()
#                     return data.get("models", [])
#                 else:
#                     raise OllamaException(f"failure while listing ollama models: {response.status_code}")
                
#         except httpx.ConnectError as e:
#             raise OllamaConnectionError(f"can not connect to ollama service: {str(e)}")
#         except httpx.TimeoutException as e:
#             raise OllamaTimeoutError(f"ollama service timeout: {str(e)}")
#         except Exception as e:
#             raise OllamaException(f"Unknown error while listing ollama models: {e}")        
        
    
#     async def generate(self, model: str, prompt: str, stream: bool = False, **kwargs) -> Optional[Dict[str, Any]]:
#         """generate text using the requested model

#         Args:
#             model (str): name of a specified model
#             prompt (str): input prompt
#             stream (bool): whether to stream response or not

#         Returns:
#             Optional[Dict[str, Any]]: response of the model or None
#         """
        
#         try:
#             async with httpx.AsyncClient(timeout=self.timeout) as client:
#                 data = {"model": model, "prompt": prompt, "stream": stream, **kwargs}
#                 response = await client.post(f"{self.base_url}/api/generate", json=data)
                
#                 if response.status_code == 200:
#                     return response.json()
#                 else:
#                     raise OllamaException(f"generation failed: {response.status_code}")
                
#         except httpx.ConnectError as e:
#             raise OllamaConnectionError(f"can not connect to ollama service: {str(e)}")
#         except httpx.TimeoutException as e:
#             raise OllamaTimeoutError(f"ollama service timeout: {str(e)}")
#         except Exception as e:
#             raise OllamaException(f"Unknown error while generating with ollama: {e}")        
        
        
        
class OllamaClient:
    
    def __init__(self, settings: Settings):
        
        self.base_url = settings.ollama_host
        self.timeout = httpx.Timeout(float(settings.ollama_timeout))
        self.response_parser = ResponseParser()
        self.prompt_builder = RAGPromptBuilder()
        
    async def health_chech(self) -> Dict[str, Any]:
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(f"{self.base_url}/api/version")
                
                if response.status_code == 200:
                    return {
                        "status": "healthy",
                        "message": "ollama service is running",
                        "version": response.json().get("version", "unknown")
                    }
                else:
                    raise OllamaException(f"ollama returned {response.status_code} code")
                
        except httpx.ConnectError as e:
            raise OllamaConnectionError(f"can't connect to ollama server: {str(e)}")
        except httpx.TimeoutException as e:
            raise OllamaTimeoutError(f"ollama srvice timeout: {str(e)}")
        except OllamaException as e:
            raise
        except Exception as e:
            raise OllamaException(f"ollama health check failure: {str(e)}")
        
    
    async def list_models(self) -> List[Dict[str, Any]]:
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                if response.status_code == 200:
                    return response.json().get("models", [])
                else:
                    raise OllamaException(f"listing ollama models failure with {response.status_code} code")
                
        except httpx.ConnectError as e:
            raise OllamaConnectionError(f"can't connect to ollama server: {str(e)}")
        except httpx.TimeoutException as e:
            raise OllamaTimeoutError(f"ollama srvice timeout: {str(e)}")
        except OllamaException as e:
            raise
        except Exception as e:
            raise OllamaException(f"error listing models: {str(e)}")      
        
    
    async def generate(self, model: str, prompt: str, stream: bool = False, **kwargs) -> Optional[Dict[str, Any]]:
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                data = {
                    "model": model,
                    "prompt": prompt,
                    "stream": stream,
                    **kwargs 
                }
                response = await client.post(f"{self.base_url}/api/generate", json=data)
                if response.status_code == 200:
                    result = response.json()
                    
                    usage_metadata = {}
                    
                    if "prompt_eval_count" in result:
                        usage_metadata["prompt_tokens"] = result.get("prompt_eval_count", 0)
                    if "eval_count" in result:
                        usage_metadata["completion_tokens"] = result.get("eval_count", 0)              
                    if usage_metadata:
                       usage_metadata["total"] = usage_metadata.get("prompt_eval_count", 0) + usage_metadata.get("completion_tokens", 0)
                    if "total_duration" in result:
                        usage_metadata["latency_ms"] = round(result.get("total_duration",0) / 1000000, 2)
                    if "prompt_eval_duration" in result:
                        usage_metadata["prompt_eval_duration_ms"] = round(result.get("prompt_eval_duration", 0) / 1000000, 2)   
                    if "eval_duration" in result:
                        usage_metadata["eval_duration_ms"] = round(result.get("eval_duration", 0) / 1000000, 2)   
                    
                    result["usage_metadata"] = usage_metadata
                    logger.debug(f"usage metadata: {usage_metadata}")
                    return result  
                        
                else:
                    raise OllamaException(f"response generation failure with {response.status_code} code")
                
        except httpx.ConnectError as e:
            raise OllamaConnectionError(f"can't connect to ollama server: {str(e)}")
        except httpx.TimeoutException as e:
            raise OllamaTimeoutError(f"ollama srvice timeout: {str(e)}")
        except OllamaException as e:
            raise
        except Exception as e:
            raise OllamaException(f"generating with ollama failure: {str(e)}")
    
    async def generate_stream(self, model: str, prompt: str, **kwargs):
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                data = {
                    "model": model,
                    "prompt": prompt,
                    "stream": True,
                    **kwargs
                }
                async with client.stream("POST", url=f"{self.base_url}/api/generate", json=data) as response:
                    if response.status_code != 200:
                        raise OllamaException(f"ollama streaming generation failed with {response.status_code} code")
                    
                    async for line in response.aiter_lines():
                        if line.strip():
                            try:
                                chunk = json.loads(line)
                                yield chunk
                            except JSONDecodeError:
                                logger.warning(f"failed to parse ollama streaming chunk")
                                continue
                            
        except httpx.ConnectError as e:
            raise OllamaConnectionError(f"can't connect to ollama server: {str(e)}")
        except httpx.TimeoutException as e:
            raise OllamaTimeoutError(f"ollama srvice timeout: {str(e)}")
        except OllamaException as e:
            raise
        except Exception as e:
            raise OllamaException(f"streaming generation with ollama failure: {str(e)}")
                           
    
    
    async def generate_rag_answer(self, query: str, chunks: List[Dict[str, Any]], model: str = "llama3.2", use_structured_output: bool = True) -> Dict[str, Any]:
        
        try:
            if use_structured_output:
                prompt_data = self.prompt_builder.create_structured_prompt(query=query, chunks=chunks)
                
                response = await self.generate(
                    model=model,
                    prompt=prompt_data["prompt"],
                    format=prompt_data["format"],
                    top_p=0.9,
                    temperature=0.7
                )
            else:
                prompt = self.prompt_builder.create_rag_prompt(query=query, chunks=chunks)
                
                response = await self.generate(
                    model=model,
                    prompt=prompt,
                    format="json",
                    top_p=0.9,
                    temperature=0.7
                )
                
            if response and "response" in response:
                parsed_response = self.response_parser.parse_structured_response(response=response["response"])
                
                if not parsed_response.get("sources"):
                    sources = []
                    seen_urls = set()
                    
                    for chunk in chunks:
                        arxiv_id = chunk.get("arxiv_id")
                        clean_arxiv_id = arxiv_id.split("v")[0] if "v" in arxiv_id else arxiv_id
                        pdf_url = f"https://arxiv.org/pdf/{clean_arxiv_id}.pdf"
                            
                        if pdf_url not in seen_urls:
                            seen_urls.add(pdf_url)
                            sources.append(arxiv_id)
                    
                    parsed_response["sources"] = sources
                    
                
                if not parsed_response.get("citations"):
                    citations = list(set(chunk.get("arxiv_id") for chunk in chunks if chunk.get("arxiv_id")))
                    parsed_response["citations"] = citations[:5]
                    
                return parsed_response

            else:
                raise OllamaException(f"ollama generated no response")
            
        except Exception as e:
            raise OllamaException(f"grnerating RAG answer failure: {str(e)}")    
    
    
    
    async def generate_rag_answer_stream(self, query: str, chunks: List[Dict[str, Any]], model: str = "llama3.2"):
        
        try:
            prompt = self.prompt_builder.create_rag_prompt(
                query=query,
                chunks=chunks
            )
            
            async for chunk in self.generate_stream(
                model=model,
                prompt=prompt,
                top_p=0.9,
                temperature=0.7
            ):
                yield chunk
        except Exception as e:
            raise OllamaException(f"generating streaming RAG answer failure: {str(e)}")