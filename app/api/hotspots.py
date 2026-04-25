from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, case
from typing import Optional
from datetime import datetime, timedelta
import json

from app.database import get_db
from app.models.models import Event, Grid, RiskScore, Intervention
from app.schemas.schemas import (
    HotspotSummary, HotspotDetail, GridFeatures,
    TimeSeriesPoint, InterventionDetail,
)

router = APIRouter(prefix="/api/hotspots", tags=["hotspots"])


@router.get("", response_model=list[HotspotSummary])
def get_hotspots(
    behavior: str = Query("all", regex="^(smoking|parking|all)$"),
    risk_level: Optional[str] = Query(None, regex="^(high_risk|emerging|persistent|moderate|low)$"),
    district: Optional[str] = None,
    db: Session = Depends(get_db),
):
    # 각 grid_id+behavior 조합에서 가장 최신(id 큰) score만 사용
    latest_ids = db.query(func.max(RiskScore.id)).group_by(
        RiskScore.grid_id, RiskScore.behavior_type
    ).all()
    latest_id_list = [r[0] for r in latest_ids]

    query = db.query(RiskScore, Grid).join(Grid, RiskScore.grid_id == Grid.grid_id).filter(
        RiskScore.id.in_(latest_id_list)
    )

    if behavior != "all":
        query = query.filter(RiskScore.behavior_type == behavior)

    if risk_level:
        query = query.filter(RiskScore.label == risk_level)

    if district:
        query = query.filter(Grid.district == district)

    query = query.order_by(RiskScore.score.desc())
    results = query.all()

    hotspots = []
    for rs, grid in results:
        event_count = db.query(func.count(Event.id)).filter(
            Event.grid_id == rs.grid_id,
            Event.event_type == rs.behavior_type,
        ).scalar()

        # Get location name from any event metadata
        sample_event = db.query(Event).filter(
            Event.grid_id == rs.grid_id
        ).first()
        location_name = None
        if sample_event and sample_event.metadata_json:
            meta = json.loads(sample_event.metadata_json) if isinstance(sample_event.metadata_json, str) else sample_event.metadata_json
            location_name = meta.get("location_name")

        hotspots.append(HotspotSummary(
            grid_id=rs.grid_id,
            center_lat=grid.center_lat,
            center_lng=grid.center_lng,
            district=grid.district,
            dong=grid.dong,
            behavior_type=rs.behavior_type,
            score=rs.score,
            label=rs.label,
            trend=rs.trend,
            event_count_90d=event_count,
            location_name=location_name,
        ))

    return hotspots


@router.get("/{grid_id}", response_model=HotspotDetail)
def get_hotspot_detail(
    grid_id: str,
    behavior: str = Query("smoking", regex="^(smoking|parking)$"),
    db: Session = Depends(get_db),
):
    grid = db.query(Grid).filter(Grid.grid_id == grid_id).first()
    rs = db.query(RiskScore).filter(
        RiskScore.grid_id == grid_id,
        RiskScore.behavior_type == behavior,
    ).first()

    if not grid or not rs:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Hotspot not found")

    # Location name
    sample_event = db.query(Event).filter(Event.grid_id == grid_id).first()
    location_name = None
    if sample_event and sample_event.metadata_json:
        meta = json.loads(sample_event.metadata_json) if isinstance(sample_event.metadata_json, str) else sample_event.metadata_json
        location_name = meta.get("location_name")

    # Time series (last 12 weeks, weekly)
    now = datetime(2026, 4, 9)
    time_series = []
    for week in range(12, 0, -1):
        start = now - timedelta(weeks=week)
        end = now - timedelta(weeks=week - 1)
        week_label = start.strftime("%m/%d")

        reports = db.query(func.count(Event.id)).filter(
            Event.grid_id == grid_id,
            Event.event_type == behavior,
            Event.source_type == "report",
            Event.occurred_at >= start,
            Event.occurred_at < end,
        ).scalar()

        enforcements = db.query(func.count(Event.id)).filter(
            Event.grid_id == grid_id,
            Event.event_type == behavior,
            Event.source_type == "enforcement",
            Event.occurred_at >= start,
            Event.occurred_at < end,
        ).scalar()

        time_series.append(TimeSeriesPoint(
            date=week_label,
            reports=reports,
            enforcements=enforcements,
        ))

    # Hourly distribution
    events = db.query(Event).filter(
        Event.grid_id == grid_id,
        Event.event_type == behavior,
    ).all()

    hourly = [0] * 24
    for e in events:
        if e.occurred_at:
            hourly[e.occurred_at.hour] += 1

    # Interventions
    interventions = db.query(Intervention).filter(
        Intervention.grid_id == grid_id,
        Intervention.behavior_type == behavior,
    ).order_by(Intervention.priority).all()

    # AI Narrative
    behavior_kr = "불법흡연" if behavior == "smoking" else "불법주정차"
    trend_kr = {"increasing": "증가", "stable": "유지", "decreasing": "감소"}.get(rs.trend, "유지")
    label_kr = {
        "high_risk": "고위험",
        "emerging": "신규 부상",
        "persistent": "고착화",
        "moderate": "주의",
        "low": "양호",
    }.get(rs.label, "")

    peak_hours = sorted(range(24), key=lambda h: hourly[h], reverse=True)[:3]
    peak_str = ", ".join(f"{h}시" for h in sorted(peak_hours))

    narrative = (
        f"이 구간({location_name or grid.dong})은 최근 90일간 {behavior_kr} 관련 사건이 "
        f"반복적으로 발생하고 있으며, 위험도 {rs.score}점({label_kr})으로 평가됩니다. "
        f"추세는 {trend_kr} 중이며, 주로 {peak_str} 시간대에 집중됩니다. "
        f"생활인구 평균 {grid.living_pop_avg:,.0f}명, 최대 {grid.living_pop_peak:,.0f}명으로 "
        f"{'유동인구 밀집 지역입니다.' if grid.living_pop_avg > 30000 else '중간 수준의 유동인구를 보입니다.'} "
        f"{'CCTV ' + str(grid.cctv_count) + '대가 설치되어 있으나 ' if grid.cctv_count > 0 else 'CCTV 미설치 구간으로 '}"
        f"{'지속적인 모니터링이 필요합니다.' if rs.label in ('high_risk', 'persistent') else '예방적 관리가 권장됩니다.'}"
    )

    return HotspotDetail(
        grid_id=grid.grid_id,
        center_lat=grid.center_lat,
        center_lng=grid.center_lng,
        district=grid.district,
        dong=grid.dong,
        behavior_type=rs.behavior_type,
        score=rs.score,
        label=rs.label,
        trend=rs.trend,
        location_name=location_name,
        grid_features=GridFeatures(
            living_pop_avg=grid.living_pop_avg,
            living_pop_peak=grid.living_pop_peak,
            cctv_count=grid.cctv_count,
            tobacco_shop_count=grid.tobacco_shop_count,
            no_smoking_zone=grid.no_smoking_zone,
            commercial_score=grid.commercial_score,
        ),
        time_series=time_series,
        hourly_distribution=hourly,
        interventions=[InterventionDetail.model_validate(i) for i in interventions],
        ai_narrative=narrative,
    )
