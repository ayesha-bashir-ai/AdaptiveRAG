from typing import List, Optional, Literal
from pydantic import BaseModel


class SourceCitation(BaseModel):
    type: Literal["pdf", "web"]
    label: str          # e.g. "report.pdf - page 4" or the web page title
    reference: str       # page number for pdf, URL for web
    snippet: str          # short excerpt used to justify the citation


class AskRequest(BaseModel):
    question: str
    collection: Optional[str] = None
    retrieval_k: Optional[int] = None
    relevance_threshold: Optional[float] = None


class AskResponse(BaseModel):
    answer: str
    used_web_fallback: bool
    grading_reasoning: str
    relevance_score: float
    sources: List[SourceCitation]


class UploadResponse(BaseModel):
    filename: str
    chunks_indexed: int
    message: str
