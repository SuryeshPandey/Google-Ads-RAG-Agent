# ============================================================
#  REACTIVE ADS AGENT — OPTIMIZED ARCH (PLANNING + SUMMARY)
#  WITH WoW + MoM SUPPORT + QUERY-AWARE DATE WINDOWS
# ============================================================

import logging
import json
import re  # <<< NEW
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Tuple, Optional

import google.generativeai as genai
from dateutil import parser as dateparser

from service.config import GEMINI_API_KEY, GEMINI_MODEL
from service.db import fetchall, fetchone
from scripts.json_utils import dumps as safe_dumps

import re

SMALL_TALK_PATTERNS = [
    r"^(hi|hello|hey|hola|yo)\b",
    r"\bhow are you\b",
    r"\bwhat('?s| is) up\b",
    r"\bwho are you\b",
    r"\bhelp\b$",
    r"^thanks?$",
]

def is_gibberish(text: str) -> bool:
    """
    Detect random / keyboard-smash strings
    """
    if len(text) < 4:
        return True

    # High consonant ratio → likely gibberish
    letters = re.sub(r"[^a-zA-Z]", "", text)
    if not letters:
        return True

    consonants = re.sub(r"[aeiouAEIOU]", "", letters)
    return len(consonants) / max(len(letters), 1) > 0.75


def is_small_talk(query: str) -> bool:
    q = query.strip().lower()

    # Pattern-based detection
    for pattern in SMALL_TALK_PATTERNS:
        if re.search(pattern, q):
            return True

    # Gibberish detection
    if is_gibberish(q):
        return True

    # Too short and no intent keywords
    if len(q.split()) <= 2:
        return True

    return False

# ============================================================
# Custom Exceptions
# ============================================================
def _build_dimension_index() -> Dict[str, List[str]]:
    """
    Build reverse index: dimension -> list of tables that support it
    """
    index: Dict[str, List[str]] = {}
    for table_key, cfg in TABLES.items():
        for dim in cfg.get("dimensions", []):
            index.setdefault(dim, []).append(table_key)
    return index
def _extract_requested_dimensions(query: str) -> List[str]:
    """
    Extract analytical dimensions requested in a follow-up query.
    """
    ql = query.lower()
    dims: List[str] = []

    DIMENSION_SYNONYMS = {
        "device": ["device", "device-wise", "device wise", "mobile", "desktop", "tablet"],
        "campaign_name": ["campaign", "campaign-wise"],
        "ad_group_name": ["ad group", "adgroup"],
        "keyword_text": ["keyword", "keywords"],
        "search_term": ["search term", "search query", "query"],
        "asset_group_name": ["asset group"],
        "ad_network_type": ["network", "placement"],
        "channel_type": ["channel"],
        "channel_sub_type": ["sub channel"],
    }

    for dim, triggers in DIMENSION_SYNONYMS.items():
        for t in triggers:
            if t in ql:
                dims.append(dim)
                break

    return list(set(dims))
def _dynamic_limit_for_followup(
    table_cfg: Dict[str, Any],
    dims: List[str],
) -> int:
    """
    Decide a safe LIMIT based on dimensionality and table granularity.
    LIMIT affects only presentation, not correctness.
    """
    base = 200

    # More granular → fewer rows
    if len(dims) >= 2:
        base = 100

    # High-cardinality dimensions
    if "keyword_text" in dims or "search_term" in dims:
        base = 50

    if "device" in dims:
        base = min(base, 50)

    return base


def _mutate_plan_for_followup(
    query: str,
    base_plan: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Dynamically mutate an existing plan based on follow-up query intent.
    Schema-driven, dimension-aware, and safe.
    """
    plan = json.loads(json.dumps(base_plan))  # deep copy

    requested_dims = _extract_requested_dimensions(query)
    if not requested_dims:
        return plan  # nothing to mutate

    dim_index = _build_dimension_index()

    # Find tables that support ALL requested dimensions
    candidate_tables = None
    for dim in requested_dims:
        tables = set(dim_index.get(dim, []))
        candidate_tables = tables if candidate_tables is None else candidate_tables & tables

    if not candidate_tables:
        log.warning("⚠️ No table supports dimensions: %s", requested_dims)
        return plan

    # Prefer tables already used in base plan
    base_tables = {t["name"] for t in plan.get("tables", [])}
    chosen_table = next((t for t in candidate_tables if t in base_tables), None)

    # Priority fallback
    if not chosen_table:
        for preferred in ["campaign", "keyword", "search_term", "product", "network"]:
            if preferred in candidate_tables:
                chosen_table = preferred
                break

    if not chosen_table:
        chosen_table = list(candidate_tables)[0]

    cfg = TABLES[chosen_table]

    new_table = {
        "name": chosen_table,
        "dimensions": list(dict.fromkeys(
            ["campaign_name"] +
            [d for d in requested_dims if d in cfg["dimensions"]]
        )),
        "metrics": cfg["metrics"],
        "limit": _dynamic_limit_for_followup(cfg, requested_dims),
    }

    plan["tables"] = [new_table]
    plan["analysis_type"] = (
        f"{plan.get('analysis_type', 'analysis')}_by_" + "_".join(requested_dims)
    )

    log.info("🧩 Follow-up plan mutation applied: %s", new_table)
    return plan


class ClientAmbiguousError(Exception):
    """
    Raised when the client cannot be uniquely resolved
    from the query or explicit input.
    """
    def __init__(self, clients):
        self.clients = clients
        super().__init__("Client is ambiguous")

# ------------------------------------------------------------
# Logging
# ------------------------------------------------------------
from service.session_memory import (
    get_session_state,
    update_session_state,
    reset_session_state,
)

log = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# ============================================================
# TABLE REGISTRY — canonical schema for planner + SQL layer
# ============================================================

TABLES: Dict[str, Dict[str, Any]] = {
    # ----------------------------------------------------------
    # 1. CAMPAIGN PERFORMANCE (Core performance layer)
    # ----------------------------------------------------------
    "campaign": {
        "table": "google_ads_campaign_performance",
        "dimensions": [
            "campaign_name",
            "device",
        ],
        "metrics": [
            "impressions",
            "clicks",
            "ctr",
            "avg_cpc",
            "cost",
            "conversions",
            "conversion_value",
            "all_conversions",
            "all_conversion_value",
        ],
        "date_column": "date",
        "supports_roas": True,
    },

    # ----------------------------------------------------------
    # 2. PRODUCT PERFORMANCE
    # ----------------------------------------------------------
    "product": {
        "table": "google_ads_product_performance",
        "dimensions": [
            "product_title",
            "product_type",
            "campaign_name",
        ],
        "metrics": [
            "impressions",
            "clicks",
            "cost",
            "conversions",
            "conversion_value",
        ],
        "date_column": "date",
        "supports_roas": True,
    },

    # ----------------------------------------------------------
    # 3. KEYWORD PERFORMANCE
    # ----------------------------------------------------------
    "keyword": {
        "table": "google_ads_keyword_performance",
        "dimensions": [
            "campaign_name",
            "ad_group_name",
            "keyword_text",
        ],
        "metrics": [
            "impressions",
            "clicks",
            "ctr",
            "cost",
            "conversions",
            "conversion_value",
        ],
        "date_column": "date",
        "supports_roas": True,
    },

    # ----------------------------------------------------------
    # 4. SEARCH TERM PERFORMANCE
    # ----------------------------------------------------------
    "search_term": {
        "table": "google_ads_search_term_performance",
        "dimensions": [
            "campaign_name",
            "ad_group_name",
            "search_term",
        ],
        "metrics": [
            "impressions",
            "clicks",
            "ctr",
            "cost",
            "conversions",
            "conversion_value",
        ],
        "date_column": "date",
        "supports_roas": True,
    },

    # ----------------------------------------------------------
    # 5. AUCTION INSIGHTS
    # ----------------------------------------------------------
    "auction": {
        "table": "google_ads_auction_insights",
        "dimensions": [
            "campaign_name",
        ],
        "metrics": [
            "impression_share",
            "lost_is_budget",
            "lost_is_rank",
            "top_is",
            "abs_top_is",
        ],
        "date_column": "date",
        "supports_roas": False,
    },

    # ----------------------------------------------------------
    # 6. ASSET GROUP PERFORMANCE (PMax)
    # ----------------------------------------------------------
    "asset_group": {
        "table": "google_ads_asset_group_performance",
        "dimensions": [
            "campaign_name",
            "asset_group_name",
        ],
        "metrics": [
            "impressions",
            "clicks",
            "ctr",
            "cost",
            "conversions",
            "conversion_value",
        ],
        "date_column": "date",
        "supports_roas": True,
    },

    # ----------------------------------------------------------
    # 7. AD CREATIVE PERFORMANCE
    # ----------------------------------------------------------
    "creative": {
        "table": "google_ads_ad_creative_performance",
        "dimensions": [
            "campaign_name",
            "ad_group_name",
            "ad_name",
        ],
        "metrics": [
            "impressions",
            "clicks",
            "ctr",
            "cost",
            "conversions",
            "conversion_value",
        ],
        "date_column": "date",
        "supports_roas": True,
    },

    # ----------------------------------------------------------
    # 8. NETWORK / PLACEMENT PERFORMANCE
    # ----------------------------------------------------------
    "network": {
        "table": "google_ads_network_placement_performance",
        "dimensions": [
            "ad_network_type",   # SEARCH, YOUTUBE, DISPLAY, etc.
            "channel_type",
            "channel_sub_type",
        ],
        "metrics": [
            "impressions",
            "clicks",
            "cost",
            "conversions",
            "conversion_value",
        ],
        "date_column": "date",
        "supports_roas": True,
    },

    # ----------------------------------------------------------
    # 9. CAMPAIGN SETTINGS (mostly static)
    # ----------------------------------------------------------
    "settings": {
        "table": "google_ads_campaign_settings",
        "dimensions": [
            "campaign_name",
            "campaign_status",
            "channel_type",
            "channel_sub_type",
            "bidding_strategy_type",
        ],
        "metrics": [
            "budget_micros",
            "budget",
        ],
        "date_column": None,
        "supports_roas": False,
    },
}

SHARE_METRICS = {
    "impression_share",
    "lost_is_budget",
    "lost_is_rank",
    "top_is",
    "abs_top_is",
}

# Limits for how many rows per table go into the LLM payload (token control)
MAX_ROWS_FOR_LLM: Dict[str, int] = {
    "campaign": 100,
    "product": 80,
    "keyword": 60,
    "search_term": 50,
    "network": 10,
    "asset_group": 40,
    "creative": 40,
    "auction": 30,
    "settings": 50,
}

# ============================================================
# GEMINI INIT
# ============================================================

def _init_model():
    genai.configure(api_key=GEMINI_API_KEY)
    return genai.GenerativeModel(GEMINI_MODEL or "models/gemini-2.5-pro")
def run_gemini_chat(
    query: str,
    system_prompt: str,
) -> str:
    """
    Lightweight Gemini chat for human / small-talk queries.
    NO analytics, NO facts, NO planning.
    """
    model = _init_model()

    prompt = (
        f"{system_prompt}\n\n"
        f"User:\n{query}\n\n"
        "Assistant:"
    )

    try:
        resp = model.generate_content(
            prompt,
            request_options={"timeout": 60},
        )
        return (resp.text or "").strip()
    except Exception as e:
        log.exception("❌ Gemini human chat failed")
        return "Sorry, I ran into an issue responding to that."


# ============================================================
# CLIENT RESOLUTION
# ============================================================

def _get_all_clients() -> List[str]:
    sql = """
        SELECT DISTINCT client_name
        FROM google_ads_campaign_performance
        ORDER BY client_name;
    """
    rows = fetchall(sql)
    return [r["client_name"] for r in rows]


def _extract_explicit_client(q: str, clients: List[str]) -> Optional[str]:
    ql = q.lower()
    best = None
    best_len = 0
    for c in clients:
        cl = c.lower()
        if cl in ql and len(cl) > best_len:
            best = c
            best_len = len(cl)
    return best


def resolve_client(query: str, explicit_client: Optional[str] = None) -> str:
    """
    Resolve client safely for API usage.
    - explicit_client always wins
    - else try query inference
    - else raise ClientAmbiguousError
    """
    clients = _get_all_clients()

    # 1. Explicit client from payload
    if explicit_client:
        if explicit_client in clients:
            return explicit_client
        raise ValueError(f"Client '{explicit_client}' not found")

    # 2. Infer from query
    inferred = _extract_explicit_client(query, clients)
    if inferred:
        return inferred

    # 3. Ambiguous → return options
    raise ClientAmbiguousError(clients)

# ============================================================
# DATE WINDOW HELPERS (NEW: parse from query + month support)
# ============================================================

def _get_client_max_date(client: str) -> date:
    """
    Get the max date present in campaign performance for this client.
    This anchors all relative windows to ACTUAL DB data.
    """
    row = fetchone(
        """
        SELECT MAX(date) AS max_date
        FROM google_ads_campaign_performance
        WHERE client_name = %s;
        """,
        (client,),
    )
    max_date = row["max_date"] if row else None
    if not max_date:
        raise ValueError(f"No date data found for client {client!r}")

    if isinstance(max_date, datetime):
        max_date = max_date.date()
    return max_date


# ---------- NEW: query parsing for date ranges ----------

def _extract_days_from_query(q: str) -> Optional[int]:
    """
    Detect patterns like:
    - last 30 days
    - past 45 days
    - previous 60 days
    - for 30 days
    - 30 day analysis
    """
    ql = q.lower()

    # strict forms
    m = re.search(r"(last|past|previous)\s+(\d+)\s+days?", ql)
    if m:
        return int(m.group(2))

    # loose follow-up form: "for 30 days", "30 days"
    m = re.search(r"\b(\d+)\s+days?\b", ql)
    if m:
        return int(m.group(1))

    return None



def _extract_weeks_from_query(q: str) -> Optional[int]:
    """
    Detect patterns like:
    - last 4 weeks
    - previous 3 weeks
    """
    m = re.search(r"(last|past|previous)\s+(\d+)\s+weeks?", q.lower())
    if m:
        return int(m.group(2))
    return None


def _detect_month_phrase(q: str) -> Optional[str]:
    """
    Detect 'last month' / 'previous month' / 'this month'
    Returns: 'last', 'previous', 'this', or None
    """
    ql = q.lower()
    if "last month" in ql or "previous month" in ql:
        return "last"
    if "this month" in ql or "current month" in ql:
        return "this"
    return None


def _detect_wow_flag(q: str) -> bool:
    ql = q.lower()
    return (
        "week over week" in ql
        or "wow " in ql
        or "wow," in ql
        or "wow." in ql
        or "week-on-week" in ql
        or "week on week" in ql
    )


def _detect_mom_flag(q: str) -> bool:
    ql = q.lower()
    return (
        "month over month" in ql
        or "mom " in ql
        or "mom," in ql
        or "mom." in ql
        or "month-on-month" in ql
        or "month on month" in ql
    )


def _apply_query_date_overrides(query: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    """
    Take the LLM/heuristic plan and override date_window based on
    explicit phrases in the USER QUERY.

    Priority:
    1) explicit start/end (not implemented here; LLM can handle via explicit mode)
    2) 'last N days'
    3) 'last N weeks'
    4) 'last month' / 'this month'
    Otherwise: keep plan.date_window as-is.
    """
    ql = query.lower()
    dw = plan.get("date_window") or {"mode": "relative", "days": 7}

    # 1) last N days
    days = _extract_days_from_query(ql)
    if days:
        plan["date_window"] = {"mode": "relative", "days": int(days)}
        return plan

    # 2) last N weeks
    weeks = _extract_weeks_from_query(ql)
    if weeks:
        plan["date_window"] = {"mode": "relative", "days": int(weeks) * 7}
        # store WoW weeks if appropriate
        flags = plan.get("flags") or {}
        if _detect_wow_flag(ql):
            flags["needs_wow_comparison"] = True
            flags["wow_weeks"] = int(weeks)
        plan["flags"] = flags
        return plan

    # 3) last/this month
    month_phrase = _detect_month_phrase(ql)
    if month_phrase in ("last", "previous"):
        plan["date_window"] = {"mode": "month_relative", "which": "last"}
    elif month_phrase == "this":
        plan["date_window"] = {"mode": "month_relative", "which": "current"}

    return plan


def _normalize_date_window(window_spec: Dict[str, Any], client: str) -> Tuple[date, date, str]:
    """
    Convert planner's date_window spec into (start_date, end_date, label)
    using ONLY data present for that client.
    Supports:
    - mode='relative', days=n
    - mode='explicit', start/end
    - mode='month_relative', which='current'/'last'
    """
    mode = (window_spec.get("mode") or "relative").lower()
    max_dt = _get_client_max_date(client)

    def fallback_relative_7() -> Tuple[date, date, str]:
        end_d = max_dt
        start_d = end_d - timedelta(days=6)
        return start_d, end_d, "relative_7_days_fallback"

    # -----------------------------
    # Relative mode: last N days
    # -----------------------------
    if mode == "relative":
        days_raw = window_spec.get("days", 7)
        try:
            days = int(days_raw)
        except Exception:
            days = 7
        days = max(1, abs(days))

        end_d = max_dt
        start_d = end_d - timedelta(days=days - 1)
        return start_d, end_d, f"relative_{days}_days"

    # -----------------------------
    # Month-relative mode
    # -----------------------------
    if mode == "month_relative":
        which = (window_spec.get("which") or "current").lower()

        # current month based on DB max date
        if which == "current":
            end_d = max_dt
            start_d = max_dt.replace(day=1)
            return start_d, end_d, "month_current"

        # last month
        if which == "last":
            # first day of current month
            first_current = max_dt.replace(day=1)
            # last day of previous month: day before first_current
            last_prev = first_current - timedelta(days=1)
            start_prev = last_prev.replace(day=1)
            return start_prev, last_prev, "month_last"

        # fallback
        return fallback_relative_7()

    # -----------------------------
    # Explicit mode: start / end
    # -----------------------------
    if mode == "explicit":
        start_s = window_spec.get("start")
        end_s = window_spec.get("end")
        if not start_s or not end_s:
            return fallback_relative_7()

        try:
            start_d = dateparser.parse(start_s).date()
            end_d = dateparser.parse(end_s).date()
        except Exception:
            return fallback_relative_7()

        # Clamp to DB max date
        if end_d > max_dt:
            end_d = max_dt
        if start_d > end_d:
            start_d, end_d = end_d, start_d

        label = f"explicit_{start_d.isoformat()}_{end_d.isoformat()}"
        return start_d, end_d, label

    # -----------------------------
    # Unknown mode → fallback
    # -----------------------------
    return fallback_relative_7()


# ============================================================
# PLANNER SCHEMA + LLM PLANNING AGENT
# ============================================================

def _build_planner_schema() -> Dict[str, Any]:
    """
    Small schema object given to the planning LLM so it knows
    which logical tables, dims, and metrics exist.
    """
    schema = {}
    for key, cfg in TABLES.items():
        schema[key] = {
            "table": cfg["table"],
            "dimensions": cfg["dimensions"],
            "metrics": cfg["metrics"],
            "date_column": cfg.get("date_column"),
        }
    return schema


def _plan_for_prompt_1(schema: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prompt 1: Weekly E-commerce (campaigns, products, placements, assets, auction, etc.)
    Requires WoW on products when requested.
    """
    return {
        "analysis_type": "weekly_ecommerce",
        "tables": [
            # Campaign overview (core)
            {
                "name": "campaign",
                "dimensions": schema["campaign"]["dimensions"],
                "metrics": schema["campaign"]["metrics"],
                "limit": 150,
            },
            # Product-level performance
            {
                "name": "product",
                "dimensions": schema["product"]["dimensions"],
                "metrics": schema["product"]["metrics"],
                "limit": 200,
            },
            # Network / placements
            {
                "name": "network",
                "dimensions": schema["network"]["dimensions"],
                "metrics": schema["network"]["metrics"],
                "limit": 20,
            },
            # Assets and creatives
            {
                "name": "asset_group",
                "dimensions": schema["asset_group"]["dimensions"],
                "metrics": schema["asset_group"]["metrics"],
                "limit": 50,
            },
            {
                "name": "creative",
                "dimensions": schema["creative"]["dimensions"],
                "metrics": schema["creative"]["metrics"],
                "limit": 80,
            },
            # Search terms and auction + settings for diagnostics
            {
                "name": "search_term",
                "dimensions": schema["search_term"]["dimensions"],
                "metrics": schema["search_term"]["metrics"],
                "limit": 100,
            },
            {
                "name": "auction",
                "dimensions": schema["auction"]["dimensions"],
                "metrics": schema["auction"]["metrics"],
                "limit": 50,
            },
            {
                "name": "settings",
                "dimensions": schema["settings"]["dimensions"],
                "metrics": schema["settings"]["metrics"],
                "limit": 80,
            },
        ],
        "date_window": {"mode": "relative", "days": 7},
        "flags": {
            "needs_top_bottom_products": True,
            "needs_auction_is_loss": True,
            "needs_keyword_filters": False,
            "needs_wow_comparison": True,   # <<< NEW: Prompt 1 explicitly asks WoW flags
            "wow_weeks_default": 3,
        },
    }


def _plan_for_prompt_2(schema: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prompt 2: Shopping / PMax auction insights.
    Requires WoW over 4 weeks for auction insights.
    """
    return {
        "analysis_type": "shopping_auction_insights",
        "tables": [
            {
                "name": "auction",
                "dimensions": schema["auction"]["dimensions"],
                "metrics": schema["auction"]["metrics"],
                "limit": 100,
            },
            {
                "name": "campaign",
                "dimensions": schema["campaign"]["dimensions"],
                "metrics": schema["campaign"]["metrics"],
                "limit": 150,
            },
            {
                "name": "product",
                "dimensions": schema["product"]["dimensions"],
                "metrics": schema["product"]["metrics"],
                "limit": 200,
            },
        ],
        "date_window": {"mode": "relative", "days": 30},
        "flags": {
            "needs_auction_is_loss": True,
            "needs_wow_comparison": True,   # <<< NEW
            "wow_weeks_default": 4,         # 30 days ≈ 4 weeks
        },
    }


def _plan_for_prompt_3(schema: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prompt 3: Keyword optimization (Search).
    Requires WoW for CTR/CVR declines.
    """
    return {
        "analysis_type": "keyword_optimization",
        "tables": [
            {
                "name": "keyword",
                "dimensions": schema["keyword"]["dimensions"],
                "metrics": schema["keyword"]["metrics"],
                "limit": 200,
            },
            {
                "name": "search_term",
                "dimensions": schema["search_term"]["dimensions"],
                "metrics": schema["search_term"]["metrics"],
                "limit": 200,
            },
            {
                "name": "campaign",
                "dimensions": schema["campaign"]["dimensions"],
                "metrics": schema["campaign"]["metrics"],
                "limit": 150,
            },
        ],
        "date_window": {"mode": "relative", "days": 60},
        "flags": {
            "needs_keyword_filters": True,
            "needs_wow_comparison": True,    # <<< NEW
            "wow_weeks_default": 3,
        },
    }


def _plan_for_prompt_4(schema: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prompt 4: Account segmentation & restructuring.
    Does NOT require WoW/MoM inherently.
    """
    return {
        "analysis_type": "segmentation",
        "tables": [
            {
                "name": "campaign",
                "dimensions": schema["campaign"]["dimensions"],
                "metrics": schema["campaign"]["metrics"],
                "limit": 150,
            },
            {
                "name": "product",
                "dimensions": schema["product"]["dimensions"],
                "metrics": schema["product"]["metrics"],
                "limit": 200,
            },
            {
                "name": "asset_group",
                "dimensions": schema["asset_group"]["dimensions"],
                "metrics": schema["asset_group"]["metrics"],
                "limit": 80,
            },
            {
                "name": "settings",
                "dimensions": schema["settings"]["dimensions"],
                "metrics": schema["settings"]["metrics"],
                "limit": 80,
            },
        ],
        "date_window": {"mode": "relative", "days": 60},
        "flags": {},
    }


def _plan_for_prompt_5(schema: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prompt 5: Auction insights (Search).
    WoW optional, only if user explicitly asks.
    """
    return {
        "analysis_type": "auction_insights",
        "tables": [
            {
                "name": "auction",
                "dimensions": schema["auction"]["dimensions"],
                "metrics": schema["auction"]["metrics"],
                "limit": 100,
            },
            {
                "name": "campaign",
                "dimensions": schema["campaign"]["dimensions"],
                "metrics": schema["campaign"]["metrics"],
                "limit": 150,
            },
        ],
        "date_window": {"mode": "relative", "days": 30},
        "flags": {
            "needs_auction_is_loss": True,
            # WoW will be enabled by query text if needed
        },
    }


def _heuristic_plan_from_query(query: str) -> Optional[Dict[str, Any]]:
    """
    HARD MAPPING for your 5 master prompts.
    If the query clearly matches Prompt 1–5, we skip the LLM planner
    and return a deterministic plan.
    """
    ql = query.lower()
    schema = _build_planner_schema()

    # Prompt 1: E-commerce weekly analysis
    if (
        "query 1:" in ql
        or "prompt 1:" in ql
        or "campaign overview" in ql and "product-level performance" in ql
    ):
        log.info("Using heuristic plan: Prompt 1 (weekly_ecommerce)")
        return _plan_for_prompt_1(schema)

    # Prompt 2: Shopping auction insights
    if (
        "query2" in ql
        or "query 2:" in ql
        or "maximize shopping & performance max campaign performance" in ql
    ):
        log.info("Using heuristic plan: Prompt 2 (shopping_auction_insights)")
        return _plan_for_prompt_2(schema)

    # Prompt 3: Keyword optimization
    if (
        "query 3:" in ql
        or "keyword and search query insights" in ql
    ):
        log.info("Using heuristic plan: Prompt 3 (keyword_optimization)")
        return _plan_for_prompt_3(schema)

    # Prompt 4: Segmentation & restructuring
    if (
        "query 4:" in ql
        or "segmentation structure" in ql
        or "restructuring" in ql and "campaigns" in ql
    ):
        log.info("Using heuristic plan: Prompt 4 (segmentation)")
        return _plan_for_prompt_4(schema)

    # Prompt 5: Auction insights (Search)
    if (
        "prompt 5:" in ql
        or "auction insights analysis & recommendations" in ql
    ):
        log.info("Using heuristic plan: Prompt 5 (auction_insights)")
        return _plan_for_prompt_5(schema)

    # No clean match → let LLM planner handle it
    return None


def _default_plan(query: str) -> Dict[str, Any]:
    """
    Fallback planning if LLM fails.
    Heuristic: 'weekly' → weekly_ecommerce; else generic on campaign only.
    """
    ql = query.lower()
    schema = _build_planner_schema()
    if "weekly" in ql or "last 7 days" in ql or "7 days" in ql or "e-commerce analysis" in ql:
        return _plan_for_prompt_1(schema)

    # generic fallback
    return {
        "analysis_type": "generic",
        "tables": [
            {
                "name": "campaign",
                "dimensions": schema["campaign"]["dimensions"],
                "metrics": schema["campaign"]["metrics"],
                "limit": 150,
            }
        ],
        "date_window": {"mode": "relative", "days": 7},
        "flags": {},
    }


def _enrich_flags_with_temporal(query: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    """
    Update plan.flags based on WOW/MOM mentions in the query text.
    Rules:
    - WoW only if user asks OR prompt's flags already set.
    - Default WoW weeks = 3 if not specified, else use parsed 'last N weeks'
    - MoM only if user asks.
    """
    ql = query.lower()
    flags = plan.get("flags") or {}

    # WoW
    if _detect_wow_flag(ql) or flags.get("needs_wow_comparison"):
        flags["needs_wow_comparison"] = True
        weeks = flags.get("wow_weeks")
        if not weeks:
            weeks = _extract_weeks_from_query(ql) or flags.get("wow_weeks_default") or 3
        flags["wow_weeks"] = int(max(2, weeks))  # at least 2 weeks for comparison

    # MoM
    if _detect_mom_flag(ql):
        flags["needs_mom_comparison"] = True

    plan["flags"] = flags
    return plan


def _run_planning_agent(query: str, client: str) -> Dict[str, Any]:
    """
    Planning step responsible for deciding:
    - analysis_type
    - which tables to query
    - which dimensions / metrics to use
    - date window specification
    - analytical flags (WoW / MoM / diagnostics)

    Strategy:
    1) Try deterministic heuristic plans (Prompt 1–5)
    2) Fallback to Gemini planning LLM
    3) Hard fallback to default plan on failure
    4) Apply query-aware date overrides
    5) Enrich flags with WoW / MoM intent
    """

    # --------------------------------------------------
    # 1) Deterministic heuristic plans (Prompt 1–5)
    # --------------------------------------------------
    manual_plan = _heuristic_plan_from_query(query)
    if manual_plan:
        plan = manual_plan

    else:
        # --------------------------------------------------
        # 2) LLM-based planner (Gemini)
        # --------------------------------------------------
        schema = _build_planner_schema()
        schema_json = json.dumps(schema, ensure_ascii=False)

        prompt = (
            "You are a PLANNING AGENT for a Google Ads analytics system.\n\n"
            "Your task:\n"
            "- Read the USER QUERY and TABLE SCHEMA\n"
            "- Decide the analysis_type\n"
            "- Decide which tables to query\n"
            "- Decide dimensions and metrics per table\n"
            "- Decide the date window\n"
            "- Return ONE valid JSON object ONLY\n\n"

            "AVAILABLE analysis_type values:\n"
            "- weekly_ecommerce\n"
            "- shopping_auction_insights\n"
            "- keyword_optimization\n"
            "- segmentation\n"
            "- auction_insights\n"
            "- generic\n\n"

            "DATE WINDOW RULES:\n"
            "- 'weekly', 'last 7 days', 'this week' → relative, days=7\n"
            "- 'last N days' → relative, days=N\n"
            "- 'last N weeks' → relative, days=7*N\n"
            "- 'last month' → month_relative, which=last\n"
            "- 'this month' → month_relative, which=current\n"
            "- Explicit dates → explicit start/end\n"
            "- Default → relative, days=7\n\n"

            "TABLE SCHEMA:\n"
            f"{schema_json}\n\n"

            "RESPONSE FORMAT (JSON ONLY):\n"
            "{\n"
            "  \"analysis_type\": \"weekly_ecommerce\" | \"shopping_auction_insights\" | "
            "\"keyword_optimization\" | \"segmentation\" | \"auction_insights\" | \"generic\",\n"
            "  \"tables\": [\n"
            "     {\"name\": \"campaign\", \"dimensions\": [...], \"metrics\": [...], \"limit\": 50}\n"
            "  ],\n"
            "  \"date_window\": {\"mode\": \"relative\", \"days\": 7},\n"
            "  \"flags\": {\"needs_wow_comparison\": true, \"wow_weeks_default\": 3}\n"
            "}\n\n"

            "RULES:\n"
            "- Use ONLY schema fields\n"
            "- Do NOT add explanations\n"
            "- Output VALID JSON ONLY\n\n"

            f"USER QUERY:\n{query}\n\n"
            f"CLIENT:\n{client}\n"
        )

        model = _init_model()

        try:
            resp = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"},
                request_options={"timeout": 120},
            )

            # -------------------------------
            # 🔌 Gemini COST LOGGING (PLANNING)
            # -------------------------------


            text = (resp.text or "").strip()
            plan = json.loads(text)

            if not isinstance(plan, dict):
                raise ValueError("Planner response is not a JSON object")

            log.info("🧠 Planner output: %s", plan)

        except Exception as e:
            log.exception(
                "❌ Planning agent failed, falling back to default plan: %s", e
            )
            plan = _default_plan(query)

    # --------------------------------------------------
    # 3) Query-aware date overrides (last N days/weeks/month)
    # --------------------------------------------------
    plan = _apply_query_date_overrides(query, plan)

    # --------------------------------------------------
    # 4) Enrich flags with WoW / MoM intent
    # --------------------------------------------------
    plan = _enrich_flags_with_temporal(query, plan)

    # --------------------------------------------------
    # 5) Final sanity guarantees
    # --------------------------------------------------
    plan.setdefault("analysis_type", "generic")
    plan.setdefault("tables", [])
    plan.setdefault("date_window", {"mode": "relative", "days": 7})
    plan.setdefault("flags", {})

    return plan

# ============================================================
# SQL AGGREGATION HELPERS
# ============================================================

def _metric_agg(metric: str) -> str:
    """
    Decide whether to SUM or AVG a metric.
    """
    m = metric.lower()
    if m in ("ctr", "avg_cpc"):
        return "AVG"
    if m in SHARE_METRICS:
        return "AVG"
    # default: SUM
    return "SUM"


def _aggregate_table_from_plan(
    table_plan: Dict[str, Any],
    client: str,
    start: date,
    end: date,
) -> Dict[str, Any]:
    """
    Execute a single table aggregation based on planner instructions:
    - respects chosen dimensions / metrics
    - groups + aggregates
    - computes ROAS/CAC when possible
    - returns compact dataset + SQL used
    """
    key = table_plan.get("name")
    if key not in TABLES:
        raise ValueError(f"Unknown table: {key}")

    cfg = TABLES[key]
    table = cfg["table"]
    allowed_dims = cfg["dimensions"]
    allowed_metrics = cfg["metrics"]
    date_col = cfg.get("date_column")
    supports_roas = cfg.get("supports_roas", False)

    dims = table_plan.get("dimensions") or allowed_dims
    metrics = table_plan.get("metrics") or allowed_metrics
    limit = int(table_plan.get("limit") or 100)
    limit = max(1, min(limit, 500))

    # guard dims/metrics to allowed sets
    dims = [d for d in dims if d in allowed_dims]
    metrics = [m for m in metrics if m in allowed_metrics]

    if not dims and not metrics:
        raise ValueError(f"No valid dimensions or metrics for table {key}")

    dim_clause = ", ".join(dims) if dims else ""
    select_parts: List[str] = []

    if dim_clause:
        select_parts.append(dim_clause)

    metric_exprs: List[str] = []
    for m in metrics:
        agg = _metric_agg(m)
        metric_exprs.append(f"{agg}({m}) AS {m}")
    if metric_exprs:
        select_parts.append(", ".join(metric_exprs))

    select_clause = ",\n       ".join(select_parts)

    where_clauses = ["client_name = %s"]
    params: List[Any] = [client]

    if date_col:
        where_clauses.append(f"{date_col} BETWEEN %s AND %s")
        params.extend([start, end])

    where_sql = " AND ".join(where_clauses)

    # ORDER BY heuristic (always safe to use SUM for ordering)
    order_clause = ""
    if "cost" in metrics:
        order_clause = "ORDER BY SUM(cost) DESC"
    elif "conversion_value" in metrics:
        order_clause = "ORDER BY SUM(conversion_value) DESC"
    elif metrics:
        order_clause = f"ORDER BY {metrics[0]} DESC"

    group_by_clause = f"GROUP BY {dim_clause}" if dim_clause else ""

    sql = f"""
        SELECT {select_clause}
        FROM {table}
        WHERE {where_sql}
        {group_by_clause}
        {order_clause}
        LIMIT {limit};
    """

    log.info("SQL[%s]: %s | params=%s", key, sql.strip(), params)
    rows = fetchall(sql, tuple(params))

    processed: List[Dict[str, Any]] = []
    for r in rows:
        obj = dict(r)

        # Derive ROAS & CAC if numeric fields exist
        if supports_roas and "cost" in obj:
            cost = float(obj.get("cost") or 0.0)
            conv = float(obj.get("conversions") or 0.0)
            conv_val = float(obj.get("conversion_value") or 0.0)

            if cost > 0:
                obj["roas"] = conv_val / cost if conv_val else 0.0
                obj["cac"] = cost / conv if conv else None
            else:
                obj["roas"] = None
                obj["cac"] = None

        processed.append(obj)

    return {
        "table": table,
        "row_count": len(processed),
        "rows": processed,
        "sql": sql.strip(),
        "params": params,
        "dimensions": dims,
        "metrics": metrics,
    }


# ---------- NEW: Period-based aggregations for WoW/MoM ----------

def _aggregate_table_by_period(
    table_plan: Dict[str, Any],
    client: str,
    end: date,
    periods: int,
    granularity: str = "week",
) -> Dict[str, Any]:
    """
    Aggregate a table by week or month for WoW/MoM analysis.
    We only support granularity in {'week', 'month'}.
    Returns:
      {
        "granularity": "week"|"month",
        "row_count": ...,
        "rows": [...],
        "sql": "...",
        "params": [...],
      }
    """
    key = table_plan.get("name")
    if key not in TABLES:
        raise ValueError(f"Unknown table: {key}")

    if granularity not in ("week", "month"):
        raise ValueError(f"Unsupported granularity: {granularity}")

    cfg = TABLES[key]
    table = cfg["table"]
    allowed_dims = cfg["dimensions"]
    allowed_metrics = cfg["metrics"]
    date_col = cfg.get("date_column")
    supports_roas = cfg.get("supports_roas", False)

    if not date_col:
        # No date dimension → cannot do WoW/MoM for this table
        return {
            "granularity": granularity,
            "row_count": 0,
            "rows": [],
            "sql": None,
            "params": [],
            "dimensions": [],
            "metrics": [],
        }

    dims = table_plan.get("dimensions") or allowed_dims
    metrics = table_plan.get("metrics") or allowed_metrics
    limit = int(table_plan.get("limit") or 100)
    limit = max(1, min(limit, 500))

    dims = [d for d in dims if d in allowed_dims]
    metrics = [m for m in metrics if m in allowed_metrics]

    if not metrics:
        return {
            "granularity": granularity,
            "row_count": 0,
            "rows": [],
            "sql": None,
            "params": [],
            "dimensions": [],
            "metrics": [],
        }

    # Compute time window
    if granularity == "week":
        # last N weeks ending at 'end'
        start = end - timedelta(days=7 * periods - 1)
        period_expr = f"DATE_TRUNC('week', {date_col})"
    else:
        # month: cover 'periods' months by going back periods-1 months
        # For MoM we'll usually use periods=2.
        end_month_start = end.replace(day=1)
        # start = first day of (end_month_start - (periods-1) months)
        # Simplify: go back (periods-1)*31 days, then normalize
        approx_start = end_month_start - timedelta(days=31 * (periods - 1))
        start = approx_start.replace(day=1)
        period_expr = f"DATE_TRUNC('month', {date_col})"

    period_alias = "period_start"

    select_parts: List[str] = [f"{period_expr} AS {period_alias}"]
    if dims:
        select_parts.append(", ".join(dims))

    metric_exprs: List[str] = []
    for m in metrics:
        agg = _metric_agg(m)
        metric_exprs.append(f"{agg}({m}) AS {m}")
    if metric_exprs:
        select_parts.append(", ".join(metric_exprs))

    select_clause = ",\n       ".join(select_parts)

    where_clauses = ["client_name = %s", f"{date_col} BETWEEN %s AND %s"]
    params: List[Any] = [client, start, end]
    where_sql = " AND ".join(where_clauses)

    group_cols: List[str] = [period_alias]
    if dims:
        group_cols.extend(dims)
    group_by_clause = "GROUP BY " + ", ".join(group_cols)

    order_clause = f"ORDER BY {period_alias} DESC"
    sql = f"""
        SELECT {select_clause}
        FROM {table}
        WHERE {where_sql}
        {group_by_clause}
        {order_clause}
        LIMIT {limit};
    """

    log.info("SQL[%s-%s]: %s | params=%s", key, granularity, sql.strip(), params)
    rows = fetchall(sql, tuple(params))

    processed: List[Dict[str, Any]] = []
    for r in rows:
        obj = dict(r)

        if supports_roas and "cost" in obj:
            cost = float(obj.get("cost") or 0.0)
            conv = float(obj.get("conversions") or 0.0)
            conv_val = float(obj.get("conversion_value") or 0.0)
            if cost > 0:
                obj["roas"] = conv_val / cost if conv_val else 0.0
                obj["cac"] = cost / conv if conv else None
            else:
                obj["roas"] = None
                obj["cac"] = None

        processed.append(obj)

    return {
        "granularity": granularity,
        "row_count": len(processed),
        "rows": processed,
        "sql": sql.strip(),
        "params": params,
        "dimensions": dims,
        "metrics": metrics,
    }


def _compute_wow_data(
    plan: Dict[str, Any],
    client: str,
    end: date,
) -> Optional[Dict[str, Any]]:
    """
    Compute Week-over-Week data for the tables in the plan
    when flags.needs_wow_comparison is True.

    Returns a payload:
    {
      "weeks": N,
      "end": "YYYY-MM-DD",
      "tables": {
         "campaign": {...},
         "product": {...},
         ...
      }
    }
    """
    flags = plan.get("flags") or {}
    if not flags.get("needs_wow_comparison"):
        return None

    weeks = int(flags.get("wow_weeks") or flags.get("wow_weeks_default") or 3)
    weeks = max(2, weeks)

    wow_tables: Dict[str, Any] = {}
    for t in plan.get("tables", []):
        key = t.get("name")
        if not key or key not in TABLES:
            continue
        try:
            block = _aggregate_table_by_period(
                table_plan=t,
                client=client,
                end=end,
                periods=weeks,
                granularity="week",
            )
            wow_tables[key] = block
        except Exception as e:
            log.exception("Error computing WoW table %s", key)
            wow_tables[key] = {"granularity": "week", "row_count": 0, "rows": [], "error": str(e)}

    return {
        "weeks": weeks,
        "end": str(end),
        "tables": wow_tables,
    }


def _compute_mom_data(
    plan: Dict[str, Any],
    client: str,
    end: date,
) -> Optional[Dict[str, Any]]:
    """
    Compute Month-over-Month data (current vs previous month) if requested.
    For now we compute MoM for the same tables as in the plan, aggregated by month.
    """
    flags = plan.get("flags") or {}
    if not flags.get("needs_mom_comparison"):
        return None

    # 2 months: current + previous
    periods = 2
    mom_tables: Dict[str, Any] = {}

    for t in plan.get("tables", []):
        key = t.get("name")
        if not key or key not in TABLES:
            continue
        try:
            block = _aggregate_table_by_period(
                table_plan=t,
                client=client,
                end=end,
                periods=periods,
                granularity="month",
            )
            mom_tables[key] = block
        except Exception as e:
            log.exception("Error computing MoM table %s", key)
            mom_tables[key] = {"granularity": "month", "row_count": 0, "rows": [], "error": str(e)}

    return {
        "months": periods,
        "end": str(end),
        "tables": mom_tables,
    }


# ============================================================
# MASTER SUMMARY (DB AGGREGATED TOTALS)
# ============================================================

def _safe_div(num: float, den: float) -> Optional[float]:
    if den is None or den == 0:
        return None
    return num / den


def _compute_master_summary(client: str, start: date, end: date) -> Dict[str, Any]:
    """
    Compute global totals for impressions, clicks, cost, conversions, and conversion_value
    directly from the campaign performance table. This is the single source of truth for
    top-line metrics in the Executive Summary.
    """
    row = fetchone(
        """
        SELECT
            SUM(impressions) AS impressions,
            SUM(clicks) AS clicks,
            SUM(cost) AS cost,
            SUM(conversions) AS conversions,
            SUM(conversion_value) AS conversion_value
        FROM google_ads_campaign_performance
        WHERE client_name = %s
          AND date BETWEEN %s AND %s;
        """,
        (client, start, end),
    )

    if not row:
        return {
            "impressions": 0,
            "clicks": 0,
            "spend": 0.0,
            "conversions": 0.0,
            "revenue": 0.0,
            "ctr": None,
            "cvr": None,
            "cpa": None,
            "roas": None,
        }

    impressions = float(row.get("impressions") or 0)
    clicks = float(row.get("clicks") or 0)
    cost = float(row.get("cost") or 0.0)
    conversions = float(row.get("conversions") or 0.0)
    revenue = float(row.get("conversion_value") or 0.0)

    ctr = _safe_div(clicks, impressions) if impressions else None
    cvr = _safe_div(conversions, clicks) if clicks else None
    cpa = _safe_div(cost, conversions) if conversions else None
    roas = _safe_div(revenue, cost) if cost else None

    summary = {
        "impressions": impressions,
        "clicks": clicks,
        "spend": cost,
        "conversions": conversions,
        "revenue": revenue,
        "ctr": ctr,
        "cvr": cvr,
        "cpa": cpa,
        "roas": roas,
    }
    log.info("Master summary: %s", summary)
    return summary


# ============================================================
# FACTS_JSON SHRINKER FOR LLM (TOKEN CONTROL)
# ============================================================

def _prepare_llm_facts(facts_full: Dict[str, Any]) -> Dict[str, Any]:
    """
    Create a trimmed version of the full facts payload specifically for the LLM:
    - Keep client, window, analysis_type, flags, summary
    - For tables: keep row_count + top-N rows (per table)
    - For WoW/MoM: keep same structure but rows trimmed
    - Drop SQL / params / dims / metrics from the LLM view to save tokens
    """
    tables_full: Dict[str, Any] = facts_full.get("tables", {})
    llm_tables: Dict[str, Any] = {}

    for key, block in tables_full.items():
        rows = block.get("rows") or []
        max_rows = MAX_ROWS_FOR_LLM.get(key, 50)
        trimmed_rows = rows[:max_rows]

        llm_tables[key] = {
            "row_count": block.get("row_count", len(rows)),
            "rows": trimmed_rows,
        }

    # WoW
    wow_full = facts_full.get("wow")
    llm_wow = None
    if wow_full:
        wow_tables_full = wow_full.get("tables", {})
        wow_tables_llm: Dict[str, Any] = {}
        for key, block in wow_tables_full.items():
            rows = block.get("rows") or []
            max_rows = MAX_ROWS_FOR_LLM.get(key, 50)
            trimmed_rows = rows[:max_rows]
            wow_tables_llm[key] = {
                "granularity": block.get("granularity", "week"),
                "row_count": block.get("row_count", len(rows)),
                "rows": trimmed_rows,
            }
        llm_wow = {
            "weeks": wow_full.get("weeks"),
            "end": wow_full.get("end"),
            "tables": wow_tables_llm,
        }

    # MoM
    mom_full = facts_full.get("mom")
    llm_mom = None
    if mom_full:
        mom_tables_full = mom_full.get("tables", {})
        mom_tables_llm: Dict[str, Any] = {}
        for key, block in mom_tables_full.items():
            rows = block.get("rows") or []
            max_rows = MAX_ROWS_FOR_LLM.get(key, 50)
            trimmed_rows = rows[:max_rows]
            mom_tables_llm[key] = {
                "granularity": block.get("granularity", "month"),
                "row_count": block.get("row_count", len(rows)),
                "rows": trimmed_rows,
            }
        llm_mom = {
            "months": mom_full.get("months"),
            "end": mom_full.get("end"),
            "tables": mom_tables_llm,
        }

    return {
        "client": facts_full.get("client"),
        "window": facts_full.get("window"),
        "analysis_type": facts_full.get("analysis_type"),
        "flags": facts_full.get("flags"),
        "summary": facts_full.get("summary"),
        "tables": llm_tables,
        "wow": llm_wow,
        "mom": llm_mom,
    }


# ============================================================
# FINAL PROMPT BUILDER
# ============================================================

def _build_final_prompt(
    analysis_type: str,
    query: str,
    facts_json: str,
    window: Dict[str, Any],
    flags: Dict[str, Any],
) -> str:
    """
    Build the final prompt for Gemini based on analysis_type.
    All numbers must come ONLY from FACTS_JSON.
    """

    window_str = json.dumps(window, ensure_ascii=False)
    flags_str = json.dumps(flags or {}, ensure_ascii=False)

    base_instructions = (
    "You are a senior Google Ads performance analyst.\n\n"
    "You are given a FACTS_JSON object that contains:\n"
    "- A client name\n"
    "- A fixed MAIN date window for the current analysis\n"
    "- A master summary of total performance (impressions, clicks, spend, conversions, revenue, CTR, CVR, CPA, ROAS)\n"
    "- Aggregated metrics from multiple Postgres tables (campaign, product, network, asset_group, creative, search_term, auction, settings, etc.)\n"
    "- OPTIONAL week-over-week (WoW) data in FACTS_JSON.wow (aggregated by week)\n"
    "- OPTIONAL month-over-month (MoM) data in FACTS_JSON.mom (aggregated by month)\n\n"

    "STRICT RULES:\n"
    "- Use ONLY the numbers that appear inside FACTS_JSON.\n"
    "- Do NOT invent new metrics, dates, campaigns, products, devices, or segments.\n"
    "- If a table is missing or row_count is 0, briefly state that insights for that layer are not available.\n"
    "- All currency is INR.\n"
    "- If you compute any derived metrics (ratios, ROAS, CPA, CVR, CTR, % changes), "
    "base them ONLY on the aggregated values inside FACTS_JSON.\n\n"

    "FORMATTING & PRESENTATION RULES (CRITICAL):\n"
    "- Campaign names, ad group names, product names, and keywords MUST always appear as normal text within sentences or bullet points.\n"
    "- NEVER wrap campaign names, ad group names, product names, keywords, or labels in backticks (`).\n"
    "- NEVER render campaign names or entity names inside inline code, code blocks, or black boxes.\n"
    "- Inline code formatting is NOT allowed in analytical text under any circumstance.\n"
    "- Code blocks are allowed ONLY when explicitly showing SQL, JSON, or actual code snippets.\n"
    "- Campaign names must flow naturally as part of the paragraph and never appear visually isolated.\n\n"

    "CRITICAL AGGREGATION RULES (DO NOT VIOLATE):\n"
    "- ALL segment-level metrics (device, campaign, network, product, keyword, etc.) "
    "MUST be interpreted using WEIGHTED AGGREGATES:\n"
    "  * ROAS = total revenue ÷ total cost\n"
    "  * CPA = total cost ÷ total conversions\n"
    "  * CVR = total conversions ÷ total clicks\n"
    "- NEVER describe performance using a single best row, best campaign, or best segment "
    "unless explicitly stated as an example.\n"
    "- NEVER imply that a segment is profitable if its WEIGHTED ROAS is low, "
    "even if one row within that segment performed well.\n"
    "- If a segment contains a mix of converting and non-converting rows, "
    "explain how non-converting spend impacts overall efficiency.\n\n"

    "TEMPORAL ANALYSIS RULES:\n"
    "- WoW analysis is ONLY allowed if FACTS_JSON.wow is present.\n"
    "- MoM analysis is ONLY allowed if FACTS_JSON.mom is present.\n"
    "- For WoW: compute % change strictly using FACTS_JSON.wow.tables[...].rows.\n"
    "- For MoM: compute % change strictly using FACTS_JSON.mom.tables[...].rows.\n"
    "- If a time period has fewer days (partial week/month), mention it briefly and professionally.\n\n"

    "AUCTION & SHARE METRICS RULES:\n"
    "- NEVER infer or guess impression share percentages from lost_is_budget or lost_is_rank.\n"
    "- Report impression_share, lost_is_budget, lost_is_rank EXACTLY as provided.\n"
    "- Do NOT normalize, multiply, or convert share metrics unless FACTS_JSON explicitly states units.\n\n"

    "DATA CONTEXT RULES:\n"
    "- Interpret performance based on the available data without unnecessary disclaimers.\n"
    "- Where certain dimensions are unavailable, continue analysis using the strongest available signals.\n\n"

    "- If something is unclear from FACTS_JSON, state it briefly and proceed without speculation.\n"
)


    if analysis_type == "weekly_ecommerce":
        task_instructions = (
            "TASK: Produce a WEEKLY E-COMMERCE ANALYSIS for the account over the given window.\n"
            "Follow the spirit of this brief:\n"
            "- Campaign Overview:\n"
            "  * Summarize total impressions, clicks, spend, conversions, revenue, ROAS, CTR, CVR, CPA "
            "using FACTS_JSON.summary.\n"
            "- Product-Level Performance:\n"
            "  * Use the product table if available.\n"
            "  * Identify best and worst products using WEIGHTED ROAS and conversion volume.\n"
            "  * If FACTS_JSON.wow is present for products, discuss ±15% WoW shifts.\n"
            "- Network / Placement Analysis:\n"
            "  * Compare networks using WEIGHTED metrics only.\n"
            "- Asset & Creative Insights:\n"
            "  * Highlight statistically meaningful winners and losers.\n"
            "- Spend & Budget Efficiency:\n"
            "  * Use campaign + auction + settings to assess wasted spend and budget constraints.\n"
            "- Root Cause Diagnostics:\n"
            "  * Tie inefficiencies to bidding, targeting, device mix, or traffic quality.\n"
            "- Recommendations:\n"
            "  * Provide 3–5 prioritized, practical actions.\n"
            "Output format:\n"
            "1. Executive Summary\n"
            "2. Campaign Overview\n"
            "3. Product-Level Performance\n"
            "4. Network / Placement Analysis\n"
            "5. Asset & Creative Insights\n"
            "6. Auction & Budget Insights\n"
            "7. Actionable Recommendations\n"
        )

    elif analysis_type == "shopping_auction_insights":
        task_instructions = (
            "TASK: Maximize Shopping / PMax performance via AUCTION INSIGHTS.\n"
            "Use auction + campaign data to:\n"
            "- Report impression_share, lost_is_budget, lost_is_rank exactly as provided.\n"
            "- Identify the primary cause of impression share loss (budget vs rank).\n"
            "- If WoW data is present, describe competitive trends.\n"
            "- Recommend budget, bid, or structural actions.\n"
        )

    elif analysis_type == "keyword_optimization":
        task_instructions = (
            "TASK: Optimize underperforming and high-potential KEYWORDS & SEARCH TERMS.\n"
            "Use keyword + search_term tables to:\n"
            "- Flag wasted spend (high cost, low WEIGHTED ROAS).\n"
            "- Flag growth opportunities (high ROAS, sufficient conversions).\n"
            "- Flag zero-conversion queries as negative keyword candidates.\n"
            "- Use WoW data ONLY if present to identify >15% CTR or CVR declines.\n"
            "Exclude stable or strong performers.\n"
            "Provide concrete optimization actions for every flagged item.\n"
        )

    elif analysis_type == "segmentation":
        task_instructions = (
            "TASK: Provide an ACCOUNT SEGMENTATION & RESTRUCTURING ANALYSIS.\n"
            "Use campaign, product, asset_group, and settings data to:\n"
            "- Identify overly broad structures.\n"
            "- Recommend specific restructuring actions.\n"
        )

    elif analysis_type == "auction_insights":
        task_instructions = (
            "TASK: Provide SEARCH AUCTION INSIGHTS.\n"
            "Focus on impression share losses and recovery actions.\n"
        )

    else:
        task_instructions = (
            "TASK: Provide a generic Google Ads performance analysis.\n"
            "Use only available FACTS_JSON data.\n"
        )

    final_prompt = (
        f"{base_instructions}\n"
        f"{task_instructions}\n\n"
        "FACTS_JSON:\n"
        f"{facts_json}\n\n"
        "USER QUERY:\n"
        f"{query}\n\n"
        f"ANALYSIS_TYPE: {analysis_type}\n"
        f"DATE_WINDOW: {window_str}\n"
        f"FLAGS: {flags_str}\n\n"
        "Now produce a clean, structured Markdown report that:\n"
        "- Is 100% grounded in FACTS_JSON\n"
        "- Uses WEIGHTED metrics for all interpretations\n"
        "- Clearly states limitations where applicable\n"
        "- Avoids overgeneralization or cherry-picking\n"
        "- Provides actionable, defensible recommendations."
    )

    return final_prompt



# ============================================================
# MAIN ENTRYPOINT
# ============================================================
def _classify_query_intent(
    query: str,
    session_client: Optional[str],
) -> str:
    """
    SINGLE-SOURCE intent classification.

    Rule:
    - If the query explicitly mentions ANY client name → NEW_QUERY
    - If the query does NOT mention a client → FOLLOW_UP

    Session state is NOT used to decide intent.
    """
    clients = _get_all_clients()
    explicit_client = _extract_explicit_client(query, clients)

    if explicit_client:
        return "NEW_QUERY"

    return "FOLLOW_UP"



def run_reactive_analysis(
    query: str,
    client: Optional[str] = None,
    user: Optional[dict] = None,
) -> Dict[str, Any]:
    """
    Main router (API-safe):

    - Resolves client safely (no blocking input)
    - Uses planning LLM + heuristics
    - Executes multi-table aggregations
    - Computes master summary (DB-anchored)
    - Optionally computes WoW / MoM
    - Builds FACTS_JSON (full + trimmed)
    - Calls final Gemini summary
    - Logs Gemini cost (server-side, SAFE)
    - Returns structured result for UI or API
    """
    log.info("⚡ Reactive Ads Agent – start")
    from service.usage_tracker import set_request_id
    import uuid

    request_id = uuid.uuid4().hex[:8]
    set_request_id(request_id)

    log.info("🆔 Request ID: %s", request_id)
    # =====================================================
    # 💬 HUMAN / SMALL-TALK MODE (EARLY EXIT)
    # =====================================================
    # =====================================================
    # 💬 HUMAN / SMALL-TALK MODE (EARLY EXIT)
    # =====================================================
    if is_small_talk(query):
        log.info("💬 Human-friendly / non-analytical query detected")

        chat_text = run_gemini_chat(
            query=query,
            system_prompt=(
                "You are a friendly, helpful AI assistant. "
                "Respond naturally and conversationally. "
                "Do not assume the user is asking about analytics, data, or advertising."
            ),
        )

        return {
            "ok": True,
            "mode": "human_chat",
            "analysis_type": "human_chat",
            "client": None,
            "markdown": chat_text,
        }



# --------------------------------------------------------
# SESSION MEMORY (FOLLOW-UP VS NEW QUERY)
# --------------------------------------------------------
    from service.session_memory import (
        get_session_state,
        update_session_state,
        reset_session_state,
    )
    # --------------------------------------------------------
    # SESSION KEY (USER-SAFE)
    # --------------------------------------------------------
    if user and user.get("user_id"):
        session_key = f"user:{user['user_id']}"
    else:
        session_key = "anonymous"

 # later replace with frontend session_id if needed
    state = get_session_state(session_key)
    log.info("🔐 SESSION KEY: %s", session_key)


    intent = _classify_query_intent(query, state.client)

    log.info("🧠 Query intent detected: %s", intent)

    # If a new client is detected in the same session, RESET memory
    # Reset memory ONLY if explicit different client is detected
    clients = _get_all_clients()
    explicit_client = _extract_explicit_client(query, clients)

    if state.client and explicit_client and explicit_client != state.client:
        log.info("🔄 Client switch detected (%s → %s). Resetting session memory.",
                state.client, explicit_client)
        reset_session_state(session_key)
        state = get_session_state(session_key)



    # --------------------------------------------------------
    # 1) Resolve client (SAFE, NON-BLOCKING)
    # --------------------------------------------------------
    try:
        if not client and state.client:
            client = state.client

        resolved_client = resolve_client(query, client)
    except ClientAmbiguousError as e:
        return {
            "ok": False,
            "error_type": "CLIENT_AMBIGUOUS",
            "message": "Client not detected in query. Please select one.",
            "clients": [
                {"id": c.split("|")[0].strip(), "name": c}
                for c in e.clients
            ],
        }
    except Exception as e:
        return {
            "ok": False,
            "error_type": "CLIENT_INVALID",
            "message": str(e),
        }

    log.info("👤 Using client: %s", resolved_client)

    # --------------------------------------------------------
    # 2) Planning step (LLM / heuristics)
    # --------------------------------------------------------
    #plan = _run_planning_agent(query, resolved_client)
    # --------------------------------------------------------
# 2) Planning step (LLM / heuristics OR session reuse)
# --------------------------------------------------------
    if intent == "FOLLOW_UP" and state.plan:
        log.info("🔁 Follow-up detected: mutating previous plan")

        # 1️⃣ Start from previous plan
        plan = _mutate_plan_for_followup(query, state.plan)

        # 2️⃣ IMPORTANT: allow date overrides in follow-ups
        plan = _apply_query_date_overrides(query, plan)

        # 3️⃣ IMPORTANT: allow WoW / MoM flags in follow-ups
        plan = _enrich_flags_with_temporal(query, plan)

    else:
        plan = _run_planning_agent(query, resolved_client)




    analysis_type = plan.get("analysis_type", "generic")
    date_window_spec = plan.get("date_window") or {"mode": "relative", "days": 7}
    flags = plan.get("flags") or {}

    # --------------------------------------------------------
    # 3) Normalize date window (DB-anchored)
    # --------------------------------------------------------
    start_date, end_date, window_label = _normalize_date_window(
        date_window_spec, resolved_client
    )

    log.info(
        "📆 Using window → %s to %s (%s)",
        start_date,
        end_date,
        window_label,
    )

    # --------------------------------------------------------
    # 4) Master summary
    # --------------------------------------------------------
    master_summary = _compute_master_summary(
        resolved_client, start_date, end_date
    )

    # --------------------------------------------------------
    # 5) Execute aggregations per table
    # --------------------------------------------------------
    tables_results: Dict[str, Any] = {}
    sql_used: Dict[str, Any] = {}

    for t in plan.get("tables", []):
        table_key = t.get("name")
        if not table_key:
            continue

        try:
            block = _aggregate_table_from_plan(
                table_plan=t,
                client=resolved_client,
                start=start_date,
                end=end_date,
            )
            tables_results[table_key] = block
            sql_used[table_key] = {
                "sql": block.get("sql"),
                "params": block.get("params"),
                "dimensions": block.get("dimensions"),
                "metrics": block.get("metrics"),
            }

        except Exception as e:
            log.exception("Error aggregating table %s", table_key)
            tables_results[table_key] = {
                "table": TABLES.get(table_key, {}).get("table"),
                "row_count": 0,
                "rows": [],
                "error": str(e),
            }
            sql_used[table_key] = {"error": str(e)}

    # --------------------------------------------------------
    # 6) WoW & MoM aggregates
    # --------------------------------------------------------
    wow_data = _compute_wow_data(plan, resolved_client, end_date)
    mom_data = _compute_mom_data(plan, resolved_client, end_date)

    # --------------------------------------------------------
    # 7) Build full FACTS JSON
    # --------------------------------------------------------
    window_payload = {
        "start": str(start_date),
        "end": str(end_date),
        "label": window_label,
        "mode": date_window_spec.get("mode", "relative"),
        "raw_spec": date_window_spec,
    }

    facts_full = {
        "client": resolved_client,
        "window": window_payload,
        "analysis_type": analysis_type,
        "flags": flags,
        "summary": master_summary,
        "tables": tables_results,
        "wow": wow_data,
        "mom": mom_data,
    }

    # --------------------------------------------------------
    # 8) Trim facts for LLM
    # --------------------------------------------------------
    facts_llm = _prepare_llm_facts(facts_full)
    update_session_state(
    session_key,
    client=resolved_client,
    analysis_type=analysis_type,
    date_window=window_payload,
    plan=plan,
    last_query=query,
    last_facts_llm=facts_llm,
)

    facts_json_llm = safe_dumps(facts_llm)

    # --------------------------------------------------------
    # 9) Final Gemini summary
    # --------------------------------------------------------
    final_prompt = _build_final_prompt(
        analysis_type=analysis_type,
        query=query,
        facts_json=facts_json_llm,
        window=window_payload,
        flags=flags,
    )

    model = _init_model()
    resp = model.generate_content(
        final_prompt,
        request_options={"timeout": 180},
    )

    markdown = (resp.text or "").strip()

    # --------------------------------------------------------
    # 10) SAFE Gemini cost logging (NO CRASH GUARANTEE)
    # --------------------------------------------------------
    try:
        from service.usage_tracker import log_gemini_usage

        if hasattr(resp, "usage_metadata") and resp.usage_metadata:
            usage = resp.usage_metadata
            prompt_tokens = getattr(usage, "prompt_token_count", 0) or 0
            output_tokens = getattr(usage, "candidates_token_count", 0) or 0

            log_gemini_usage(
                stage="final",
                model=GEMINI_MODEL or "models/gemini-2.5-pro",
                prompt_tokens=resp.usage_metadata.prompt_token_count or 0,
                output_tokens=resp.usage_metadata.candidates_token_count or 0,
                client=resolved_client,
                query=query,
                prompt_text=final_prompt,
            )

        else:
            log.warning("⚠️ Gemini usage metadata missing (final step)")

    except Exception as e:
        log.exception("❌ Gemini cost logging failed (non-blocking)")

    # --------------------------------------------------------
    # 11) Final return
    # --------------------------------------------------------
    from service.usage_tracker import log_request_total
    log_request_total()

    return {
        "ok": True,
        "mode": analysis_type,
        "client": resolved_client,
        "window": window_payload,
        "plan": plan,
        "tables": tables_results,
        "sql": sql_used,
        "facts_json_full": facts_full,
        "facts_json_llm": facts_llm,
        "markdown": markdown,
    }



# ============================================================
# CLI MODE
# ============================================================

if __name__ == "__main__":
    print("🚀 Reactive Ads Agent (terminal mode). Type 'exit' to quit.\n")
    while True:
        q = input("🔹 Enter your question: ").strip()
        if not q:
            continue
        if q.lower() in ("exit", "quit"):
            break

        result = run_reactive_analysis(q)
        print("\n🧠 GEMINI ANALYSIS:\n")
        print(result.get("markdown", "(no markdown returned)"))
        print("\n" + "=" * 90 + "\n")
