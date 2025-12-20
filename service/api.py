# service/api.py
from __future__ import annotations
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import google.generativeai as genai

from .analyze_logic import run_full_pipeline
from .intent_classifier import classify_intent
from .config import GEMINI_API_KEY  # make sure this exists

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="Per4mance Guru API", version="1.0.0")

# CORS for local FE
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure Gemini once
genai.configure(api_key=GEMINI_API_KEY)
CHAT_MODEL = genai.GenerativeModel("gemini-2.5-pro")  # reuse

@app.get("/healthz")
def healthz():
    return {"ok": True, "reason": None}

@app.post("/analyze")
async def analyze(payload: dict):
    query = (payload.get("query") or "").strip()
    if not query:
        return {"ok": False, "error": "Please enter a query."}

    try:
        intent = classify_intent(query).lower()
        logger.info(f"🧠 Detected intent: {intent}")

        if intent == "analysis":
            logger.info("🔍 Running analytical pipeline...")
            return await run_full_pipeline(query)

        # friendly chat fallback (no hardcoding, just Gemini)
        logger.info("💬 Switching to friendly chat mode...")
        resp = CHAT_MODEL.generate_content(
            "You are Per4mance Guru — a friendly assistant. "
            "If the user greets or chats casually, greet back and offer help. "
            "Keep it natural and concise; don’t analyze data unless asked.\n\n"
            f"User: {query}"
        )
        answer = (resp.text or "").strip() or "Hey! How can I help you today?"
        return {"ok": True, "mode": "chat", "answer_markdown": answer}

    except Exception as e:
        logger.exception("Error in /analyze")
        return {"ok": False, "error": str(e)}
