from typing import List, Dict, Optional, Any, Literal

from pydantic import Field, BaseModel

class GradeDocuments(BaseModel):
    
    binary_score: Literal["yes", "no"] = Field(description="whether the document is relevant or not. ('yes' or 'no)")
    reasoning: str = Field(default="", description="the reason of the decision")
    
class GuardrailScoring(BaseModel):
    
    score: int = Field(description="relevance score (0-100)", ge=0, le=100)
    reason: str = Field(description="the reason for the chosen score")
    
class SourceItem(BaseModel):
    
    arxiv_id: str = Field(description="paper arxiv id")
    title: str = Field(description="paper title")
    authors: List[str] = Field(description="paper authors")
    url: str = Field(description="paper link")
    relevance_score: float = Field(default=0.0, description="relevance score between the query and paper")
    
    def to_dict(self) -> Dict[str, Any]:
        return{
            "arxiv_id": self.arxiv_id,
            "title": self.title,
            "authors": self.authors,
            "url": self.url,
            "relevance_score": self.relevance_score
        }
        
        
class ToolArtifact(BaseModel):
    
    tool_name: str = Field(description="name of the tool")
    tool_call_id: str = Field(description="ID of the tool call")
    content: Any = Field(description="tool result content")
    metadata: Dict[str, Any] = Field(description="metadata", default_factory=dict)
    
    
class RoutingDecision(BaseModel):
    
    route: Literal["RETRIEVE", "OUT_OF_SCOPE", "GENERATE_ANSWER", "REWRIRE_QUERY"] = Field(description="next node to route")
    reason: str = Field(default="", description="the reason for choosing that route")
    
    
class GradingResult(BaseModel):
    
    score: float = Field(default=0.0, description="relevance score")
    reasoning: str = Field(default="", description="the reason for choosing the grading")
    is_relevant: bool = Field(description="whether the document is relevant or not")
    document_id: str = Field(description="ID of the doc")
    
  
class ReasoningStep(BaseModel):
    
    step_name: str = Field(description="name of the reasoning step") 
    metadata: Dict[str, Any] = Field(description="step metadata", default_factory=dict)
    description: str = Field(description="human readable description")
    
    
class QueryRewriteOutput(BaseModel):
    
    rewrited_query: str = Field(description="the improved query optimized for document retrieval")
    reasoning: str = Field(description="explanation about how the quesry has been improved")
    
