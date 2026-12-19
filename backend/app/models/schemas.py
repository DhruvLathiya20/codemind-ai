from pydantic import BaseModel, Field


class IndexRepoRequest(BaseModel):
    url: str = Field(..., min_length=1, description="Public GitHub repository URL")
    overwrite: bool = Field(
        default=False,
        description="Set True to re-clone and re-index from scratch",
    )


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, description="Question about the repo")
    k: int = Field(default=5, ge=1, le=12, description="Number of code chunks to retrieve")


class SourceReference(BaseModel):
    file_name: str
    file_path: str
    language: str
    start_line: int
    end_line: int
    snippet: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceReference]
    search_query: str
