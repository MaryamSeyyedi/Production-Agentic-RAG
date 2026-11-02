import logging
import time
from typing import List, Dict, Optional

from langchain_core.messages import HumanMessage
from langgraph.graph import START, END, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from langfuse.langchain import CallbackHandler

from src2.services.embeddings.jina_client import JinaEmbeddingClient
from src2.services.opensearch.client import OpenSearchClient
from src2.services.ollama.client import OllamaClient
from src2.services.langfuse.client import LangfuseTracer

from src2.services.agents.config import GraphConfig
from src2.services.agents.context import Context
from src2.services.agents.state import AgentState
from src2.services.agents.tools import create_retriever_tool
from src2.services.agents.nodes.generate_answer_node import ainvoke_generate_answer_step
from src2.services.agents.nodes.grade_documents_node import ainvoke_grade_documents_step
from src2.services.agents.nodes.guardrail_node import continue_after_guardrail, ainvoke_guardrail_step
from src2.services.agents.nodes.out_of_scope_node import ainvoke_out_of_scope_step
from src2.services.agents.nodes.retrieve_node import ainvoke_retrieve_step
from src2.services.agents.nodes.rewrite_query_node import ainvoke_rewrite_query_step


logger = logging.getLogger(__name__)


class AgenticRAGService:
    
    def __init__(
        self,
        embeddings: JinaEmbeddingClient,
        opensearch_client: OpenSearchClient,
        ollama_client: OllamaClient,
        langfuse_tracer: Optional[LangfuseTracer] = None,
        graph_config: Optional[GraphConfig] = None
    ):
        
        self.opensearch_client = opensearch_client
        self.embeddings = embeddings
        self.ollama_client = ollama_client
        self.langfuse_tracer = langfuse_tracer
        self.graph_config = graph_config or GraphConfig()
        
        logger.info(f"Configuration for Agentic RAG Service:/n/n")
        logger.info(f"LLM model: {self.graph_config.model}")
        logger.info(f"Hybrid search type: {self.graph_config.use_hybrid}")
        logger.info(f"Top K: {self.graph_config.top_k}")
        logger.info(f"Max retrieval attempts: {self.graph_config.max_retrieval_attempts}")
        logger.info(f"Guardrail threshold: {self.graph_config.guardrail_threshold}")
        
        
        self.graph = self._build_graph()
        logger.info(f"Agentic RAG Service initialized successfully")
                    
    
    def _build_graph(self):
        
        logger.info(f"creating lamggraph workflow for Agentic RAG Service")
        
        workflow = StateGraph(AgentState, context_schema=Context)     
        retrieval_tool = create_retriever_tool(
            opensearch_client=self.opensearch_client,
            embedding_client=self.embeddings,
            top_k=self.graph_config.top_k,
            use_hybrid=self.graph_config.use_hybrid
        )
        tools = [retrieval_tool]
        
        logger.info(f"adding nodes to workflow")
        workflow.add_node("retrieve", ainvoke_retrieve_step)
        workflow.add_node("generate_answer", ainvoke_generate_answer_step)
        workflow.add_node("rewrite_query", ainvoke_rewrite_query_step)
        workflow.add_node("grade_documents", ainvoke_grade_documents_step)
        workflow.add_node("guardrail", ainvoke_guardrail_step)
        workflow.add_node("out_of_scope", ainvoke_out_of_scope_step)
        workflow.add_node("tool_retrieve", ToolNode(tools))
        
        logger.info(f"adding edges to workflow")
        workflow.add_edge(START, "guardrail")
        workflow.add_conditional_edges(
            "guardrail",
            continue_after_guardrail,
            {
                "continue": "retrieve",
                "out_of_scope": "out_of_scope"
            }
            
        )
        workflow.add_edge("out_of_scope", END)
        workflow.add_conditional_edges(
            "retrieve",
            tools_condition,
            {
                "tools": "tool_retrieve",
                END:END
            }
        )
        workflow.add_edge("tool_retrieve", "grade_documents")
        workflow.add_conditional_edges(
            "grade_documents",
            lambda state: state.get("routing_decision", "generate_answer"),
            {
                "generate_answer": "generate_answer",
                "rewrite_query": "rewrite_query"
            }
        )
        workflow.add_edge("rewrite_query", "retrieve")
        workflow.add_edge("generate_answer", END)
        
        graph = workflow.compile()
        return graph
    
    
    async def ask(
        self,
        query: str,
        user_id: str = "api_user",
        model: Optional[str] = None
    ) -> dict:
        
        model_to_use = model or self.graph_config.model
        
        logger.info('*' * 80)
        logger.info(f"starting Agentic RAG request")
        logger.info(f"user query: {query}")
        logger.info(f"user id: {user_id}")
        logger.info(f"model: {model}")
        logger.info('*' * 80)
        
        if not query or len(query.strip()) == 0:
            logger.error(f"query is empty")
            raise ValueError(f"query is empty")
        
        trace = None
        if self.langfuse_tracer and self.langfuse_tracer.client:
            logger.info(f"creating langfuse trace")
            
            metadata = {
                "service": "agentic-rag",
                "top_k": self.graph_config.top_k,
                "model": model_to_use,
                "hybrid": self.graph_config.use_hybrid,
                "env": self.graph_config.settings.environment
            }
            trace = self.langfuse_tracer.client.start_as_current_span(
                name="agentic_rag_request"
            )
            
            async def _execute_with_trace():
                
                if trace is not None:
                    with trace as trace_object:
                        trace_object.update(
                            input={"query": query},
                            metadata=metadata,
                            user_id=user_id,
                            session_id=f"session_{user_id}"
                        )
                        logger.debug(f"trace created")
                        return await self._run_workflow(query, model_to_use, user_id, None)
                
            try:
                return await _execute_with_trace()
            except Exception as e:
                logger.error(f"error in agentic RAG execution: {str(e)}")
                raise   
            
            
    async def _run_workflow(
        self,
        query: str,
        model_to_use: str,
        user_id: str, 
        trace
    ) -> dict:
        try:
            
            logger.info(f"invoking langgraph workflow")
            start_time = time.time()
            
            input_state = {
                "messages": [HumanMessage(content=query)],
                "retrieval_attempts": 0,
                "guardrail_result": None,
                "routing_decision": None,
                "sources": None,
                "relevant_sources": [],
                "relevant_tool_artifacts": None,
                "grading_results": [],
                "metadata": {},
                "original_query": None,
                "rewriting_query": None
            }
            
            runtime_context = Context(
                ollama_client=self.ollama_client,
                opensearch_client=self.opensearch_client,
                embeddings_client=self.embeddings,
                langfuse_tracer=self.langfuse_tracer,
                trace=trace,
                langfuse_enabled=self.langfuse_tracer is not None and self.langfuse_tracer.client is not None,
                model_name=model_to_use,
                temperature=self.graph_config.temperature,
                top_k=self.graph_config.top_k,
                max_retrieval_attempts=self.graph_config.max_retrieval_attempts,
                guardrail_threshold=self.graph_config.guardrail_threshold,
            )
            
            config = {
                "thread_id": f"user_{user_id}_session_{int(time.time())}"
            }
            
            if self.langfuse_tracer and trace:
                try:
                    callback_handler = CallbackHandler()
                    config["callbacks"] = [callback_handler]
                    logger.info(f"CallbackHandler added")
                except Exception as e:
                    logger.warning(f"creating FallbackHandler failure: {str(e)}")
                
        
            result = await self.graph.ainvoke(
                # AgentState(**input_state),
                input_state
                config=config,
                context=runtime_context
            )
            
            execution_time = time.time() - start_time
            logger.info(f"workflow executed completely in {execution_time} seconds")
            
            
            answer = self._extract_answer(result)
            sources = self._extract_sources(result)
            retrieval_attempts = result.get("retrieval_attempts")
            reasoning_steps = self._extract_reasoning_steps(result)
            
            if trace:
                trace.update(
                    output={
                        "answer": answer,
                        "sources_count": len(sources),
                        "retrieval_attempts": retrieval_attempts,
                        "reasoning_steps": reasoning_steps,
                        "execution_time": execution_time
                    }
                )
                trace.end()
                self.langfuse_tracer.flush()
                
            logger.info('*' * 80)
            logger.info(f"Agentic RAG request completed")
            logger.info(f"answer length: {len(answer)}")
            logger.info(f"number of sources: {len(sources)}")
            logger.info(f"number of retrieval attempts: {retrieval_attempts}")
            logger.info(f"execution time: {execution_time}")
            logger.info('*' * 80)


            return {
                "query": query,
                "answer": answer,
                "sources": sources,
                "reasoning_steps": reasoning_steps,
                "retrieval_attempts": retrieval_attempts,
                "rewritten_query": result.get("rewritten_query"),
                "execution_time": execution_time,
                "guardrail_score": result.get("guardrail_result").score if result.get("guardrail_result") else None,
            }
            
        except Exception as e:
            logger.error(f"workflow execution failure")

            if trace:
                trace.update(output={"error": str(e)})
                trace.end()
                self.langfuse_tracer.flush()
            raise
        
        
    def _extract_answer(self, result: dict) -> str:
        
        messages = result.get("messages", [])
        if not messages:
            return "no answer"
        last_message = messages[-1]
        return last_message.content if hasattr(last_message, "content") else str(last_message)
    
    def _extract_sources(self, result: dict) -> List[dict]:
        
        sources = []
        relevant_sources = result.get("relevant_sources", [])
        
        for source in relevant_sources:
            if hasattr(source, "to_dict"):
                sources.append(source.todict())
            elif isinstance(source, dict):
                sources.append(source)
        
        return sources
    
    def _extract_reasoning_steps(self, result: dict) -> List[str]:
        
        reasoning_steps = []
        grading_results = result.get("grading_results", [])
        guardrail_result = result.get("guardrail_results", [])
        retrieval_attempts = result.get("retrieval_attempts", 0)
        
        if guardrail_result:
            reasoning_steps.append(f"validated query (score: {guardrail_result.score} / 100)")
            
        if retrieval_attempts > 0:
            reasoning_steps.append(f"documents retrieved in {retrieval_attempts} attempts")
            
        if grading_results:
            count = sum(1 for result in grading_results if result.is_relevant)
            reasoning_steps.append(f"{count} relevant documents")
            
        if result.get("rewritten_query"):
            reasoning_steps.append("query re-writted for better retrieval")
            
        reasoning_steps.append("answer generated from context")
        
        return reasoning_steps
    
    
    def get_graph(self):
        
        mermaid = self.graph.get_graph().draw_mermaid()
        ascii = self.graph.get_graph().print_ascii()
        png = self.graph.get_graph().draw_mermaid_png()
        
        return mermaid, ascii, png
            
            