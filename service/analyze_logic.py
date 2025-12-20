# ============================================================
# service/analyze_logic.py
# Unified Ads analytics pipeline using ads_master_view (topline schema)
# ============================================================

import logging
from service.db import get_conn
from service.utils.nlp_time import extract_time_range
from service.graph import run_agent

log = logging.getLogger(__name__)

# ---- Helpers ------------------------------------------------

# Keywords -> columns you actually have in ads_master_view
_BASE_METRIC_MAP = {
    "impression": "impressions_topline",
    "click": "clicks_topline",
    "cost": "cost_topline",
    "ctr": "ctr_raw",  # raw-only; exists in the view as *_raw
    "conversion": "conversions_topline",
    "value": "conversion_value_topline",
    # legacy names that might appear in code or prompts:
    "roas_topline": "roas_std_topline",
    "cac_topline": "cac_std_topline",
    # explicit new names:
    "roas": "roas_std_topline",
    "cac": "cac_std_topline",
    "all conversion": "all_conversions_topline",
    "all conversions": "all_conversions_topline",
    "all value": "all_conversion_value_topline",
    "all value(s)": "all_conversion_value_topline",
}

# If user mentions ROAS/CAC and also "all" anywhere, include the All-Conv variants too.
def _expand_metrics_from_query(q: str) -> list[str]:
    ql = q.lower()

    # Start with defaults if nothing specific is asked
    metrics = []

    # Pull explicit mentions from the map
    for kw, col in _BASE_METRIC_MAP.items():
        if kw in ql:
            metrics.append(col)

    # If nothing matched, use a sensible default set
    if not metrics:
        metrics = [
            "clicks_topline",
            "cost_topline",
            "conversions_topline",
            "conversion_value_topline",
            "roas_std_topline",
            "cac_std_topline",
        ]

    # If user suggests "all" (or we already pulled an all_* column), add the All-Conv ROAS/CAC
    wants_all = (" all " in f" {ql} ") or any(
        m.startswith("all_") for m in metrics
    )
    if wants_all:
        if "all_conversions_topline" not in metrics:
            metrics.append("all_conversions_topline")
        if "all_conversion_value_topline" not in metrics:
            metrics.append("all_conversion_value_topline")
        # Include the All-Conv efficiency metrics
        if "roas_all_topline" not in metrics:
            metrics.append("roas_all_topline")
        if "cac_all_topline" not in metrics:
            metrics.append("cac_all_topline")

    # Always dedupe while preserving order
    seen = set()
    deduped = []
    for m in metrics:
        if m and m not in seen:
            deduped.append(m)
            seen.add(m)

    return deduped


def _detect_source_filter(q: str) -> str | None:
    ql = q.lower()
    if "campaign" in ql: return "campaign"
    if "product" in ql: return "product"
    if "keyword" in ql: return "keyword"
    if "audience" in ql: return "audience"
    if "auction" in ql: return "auction"
    return None


async def run_full_pipeline(query: str) -> dict:
    """
    Unified Ads RAG pipeline — uses ads_master_view with *_topline columns.
    Dynamically selects metrics & source type (campaign, product, keyword, etc.)
    and runs reasoning via Gemini.
    """
    try:
        log.info("🚀 Running Ads RAG pipeline for: %s", query)

        # 1) Parse time range
        start_date, end_date, period_label = extract_time_range(query)

        # 2) Build metrics list from query (handles legacy -> new alias mapping)
        metrics = _expand_metrics_from_query(query)

        # 3) Optional source filter
        source_filter = _detect_source_filter(query)

        # 4) Build SQL (parametrized — no string injection garbage)
        select_cols = ", ".join(
            ["source", "date", "entity_id", "entity_name", "device"] + metrics
        )

        sql = f"""
            SELECT {select_cols}
            FROM public.ads_master_view
            WHERE date BETWEEN %s AND %s
            {"AND source = %s" if source_filter else ""}
            ORDER BY date ASC;
        """

        params = [start_date, end_date]
        if source_filter:
            params.append(source_filter)

        # 5) Execute
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            colnames = [desc[0] for desc in cur.description]
        conn.close()

        if not rows:
            msg = (
                f"No data found in ads_master_view for {period_label} "
                f"({start_date.date()} → {end_date.date()})"
            )
            log.warning(msg)
            return {"ok": False, "error": msg}

        # 6) Facts block
        facts = {
            "row_count": len(rows),
            "columns": colnames,
            "period": period_label,
            "source": source_filter or "all",
        }

        # 7) Send to reasoning agent
        payload = {
            "query": query,
            "period": {
                "start": str(start_date.date()),
                "end": str(end_date.date()),
                "label": period_label,
            },
            "metrics": metrics,
            "facts": facts,
            "rows": rows,
        }

        log.info("📊 Query returned %d rows across columns: %s", len(rows), metrics)

        answer_markdown = run_agent(payload)

        return {
            "ok": True,
            "mode": "freeform",
            "query": query,
            "period": payload["period"],
            "source": source_filter or "all",
            "metrics": metrics,
            "facts": facts,
            "answer_markdown": answer_markdown,
        }

    except Exception as e:
        log.exception("❌ Ads unified pipeline failed")
        return {"ok": False, "error": str(e)}
