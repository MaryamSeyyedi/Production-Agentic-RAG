import logging
from typing import List, Optional, Dict, Any

from langchain_core.messages import HumanMessage, AIMessage, ToolMessage

from src2.services.agents.models import ToolArtifact, SourceItem, ReasoningStep


logger = logging.getLogger(__name__)


def extract_sources_from_tool_messages(messages: List) -> List[SourceItem]:
    
    sources = []
    for message in messages:
        if isinstance(message, ToolMessage) and hasattr(message, "name"):
            if message.name =="retrieve_papers":
                # parse message for sources
                pass
    
    return sources


def extract_tool_artifacts(messages: List) -> List[ToolArtifact]:
    
    artifacts = []
    for message in messages:
        if isinstance(message, ToolMessage):
            artifact = {
                "tool_name": getattr(message, "name", "unknown"),
                "tool_call_id": getattr(message, "tool_call_id", ""),
                "content": message.content,
                "metadata":{}
            }
            artifacts.append(artifact)
            
    return artifacts


def create_reasoning_step(
    step_name: str,
    description: str,
    metadata: Optional[Dict] = None,
) -> ReasoningStep:

    return ReasoningStep(
        step_name=step_name,
        description=description,
        metadata=metadata or {},
    )  
    

def filter_messages(messages: List) -> List[AIMessage | HumanMessage]:
    
    return [message for message in messages if isinstance(message, (AIMessage | HumanMessage))]


def get_latest_query(messages: List):
    
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            return message.content
            # return str(message.content[0])
        
    raise ValueError(f"no query found in messages")


def get_latest_context(messages: List):
    
    for message in reversed(messages):
        if isinstance(message, ToolMessage):
            return message.content if hasattr(message, "content") else ""