import logging
from typing import Optional, List, Dict, Any
from contextlib import contextmanager

from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

from src2.config import Settings


logger = logging.getLogger(__name__)


class LangfuseTracer:
    
    def __init__(
        self,
        settings: Settings
    ):
        self.settings = settings.langfuse
        self.client: Optional[Langfuse] = None
        if self.settings.enabled and self.settings.public_key and self.settings.private_key:
            try:
                self.client = Langfuse(
                    public_key=self.settings.public_key,
                    secret_key=self.settings.private_key,
                    host=self.settings.host,
                    debug=self.settings.debug,
                    flush_at=self.settings.flush_at,
                    flush_interval=self.settings.flush_interval
                )
                logger.info(f"langfuse client initialized successfully on host: {self.settings.host}")
            except Exception as e:
                logger.error(f"initializing langfuse failure: {str(e)}")
                self.client = None
        else:
            logger.info(f"not enough credentials for creating langfuse tracer")
            
    
    @contextmanager
    def trace_rag_request(
        self,
        query: str,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        
        if not self.client:
            yield None
            return
        
        try:          
            trace = self.client.trace(
                name="rag_request",
                input={"query": query},
                matadata=metadata or {},
                user_id=user_id,
                session_id=session_id
            )
            yield trace
        except Exception as e:
            logger.error(f"creating langfuse trace failure: {str(e)}")
            yield None
            
        
    def create_span(
        self,
        trace,
        name: str,
        input_data: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
            
        if not (self.client or trace):
            return None
        
        try:
            span = self.client.span(
                trace_id=trace.trace_id,
                name=name,
                input=input_data,
                metadata=metadata or {}
            )
            return span
        except Exception as e:
            logger.error(f"creating span {name} failure: {str(e)}")
            return None
            
    @contextmanager       
    def start_span(
            self,
            name: str,
            input_data: Optional[Any] = None,
            metadata: Optional[Dict[str, Any]] = None
        ):
                
        if not self.client:
            yield None
            return
        
        try:
            span = self.client.span(
                name=name,
                input=input_data,
                metadata=metadata or {}
            )
            return span
        except Exception as e:
            logger.error(f"creating span {name} failure: {str(e)}")
            return None
            
    def create_generation(
        self,
        trace,
        name: str,
        model: str,
        input_data: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        output: Optional[str] = None,
        usage: Optional[Dict[str, Any]] = None
    ):
        
        if not (self.client or trace):
            return None
        
        try:
            generation = self.client.generation(
                trace_id=trace.trace_id,
                name=name,
                model=model,
                input=input_data,
                metadata=metadata or {},
                output=output,
                usage=usage
            )
            return generation
        except Exception as e:
            logger.error(f"creating generation failure: {str(e)}")
            return None
        
    @contextmanager   
    def start_generation(
        self,
        name: str,
        model: str,
        input_data: Any,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        
        if not self.client:
            yield None
            return
        
        try:
            generation = self.client.generation(
                name=name,
                model=model,
                input=input_data,
                metadata=metadata or {},
            )
            return generation
        except Exception as e:
            logger.error(f"creating generation failure: {str(e)}")
            return None    
    
    
    def update_generation(
        self,
        generation,
        output: Any,
        usage_metadata: Optional[Dict[str, Any]],
        completion_start_time: Optional[float] = None
    ):
        if not generation:
            return
        try:
            update_data = {"output": output}
            
            if usage_metadata:
                if "prompt_tokens" in usage_metadata:
                    update_data["usage"] = {
                        "input": usage_metadata.get("prompt_tokens", 0),
                        "output": usage_metadata.get("completion_tokens", 0),
                        "total": usage_metadata.get("total_tokens", 0),
                    }
                if "latency_ms" in usage_metadata:
                    update_data["metadata"] = update_data.get("metadata", {})
                    update_data["metadata"]["latency_ms"] = usage_metadata["latency_ms"]

            generation.update(**update_data)
            generation.end()
        except Exception as e:
            logger.error(f"updating langfuse generation failure: {str(e)}")
            
        
    def score_trace(
        self,
        trace,
        name: str,
        value: float,
        comment: Optional[str] = None
    ):
        
        if not (self.client or trace):
            return
        try:
            self.client.score(
                trace_id=trace.trace_id,
                name=name,
                value=value,
                comment=comment
            )
        except Exception as e:
            logger.error(f"scoring trace failure: {str(e)}")
            
            
    def update_span(
        self,
        span,
        output: Optional[Any] = None,
        metadata: Optional[Dict[str, Any]] = None,
        level: Optional[str] = None,
        status_message: Optional[str] = None
    ):
        if not (span):
            return
        try:
            if output is not None:
                span.update(output=output)
            if metadata is not None:
                span.update(metadata=metadata)
            if level is not None:
                span.update(level=level)
            if status_message is not None:
                span.update(status_message=status_message)
        except Exception as e:
            logger.error(f"updating span failure: {str(e)}")
            
    
    def end_span(
        self,
        span,
        output: Optional[Any] = None,
        metadata: Optional[Dict[str, Any]] = None,
        
    ):
        if not span:
            return
        try:
            if output is not None or metadata is not None:
                self.update_span(span=span, output=output, metadata=metadata)
            span.end()
        except Exception as e:
            logger.error(f"ending span failure: {str(e)}")
            
    
    def flush(self):
        if self.client:
            try:
                self.client.flush()
            except Exception as e:
                logger.error(f"flushing langfuse failure: {str(e)}")
                
    
    def shutdown(self):
        if self.client:
            try:
                self.client.flush()
                self.client.shutdown()
            except Exception as e:
                logger.error(f"shutting down langfuse failure: {str(e)}")
                
        
    def get_callback_handler(
        self,
        trace_name: Optional[str] = None,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        
        if not self.client:
            return None
        try:
            handler = CallbackHandler(
                trace_name=trace_name,
                user_id=user_id,
                session_id=session_id,
                tags=tags,
                metadata=metadata
            )
            return handler
        except Exception as e:
            logger.error(f"error creating langfuse CallbackHandler: {str(e)}")
            return None
        
     @contextmanager()   
    def trace_langgraph_agent(
        self,
        name: str,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        tags: Optional[list[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        if not self.client:
            yield (None, None)
            return
        
        handler = self.get_callback_handler(
            trace_name=name,
            user_id=user_id,
            session_id=session_id,
            metadata=metadata,
            tags=tags
        )
        yield(None, handler)
        
        
    def get_trace_id(self, trace=None) -> Optional[str]:
        
        if not self.client:
            return None
        
        try:
            trace_id = self.client.get_current_trace_id()
            return trace_id
        except Exception as e:
            logger.error(f"getting langfuse trace id failure: {str(e)}")
            return None
        
        
    def submit_feedback(
        self,
        trace_id: str,
        score: float,
        comment: Optional[str],
        name: str = "user-feedback"
    ) -> bool:
        
        if not self.client:
            logger.warning(f"not able to submit feedback (langfuse is disabled)")
            return False
        try:
            self.client.score(
                trace_id=trace_id,
                name=name,
                score=score,
                comment=comment
            )
            logger.info(f"feedback submitted successfully. trace: {trace_id} score: {score}")
            return True
        
        except Exception as e:
            logger.error(f"submitting langfuse feedback failure: {str(e)}")
            return False