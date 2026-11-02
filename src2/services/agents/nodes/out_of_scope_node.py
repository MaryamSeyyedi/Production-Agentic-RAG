import logging
from typing import List, Dict, Any

from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime

from src2.services.agents.nodes.utils import get_latest_query
from src2.services.agents.state import AgentState
from src2.services.agents.context import Context


logger = logging.getLogger(__name__)


async def ainvoke_out_of_scope_step(
    state: AgentState,
    runtime: Runtime[Context]
) -> Dict[str, List[AIMessage]]:
    
    logger.info(f"NODE: out_of_scope")
    
    query = get_latest_query(state["messages"])
    response = ("""
    I apologize, but it seems that the question: '{question}' is out of my domain expertise.
    I can only answer questions about academic research papers in AI, ML and CS.
    """)
    
    logger.info(f"responding with out-of-scope message")
    return {"messages": [AIMessage(content=response)]}
    