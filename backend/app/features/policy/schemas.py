from pydantic import BaseModel, Field


class Quote(BaseModel):
    source: int = Field(description="Number of the excerpt, starting at 1")
    text: str = Field(description="Exact words copied from that excerpt")


class PolicyAnswer(BaseModel):
    found: bool
    answer: str
    quotes: list[Quote] = Field(default_factory=list)
