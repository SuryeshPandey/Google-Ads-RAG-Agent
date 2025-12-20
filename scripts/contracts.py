from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import date


# ============================================================
# 1️⃣ Metric Row (Aggregated Row)
# ============================================================
class MetricRow(BaseModel):
    """
    Aggregated row from SQL query (after GROUP BY).
    Fields reflect the dimension + aggregated metrics.
    """
    dim: str
    clicks: float
    conversions: float
    cost: float
    ctr: float


# ============================================================
# 2️⃣ Period Block (One Time Window)
# ============================================================
class PeriodBlock(BaseModel):
    """
    Represents a single time window of data.
    Rows MUST be MetricRow list.
    """
    label: str
    start_date: date
    end_date: date
    rows: List[MetricRow]


# ============================================================
# 3️⃣ Trend Row
# ============================================================
class TrendRow(BaseModel):
    """
    TrendRow uses dim for group_key because group_key is NOT always a date.
    """
    dim: str
    ctr: float
    cost: float
    clicks: float


# ============================================================
# 4️⃣ Compare Payload
# ============================================================
class ComparePayload(BaseModel):
    task: str = "compare"
    group_by: str
    metrics: List[str]
    periods: List[PeriodBlock] = Field(..., min_length=2, max_length=2)
    warnings: List[str] = []


# ============================================================
# 5️⃣ Trend Payload
# ============================================================
class TrendPayload(BaseModel):
    task: str = "trend"
    group_by: str
    metrics: List[str]
    period: PeriodBlock
    trend: List[TrendRow]
    warnings: List[str] = []


# ============================================================
# 6️⃣ Diagnose structures
# ============================================================
class DiagnoseRow(BaseModel):
    dim: str
    cost: float
    conversions: float
    cpa: Optional[float] = None


class DiagnosePayload(BaseModel):
    task: str = "diagnose"
    group_by: str
    period: PeriodBlock
    rows: List[DiagnoseRow]
    wasted_count: Optional[int] = None
    wasted_total_cost: Optional[float] = None
    top_wasted: Optional[List[DiagnoseRow]] = None
    warnings: List[str] = []
