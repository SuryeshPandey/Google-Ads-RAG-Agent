import os
import json
import yaml
import logging
import re
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Tuple, Optional
from service.usage_tracker import log_gemini_usage

from psycopg import connect
from psycopg.rows import dict_row

from pypdf import PdfReader
import google.generativeai as genai
from langgraph.graph import StateGraph, END

# === Local strict modules (corrected absolute imports) ===
from scripts.contracts import (
    ComparePayload, PeriodBlock, MetricRow,
    TrendPayload, TrendRow,
    DiagnosePayload, DiagnoseRow
)
from scripts.validators import (
    check_date_coverage, check_nonnegativity, check_internal_consistency, merge_warnings
)
from scripts.json_utils import dumps  # safe JSON (Decimal/date) serializer


# -----------------------------
# Logging
# -----------------------------
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# -----------------------------
# Config
# -----------------------------
API_YAML = "/Users/suryeshpandey/Downloads/secret/config/Lang_API.yaml"
SOP_PDF_PATH = "/Users/suryeshpandey/Downloads/PG SOP.pdf"

DB_CFG = {
    "dbname": "marketing_data",
    "user":  "suryeshpandey",
    "password": os.environ.get("PGPASSWORD", ""),  # set if you have one
    "host": "localhost",
    "port": 5432,
}

MODEL_NAME = "models/gemini-2.5-pro"  # if this errors, use "gemini-2.5-pro"

TABLE = "public.google_ads_campaign_performance"

# -----------------------------
# Helpers: dates
# -----------------------------
def today_india() -> date:
    # Asia/Kolkata (+05:30) — naive local date is fine for day windows
    return datetime.now().date()

def week_bounds_for(dt: date) -> Tuple[date, date]:
    # Monday..Sunday window containing dt (inclusive)
    start = dt - timedelta(days=dt.weekday())
    end = start + timedelta(days=6)
    return (start, end)

def last_week_range() -> Tuple[date, date]:
    start_this, _ = week_bounds_for(today_india())
    last_end = start_this - timedelta(days=1)
    last_start = last_end - timedelta(days=6)
    return (last_start, last_end)

def this_week_range() -> Tuple[date, date]:
    return week_bounds_for(today_india())

def last_n_days_range(n: int) -> Tuple[date, date]:
    end = today_india()
    start = end - timedelta(days=n-1)
    return (start, end)

# -----------------------------
# SOP loading + naive retrieval
# -----------------------------
def _load_pdf_text(path: str) -> str:
    reader = PdfReader(path)
    texts = []
    for i, page in enumerate(reader.pages):
        try:
            t = page.extract_text() or ""
            if t:
                texts.append(t.strip())
        except Exception as e:
            logger.warning("PDF text extraction failed on page %d: %s", i, e)
    return "\n\n".join([t for t in texts if t])

def select_sop_snippets(sop_text: str, query: str, k: int = 4) -> List[str]:
    # keyword overlap ranker (replace with embedder later)
    paras = [p.strip() for p in sop_text.split("\n") if p.strip()]
    q_tokens = set(query.lower().split())
    def score(p):
        pt = set(p.lower().split())
        return len(q_tokens & pt)
    ranked = sorted(paras, key=score, reverse=True)
    return ranked[:k]

# -----------------------------
# DB Connection (psycopg v3 only)
# -----------------------------
def pg_conn():
    conn = connect(
        dbname=DB_CFG["dbname"],
        user=DB_CFG["user"],
        password=DB_CFG["password"],
        host=DB_CFG["host"],
        port=DB_CFG["port"],
        autocommit=True,
        row_factory=dict_row
    )
    return conn

# -----------------------------
# Plan extraction (router)
# -----------------------------
def plan_from_query(q: Any) -> Dict[str, Any]:
    """
    Detects intent, timeframe, metrics, filters, grouping.
    Handles 'this week', 'last 7 days', 'this month', etc.
    """
    if isinstance(q, dict):
        q = q.get("query", "")
    ql = (q or "").lower().strip()

    # metrics requested; default sane set
    metrics: List[str] = []
    for m in ["clicks", "conversions", "cost", "ctr", "cpc", "roas", "impressions", "conversion_value"]:
        if m in ql:
            metrics.append(m)
    if not metrics:
        metrics = ["clicks", "conversions", "cost", "ctr"]

    # timeframe
    start, end, label = parse_timeframe(ql, today_india())

    # task
    if any(w in ql for w in ["compare", "vs", "better", "week over week", "wow"]):
        task = "compare"
        periods = [{"label": "last_week"}, {"label": "this_week"}]  # we resolve to dates later
        group_by = "device"
    elif any(w in ql for w in ["trend", "over time", "daily trend", "time series", "pattern"]):
        task = "trend"
        periods = [{"label": label, "start": start, "end": end}]
        group_by = "date"
    elif any(w in ql for w in ["waste", "wasted", "inefficient", "diagnose", "zero conversion", "low roas"]):
        task = "diagnose"
        periods = [{"label": label, "start": start, "end": end}]
        group_by = "campaign"
    else:
        task = "trend"
        periods = [{"label": label, "start": start, "end": end}]
        group_by = "date"

    # filters
    filters: Dict[str, Any] = {}
    if "mobile" in ql:
        filters["device"] = ["MOBILE"]
    elif "desktop" in ql:
        filters["device"] = ["DESKTOP"]
    elif "tablet" in ql:
        filters["device"] = ["TABLET"]

    if "campaign" in ql and "all" not in ql:
        filters["dimension"] = "campaign"

    return {
        "task": task,
        "metrics": metrics,
        "periods": periods,
        "group_by": group_by,  # string (device/date/campaign) — consistent with fetch_* funcs
        "filters": filters,
        "needs_sop": True
    }

def parse_timeframe(ql: str, today: date) -> Tuple[date, date, str]:
    """Detect timeframe keywords and return (start, end, label)."""
    if "this week" in ql:
        start = today - timedelta(days=today.weekday())
        end = today
        return start, end, "this_week"

    if "last week" in ql:
        end = today - timedelta(days=today.weekday() + 1)
        start = end - timedelta(days=6)
        return start, end, "last_week"

    if "this month" in ql:
        start = date(today.year, today.month, 1)
        end = today
        return start, end, "this_month"

    if "last month" in ql:
        first_this_month = date(today.year, today.month, 1)
        end = first_this_month - timedelta(days=1)
        start = date(end.year, end.month, 1)
        return start, end, "last_month"

    # “last X day(s)”
    match = re.search(r"last\s+(\d+)\s+day(s)?", ql)
    if match:
        days = int(match.group(1))
        start = today - timedelta(days=days)
        end = today
        return start, end, f"last_{days}_days"

    # fallback = last 14 days
    start = today - timedelta(days=14)
    end = today
    return start, end, "last_14_days"

# -----------------------------
# SQL Templates
# -----------------------------
SQL_BASE_DYNAMIC = f"""
    SELECT DISTINCT ON (campaign_id, date, device)
           campaign_id, campaign_name, date, device,
           impressions, clicks, ctr, avg_cpc, cost,
           conversions, all_conversions, conversion_value, all_conversion_value
    FROM {TABLE}
    WHERE date BETWEEN %s AND %s
"""

def sql_for_compare(group_by: str) -> str:
    if group_by != "device":
        raise ValueError("compare currently supports group_by=device only")
    return f"""
        SELECT device AS group_key,
               SUM(clicks) AS clicks,
               SUM(conversions) AS conversions,
               ROUND(SUM(cost)::numeric, 2) AS cost,
               ROUND(AVG(ctr)::numeric, 4) AS ctr
        FROM (
            {SQL_BASE_DYNAMIC}
        ) d
        GROUP BY device
        ORDER BY device ASC;
    """

def sql_for_trend(filters: Dict[str, Any]) -> Tuple[str, List[str]]:
    where = "WHERE date BETWEEN %s AND %s"
    params_order = ["start", "end"]
    device_filter = False
    if filters.get("device"):
        where += " AND device = ANY(%s)"
        params_order.append("device")
        device_filter = True

    sql = f"""
        SELECT date AS group_key,
               ROUND(AVG(ctr)::numeric, 4) AS ctr,
               ROUND(SUM(cost)::numeric, 2) AS cost,
               SUM(clicks) AS clicks
        FROM (
            SELECT DISTINCT ON (campaign_id, date, device)
                   campaign_id, campaign_name, date, device,
                   impressions, clicks, ctr, avg_cpc, cost,
                   conversions, all_conversions, conversion_value, all_conversion_value
            FROM {TABLE}
            {where}
        ) d
        GROUP BY date
        ORDER BY date ASC;
    """
    return sql, params_order

def sql_for_diagnose(group_by: str) -> str:
    if group_by != "campaign":
        raise ValueError("diagnose currently supports group_by=campaign only")
    return f"""
        SELECT campaign_name AS group_key,
               ROUND(SUM(cost)::numeric, 2) AS cost,
               SUM(conversions) AS conversions
        FROM (
            {SQL_BASE_DYNAMIC}
        ) d
        GROUP BY campaign_name
        ORDER BY campaign_name ASC;
    """

# -----------------------------
# DB fetches → Pydantic payloads
# -----------------------------
def fetch_compare_payload(conn, plan: Dict[str, Any]) -> ComparePayload:
    # Resolve last vs this week (we ignore plan.periods labels intentionally)
    last_start, last_end = last_week_range()
    this_start, this_end = this_week_range()

    sql = sql_for_compare(plan["group_by"])

    with conn.cursor() as cur:
        # last
        cur.execute(sql, (last_start, last_end))
        rows_last = [r for r in cur.fetchall()]
        # this
        cur.execute(sql, (this_start, this_end))
        rows_this = [r for r in cur.fetchall()]

    def to_rows(rows):
        return [MetricRow(
            dim=r["group_key"],
            clicks=float(r.get("clicks") or 0),
            conversions=float(r.get("conversions") or 0),
            cost=float(r.get("cost") or 0),
            ctr=float(r.get("ctr") or 0),
        ) for r in rows]

    pb_last = PeriodBlock(label="last_week", start_date=last_start, end_date=last_end, rows=to_rows(rows_last))
    pb_this = PeriodBlock(label="this_week", start_date=this_start, end_date=this_end, rows=to_rows(rows_this))

    payload = ComparePayload(
        group_by=plan["group_by"],
        metrics=plan["metrics"],
        periods=[pb_last, pb_this],
        warnings=[]
    )

    warns = merge_warnings(
        check_nonnegativity(pb_last.rows + pb_this.rows, ["clicks","conversions","cost","ctr"]),
        check_internal_consistency(pb_last.rows + pb_this.rows)
    )
    payload.warnings = warns
    return payload

def _period_from_plan_or_default(plan: Dict[str, Any], default_days: int) -> Tuple[date, date, str]:
    p = (plan.get("periods") or [{}])[0]
    start = p.get("start")
    end = p.get("end")
    label = p.get("label") or f"last_{default_days}_days"
    if isinstance(start, date) and isinstance(end, date):
        return start, end, label
    # try to coerce iso strings
    if isinstance(start, str) and isinstance(end, str):
        return datetime.fromisoformat(start).date(), datetime.fromisoformat(end).date(), label
    # fallback
    s, e = last_n_days_range(default_days)
    return s, e, f"last_{default_days}_days"

def fetch_trend_payload(conn, plan: Dict[str, Any]) -> TrendPayload:
    # HONOR PLAN PERIOD
    start, end, label = _period_from_plan_or_default(plan, default_days=14)
    sql, params_order = sql_for_trend(plan.get("filters", {}))

    params: List[Any] = []
    for key in params_order:
        if key == "start":
            params.append(start)
        elif key == "end":
            params.append(end)
        elif key == "device":
            params.append(plan.get("filters", {}).get("device"))

    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = [r for r in cur.fetchall()]

    trend_rows: List[TrendRow] = []
    present_dates: List[date] = []
    for r in rows:
        d = r["group_key"]
        present_dates.append(d)
        trend_rows.append(
            TrendRow(
                date=d,
                ctr=float(r.get("ctr") or 0),
                cost=float(r.get("cost") or 0),
                clicks=float(r.get("clicks") or 0),
            )
        )

    pb = PeriodBlock(label=label, start_date=start, end_date=end, rows=[])
    warns = merge_warnings(
        check_date_coverage((start, end), present_dates)
    )
    payload = TrendPayload(
        metrics=plan["metrics"],
        period=pb,
        trend=trend_rows,
        warnings=warns
    )
    return payload

def fetch_diagnose_payload(conn, plan: Dict[str, Any]) -> DiagnosePayload:
    # HONOR PLAN PERIOD
    start, end, label = _period_from_plan_or_default(plan, default_days=30)

    sql = sql_for_diagnose(plan["group_by"])
    with conn.cursor() as cur:
        cur.execute(sql, (start, end))
        rows = [r for r in cur.fetchall()]

    diag_rows: List[DiagnoseRow] = []
    wasted_total = 0.0
    wasted_count = 0
    for r in rows:
        conv = float(r.get("conversions") or 0)
        cost = float(r.get("cost") or 0)
        cpa = (cost / conv) if conv > 0 else None
        diag_rows.append(DiagnoseRow(
            group_key=r["group_key"],
            cost=cost,
            conversions=conv,
            cpa=cpa
        ))
        if cost > 0 and conv <= 0:
            wasted_total += cost
            wasted_count += 1

    top_wasted = sorted([rr for rr in diag_rows if rr.conversions <= 0 and rr.cost > 0],
                        key=lambda x: x.cost, reverse=True)[:20]

    pb = PeriodBlock(label=label, start_date=start, end_date=end, rows=[])
    payload = DiagnosePayload(
        group_by=plan["group_by"],
        period=pb,
        rows=diag_rows,
        wasted_count=wasted_count,
        wasted_total_cost=round(wasted_total, 2),
        top_wasted=top_wasted,
        warnings=[]
    )

    warns = merge_warnings(
        check_nonnegativity(diag_rows, ["cost","conversions"]),
    )
    payload.warnings = warns
    return payload

# -----------------------------
# Gemini LLM setup
# -----------------------------
def load_api_key() -> str:
    with open(API_YAML, "r") as f:
        cfg = yaml.safe_load(f) or {}
    key = cfg.get("GOOGLE_API_KEY")
    if not key:
        raise SystemExit("❌ GOOGLE_API_KEY missing in YAML.")
    return key

def init_llm():
    key = load_api_key()
    genai.configure(api_key=key)
    model = genai.GenerativeModel(MODEL_NAME)
    logger.info("✅ Gemini ready: %s", MODEL_NAME)
    return model

# -----------------------------
# Reasoning (LLM) with strict contract
# -----------------------------
SYSTEM_PROMPT = """You are a performance marketing analyst.
RULES:
- Use ONLY the JSON under FACTS. Do not invent values or rows.
- All numeric statements must come from FACTS.
- If dates are missing, report only the provided warnings.
- Tie recommendations to SOP when relevant. Do not fabricate SOP text.
- End with an 'Evidence' block echoing the exact numbers you used.
"""

def reason_with_gemini(model, original_query: str, payload_obj: Any, sop_snips: List[str]) -> str:
    """
    Generate a structured marketing analysis using Gemini 2.5 Pro.
    Includes full token + cost logging.
    """
    # --- Prepare prompt ---
    json_payload = dumps(payload_obj)  # safe JSON (Decimal/date) serializer
    sop_block = "\n".join(f"- {s}" for s in sop_snips) if sop_snips else ""

    prompt = f"""{SYSTEM_PROMPT}

QUESTION:
{original_query}

FACTS (STRICT JSON):
{json_payload}

SOP EXCERPTS (optional):
{sop_block}

RESPONSE FORMAT:
1) Executive Summary (3-6 bullets)
2) Breakdown (devices or campaigns, as applicable) with exact numbers
3) What changed and why (connect to SOP when helpful)
4) Actions (3-5 items, each with a concrete metric target and timeframe)
5) Evidence (verbatim key numbers pulled from FACTS)
"""

    try:
        # --- Gemini API call ---
        resp = model.generate_content(prompt, request_options={"timeout": 60})

        # --- Token & Cost Logging ---
        if hasattr(resp, "usage_metadata") and resp.usage_metadata is not None:
            usage = resp.usage_metadata
            input_tokens = getattr(usage, "prompt_token_count", 0) or 0
            output_tokens = getattr(usage, "candidates_token_count", 0) or 0
            log_gemini_usage("reasoning", MODEL_NAME, input_tokens, output_tokens)


            # Pricing (Gemini 2.5 Pro as of 2025)
            COST_PER_1K_INPUT = 0.000125
            COST_PER_1K_OUTPUT = 0.000375
            cost_usd = (input_tokens / 1000 * COST_PER_1K_INPUT) + (output_tokens / 1000 * COST_PER_1K_OUTPUT)

            logger.info(
                f"🧾 Gemini usage: total={total_tokens} | in={input_tokens} | out={output_tokens} | "
                f"💲 est_cost=${cost_usd:.6f} per query"
            )
        else:
            logger.warning("⚠️ No usage metadata returned from Gemini response")

        # --- Return model output safely ---
        return (resp.text or "").strip()

    except Exception as e:
        logger.exception(f"❌ Gemini reasoning call failed: {e}")
        return "Gemini reasoning failed."

# -----------------------------
# LangGraph nodes
# -----------------------------
def node_plan(state: Dict[str, Any]):
    q = state["user_query"]
    plan = plan_from_query(q)
    logger.info("🧭 Plan: %s", dumps(plan))
    return {**state, "plan": plan}

def node_retrieve(state: Dict[str, Any]):
    conn = state.get("conn")
    if conn is None:
        conn = pg_conn()
        state["conn"] = conn
        logger.info("✅ Connected to PostgreSQL")

    plan = state["plan"]
    task = plan["task"]

    if task == "compare":
        payload = fetch_compare_payload(conn, plan)
        logger.info("📦 Aggregates retrieved for compare.")
        return {**state, "payload": payload}
    elif task == "trend":
        payload = fetch_trend_payload(conn, plan)
        logger.info("📦 Aggregates retrieved for trend.")
        return {**state, "payload": payload}
    elif task == "diagnose":
        payload = fetch_diagnose_payload(conn, plan)
        logger.info("📦 Aggregates retrieved for diagnose.")
        return {**state, "payload": payload}
    else:
        raise ValueError(f"Unknown task: {task}")

def node_sop(state: Dict[str, Any]):
    if state["plan"].get("needs_sop", True):
        q = state["user_query"]
        # Defensive: handle both string and dict
        if isinstance(q, dict):
            q = q.get("query", "")
        if not isinstance(q, str):
            q = str(q)
        sop_snips = select_sop_snippets(state["_SOP_TEXT"], q, k=4)
        logger.info("🧾 SOP snippets selected: %d (k=4)", len(sop_snips))
    else:
        sop_snips = []
    return {**state, "sop_snips": sop_snips}


def node_reason(state: Dict[str, Any]):
    out = reason_with_gemini(state["_LLM"], state["user_query"], state["payload"], state.get("sop_snips", []))
    logger.info("🤖 Final response generated.")
    return {**state, "output": out}

# -----------------------------
# Build graph
# -----------------------------
def build_graph():
    g = StateGraph(dict)
    g.add_node("plan", node_plan)
    g.add_node("retrieve", node_retrieve)
    g.add_node("sop", node_sop)
    g.add_node("reason", node_reason)

    g.set_entry_point("plan")
    g.add_edge("plan", "retrieve")
    g.add_edge("retrieve", "sop")
    g.add_edge("sop", "reason")
    g.add_edge("reason", END)
    return g.compile()

# -----------------------------
# Main
# -----------------------------
if __name__ == "__main__":
    # LLM + SOP
    _LLM = init_llm()
    sop_text = _load_pdf_text(SOP_PDF_PATH)
    logger.info("📄 SOP loaded: %s (%d chars)", SOP_PDF_PATH, len(sop_text))

    # Single DB connection for all invocations in this run (optional)
    conn = pg_conn()
    logger.info("🚀 Starting Ads RAG Agent (LangGraph + Gemini + Postgres + SOP)")

    # Build app
    app = build_graph()

    # Example queries
    queries = [
        "Compare last week with this week across devices for clicks, conversions, cost, and ctr. Which performed better and why?",
        "Show a 14-day CTR and cost trend for MOBILE only. What stands out and what should we change?",
        "Which campaigns wasted the most spend in the last 30 days and what should we do now?"
    ]

    for q in queries:
        logger.info("🧠 Query: %s", q)
        try:
            result = app.invoke({
                "user_query": q,
                "conn": conn,
                "_LLM": _LLM,
                "_SOP_TEXT": sop_text
            })
            print("\n================= ANSWER =================\n")
            print(result["output"])
            print("\n==========================================\n")
        except Exception as e:
            logger.exception("Pipeline failed for query: %s", q)
