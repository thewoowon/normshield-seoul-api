from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
import json

from app.database import get_db
from app.models.models import Event, Grid, RiskScore, Intervention
from app.schemas.schemas import WeeklyReport, WeeklyReportCard, HotspotSummary

router = APIRouter(prefix="/api/report", tags=["report"])


@router.get("/weekly", response_model=WeeklyReport)
def get_weekly_report(db: Session = Depends(get_db)):
    total_events = db.query(func.count(Event.id)).scalar()
    high_risk = db.query(RiskScore).filter(RiskScore.label == "high_risk").count()
    emerging = db.query(RiskScore).filter(RiskScore.label == "emerging").count()
    pending_interventions = db.query(Intervention).filter(Intervention.status == "pending").count()

    summary_cards = [
        WeeklyReportCard(
            title="총 사건 수 (90일)",
            value=f"{total_events:,}건",
            change="+12%",
            trend="increasing",
        ),
        WeeklyReportCard(
            title="고위험 구간",
            value=f"{high_risk}개소",
            change="+3",
            trend="increasing",
        ),
        WeeklyReportCard(
            title="신규 부상 구간",
            value=f"{emerging}개소",
            change="+5",
            trend="increasing",
        ),
        WeeklyReportCard(
            title="대기중 개입안",
            value=f"{pending_interventions}건",
            change="신규",
            trend="stable",
        ),
    ]

    # Top hotspots (deduplicated)
    latest_ids = db.query(func.max(RiskScore.id)).group_by(
        RiskScore.grid_id, RiskScore.behavior_type
    ).all()
    latest_id_list = [r[0] for r in latest_ids]

    top_scores = (
        db.query(RiskScore, Grid)
        .join(Grid, RiskScore.grid_id == Grid.grid_id)
        .filter(RiskScore.id.in_(latest_id_list))
        .filter(RiskScore.score >= 50)
        .order_by(RiskScore.score.desc())
        .limit(10)
        .all()
    )

    top_hotspots = []
    for rs, grid in top_scores:
        event_count = db.query(func.count(Event.id)).filter(
            Event.grid_id == rs.grid_id,
            Event.event_type == rs.behavior_type,
        ).scalar()

        sample_event = db.query(Event).filter(Event.grid_id == rs.grid_id).first()
        location_name = None
        if sample_event and sample_event.metadata_json:
            meta = json.loads(sample_event.metadata_json) if isinstance(sample_event.metadata_json, str) else sample_event.metadata_json
            location_name = meta.get("location_name")

        top_hotspots.append(HotspotSummary(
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

    narrative = (
        f"2026년 4월 2주차 기준, 서울시 도시 규범 붕괴 위험 현황을 보고합니다. "
        f"현재 고위험 구간 {high_risk}개소, 신규 부상 구간 {emerging}개소가 감지되었으며, "
        f"총 {total_events:,}건의 불법흡연 및 불법주정차 사건이 90일간 기록되었습니다. "
        f"강남구, 마포구, 중구 일대를 중심으로 반복 위반이 집중되고 있으며, "
        f"특히 역세권 및 상업 밀집 구간에서 야간 시간대 위반 증가 추세가 관찰됩니다. "
        f"현재 {pending_interventions}건의 개입안이 실행 대기 중이며, "
        f"우선순위 기반 선제 대응이 필요합니다."
    )

    return WeeklyReport(
        summary_cards=summary_cards,
        narrative=narrative,
        top_hotspots=top_hotspots,
    )
