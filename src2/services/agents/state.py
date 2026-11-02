from typing import Annotated, List, Dict, Any, Optional, TypedDict

from langgraph.graph.message import add_messages
from langchain_core.messages import AnyMessage

from src2.services.agents.models import GradingResult, GuardrailScoring, RoutingDecision, SourceItem, ToolArtifact


class AgentState(TypedDict):
    
    original_query: Optional[str]
    rewritten_query: Optional[str]
    metadata: Dict[str, Any]
    grading_results: List[GradingResult]
    sources: Optional[Dict[str, Any]]
    relevant_sources: List[SourceItem]
    retrieval_attempts: int
    guardrail_result: Optional[GuardrailScoring]
    routing_decision: Optional[RoutingDecision]
    relevant_tool_artifacts: Optional[List[ToolArtifact]]
    messages: Annotated[list[AnyMessage], add_messages]
    