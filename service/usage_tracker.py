# service/usage_tracker.py

# ============================================================
# Request-scoped context helpers (REQUIRED by reactive_agent)
# ============================================================

_REQUEST_ID = None

def set_request_id(request_id: str | None):
    """
    Attach a request identifier for the current execution.
    Safe no-op if unused.
    """
    global _REQUEST_ID
    _REQUEST_ID = request_id


def get_request_id() -> str | None:
    """
    Fetch the current request identifier if present.
    """
    return _REQUEST_ID


# ============================================================
# Standard imports
# ============================================================

import os
import json
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

_LOCK = threading.Lock()

# ============================================================
# Pricing (Gemini Developer API)
# ============================================================
# Source: https://ai.google.dev/gemini-api/docs/pricing
#
# Gemini 2.5 Pro (Paid tier, per 1M tokens, USD):
# Input:
#   ≤200k prompt tokens  → $1.25
#   >200k prompt tokens → $2.50
# Output (includes thinking tokens):
#   ≤200k prompt tokens  → $10.00
#   >200k prompt tokens → $15.00
#
# If using FREE tier → set GEMINI_BILLING_MODE=free
# ============================================================

@dataclass(frozen=True)
class ModelRates:
    input_per_1m_le_200k: float
    input_per_1m_gt_200k: float
    output_per_1m_le_200k: float
    output_per_1m_gt_200k: float


RATES_USD_PER_1M: Dict[str, ModelRates] = {
    "gemini-2.5-pro": ModelRates(1.25, 2.50, 10.00, 15.00),
    "models/gemini-2.5-pro": ModelRates(1.25, 2.50, 10.00, 15.00),
}


# ============================================================
# Helpers
# ============================================================

def _now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _get_usd_to_inr() -> float:
    v = os.getenv("GEMINI_USD_TO_INR", "").strip()
    try:
        return float(v) if v else 83.0
    except Exception:
        return 83.0


def _get_billing_mode() -> str:
    return os.getenv("GEMINI_BILLING_MODE", "paid").strip().lower()


def _get_log_path() -> Path:
    override = os.getenv("GEMINI_USAGE_LOG_PATH", "").strip()
    path = Path(override) if override else Path("reports") / "gemini_usage.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _extract_tokens_from_usage_metadata(usage_metadata: Any) -> Tuple[int, int]:
    """
    Extract prompt + output tokens from Gemini usage metadata.
    Returns (prompt_tokens, output_tokens)
    """
    if usage_metadata is None:
        return 0, 0

    # dict-like
    if isinstance(usage_metadata, dict):
        return (
            int(usage_metadata.get("prompt_token_count") or 0),
            int(
                usage_metadata.get("candidates_token_count")
                or usage_metadata.get("output_token_count")
                or 0
            ),
        )

    # attribute-like
    return (
        int(getattr(usage_metadata, "prompt_token_count", 0) or 0),
        int(
            getattr(usage_metadata, "candidates_token_count", 0)
            or getattr(usage_metadata, "output_token_count", 0)
            or 0
        ),
    )


def _estimate_tokens_from_text(text: str) -> int:
    """
    Conservative heuristic:
    ~4 characters ≈ 1 token.
    """
    if not text:
        return 0
    return max(1, len(text) // 4)


def _pick_rates(model: str, prompt_tokens: int) -> Optional[Tuple[float, float]]:
    rates = RATES_USD_PER_1M.get(model)
    if not rates:
        return None

    if prompt_tokens > 200_000:
        return rates.input_per_1m_gt_200k, rates.output_per_1m_gt_200k
    return rates.input_per_1m_le_200k, rates.output_per_1m_le_200k


def estimate_cost_inr(
    model: str,
    prompt_tokens: int,
    output_tokens: int,
) -> Tuple[float, float, float]:
    """
    Returns (usd_cost, inr_cost, usd_to_inr_used)
    """
    if _get_billing_mode() == "free":
        return 0.0, 0.0, _get_usd_to_inr()

    usd_to_inr = _get_usd_to_inr()
    picked = _pick_rates(model, prompt_tokens)
    if not picked:
        return 0.0, 0.0, usd_to_inr

    in_price, out_price = picked
    usd_cost = (
        (prompt_tokens / 1_000_000) * in_price
        + (output_tokens / 1_000_000) * out_price
    )
    return usd_cost, usd_cost * usd_to_inr, usd_to_inr


# ============================================================
# Public API (BACKWARD + FORWARD SAFE)
# ============================================================

def log_gemini_usage(
    stage: str,
    model: str,
    input_tokens: Optional[int] = None,
    output_tokens: Optional[int] = None,
    client: Optional[str] = None,
    query: Optional[str] = None,
    usage_metadata: Any = None,
    prompt_text: Optional[str] = None,
    **_ignored: Any,
) -> Dict[str, Any]:
    """
    Safe Gemini usage logger.
    NEVER raises.
    """

    # 1) Prefer Gemini metadata
    if usage_metadata is not None:
        prompt_tokens, out_tokens = _extract_tokens_from_usage_metadata(usage_metadata)
    else:
        prompt_tokens = int(input_tokens or 0)
        out_tokens = int(output_tokens or 0)

    # 2) Fallback if Gemini reports 0 prompt tokens
    if prompt_tokens == 0 and prompt_text:
        prompt_tokens = _estimate_tokens_from_text(prompt_text)

    total_tokens = prompt_tokens + out_tokens

    usd_cost, inr_cost, usd_to_inr = estimate_cost_inr(
        model, prompt_tokens, out_tokens
    )

    record = {
        "timestamp": _now_ts(),
        "client": client,
        "stage": stage,
        "model": model,
        "prompt_tokens": prompt_tokens,
        "output_tokens": out_tokens,
        "total_tokens": total_tokens,
        "usd_cost_est": round(usd_cost, 6),
        "inr_cost_est": round(inr_cost, 4),
        "usd_to_inr_used": usd_to_inr,
        "billing_mode": _get_billing_mode(),
        "query": query,
    }

    pretty = (
        "\n"
        "============================================================\n"
        f"TIMESTAMP : {record['timestamp']}\n"
        f"CLIENT    : {record['client']}\n"
        f"STAGE     : {record['stage']}\n"
        f"MODEL     : {record['model']}\n\n"
        f"PROMPT TOKENS : {record['prompt_tokens']}\n"
        f"OUTPUT TOKENS : {record['output_tokens']}\n"
        f"TOTAL TOKENS  : {record['total_tokens']}\n\n"
        f"USD→INR USED  : {record['usd_to_inr_used']}\n"
        f"BILLING MODE  : {record['billing_mode']}\n\n"
        f"ESTIMATED COST (USD): ${record['usd_cost_est']}\n"
        f"ESTIMATED COST (INR): ₹{record['inr_cost_est']}\n"
        "------------------------------------------------------------\n"
        f"JSON_RECORD:\n{json.dumps(record, ensure_ascii=False)}\n"
        "============================================================\n"
    )

    with _LOCK:
        path = _get_log_path()
        path.write_text(
            path.read_text(encoding="utf-8") + pretty if path.exists() else pretty,
            encoding="utf-8",
        )

    return record


# ============================================================
# Request-level aggregation (SAFE STUB)
# ============================================================

def log_request_total(
    request_id: str | None = None,
    client: str | None = None,
    **_ignored,
):
    """
    Required by reactive_agent.
    Safe no-op for now.
    """
    return {
        "request_id": request_id,
        "client": client,
        "status": "noop",
    }
