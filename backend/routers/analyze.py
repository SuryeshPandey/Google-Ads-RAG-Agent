from fastapi import APIRouter
from backend.schemas import AnalyzeRequest
from service.reactive_agent import run_reactive_analysis

router = APIRouter(prefix="/api", tags=["analysis"])



@router.get("/healthz")
def healthz():
    return {"ok": True}


@router.post("/analyze")
def analyze(req: AnalyzeRequest):
    result = run_reactive_analysis(
        query=req.query,
        client=req.client,
    )

    # Client ambiguity or error → return as-is
    if result.get("ok") is False:
        return result

    # Adapt to frontend contract
    return {
        "ok": True,
        "mode": "chat",
        "answer_markdown": result.get("markdown", ""),
        "payload": [],
    }
