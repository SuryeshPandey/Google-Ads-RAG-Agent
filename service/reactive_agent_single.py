# ============================================================
#  SINGLE TABLE ANALYSIS ENGINE (fallback for non-weekly queries)
#  v3 – no circular import; client injected by caller
# ============================================================

import logging
from typing import Any, Dict, List

import google.generativeai as genai

from service.db import fetchall
from service.config import GEMINI_API_KEY
from scripts.json_utils import dumps as safe_dumps

log = logging.getLogger(__name__)


# -------------------------------------------------------------------
# Basic table config for simple single-table analysis
# -------------------------------------------------------------------
TABLE_CONFIG: Dict[str, Dict[str, Any]] = {
    "campaign": {
        "table": "google_ads_campaign_performance",
        "dimensions": {
            "campaign": "campaign_name",
            "device": "device",
            "date": "date",
        },
        "metrics": [
            "impressions", "clicks", "cost",
            "conversions", "conversion_value",
            "ctr", "avg_cpc",
        ],
    },
    "keyword": {
        "table": "google_ads_keyword_performance",
        "dimensions": {
            "campaign": "campaign_name",
            "keyword": "keyword_text",
            "date": "date",
        },
        "metrics": [
            "impressions", "clicks", "cost",
            "conversions", "conversion_value",
            "ctr",
        ],
    },
    "product": {
        "table": "google_ads_product_performance",
        "dimensions": {
            "campaign": "campaign_name",
            "product": "product_title",
            "date": "date",
        },
        "metrics": [
            "impressions", "clicks", "cost",
            "conversions", "conversion_value",
            "ctr",
        ],
    },
    "search_term": {
        "table": "google_ads_search_term_performance",
        "dimensions": {
            "campaign": "campaign_name",
            "search_term": "search_term",
            "date": "date",
        },
        "metrics": [
            "impressions", "clicks", "cost",
            "conversions", "conversion_value",
            "ctr",
        ],
    },
}


# -------------------------------------------------------------------
# Model init
# -------------------------------------------------------------------
def _init_model():
    genai.configure(api_key=GEMINI_API_KEY)
    return genai.GenerativeModel("gemini-2.5-pro")


# -------------------------------------------------------------------
# Detect table type from query
# -------------------------------------------------------------------
def _detect_table(query: str) -> str:
    q = query.lower()
    if "search term" in q or "queries" in q or "query report" in q:
        return "search_term"
    if "product" in q or "sku" in q or "shopping" in q:
        return "product"
    if "keyword" in q:
        return "keyword"
    return "campaign"


# -------------------------------------------------------------------
# Detect grouping grain (very simple)
# -------------------------------------------------------------------
def _detect_group_cols(query: str, dims: Dict[str, str]) -> List[str]:
    q = query.lower()

    if "device" in q and "device" in dims:
        return [dims.get("campaign", ""), dims.get("device", "")]
    if "campaign" in q and "campaign" in dims:
        return [dims.get("campaign", "")]
    if ("daily" in q or "trend" in q or "day by day" in q) and "date" in dims:
        return [dims.get("date", "")]
    # default: campaign-level
    return [dims.get("campaign", "")] if "campaign" in dims else [v for v in dims.values()][0:1]


# -------------------------------------------------------------------
# Build SQL
# -------------------------------------------------------------------
def _build_sql(table: str, dims: List[str], metrics: List[str], client: str, start, end) -> str:
    group_clause = ", ".join(dims)

    metric_exprs: List[str] = []
    for m in metrics:
        agg = "SUM"
        if m in ("ctr", "avg_cpc"):
            agg = "AVG"
        metric_exprs.append(f"{agg}({m}) AS {m}")

    sql = f"""
        SELECT {group_clause},
               {", ".join(metric_exprs)}
        FROM {table}
        WHERE client_name = %s
          AND date BETWEEN %s AND %s
        GROUP BY {group_clause}
        ORDER BY SUM(cost) DESC
        LIMIT 200;
    """
    return sql


# -------------------------------------------------------------------
# Run aggregation
# -------------------------------------------------------------------
def _aggregate_single(table_key: str, client: str, start, end) -> List[Dict[str, Any]]:
    cfg = TABLE_CONFIG[table_key]
    table = cfg["table"]
    dims = cfg["dimensions"]

    group_cols = _detect_group_cols("default", dims)
    group_cols = [c for c in group_cols if c]

    sql = _build_sql(table, group_cols, cfg["metrics"], client, start, end)
    log.info("Single-table SQL[%s]: %s | params=%s", table_key, sql.strip(),
             (client, start.date(), end.date()))

    rows = fetchall(sql, (client, start.date(), end.date()))

    processed: List[Dict[str, Any]] = []
    for r in rows:
        obj = dict(r)
        cost = float(obj.get("cost") or 0.0)
        conversions = float(obj.get("conversions") or 0.0)
        conv_value = float(obj.get("conversion_value") or 0.0)

        if cost > 0:
            obj["roas"] = conv_value / cost if conv_value else None
            obj["cac"] = cost / conversions if conversions > 0 else None
        else:
            obj["roas"] = None
            obj["cac"] = None

        processed.append(obj)

    return processed


# -------------------------------------------------------------------
# Gemini summary
# -------------------------------------------------------------------
def _summarize(query: str, table_key: str, rows: List[Dict[str, Any]]) -> str:
    model = _init_model()

    facts = {
        "table": table_key,
        "rows": rows,
        "row_count": len(rows),
    }

    payload = safe_dumps(facts)

    prompt = f"""
You are a senior Google Ads analyst.

Use ONLY the FACTS JSON below.  
Do not invent or assume anything outside this data.

FACTS_JSON:
{payload}

User query:
{query}

Write a short performance analysis:
- 3–5 key insights
- highlight top segments
- highlight efficiency vs waste
- add 3 concrete optimization recommendations
"""

    resp = model.generate_content(prompt, request_options={"timeout": 60})
    return (resp.text or "").strip()


# -------------------------------------------------------------------
# PUBLIC ENTRYPOINT
# -------------------------------------------------------------------
def run_single_table_analysis(query: str, client: str, start, end) -> Dict[str, Any]:
    """
    Run a simple, single-table aggregation for non-weekly queries.
    Caller is responsible for resolving client and date window.
    """
    table_key = _detect_table(query)
    log.info("Single-table analysis on table=%s for client=%s", table_key, client)

    rows = _aggregate_single(table_key, client, start, end)
    summary = _summarize(query, table_key, rows)

    return {
        "ok": True,
        "table": table_key,
        "client": client,
        "rows": rows,
        "markdown": summary,
    }
