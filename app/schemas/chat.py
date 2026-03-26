from pydantic import BaseModel, Field
from typing import Optional


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000, description="User query")
    session_id: Optional[str] = Field(None, description="Session ID for conversation history")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {"query": "What is LangGraph?", "session_id": "user-123"}
            ]
        }
    }


class SourceDocument(BaseModel):
    content: str
    source: str
    page: Optional[int] = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceDocument]
    route: str = Field(..., description="Agent route taken: 'rag' or 'direct'")
    session_id: Optional[str] = None


class IngestRequest(BaseModel):
    collection_name: str = Field(default="default", description="ChromaDB collection name")


class IngestResponse(BaseModel):
    message: str
    chunks_added: int
    collection_name: str
