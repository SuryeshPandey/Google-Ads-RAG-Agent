from fastapi import APIRouter, Depends
from backend.schemas import AnalyzeRequest
from backend.auth_google import verify_google_token
from service.reactive_agent import run_reactive_analysis
from backend.db import insert_chat_message

router = APIRouter(prefix="/api", tags=["analysis"])


@router.get("/healthz")
def healthz():
    return {"ok": True}


@router.post("/analyze")
def analyze(
    req: AnalyzeRequest,
    user=Depends(verify_google_token),
):
    # -------------------------------------------------
    # Resolve identity safely
    # -------------------------------------------------
    user_id = user["user_id"] if user else "anonymous"
    session_id = req.session_id or "default"

    # -------------------------------------------------
    # 1️⃣ Store USER message
    # -------------------------------------------------
    insert_chat_message(
        user_id=user_id,
        session_id=session_id,
        role="user",
        content=req.query,
    )

    # -------------------------------------------------
    # 2️⃣ Run agent (UNCHANGED)
    # -------------------------------------------------
    result = run_reactive_analysis(
        query=req.query,
        client=req.client,
        user=user,
    )

    if result.get("ok") is False:
        return result

    answer = result.get("markdown", "")

    # -------------------------------------------------
    # 3️⃣ Store ASSISTANT message
    # -------------------------------------------------
    insert_chat_message(
        user_id=user_id,
        session_id=session_id,
        role="assistant",
        content=answer,
    )

    # -------------------------------------------------
    # 4️⃣ Return response (UNCHANGED CONTRACT)
    # -------------------------------------------------
    return {
        "ok": True,
        "mode": "chat",
        "answer_markdown": answer,
        "payload": [],
    }
