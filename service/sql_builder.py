# service/sql_builder.py

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional


# ---------------------------------------------------------
# Intent dataclass (optional; you can also pass plain dict)
# ---------------------------------------------------------

@dataclass
class QueryIntent:
    task: str                     # "account_overview" | "entity_performance" | "auction_insights"
    base: Optional[str] = None    # "campaign" | "product" | "channel_type" | "ad_network_type" | "asset_group" | "ad_creative"
    client_name: str = ""
    start_date: str = ""
    end_date: str = ""
    group_by: List[str] = field(default_factory=list)
    mode: str = "summary"         # "summary" | "top" | "bottom"
    sort_by: str = "spend"        # "spend" | "revenue" | "roas" | "conversions" | "ctr" | "cvr" | "cpa"
    limit: Optional[int] = None
    min_spend: Optional[float] = None  # used as HAVING SUM(cost) >= min_spend


# ---------------------------------------------------------
# Config for each base
# ---------------------------------------------------------

BASE_CONFIG: Dict[str, Dict[str, Any]] = {
    # 1) Campaign-level metrics (date × campaign × device)
    "campaign": {
        "table": "google_ads_campaign_performance",
        "default_group_by": ["campaign_name"],
        "allowed_group_by": [
            "campaign_name",
            "date",
            "device",
            "currency_code",
        ],
    },
    # 2) Product-level metrics
    "product": {
        "table": "google_ads_product_performance",
        "default_group_by": ["product_title"],
        "allowed_group_by": [
            "product_title",
            "product_type",
            "campaign_name",
            "date",
        ],
    },
    # 3) Channel-level placement (Search / PMax / Demand Gen / etc.)
    "channel_type": {
        "table": "google_ads_network_placement_performance",
        "default_group_by": ["channel_type"],
        "allowed_group_by": [
            "channel_type",
            "channel_sub_type",
            "campaign_name",
            "ad_network_type",
            "date",
        ],
    },
    # 4) Ad-network level (SEARCH / YOUTUBE / MIXED / etc.)
    "ad_network_type": {
        "table": "google_ads_network_placement_performance",
        "default_group_by": ["ad_network_type"],
        "allowed_group_by": [
            "ad_network_type",
            "channel_type",
            "campaign_name",
            "date",
        ],
    },
    # 5) Asset-group performance (PMax)
    "asset_group": {
        "table": "google_ads_asset_group_performance",
        "default_group_by": ["campaign_name", "asset_group_name"],
        "allowed_group_by": [
            "campaign_name",
            "asset_group_name",
            "date",
        ],
    },
    # 6) Ad-creative performance
    "ad_creative": {
        "table": "google_ads_ad_creative_performance",
        "default_group_by": ["campaign_name", "ad_name"],
        "allowed_group_by": [
            "campaign_name",
            "ad_name",
            "ad_type",
            "ad_status",
            "date",
        ],
    },
}


# ---------------------------------------------------------
# Public API
# ---------------------------------------------------------

def build_sql_for_task(intent_dict: Dict[str, Any]) -> str:
    """
    Main entrypoint used by the planner.

    Parameters
    ----------
    intent_dict : dict
        Expected keys:
          - task: "account_overview" | "entity_performance" | "auction_insights"
          - base: (for entity_performance) see BASE_CONFIG keys
          - client_name, start_date, end_date
          - group_by: optional list of dimension names
          - mode: "summary" | "top" | "bottom"
          - sort_by: "spend" | "revenue" | "roas" | "conversions" | "ctr" | "cvr" | "cpa"
          - limit: optional int
          - min_spend: optional float

    Returns
    -------
    str
        A parameterized SQL string using %(client_name)s, %(start_date)s, %(end_date)s, etc.
    """
    intent = QueryIntent(**intent_dict)

    if intent.task == "account_overview":
        return _build_account_overview_sql()

    if intent.task == "entity_performance":
        if not intent.base:
            raise ValueError("entity_performance task requires 'base' (e.g. 'campaign', 'product').")
        return _build_entity_performance_sql(intent)

    if intent.task == "auction_insights":
        return _build_auction_insights_sql()

    raise ValueError(f"Unknown task: {intent.task}")


# ---------------------------------------------------------
# 1) Account-level overview (single row)
# ---------------------------------------------------------

def _build_account_overview_sql() -> str:
    """
    Full account rollup over a date range for a given client_name.
    Mirrors the query you already validated:

    SELECT 
        SUM(impressions) AS impressions,
        SUM(clicks) AS clicks,
        SUM(cost) AS spend,
        SUM(conversions) AS conversions,
        SUM(conversion_value) AS revenue,
        ROUND((SUM(conversion_value)::numeric / NULLIF(SUM(cost)::numeric, 0)), 2) AS roas,
        ROUND((SUM(clicks)::numeric / NULLIF(SUM(impressions)::numeric, 0)), 4) AS ctr,
        ROUND((SUM(conversions)::numeric / NULLIF(SUM(clicks)::numeric, 0)), 4) AS cvr,
        ROUND((SUM(cost)::numeric / NULLIF(SUM(conversions)::numeric, 0)), 2) AS cpa
    ...
    """
    return """
SELECT 
    SUM(impressions) AS impressions,
    SUM(clicks) AS clicks,
    SUM(cost) AS spend,
    SUM(conversions) AS conversions,
    SUM(conversion_value) AS revenue,
    ROUND((SUM(conversion_value)::numeric / NULLIF(SUM(cost)::numeric, 0)), 2) AS roas,
    ROUND((SUM(clicks)::numeric / NULLIF(SUM(impressions)::numeric, 0)), 4) AS ctr,
    ROUND((SUM(conversions)::numeric / NULLIF(SUM(clicks)::numeric, 0)), 4) AS cvr,
    ROUND((SUM(cost)::numeric / NULLIF(SUM(conversions)::numeric, 0)), 2) AS cpa
FROM google_ads_campaign_performance
WHERE client_name = %(client_name)s
  AND date BETWEEN %(start_date)s AND %(end_date)s
;
""".strip()


# ---------------------------------------------------------
# 2) Generic "entity performance" (campaigns, products, channels, ads, ...)
# ---------------------------------------------------------

def _build_entity_performance_sql(intent: QueryIntent) -> str:
    base_key = intent.base
    if base_key not in BASE_CONFIG:
        raise ValueError(f"Unsupported base '{base_key}'. Allowed: {list(BASE_CONFIG.keys())}")

    cfg = BASE_CONFIG[base_key]
    table = cfg["table"]
    allowed_group_by = set(cfg["allowed_group_by"])
    default_group_by = cfg["default_group_by"]

    # Use intent.group_by if valid; else default
    if intent.group_by:
        group_by_cols = [c for c in intent.group_by if c in allowed_group_by]
        if not group_by_cols:
            group_by_cols = default_group_by  # fallback
    else:
        group_by_cols = default_group_by

    # SELECT group-by columns
    select_parts: List[str] = []
    if group_by_cols:
        for col in group_by_cols:
            select_parts.append(f"{col}")

    # Common metrics
    metric_parts = [
        "SUM(impressions) AS impressions",
        "SUM(clicks) AS clicks",
        "SUM(cost) AS spend",
        "SUM(conversions) AS conversions",
        "SUM(conversion_value) AS revenue",
        "ROUND((SUM(conversion_value)::numeric / NULLIF(SUM(cost)::numeric, 0)), 2) AS roas",
        "ROUND((SUM(clicks)::numeric / NULLIF(SUM(impressions)::numeric, 0)), 4) AS ctr",
        "ROUND((SUM(conversions)::numeric / NULLIF(SUM(clicks)::numeric, 0)), 4) AS cvr",
        "ROUND((SUM(cost)::numeric / NULLIF(SUM(conversions)::numeric, 0)), 2) AS cpa",
    ]
    select_parts.extend(metric_parts)

    # Base query
    sql = f"""
SELECT
    {",\n    ".join(select_parts)}
FROM {table}
WHERE client_name = %(client_name)s
  AND date BETWEEN %(start_date)s AND %(end_date)s
""".rstrip()

    # GROUP BY
    if group_by_cols:
        sql += "\nGROUP BY " + ", ".join(group_by_cols)

    # HAVING (min_spend)
    if intent.min_spend is not None and group_by_cols:
        sql += "\nHAVING SUM(cost) >= %(min_spend)s"

    # ORDER BY
    sort_map = {
        "spend": "spend",
        "revenue": "revenue",
        "roas": "roas",
        "conversions": "conversions",
        "ctr": "ctr",
        "cvr": "cvr",
        "cpa": "cpa",
    }
    sort_col = sort_map.get(intent.sort_by, "spend")

    if intent.mode in ("top", "bottom"):
        direction = "DESC" if intent.mode == "top" else "ASC"
        sql += f"\nORDER BY {sort_col} {direction}"

    # LIMIT
    if intent.limit is not None and intent.limit > 0:
        sql += "\nLIMIT %(limit)s"

    sql += "\n;"

    return sql.strip()


# ---------------------------------------------------------
# 3) Auction insights (campaign × impression_share, lost_is_budget, lost_is_rank)
# ---------------------------------------------------------

def _build_auction_insights_sql() -> str:
    """
    Aggregate auction insights at campaign level over a date range.

    We use AVG for impression_share / lost_is_budget / lost_is_rank.
    """
    return """
SELECT
    campaign_name,
    ROUND(AVG(impression_share)::numeric, 4) AS impression_share,
    ROUND(AVG(lost_is_budget)::numeric, 4)   AS lost_is_budget,
    ROUND(AVG(lost_is_rank)::numeric, 4)     AS lost_is_rank,
    ROUND(AVG(top_is)::numeric, 4)           AS top_is,
    ROUND(AVG(abs_top_is)::numeric, 4)       AS abs_top_is
FROM google_ads_auction_insights
WHERE client_name = %(client_name)s
  AND date BETWEEN %(start_date)s AND %(end_date)s
GROUP BY campaign_name
ORDER BY impression_share DESC
;
""".strip()
