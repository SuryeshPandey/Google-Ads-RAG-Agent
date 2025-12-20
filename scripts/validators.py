from datetime import datetime, timedelta, date
from typing import Dict, List, Tuple, Any
from decimal import Decimal
import logging

log = logging.getLogger(__name__)

# ---- 1. Metric validation ----
def validate_metrics(task: str, metrics: List[str]) -> bool:
    valid = {
        "compare": {"impressions","clicks","ctr","avg_cpc","cost","conversions",
                    "conversion_value","all_conversions","all_conversion_value"},
        "trend": {"impressions","clicks","ctr","avg_cpc","cost","conversions",
                  "conversion_value","all_conversions","all_conversion_value"},
        "diagnose": {"impressions","clicks","ctr","avg_cpc","cost","conversions",
                     "conversion_value","all_conversions","all_conversion_value"},
    }[task]
    bad = [m for m in metrics if m not in valid]
    if bad:
        raise ValueError(f"Invalid metrics for task '{task}': {bad}")
    return True


# ---- 2. Group-by validation ----
def validate_group_by(task: str, group_by: str) -> bool:
    allowed = {
        "compare": {"device","campaign","date"},
        "trend": {"date"},
        "diagnose": {"campaign"},
    }[task]
    if group_by not in allowed:
        raise ValueError(f"Invalid group_by '{group_by}' for task '{task}'")
    return True


# ---- 3. Periods enforcement ----
def ensure_periods(task: str, periods: List[Dict]) -> bool:
    if not periods:
        raise ValueError("No periods provided")
    if task == "compare" and len(periods) != 2:
        raise ValueError("Compare task must have exactly two periods")
    if task in ("trend","diagnose") and len(periods) < 1:
        raise ValueError(f"{task} task requires at least one period")
    return True


# ---- 4. Relative period resolver ----
def resolve_relative_period(label: str, today: datetime) -> Tuple[date, date]:
    """Convert relative labels (last_week, this_week, etc.) into concrete start/end dates."""
    today_date = today.date()
    weekday = today_date.weekday()  # Monday=0

    if label == "this_week":
        start = today_date - timedelta(days=weekday)
        end = start + timedelta(days=6)
    elif label == "last_week":
        end = today_date - timedelta(days=weekday + 1)
        start = end - timedelta(days=6)
    elif label == "last_14_days":
        end = today_date
        start = end - timedelta(days=13)
    elif label == "last_30_days":
        end = today_date
        start = end - timedelta(days=29)
    else:
        raise ValueError(f"Unknown period label: {label}")

    if start > end:
        start, end = end, start
    return start, end


# ---- 5. Filter normalization ----
def normalize_filters(filters: Dict) -> Dict:
    out = {}
    for k, v in (filters or {}).items():
        if not v:
            continue
        if k == "device":
            out[k] = [s.upper() for s in v]
        else:
            out[k] = v
    return out


# ---- 6. Post-aggregation sanity ----
def post_aggregation_sanity(rows: List[Dict]) -> List[Dict]:
    """Coerce Decimals to float, date/datetime to ISO strings."""
    cleaned = []
    for r in rows:
        new = {}
        for k, v in r.items():
            if isinstance(v, Decimal):
                new[k] = float(v)
            elif isinstance(v, (datetime, date)):
                new[k] = v.isoformat()
            else:
                new[k] = v
        cleaned.append(new)
    return cleaned


# ---- 7. Validation utilities for RAG pipeline ----
def _safe_get(obj: Any, key: str, default: Any = 0) -> Any:
    """Safely retrieve key from dict or Pydantic model."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def check_date_coverage(period_range: Tuple[date, date], present_dates: List[date]) -> List[str]:
    """Warn if there are missing dates in a continuous expected range."""
    if not present_dates:
        return ["No data returned for given date range."]
    expected_days = (period_range[1] - period_range[0]).days + 1
    unique_days = len(set(present_dates))
    if unique_days < expected_days:
        return [f"Data missing for {expected_days - unique_days} day(s) out of expected {expected_days}."]
    return []


def check_nonnegativity(rows: List[Any], fields: List[str]) -> List[str]:
    """Warn if any numeric field is negative."""
    warns = []
    for r in rows:
        for f in fields:
            v = _safe_get(r, f, None)
            if v is not None and isinstance(v, (int, float)) and v < 0:
                warns.append(f"Negative value detected for {f} in {r}.")
    return warns


def check_internal_consistency(rows: List[Any]) -> List[str]:
    """Detect impossible metric combinations."""
    warns = []
    for r in rows:
        clicks = _safe_get(r, "clicks", 0)
        impressions = _safe_get(r, "impressions", 0)
        ctr = _safe_get(r, "ctr", 0)
        if impressions > 0 and abs(ctr - (clicks / impressions)) > 0.1:
            warns.append(f"Inconsistent CTR for row: {r}")
    return warns


def merge_warnings(*warn_lists: List[List[str]]) -> List[str]:
    """Merge and deduplicate warnings."""
    flat = [w for sub in warn_lists for w in sub if w]
    return sorted(set(flat))
