"""
행동 전파 시뮬레이션 API
- 특정 구간에서 시작된 위반 행동이 인접 구간으로 확산되는 과정을 시뮬레이션
- 시간 단계별로 전파 상태를 반환
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
import math
import json

from app.database import get_db
from app.models.models import Event, Grid, RiskScore

router = APIRouter(prefix="/api/simulation", tags=["simulation"])


def haversine_km(lat1, lng1, lat2, lng2):
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng / 2) ** 2
    return R * 2 * math.asin(math.sqrt(a))


@router.get("/contagion")
def get_contagion_simulation(
    behavior: str = Query("smoking", regex="^(smoking|parking)$"),
    steps: int = Query(8, ge=4, le=16),
    db: Session = Depends(get_db),
):
    """
    행동 전파 시뮬레이션.
    각 step은 약 1주를 나타냄.
    초기 high-risk 구간에서 시작하여 인접 구간으로 전파되는 과정을 시뮬레이션.
    """

    # 모든 grid + risk score 로드
    grids = db.query(Grid).all()
    scores = db.query(RiskScore).filter(RiskScore.behavior_type == behavior).all()
    score_map = {s.grid_id: s for s in scores}

    # 이벤트 카운트
    event_counts = dict(
        db.query(Event.grid_id, func.count(Event.id))
        .filter(Event.event_type == behavior)
        .group_by(Event.grid_id)
        .all()
    )

    # location name 매핑
    name_map = {}
    for g in grids:
        ev = db.query(Event).filter(Event.grid_id == g.grid_id).first()
        if ev and ev.metadata_json:
            meta = json.loads(ev.metadata_json) if isinstance(ev.metadata_json, str) else ev.metadata_json
            name_map[g.grid_id] = meta.get("location_name")

    # 구간별 초기 risk (0~1)
    grid_risk = {}
    for g in grids:
        rs = score_map.get(g.grid_id)
        grid_risk[g.grid_id] = (rs.score / 100.0) if rs else 0.0

    # 인접 관계 (3km 이내)
    adjacency = {}
    for g1 in grids:
        neighbors = []
        for g2 in grids:
            if g1.grid_id == g2.grid_id:
                continue
            dist = haversine_km(g1.center_lat, g1.center_lng, g2.center_lat, g2.center_lng)
            if dist <= 3.0:
                neighbors.append((g2.grid_id, dist))
        adjacency[g1.grid_id] = neighbors

    # 시뮬레이션 실행
    timeline = []

    for step in range(steps):
        # 현재 상태 스냅샷
        frame_nodes = []
        for g in grids:
            risk = grid_risk[g.grid_id]
            if risk < 0.15:
                status = "safe"
            elif risk < 0.4:
                status = "watch"
            elif risk < 0.65:
                status = "emerging"
            elif risk < 0.85:
                status = "high_risk"
            else:
                status = "critical"

            frame_nodes.append({
                "grid_id": g.grid_id,
                "lat": g.center_lat,
                "lng": g.center_lng,
                "district": g.district,
                "dong": g.dong,
                "location_name": name_map.get(g.grid_id),
                "risk": round(risk, 3),
                "status": status,
                "event_count": event_counts.get(g.grid_id, 0),
            })

        timeline.append({
            "step": step,
            "week_label": f"{step}주차",
            "nodes": frame_nodes,
            "stats": {
                "critical": sum(1 for n in frame_nodes if n["status"] == "critical"),
                "high_risk": sum(1 for n in frame_nodes if n["status"] == "high_risk"),
                "emerging": sum(1 for n in frame_nodes if n["status"] == "emerging"),
                "watch": sum(1 for n in frame_nodes if n["status"] == "watch"),
                "safe": sum(1 for n in frame_nodes if n["status"] == "safe"),
            },
        })

        # 전파 로직: 고위험 구간이 인접 구간의 risk를 올림
        new_risk = dict(grid_risk)
        for g in grids:
            current = grid_risk[g.grid_id]
            contagion_pressure = 0.0

            for neighbor_id, dist in adjacency.get(g.grid_id, []):
                neighbor_risk = grid_risk[neighbor_id]
                if neighbor_risk > current:
                    # 거리가 가까울수록, 이웃 위험이 높을수록 전파 압력 증가
                    proximity = max(0, 1.0 - dist / 3.0)
                    pressure = neighbor_risk * proximity * 0.08
                    contagion_pressure += pressure

            # 자체 악화 (고위험은 더 빨리 악화)
            self_growth = current * 0.03 if current > 0.3 else 0.0

            # 환경 요인 부스트
            env_boost = 0.0
            rs = score_map.get(g.grid_id)
            if rs and g.living_pop_avg > 30000:
                env_boost = 0.01
            if g.cctv_count == 0 and current > 0.2:
                env_boost += 0.005

            new_val = current + contagion_pressure + self_growth + env_boost
            new_risk[g.grid_id] = min(1.0, new_val)

        grid_risk = new_risk

    return {
        "behavior": behavior,
        "total_steps": steps,
        "total_grids": len(grids),
        "timeline": timeline,
    }


@router.get("/forecast")
def get_forecast(
    grid_id: str = Query(...),
    behavior: str = Query("smoking", regex="^(smoking|parking)$"),
    weeks_ahead: int = Query(4, ge=1, le=8),
    db: Session = Depends(get_db),
):
    """
    특정 구간의 시계열 예측.
    과거 12주 데이터 기반으로 향후 N주 예측.
    """
    from datetime import datetime, timedelta

    grid = db.query(Grid).filter(Grid.grid_id == grid_id).first()
    rs = db.query(RiskScore).filter(
        RiskScore.grid_id == grid_id,
        RiskScore.behavior_type == behavior,
    ).first()

    if not grid or not rs:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Grid not found")

    now = datetime(2026, 4, 9)

    # 과거 12주 주간 데이터
    history = []
    for week in range(12, 0, -1):
        start = now - timedelta(weeks=week)
        end = now - timedelta(weeks=week - 1)

        count = db.query(func.count(Event.id)).filter(
            Event.grid_id == grid_id,
            Event.event_type == behavior,
            Event.occurred_at >= start,
            Event.occurred_at < end,
        ).scalar()

        history.append({
            "week": 12 - week + 1,
            "date": start.strftime("%m/%d"),
            "events": count,
            "type": "actual",
        })

    # 간단한 예측: 최근 4주 트렌드 기반 선형 외삽 + risk factor
    recent_4 = [h["events"] for h in history[-4:]]
    if len(recent_4) >= 2 and sum(recent_4) > 0:
        trend = (recent_4[-1] - recent_4[0]) / max(len(recent_4) - 1, 1)
    else:
        trend = 0

    avg_recent = sum(recent_4) / max(len(recent_4), 1)
    risk_multiplier = 1.0 + (rs.score / 100.0) * 0.3  # 고위험일수록 증가 예측

    forecast = []
    for w in range(1, weeks_ahead + 1):
        predicted = max(0, avg_recent + trend * w * risk_multiplier)
        # 약간의 변동성 추가
        import random
        random.seed(hash(f"{grid_id}{behavior}{w}"))
        noise = random.uniform(-0.5, 0.5)
        predicted = max(0, round(predicted + noise, 1))

        forecast_date = now + timedelta(weeks=w)
        forecast.append({
            "week": 12 + w,
            "date": forecast_date.strftime("%m/%d"),
            "events": predicted,
            "type": "forecast",
        })

    # 상습화 예측
    will_escalate = trend > 0.3 and rs.score >= 50
    escalation_msg = None
    if will_escalate:
        weeks_to_escalate = max(1, int((70 - rs.score) / (trend * 10 + 1)) + 1)
        if weeks_to_escalate <= weeks_ahead:
            escalation_msg = f"현재 추세 유지 시 약 {weeks_to_escalate}주 내 상습화 구간 진입이 예상됩니다."
        else:
            escalation_msg = f"현재 추세가 지속될 경우 약 {weeks_to_escalate}주 후 상습화 위험이 있습니다."

    return {
        "grid_id": grid_id,
        "behavior": behavior,
        "history": history,
        "forecast": forecast,
        "trend_direction": "increasing" if trend > 0.2 else "decreasing" if trend < -0.2 else "stable",
        "trend_slope": round(trend, 2),
        "will_escalate": will_escalate,
        "escalation_message": escalation_msg,
        "risk_score": rs.score,
    }


@router.get("/intervention-impact")
def get_intervention_impact(
    grid_id: str = Query(...),
    behavior: str = Query("smoking", regex="^(smoking|parking)$"),
    db: Session = Depends(get_db),
):
    """
    개입 전후 비교 시뮬레이션.
    현재 상태(개입 전)와 개입 후 예상 변화를 비교.
    """
    from datetime import datetime, timedelta
    import random

    grid = db.query(Grid).filter(Grid.grid_id == grid_id).first()
    rs = db.query(RiskScore).filter(
        RiskScore.grid_id == grid_id,
        RiskScore.behavior_type == behavior,
    ).first()

    if not grid or not rs:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Grid not found")

    now = datetime(2026, 4, 9)
    random.seed(hash(f"{grid_id}{behavior}impact"))

    # 과거 8주 실제 데이터 (개입 전)
    before = []
    for week in range(8, 0, -1):
        start = now - timedelta(weeks=week)
        end = now - timedelta(weeks=week - 1)
        count = db.query(func.count(Event.id)).filter(
            Event.grid_id == grid_id,
            Event.event_type == behavior,
            Event.occurred_at >= start,
            Event.occurred_at < end,
        ).scalar()
        before.append({
            "week": f"-{week}주",
            "events": count,
        })

    avg_before = sum(b["events"] for b in before) / max(len(before), 1)

    # 개입 시나리오별 예측 효과
    scenarios = []

    # 시나리오 1: 계도 강화
    reduction_1 = 0.25
    after_1 = []
    for w in range(1, 9):
        decay = min(1.0, w * 0.05)
        effective_reduction = reduction_1 * (1 - decay * 0.3)
        predicted = max(0, round(avg_before * (1 - effective_reduction) + random.uniform(-0.5, 0.5), 1))
        after_1.append({"week": f"+{w}주", "events": predicted})

    scenarios.append({
        "name": "계도 인력 집중 배치" if behavior == "smoking" else "시간대별 단속 집중",
        "type": "enforcement",
        "reduction_rate": f"{int(reduction_1 * 100)}%",
        "timeline": after_1,
        "cost": "중",
        "sustainability": "단기",
        "description": "단속/계도 인력을 집중 투입하여 즉각적 억제 효과를 기대하나, 철수 시 재발 가능성 있음",
    })

    # 시나리오 2: 환경 개선
    reduction_2 = 0.40
    after_2 = []
    for w in range(1, 9):
        ramp = min(1.0, w / 3.0)  # 효과가 점진적으로 발현
        effective_reduction = reduction_2 * ramp
        predicted = max(0, round(avg_before * (1 - effective_reduction) + random.uniform(-0.5, 0.5), 1))
        after_2.append({"week": f"+{w}주", "events": predicted})

    scenarios.append({
        "name": "흡연구역 유도 + 안내판 강화" if behavior == "smoking" else "대체주차 안내 + 유도표지",
        "type": "environmental",
        "reduction_rate": f"{int(reduction_2 * 100)}%",
        "timeline": after_2,
        "cost": "중",
        "sustainability": "중장기",
        "description": "환경적 유도 방식으로 초기 효과는 느리나 지속성이 높음",
    })

    # 시나리오 3: 종합 개입
    reduction_3 = 0.55
    after_3 = []
    for w in range(1, 9):
        ramp = min(1.0, w / 2.0)
        effective_reduction = reduction_3 * ramp
        predicted = max(0, round(avg_before * (1 - effective_reduction) + random.uniform(-0.5, 0.5), 1))
        after_3.append({"week": f"+{w}주", "events": predicted})

    scenarios.append({
        "name": "종합 개입 (계도 + 환경 + AI 모니터링)",
        "type": "comprehensive",
        "reduction_rate": f"{int(reduction_3 * 100)}%",
        "timeline": after_3,
        "cost": "높음",
        "sustainability": "장기",
        "description": "계도, 환경 정비, AI 감시를 병행하여 최대 효과를 기대. 초기 투입 비용이 높으나 장기적 규범 회복 가능",
    })

    # location name
    ev = db.query(Event).filter(Event.grid_id == grid_id).first()
    location_name = None
    if ev and ev.metadata_json:
        meta = json.loads(ev.metadata_json) if isinstance(ev.metadata_json, str) else ev.metadata_json
        location_name = meta.get("location_name")

    return {
        "grid_id": grid_id,
        "behavior": behavior,
        "location_name": location_name or grid.dong,
        "district": grid.district,
        "current_score": rs.score,
        "avg_weekly_events": round(avg_before, 1),
        "before": before,
        "scenarios": scenarios,
    }
