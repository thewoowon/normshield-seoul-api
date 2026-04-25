from pydantic import BaseModel
from typing import Optional


class HotspotSummary(BaseModel):
    grid_id: str
    center_lat: float
    center_lng: float
    district: str
    dong: str
    behavior_type: str
    score: float
    label: str
    trend: str
    event_count_90d: int
    location_name: Optional[str] = None

    class Config:
        from_attributes = True


class TimeSeriesPoint(BaseModel):
    date: str
    reports: int
    enforcements: int


class GridFeatures(BaseModel):
    living_pop_avg: float
    living_pop_peak: float
    cctv_count: int
    tobacco_shop_count: int
    no_smoking_zone: int
    commercial_score: float


class InterventionDetail(BaseModel):
    id: int
    recommended_action: str
    priority: int
    rationale: str
    expected_effect: str
    status: str

    class Config:
        from_attributes = True


class HotspotDetail(BaseModel):
    grid_id: str
    center_lat: float
    center_lng: float
    district: str
    dong: str
    behavior_type: str
    score: float
    label: str
    trend: str
    location_name: Optional[str] = None
    grid_features: GridFeatures
    time_series: list[TimeSeriesPoint]
    hourly_distribution: list[int]  # 24 values
    interventions: list[InterventionDetail]
    ai_narrative: str


class OverviewMetrics(BaseModel):
    total_hotspots: int
    high_risk_count: int
    emerging_count: int
    persistent_count: int
    improved_zones: int
    total_events_90d: int
    smoking_events: int
    parking_events: int
    top_districts: list[dict]


class WeeklyReportCard(BaseModel):
    title: str
    value: str
    change: str
    trend: str


class WeeklyReport(BaseModel):
    summary_cards: list[WeeklyReportCard]
    narrative: str
    top_hotspots: list[HotspotSummary]


class FeedbackCreate(BaseModel):
    grid_id: str
    user_type: str = "citizen"
    content: str


class DistrictSummary(BaseModel):
    district: str
    total_grids: int
    high_risk_grids: int
    avg_score: float
    top_behavior: str
    total_events: int
