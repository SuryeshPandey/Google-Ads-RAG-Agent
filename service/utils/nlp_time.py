# service/utils/nlp_time.py

from datetime import datetime, timedelta
import re
from service.db import fetchall


# -----------------------------------------------------------
# Helper: get max(date) available in DB across all tables
# -----------------------------------------------------------
def get_global_max_date():
    sql = """
        SELECT MAX(last_date) AS max_date
        FROM (
            SELECT MAX(date) AS last_date FROM google_ads_campaign_performance
            UNION ALL
            SELECT MAX(date) FROM google_ads_product_performance
            UNION ALL
            SELECT MAX(date) FROM google_ads_keyword_performance
            UNION ALL
            SELECT MAX(date) FROM google_ads_search_term_performance
            UNION ALL
            SELECT MAX(date) FROM google_ads_network_placement_performance
            UNION ALL
            SELECT MAX(date) FROM google_ads_ad_creative_performance
            UNION ALL
            SELECT MAX(date) FROM google_ads_asset_group_performance
            UNION ALL
            SELECT MAX(date) FROM google_ads_auction_insights
        ) t;
    """
    rows = fetchall(sql)
    return rows[0]["max_date"]


# -----------------------------------------------------------
# Clamp a requested (start,end) range to actual DB date limits
# -----------------------------------------------------------
def clamp_to_db(start, end):
    max_db_date = get_global_max_date()

    # If user tries to get future dates, we clamp to max_db_date
    if end > max_db_date:
        end = max_db_date

    # If start goes beyond max_db_date, shift back
    if start > max_db_date:
        start = max_db_date - timedelta(days=30)

    return start, end, max_db_date


# -----------------------------------------------------------
# Natural-language time extraction
# Always DB-aware after final step
# -----------------------------------------------------------
def extract_time_range(query: str):
    """
    Parse natural-language time expressions.
    Always returns: (start_datetime, end_datetime, max_db_date, label)
    """

    q = query.lower().strip()
    today = datetime.today()

    # -----------------------
    # Explicit single-day refs
    # -----------------------
    if "yesterday" in q:
        start = end = today - timedelta(days=1)
        start, end, max_db = clamp_to_db(start, end)
        return start, end, max_db, "yesterday"

    if "today" in q:
        start = end = today
        start, end, max_db = clamp_to_db(start, end)
        return start, end, max_db, "today"

    # -----------------------
    # Weekly references
    # -----------------------
    if "this week" in q:
        start = today - timedelta(days=today.weekday())
        end = today
        start, end, max_db = clamp_to_db(start, end)
        return start, end, max_db, "this_week"

    if "last week" in q:
        start = today - timedelta(days=today.weekday() + 7)
        end = start + timedelta(days=6)
        start, end, max_db = clamp_to_db(start, end)
        return start, end, max_db, "last_week"

    # -----------------------
    # Monthly references
    # -----------------------
    if "last month" in q:
        first_this_month = today.replace(day=1)
        end = first_this_month - timedelta(days=1)
        start = end.replace(day=1)
        start, end, max_db = clamp_to_db(start, end)
        return start, end, max_db, "last_month"

    if "this month" in q:
        start = today.replace(day=1)
        end = today
        start, end, max_db = clamp_to_db(start, end)
        return start, end, max_db, "this_month"

    # -----------------------
    # Last N days
    # -----------------------
    match = re.search(r"last\s+(\d+)\s+days", q)
    if match:
        n = int(match.group(1))
        end = today
        start = today - timedelta(days=n)
        start, end, max_db = clamp_to_db(start, end)
        return start, end, max_db, f"last_{n}_days"

    # -----------------------
    # Explicit date range
    # -----------------------
    match = re.search(
        r"from\s+(\d{4}-\d{2}-\d{2})\s+(?:to|until)\s+(\d{4}-\d{2}-\d{2})",
        q
    )
    if match:
        start = datetime.strptime(match.group(1), "%Y-%m-%d")
        end = datetime.strptime(match.group(2), "%Y-%m-%d")
        start, end, max_db = clamp_to_db(start, end)
        return start, end, max_db, f"custom_{start.date()}_{end.date()}"

    # -----------------------
    # Fallback → auto 30 days
    # -----------------------
    end = today
    start = today - timedelta(days=30)
    start, end, max_db = clamp_to_db(start, end)
    return start, end, max_db, "auto_30_days"
