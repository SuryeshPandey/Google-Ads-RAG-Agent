# ============================================================
# service/graph.py — FINAL CLEAN VERSION
# ============================================================

import json
import logging
from datetime import datetime, date
from decimal import Decimal
from typing import Any, Dict, List, Tuple
from collections import defaultdict

import google.generativeai as genai
import psycopg
from psycopg.rows import dict_row
from langgraph.graph import StateGraph, END
from pypdf import PdfReader

from service.config import GEMINI_API_KEY, GEMINI_MODEL, PG_DSN, SOP_PATH

from service.utils.nlp_time import extract_time_range

from scripts.contracts import (
    ComparePayload, PeriodBlock, MetricRow,
    TrendPayload, TrendRow,
    DiagnosePayload, DiagnoseRow
)
from scripts.json_utils import dumps

log = logging.getLogger(__name__)

# ============================================================
# CONSTANTS
# ============================================================

RAW_METRICS = [
    "impressions_raw",
    "clicks_raw",
    "ctr_raw",
    "avg_cpc_raw",
    "cost_raw",
    "conversions_raw",
    "conversion_value_raw",
    "all_conversions_raw",
    "all_conversion_value_raw",
    "roas_raw",
    "cac_raw",
]

TOPLINE_METRICS = [
    "impressions_topline",
    "clicks_topline",
    "cost_topline",
    "conversions_topline",
    "conversion_value_topline",
    "all_conversions_topline",
    "all_conversion_value_topline",
    "roas_std_topline",
    "cac_std_topline",
    "roas_all_topline",
    "cac_all_topline",
]

AVAILABLE_METRICS = [*TOPLINE_METRICS, "ctr_raw"]

DIMENSIONS = ["date", "device", "entity_name"]


# ============================================================
# CORE SETUP
# ============================================================

def _init_llm():
    genai.configure(api_key=GEMINI_API_KEY)
    return genai.GenerativeModel(GEMINI_MODEL)

def _load_pdf_text(path: str) -> str:
    reader = PdfReader(path)
    out = []
    for i, p in enumerate(reader.pages):
        try:
            t = p.extract_text() or ""
            if t.strip():
                out.append(t.strip())
        except Exception as e:
            log.warning("PDF extraction failed on page %d: %s", i, e)
    return "\n\n".join(out)

def _pg_conn():
    return psycopg.connect(PG_DSN, autocommit=True, row_factory=dict_row)


# ============================================================
# PLANNER UTILITIES
# ============================================================

def _strip_code_fences(txt: str) -> str:
    if not txt:
        return ""
    t = txt.strip()
    if t.startswith("```"):
        t = t.replace("```json", "```", 1)
        parts = t.split("```")
        for part in parts:
            if part.strip().startswith("{"):
                return part.strip()
        return ""
    return t

def _sanitize_metrics(metrics: List[str]) -> List[str]:
    out = []
    seen = set()
    for m in metrics or []:
        m = (m or "").strip()
        if not m:
            continue
        if m in AVAILABLE_METRICS and m not in seen:
            out.append(m)
            seen.add(m)
    if not out:
        out = [*TOPLINE_METRICS, "ctr_raw"]
    return out

def _sanitize_group_by(group_by: str) -> str:
    gb = (group_by or "").strip().lower()
    return gb if gb in DIMENSIONS else "date"

def _default_filters(filters: Dict[str, Any] | None) -> Dict[str, Any]:
    f = dict(filters or {})
    if not f.get("source"):
        f["source"] = "campaign"
    return f

def _infer_task_and_group_by_from_query(query: str) -> Tuple[str, str]:
    q = (query or "").lower()

    diagnose_triggers = [
        "waste", "wasted", "zero conversion", "0 conversion",
        "no conversions", "leakage", "non-converting", "wastage"
    ]
    if any(t in q for t in diagnose_triggers):
        return "diagnose", "entity_name"

    if any(k in q for k in ["device", "mobile", "desktop", "tablet"]):
        return "trend", "device"
    if any(k in q for k in ["campaign", "product", "keyword", "audience", "auction", "source", "breakdown"]):
        return "trend", "entity_name"
    if "trend" in q or "daily" in q or "day by day" in q:
        return "trend", "date"
    if any(k in q for k in ["compare", "vs", "wow", "mom", "previous period", "last period"]):
        return "compare", "date"

    return "trend", "date"


# ============================================================
# PLANNER
# ============================================================

def plan_from_query(query: str) -> Dict[str, Any]:
    """
    LLM creates a small JSON plan. We strictly sanitize its output
    to prevent bad keys/metrics leaking into SQL. We also apply an
    override so 'diagnose' is only used for explicit waste analysis.
    """

    # --- INIT MODEL + TIME RANGE ---
    model = _init_llm()
    start_dt, end_dt, label = extract_time_range(query)

    # --- HARD OVERRIDE TASK/GROUP BEFORE LLM ---
    inferred_task, inferred_group_by = _infer_task_and_group_by_from_query(query)

    metrics_hint = json.dumps(AVAILABLE_METRICS, indent=2)
    dims_hint = json.dumps(DIMENSIONS, indent=2)

    prompt = f"""
Convert the user's question into strict JSON for Ads performance analysis.

Allowed metrics (choose any subset, ONLY from this list):
{metrics_hint}

Allowed group_by (choose exactly one):
{dims_hint}

Schema to output (NO extra keys, all lowercase keys):
{{
  "task": "compare" | "trend" | "diagnose",
  "metrics": [ ...from allowed metrics... ],
  "group_by": "...one of allowed group_by...",
  "filters": {{"source": "campaign"}},  // optional; defaults to "campaign"
  "periods": [{{"label": "{label}", "start": "{start_dt.date()}", "end": "{end_dt.date()}"}}]
}}

User query: "{query}"

Rules:
- Output ONLY valid JSON (single object). No backticks. No prose. No code fences.
- If unsure, set "task": "{inferred_task}", "group_by": "{inferred_group_by}", and include all metrics.
"""
    # --- CALL LLM SAFELY ---
    try:
        resp = model.generate_content(prompt)
        text = _strip_code_fences((resp.text or "").strip())
        plan = json.loads(text)
    except Exception as e:
        log.warning("Planner failed; using fallback: %s", e)
        plan = {
            "task": inferred_task,
            "metrics": [*TOPLINE_METRICS, "ctr_raw"],
            "group_by": inferred_group_by,
            "filters": {"source": "campaign"},
            "periods": [{
                "label": label,
                "start": str(start_dt.date()),
                "end": str(end_dt.date())
            }]
        }

    # --- SANITIZATION RULES ---
    plan["task"] = (plan.get("task") or inferred_task).lower()
    plan["group_by"] = _sanitize_group_by(plan.get("group_by") or inferred_group_by)
    plan["metrics"] = _sanitize_metrics(plan.get("metrics") or [])
    plan["filters"] = _default_filters(plan.get("filters"))

    # ===============================================================
    # ✅ FORCE-PERIOD FIX — THE MOST CRITICAL BUGFIX
    # ===============================================================
    if plan["task"] == "compare":
        # Current period (mapped from natural language)
        curr_start = start_dt.date()
        curr_end = end_dt.date()

        # Calculate previous period by shifting back the same duration
        period_length = (end_dt - start_dt)
        prev_end_dt = start_dt - timedelta(days=1)
        prev_start_dt = prev_end_dt - period_length

        plan["periods"] = [
            {
                "label": f"{label}_current",
                "start": str(curr_start),
                "end": str(curr_end)
            },
            {
                "label": f"{label}_previous",
                "start": str(prev_start_dt.date()),
                "end": str(prev_end_dt.date())
            }
        ]
    else:
        # Trend / Diagnose → single period
        plan["periods"] = [{
            "label": label,
            "start": str(start_dt.date()),
            "end": str(end_dt.date())
        }]

    # DEBUG PRINT
    log.info("Plan: %s", json.dumps(plan, indent=2, default=str))
    return plan



# ============================================================
# PERIOD UTILITIES
# ============================================================

def _coerce_date_str(v: Any) -> str:
    if isinstance(v, date): return str(v)
    if isinstance(v, datetime): return str(v.date())
    if isinstance(v, str): return v
    raise ValueError(f"Invalid date: {v}")

def resolve_periods(periods_in: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    return [{
        "label": p.get("label", ""),
        "start": _coerce_date_str(p.get("start")),
        "end": _coerce_date_str(p.get("end"))
    } for p in periods_in]


# ============================================================
# SQL BUILDER
# ============================================================

def sql_for_master(group_by: str, metrics: List[str], filters: Dict[str, Any]) -> Tuple[str, List[Any]]:
    where = ["date BETWEEN %s AND %s"]
    params: List[Any] = []

    src = (filters.get("source") or "campaign").strip().lower()
    where.append("source = %s")
    params.append(src)

    dev_filter = filters.get("device")
    if dev_filter and src == "campaign":
        where.append("device = ANY(%s)")
        params.append(dev_filter)

    gcol = group_by if group_by in DIMENSIONS else "date"

    safe_metrics = [m for m in (metrics or []) if m in AVAILABLE_METRICS]
    if not safe_metrics:
        safe_metrics = [*TOPLINE_METRICS, "ctr_raw"]

    metric_exprs = []
    for m in safe_metrics:
        if m == "ctr_raw":
            metric_exprs.append("AVG(ctr_raw) AS ctr_raw")
        else:
            metric_exprs.append(f"SUM({m}) AS {m}")

    metric_clause = ", ".join(metric_exprs)

    sql = f"""
        SELECT {gcol} AS group_key,
               {metric_clause}
        FROM public.ads_master_view
        WHERE {' AND '.join(where)}
        GROUP BY {gcol}
        ORDER BY {gcol};
    """
    return sql, params


# ============================================================
# DATA FETCH
# ============================================================

def _fetch_rows(conn, sql: str, params: List[Any], selected_metrics: List[str]) -> List[Dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        raw = cur.fetchall()

    if not raw:
        return []

    # collapse >1000 rows
    if len(raw) > 1000:
        acc = defaultdict(lambda: defaultdict(float))
        for r in raw:
            key = r.get("group_key")
            for m in selected_metrics:
                v = r.get(m)
                if v is not None:
                    acc[key][m] += float(v)
        collapsed = []
        for k, v in acc.items():
            obj = {"group_key": k}
            for m in selected_metrics:
                obj[m] = round(v.get(m, 0), 6)
            collapsed.append(obj)
        return collapsed

    rows = []
    for r in raw:
        clean = {"group_key": r.get("group_key")}
        for m in selected_metrics:
            val = r.get(m)
            if isinstance(val, Decimal): val = float(val)
            if isinstance(val, (date, datetime)): val = str(val)
            clean[m] = val
        rows.append(clean)
    return rows


# ============================================================
# RETRIEVE WRAPPER
# ============================================================

def retrieve(plan: Dict[str, Any]) -> Tuple[List[Dict[str, str]], Dict[str, Any]]:
    conn = _pg_conn()
    periods = resolve_periods(plan["periods"])
    task = plan["task"]
    group_by = plan["group_by"]
    filters = plan.get("filters", {})
    metrics = _sanitize_metrics(plan.get("metrics") or [])

    sql, base_params = sql_for_master(group_by, metrics, filters)

    def get_rows(p):
        params = [p["start"], p["end"], *base_params]
        return _fetch_rows(conn, sql, params, metrics)

    blocks = {
        "task": task,
        "metrics": metrics,
        "group_by": group_by,
        "filters": filters,
        "warnings": []
    }

    if task == "compare":
        temp = []
        for idx, p in enumerate(periods):
            temp.append({
                "label": p["label"],
                "start_date": p["start"],
                "end_date": p["end"],
                "rows": get_rows(p)
            })
        if len(temp) == 1:
            temp = [temp[0], temp[0]]
        blocks["periods"] = temp[:2]

    elif task == "trend":
        p = periods[0]
        blocks["period"] = {
            "label": p["label"],
            "start_date": p["start"],
            "end_date": p["end"]
        }
        blocks["trend"] = get_rows(p)

    else:  # diagnose
        p = periods[0]
        blocks["period"] = {
            "label": p["label"],
            "start_date": p["start"],
            "end_date": p["end"]
        }
        blocks["rows"] = get_rows(p)

    return periods, blocks


# ============================================================
# PAYLOAD BUILDERS
# ============================================================

def _to_compare_payload(plan, blocks):
    def build_rows(raw):
        out = []
        for r in raw:
            out.append(MetricRow(
                dim=str(r.get("group_key", "")),
                clicks=float(r.get("clicks_topline") or 0),
                conversions=float(r.get("conversions_topline") or 0),
                cost=float(r.get("cost_topline") or 0),
                ctr=float(r.get("ctr_raw") or 0),
            ))
        return out

    pbs = []
    for p in blocks["periods"]:
        pbs.append(
            PeriodBlock(
                label=p["label"],
                start_date=p["start_date"],
                end_date=p["end_date"],
                rows=build_rows(p["rows"])
            )
        )

    return ComparePayload(
        group_by=plan["group_by"],
        metrics=plan["metrics"],
        periods=pbs,
        warnings=blocks.get("warnings", [])
    )

def _to_trend_payload(plan, blocks):
    p = blocks["period"]
    trend_rows = []
    for r in blocks.get("trend", []):
        trend_rows.append(TrendRow(
            dim=str(r.get("group_key")),
            ctr=float(r.get("ctr_raw") or 0),
            cost=float(r.get("cost_topline") or 0),
            clicks=float(r.get("clicks_topline") or 0),
        ))
    return TrendPayload(
        group_by=plan["group_by"],
        metrics=plan["metrics"],
        period=PeriodBlock(
            label=p["label"],
            start_date=p["start_date"],
            end_date=p["end_date"],
            rows=[]
        ),
        trend=trend_rows,
        warnings=blocks.get("warnings", [])
    )

def _to_diagnose_payload(plan, blocks):
    p = blocks["period"]
    rows = []
    wasted_total = 0
    wasted_count = 0

    for r in blocks.get("rows", []):
        cost = float(r.get("cost_topline") or 0)
        conv = float(r.get("conversions_topline") or 0)
        cpa = cost / conv if conv > 0 else None
        rows.append(DiagnoseRow(
            dim=str(r.get("group_key")),
            cost=cost,
            conversions=conv,
            cpa=cpa
        ))
        if cost > 0 and conv <= 0:
            wasted_total += cost
            wasted_count += 1

    top_wasted = sorted(
        [x for x in rows if x.cost > 0 and (x.conversions or 0) <= 0],
        key=lambda x: x.cost,
        reverse=True
    )[:20]

    return DiagnosePayload(
        group_by=plan["group_by"],
        period=PeriodBlock(
            label=p["label"],
            start_date=p["start_date"],
            end_date=p["end_date"],
            rows=[]
        ),
        rows=rows,
        wasted_count=wasted_count,
        wasted_total_cost=round(wasted_total, 2),
        top_wasted=top_wasted,
        warnings=blocks.get("warnings", [])
    )


# ============================================================
# REASONING + LLM
# ============================================================

SYSTEM_PROMPT = """You are a performance marketing analyst.
Rules:
- All monetary values are in INR.
- Use only FACTS JSON, no invented values.
- CAC = cost/conversions.
- ROAS = conversion_value/cost.
- Use *_topline fields for business metrics.
- Format money as ₹X,XXX.XX.
"""


def _reason_with_gemini(model, query: str, payload_obj: Any, sop_snips: List[str]) -> str:
    json_payload = dumps(payload_obj)
    sop_block = "\n".join(f"- {s}" for s in sop_snips) if sop_snips else ""

    prompt = f"""{SYSTEM_PROMPT}

Query: {query}

FACTS:
{json_payload}

SOP Context:
{sop_block}

Respond in Markdown:
1. Executive Summary
2. Detailed Metric Comparison
3. Key Drivers
4. Recommendations
5. Evidence Table
"""
    resp = model.generate_content(prompt, request_options={"timeout": 60})
    return (resp.text or "").strip()


def _select_sop_snippets(sop_text: str, query: str, k: int = 4) -> List[str]:
    paras = [p.strip() for p in sop_text.split("\n") if p.strip()]
    q_tokens = set(query.lower().split())
    return sorted(paras, key=lambda p: len(q_tokens & set(p.lower().split())), reverse=True)[:k]



# ============================================================
# REASON PIPELINE
# ============================================================

def reason(plan, periods, blocks, query):
    model = _init_llm()
    sop_text = _load_pdf_text(SOP_PATH)
    sop_snips = _select_sop_snippets(sop_text, query, k=4)

    if plan["task"] == "compare":
        payload = _to_compare_payload(plan, blocks)
    elif plan["task"] == "trend":
        payload = _to_trend_payload(plan, blocks)
    else:
        payload = _to_diagnose_payload(plan, blocks)

    return _reason_with_gemini(model, query, payload, sop_snips)


# ============================================================
# LANGGRAPH PIPELINE
# ============================================================

def node_plan(state):
    return {**state, "plan": plan_from_query(state["user_query"])}

def node_resolve_periods(state):
    return {**state, "periods": resolve_periods(state["plan"]["periods"])}

def node_retrieve(state):
    periods, blocks = retrieve(state["plan"])
    return {**state, "periods": periods, "blocks": blocks}

def node_reason(state):
    out = reason(state["plan"], state["periods"], state["blocks"], state["user_query"])
    return {**state, "output": out}

def build_graph():
    g = StateGraph(dict)
    g.add_node("plan", node_plan)
    g.add_node("resolve_periods", node_resolve_periods)
    g.add_node("retrieve", node_retrieve)
    g.add_node("reason", node_reason)
    g.set_entry_point("plan")
    g.add_edge("plan", "resolve_periods")
    g.add_edge("resolve_periods", "retrieve")
    g.add_edge("retrieve", "reason")
    g.add_edge("reason", END)
    return g.compile()

# ============================================================
# PUBLIC API
# ============================================================

def run_agent(payload_or_query):
    try:
        query = (
            payload_or_query.get("query")
            if isinstance(payload_or_query, dict)
            else str(payload_or_query)
        )
        app = build_graph()
        state = {"user_query": query}
        result = app.invoke(state)
        return result.get("output", "(no output)")
    except Exception as e:


        log.exception("run_agent() failed")
        return f"❌ Agent failed: {type(e).__name__}: {e}"


# ============================================================
# NOTE
# ============================================================
# This file is now a PURE BACKEND MODULE.
#
# No CLI and no Streamlit UI will live here.
# Why?
# - Streamlit executes scripts as __main__, breaking relative imports.
# - LangGraph also needs clean module loading.
# - FastAPI imports run_agent from here.
#
# A separate CLI wrapper and Streamlit app must be created:
#
# CLI:      service/graph_cli.py
# Streamlit: service/graph_app.py
#
# Both will import:
#     from service.graph import run_agent
#
# This keeps the system clean, modular, and production-safe.
# ============================================================
