from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.models import Event, Grid, RiskScore
from app.schemas.schemas import OverviewMetrics, DistrictSummary

router = APIRouter(prefix="/api/metrics", tags=["metrics"])


@router.get("/overview", response_model=OverviewMetrics)
def get_overview(db: Session = Depends(get_db)):
    total_hotspots = db.query(RiskScore).filter(RiskScore.score >= 50).count()
    high_risk = db.query(RiskScore).filter(RiskScore.label == "high_risk").count()
    emerging = db.query(RiskScore).filter(RiskScore.label == "emerging").count()
    persistent = db.query(RiskScore).filter(RiskScore.label == "persistent").count()
    improved = db.query(RiskScore).filter(RiskScore.trend == "decreasing").count()

    total_events = db.query(func.count(Event.id)).scalar()
    smoking_events = db.query(func.count(Event.id)).filter(Event.event_type == "smoking").scalar()
    parking_events = db.query(func.count(Event.id)).filter(Event.event_type == "parking").scalar()

    # Top districts by event count
    district_counts = (
        db.query(Event.district, func.count(Event.id).label("cnt"))
        .group_by(Event.district)
        .order_by(func.count(Event.id).desc())
        .limit(5)
        .all()
    )

    top_districts = [{"district": d, "count": c} for d, c in district_counts]

    return OverviewMetrics(
        total_hotspots=total_hotspots,
        high_risk_count=high_risk,
        emerging_count=emerging,
        persistent_count=persistent,
        improved_zones=improved,
        total_events_90d=total_events,
        smoking_events=smoking_events,
        parking_events=parking_events,
        top_districts=top_districts,
    )


@router.get("/districts", response_model=list[DistrictSummary])
def get_district_summaries(db: Session = Depends(get_db)):
    districts = db.query(Grid.district).distinct().all()
    summaries = []

    for (district,) in districts:
        grids = db.query(Grid).filter(Grid.district == district).all()
        grid_ids = [g.grid_id for g in grids]

        high_risk = db.query(RiskScore).filter(
            RiskScore.grid_id.in_(grid_ids),
            RiskScore.label == "high_risk",
        ).count()

        avg_score = db.query(func.avg(RiskScore.score)).filter(
            RiskScore.grid_id.in_(grid_ids),
        ).scalar() or 0

        smoking_count = db.query(func.count(Event.id)).filter(
            Event.district == district,
            Event.event_type == "smoking",
        ).scalar()

        parking_count = db.query(func.count(Event.id)).filter(
            Event.district == district,
            Event.event_type == "parking",
        ).scalar()

        total_events = smoking_count + parking_count
        top_behavior = "smoking" if smoking_count > parking_count else "parking"

        summaries.append(DistrictSummary(
            district=district,
            total_grids=len(grids),
            high_risk_grids=high_risk,
            avg_score=round(avg_score, 1),
            top_behavior=top_behavior,
            total_events=total_events,
        ))

    summaries.sort(key=lambda s: s.avg_score, reverse=True)
    return summaries
