from typing import List, Tuple
from datetime import date, timedelta

def daterange(a: date, b: date):
    """Inclusive range generator."""
    while a <= b:
        yield a
        a += timedelta(days=1)

def check_date_coverage(requested: Tuple[date, date], present_dates: List[date]) -> List[str]:
    want = set(daterange(requested[0], requested[1]))
    have = set(present_dates)
    miss = sorted(want - have)
    if miss:
        return [f"Missing dates in dataset: {', '.join(map(str, miss))}"]
    return []

def check_nonnegativity(rows, numeric_fields) -> List[str]:
    warns = []
    for r in rows:
        for k in numeric_fields:
            v = getattr(r, k, None)
            if v is not None and v < 0:
                warns.append(f"Negative value for {k} in {getattr(r, 'group_key', '(row)')}: {v}")
    return warns

def check_internal_consistency(rows) -> List[str]:
    warns = []
    for r in rows:
        if getattr(r, "clicks", 0) == 0 and getattr(r, "avg_ctr", 0) > 0:
            warns.append(f"CTR>0 with zero clicks in {r.group_key} (ctr={r.avg_ctr}).")
    return warns

def merge_warnings(*warn_lists: List[str]) -> List[str]:
    """Flatten and deduplicate warning lists."""
    flat = [w for sub in warn_lists for w in sub if w]
    return sorted(set(flat))
