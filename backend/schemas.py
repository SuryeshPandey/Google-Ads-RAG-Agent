from pydantic import BaseModel
from typing import Optional


class AnalyzeRequest(BaseModel):
    query: str
    client: Optional[str] = None
    debug: bool = False
