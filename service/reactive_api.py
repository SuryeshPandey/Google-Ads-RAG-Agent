# service/reactive_api.py

import logging
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Any, Dict

from .reactive_agent import run_reactive_agent   # <-- Your new agent

# -------------------------------------------------
# Logging
# -------------------------------------------------
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# -------------------------------------------------
# FastAPI App
# -------------------------------------------------
app = FastAPI(
    title="Reactive Google Ads Analytics API",
    version="1.0.0",
    description="FastAPI wrapper for the Reactive SQL Agent"
)

# -------------------------------------------------
# CORS (so Streamlit can access)
# -------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------------------------
# Request Model
# -------------------------------------------------
class QueryRequest(BaseModel):
    query: str


# -------------------------------------------------
# Health check
# -------------------------------------------------
@app.get("/healthz")
def health_check():
    return {"status": "ok", "message": "Reactive Ads API running"}


# -------------------------------------------------
# Analyze endpoint (NEW PIPELINE)
# -------------------------------------------------
@app.post("/analyze")
def analyze(payload: QueryRequest):
    """
    Main endpoint for Streamlit.
    Routes queries to the NEW reactive agent.
    """
    try:
        logger.info(f"🔍 Incoming query: {payload.query}")

        result = run_reactive_agent(payload.query)

        return {
            "ok": True,
            "query": payload.query,
            "response": result
        }

    except Exception as e:
        logger.exception("❌ Reactive agent failed")
        raise HTTPException(status_code=500, detail=str(e))


# -------------------------------------------------
# Root endpoint
# -------------------------------------------------
@app.get("/")
def root():
    return {
        "message": "Welcome to the Reactive Google Ads Analytics API",
        "endpoints": ["/analyze", "/healthz"]
    }
