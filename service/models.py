# service/models.py
from __future__ import annotations
from typing import List, Literal, Optional, Union
from pydantic import BaseModel, field_validator
from datetime import date, datetime, timedelta

# -------- Simple freeform payload --------
class QueryPayload(BaseModel):
    query: str

# -------- Structured analytics payload --------
class PeriodWindow(BaseModel):
    start: str  # YYYY-MM-DD
    end: str    # YYYY-MM-DD

    @field_validator("start", "end")
    @classmethod
    def validate_iso(cls, v: str) -> str:
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except ValueError:
            raise ValueError("Must be YYYY-MM-DD")
        return v

class PeriodSpec(BaseModel):
    current: PeriodWindow
    previous: Optional[PeriodWindow] = None

class TrendSpec(BaseModel):
    compare: Optional[Literal["week_over_week","day_over_day","month_over_month"]] = None
    by: Optional[List[str]] = None  # e.g. ["device","campaign"]

class TrendPayload(BaseModel):
    task: Literal["trend"] = "trend"
    metric: Union[str, List[str]] = "clicks"
    dimensions: Optional[List[str]] = ["device"]
    period: Optional[PeriodSpec] = None
    trend: Optional[TrendSpec] = None
    filters: Optional[dict] = None

# Union accepted by /analyze (we’ll pick one at runtime)
AnalyzePayload = Union[QueryPayload, TrendPayload]

# -------- Defaults --------
def _yesterday() -> date:
    # Keep it simple; backend uses system time. You can timezone-align later.
    return date.today() - timedelta(days=1)

def default_period_last_7_vs_prev_7() -> PeriodSpec:
    y = _yesterday()
    curr_end = y
    curr_start = y - timedelta(days=6)
    prev_end = curr_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=6)
    return PeriodSpec(
        current=PeriodWindow(start=str(curr_start), end=str(curr_end)),
        previous=PeriodWindow(start=str(prev_start), end=str(prev_end)),
    )

def apply_safe_defaults(p: TrendPayload) -> TrendPayload:
    if p.period is None:
        p.period = default_period_last_7_vs_prev_7()
    if p.trend is None:
        p.trend = TrendSpec(compare="week_over_week", by=(p.dimensions or ["device"]))
    if p.dimensions is None:
        p.dimensions = ["device"]
    if isinstance(p.metric, list) and not p.metric:
        p.metric = "clicks"
    return p
