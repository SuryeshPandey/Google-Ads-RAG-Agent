from pydantic import BaseModel
from typing import Optional

class AnalyzeRequest(BaseModel):
    query: str
    client: Optional[str] = None
    session_id: Optional[str] = None   # 👈 ADD THIS
    debug: bool = False
