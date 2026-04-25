"""
Seed data generator for NormShield Seoul demo.
Uses real Seoul coordinates and district/dong names.
"""

import random
import json
from datetime import datetime, timedelta
from app.database import engine, SessionLocal, Base
from app.models.models import Event, Grid, RiskScore, Intervention

random.seed(42)

# Real Seoul hotspot locations with district/dong info
HOTSPOT_LOCATIONS = [
    # (name, lat, lng, district, dong)
    ("강남역 사거리", 37.4979, 127.0276, "강남구", "역삼동"),
    ("강남역 11번출구", 37.4985, 127.0265, "강남구", "역삼동"),
    ("역삼역 인근", 37.5007, 127.0365, "강남구", "역삼동"),
    ("선릉역 먹자골목", 37.5045, 127.0490, "강남구", "역삼동"),
    ("삼성역 코엑스 앞", 37.5088, 127.0632, "강남구", "삼성동"),
    ("홍대입구역 앞", 37.5563, 126.9237, "마포구", "서교동"),
    ("홍대 걷고싶은거리", 37.5536, 126.9220, "마포구", "서교동"),
    ("연남동 골목", 37.5609, 126.9240, "마포구", "연남동"),
    ("합정역 인근", 37.5495, 126.9137, "마포구", "합정동"),
    ("신촌역 로터리", 37.5552, 126.9369, "서대문구", "창천동"),
    ("이대역 앞", 37.5569, 126.9462, "서대문구", "대현동"),
    ("건대입구역 먹자골목", 37.5404, 127.0693, "광진구", "화양동"),
    ("건대 로데오거리", 37.5415, 127.0668, "광진구", "화양동"),
    ("잠실역 롯데월드타워 앞", 37.5136, 127.1020, "송파구", "잠실동"),
    ("잠실새내역", 37.5112, 127.0868, "송파구", "잠실동"),
    ("명동 중앙로", 37.5636, 126.9830, "중구", "명동"),
    ("을지로입구역", 37.5660, 126.9824, "중구", "을지로1가"),
    ("종로3가 피맛골", 37.5710, 126.9920, "종로구", "종로3가"),
    ("광화문 세종대로", 37.5720, 126.9769, "종로구", "세종로"),
    ("동대문 DDP 앞", 37.5671, 127.0095, "중구", "을지로6가"),
    ("서울역 앞", 37.5547, 126.9707, "용산구", "한강로1가"),
    ("이태원 해밀턴호텔 앞", 37.5344, 126.9940, "용산구", "이태원동"),
    ("노량진 수산시장", 37.5133, 126.9406, "동작구", "노량진동"),
    ("여의도 IFC 앞", 37.5259, 126.9257, "영등포구", "여의도동"),
    ("영등포 타임스퀘어", 37.5170, 126.9032, "영등포구", "영등포동"),
    ("왕십리역 인근", 37.5614, 127.0381, "성동구", "행당동"),
    ("성수동 카페거리", 37.5445, 127.0560, "성동구", "성수동"),
    ("가산디지털단지역", 37.4813, 126.8828, "금천구", "가산동"),
    ("구로디지털단지역", 37.4854, 126.9015, "구로구", "구로동"),
    ("사당역 먹자골목", 37.4766, 126.9815, "동작구", "사당동"),
    ("신림역 순대타운", 37.4840, 126.9293, "관악구", "신림동"),
    ("천호역 로데오거리", 37.5388, 127.1235, "강동구", "천호동"),
    ("목동 행복한거리", 37.5266, 126.8748, "양천구", "목동"),
    ("수유역 먹자골목", 37.6387, 127.0253, "강북구", "수유동"),
    ("노원역 인근", 37.6554, 127.0613, "노원구", "상계동"),
    ("대학로 마로니에공원", 37.5813, 127.0019, "종로구", "동숭동"),
    ("압구정 로데오거리", 37.5270, 127.0404, "강남구", "압구정동"),
    ("청담동 명품거리", 37.5247, 127.0520, "강남구", "청담동"),
    ("서초역 법원 앞", 37.4917, 127.0078, "서초구", "서초동"),
    ("교대역 인근", 37.4935, 127.0147, "서초구", "서초동"),
]

# Additional dispersed locations for lower-risk grids
DISPERSED_LOCATIONS = [
    ("도봉산역", 37.6890, 127.0445, "도봉구", "도봉동"),
    ("쌍문역", 37.6485, 127.0342, "도봉구", "쌍문동"),
    ("불광역", 37.6100, 126.9296, "은평구", "불광동"),
    ("연신내역", 37.6190, 126.9210, "은평구", "대조동"),
    ("상봉역", 37.5959, 127.0857, "중랑구", "망우동"),
    ("면목역", 37.5774, 127.0836, "중랑구", "면목동"),
    ("석촌역", 37.5055, 127.1068, "송파구", "석촌동"),
    ("방이역", 37.5081, 127.1264, "송파구", "방이동"),
    ("개봉역", 37.4930, 126.8556, "구로구", "개봉동"),
    ("신도림역", 37.5088, 126.8912, "구로구", "신도림동"),
    ("화곡역", 37.5331, 126.8396, "강서구", "화곡동"),
    ("발산역", 37.5586, 126.8397, "강서구", "내발산동"),
    ("태릉입구역", 37.6177, 127.0754, "노원구", "공릉동"),
    ("공릉역", 37.6253, 127.0730, "노원구", "공릉동"),
    ("장한평역", 37.5611, 127.0643, "동대문구", "장안동"),
    ("답십리역", 37.5673, 127.0531, "동대문구", "답십리동"),
    ("미아사거리역", 37.6133, 127.0297, "강북구", "미아동"),
    ("길음역", 37.6032, 127.0250, "성북구", "길음동"),
    ("동묘앞역", 37.5729, 127.0162, "종로구", "숭인동"),
    ("약수역", 37.5548, 127.0101, "중구", "신당동"),
]


def generate_grid_id(lat: float, lng: float) -> str:
    """Generate a simple grid ID based on coordinates."""
    lat_idx = int((lat - 37.4) * 1000)
    lng_idx = int((lng - 126.8) * 1000)
    return f"G{lat_idx:04d}{lng_idx:04d}"


def create_grids(db):
    """Create grid records for all locations."""
    grids = []
    all_locations = HOTSPOT_LOCATIONS + DISPERSED_LOCATIONS

    for name, lat, lng, district, dong in all_locations:
        grid_id = generate_grid_id(lat, lng)
        is_hotspot = (name, lat, lng, district, dong) in HOTSPOT_LOCATIONS

        grid = Grid(
            grid_id=grid_id,
            center_lat=lat,
            center_lng=lng,
            district=district,
            dong=dong,
            living_pop_avg=random.randint(5000, 80000) if is_hotspot else random.randint(1000, 15000),
            living_pop_peak=random.randint(50000, 150000) if is_hotspot else random.randint(8000, 30000),
            cctv_count=random.randint(0, 8),
            tobacco_shop_count=random.randint(0, 12) if is_hotspot else random.randint(0, 3),
            no_smoking_zone=1 if random.random() > 0.3 else 0,
            commercial_score=round(random.uniform(60, 95), 1) if is_hotspot else round(random.uniform(20, 60), 1),
        )
        grids.append(grid)

    db.add_all(grids)
    db.commit()
    return grids


def create_events(db, grids):
    """Create event records - reports and enforcement actions."""
    events = []
    now = datetime(2026, 4, 9)

    for grid in grids:
        is_hotspot = grid.living_pop_avg > 15000
        loc = next(
            ((n, la, ln, d, dn) for n, la, ln, d, dn in HOTSPOT_LOCATIONS + DISPERSED_LOCATIONS
             if generate_grid_id(la, ln) == grid.grid_id),
            None
        )
        if not loc:
            continue

        name, lat, lng, district, dong = loc

        # Smoking events
        smoking_count = random.randint(15, 60) if is_hotspot else random.randint(0, 8)
        for _ in range(smoking_count):
            days_ago = random.randint(0, 90)
            hour = random.choices(
                range(24),
                weights=[1,1,1,1,1,2,3,5,8,7,6,7,8,7,6,5,6,8,10,9,7,5,3,2],
            )[0]
            event = Event(
                event_type="smoking",
                source_type=random.choice(["report", "report", "report", "enforcement"]),
                occurred_at=now - timedelta(days=days_ago, hours=random.randint(0,3), minutes=random.randint(0,59)),
                lat=lat + random.uniform(-0.001, 0.001),
                lng=lng + random.uniform(-0.001, 0.001),
                district=district,
                dong=dong,
                grid_id=grid.grid_id,
                raw_address=f"서울특별시 {district} {dong}",
                metadata_json=json.dumps({"location_name": name}, ensure_ascii=False),
            )
            events.append(event)

        # Parking events
        parking_count = random.randint(20, 80) if is_hotspot else random.randint(0, 10)
        for _ in range(parking_count):
            days_ago = random.randint(0, 90)
            hour = random.choices(
                range(24),
                weights=[2,1,1,1,1,1,2,4,6,5,5,6,7,6,5,5,6,7,9,10,8,6,4,3],
            )[0]
            event = Event(
                event_type="parking",
                source_type=random.choice(["report", "report", "enforcement", "enforcement"]),
                occurred_at=now - timedelta(days=days_ago, hours=random.randint(0,3), minutes=random.randint(0,59)),
                lat=lat + random.uniform(-0.002, 0.002),
                lng=lng + random.uniform(-0.002, 0.002),
                district=district,
                dong=dong,
                grid_id=grid.grid_id,
                raw_address=f"서울특별시 {district} {dong}",
                metadata_json=json.dumps({"location_name": name}, ensure_ascii=False),
            )
            events.append(event)

    db.add_all(events)
    db.commit()
    return events


def compute_risk_scores(db, grids):
    """Compute risk scores for each grid."""
    now_str = "2026-04-09"
    scores = []

    for grid in grids:
        is_hotspot = grid.living_pop_avg > 15000

        for behavior in ["smoking", "parking"]:
            # Count recent events
            recent_events = db.query(Event).filter(
                Event.grid_id == grid.grid_id,
                Event.event_type == behavior,
            ).count()

            report_count = db.query(Event).filter(
                Event.grid_id == grid.grid_id,
                Event.event_type == behavior,
                Event.source_type == "report",
            ).count()

            enforcement_count = db.query(Event).filter(
                Event.grid_id == grid.grid_id,
                Event.event_type == behavior,
                Event.source_type == "enforcement",
            ).count()

            # Risk score calculation
            w1, w2, w3, w4, w5 = 0.3, 0.2, 0.2, 0.15, 0.15

            recent_norm = min(recent_events / 40.0, 1.0)
            repeat_ratio = (report_count / max(enforcement_count, 1))
            repeat_norm = min(repeat_ratio / 3.0, 1.0)
            pop_pressure = min(grid.living_pop_avg / 40000.0, 1.0)
            env_exposure = min((grid.tobacco_shop_count + grid.commercial_score / 10.0) / 8.0, 1.0) if behavior == "smoking" else min(grid.commercial_score / 70.0, 1.0)
            intervention_coverage = min((grid.cctv_count + grid.no_smoking_zone) / 12.0, 1.0)

            score = (
                w1 * recent_norm
                + w2 * repeat_norm
                + w3 * pop_pressure
                + w4 * env_exposure
                - w5 * intervention_coverage
            ) * 100

            # Boost hotspot areas
            if is_hotspot:
                score *= 1.3

            score = max(0, min(100, score + random.uniform(-5, 8)))
            score = round(score, 1)

            # Label assignment
            if score >= 70:
                label = "high_risk"
            elif score >= 50:
                # Some are emerging, some persistent
                if repeat_ratio > 2.5:
                    label = "persistent"
                else:
                    label = "emerging"
            elif score >= 30:
                label = "moderate"
            else:
                label = "low"

            # Trend
            if is_hotspot:
                trend = random.choice(["increasing", "increasing", "stable"])
            else:
                trend = random.choice(["stable", "decreasing", "stable"])

            risk = RiskScore(
                grid_id=grid.grid_id,
                behavior_type=behavior,
                score=score,
                label=label,
                trend=trend,
                prediction_date=now_str,
                model_version="v1.0",
            )
            scores.append(risk)

    db.add_all(scores)
    db.commit()
    return scores


INTERVENTION_ACTIONS = {
    "smoking": {
        "high_risk": [
            ("금연 안내판 강화 + 특정 시간대 집중 계도", "높음", "반복 민원 30% 감소 예상"),
            ("이동형 AI 경고 장치 배치 + 흡연구역 유도 안내", "높음", "흡연 행위 40% 감소 예상"),
            ("보행 동선 재설계 + 시간대별 계도 인력 배치", "높음", "규범 회복률 증가 예상"),
        ],
        "emerging": [
            ("금연 안내 표지 보강 + 주간 모니터링", "중간", "상습화 사전 차단"),
            ("흡연구역 가시성 개선 + 안내 캠페인", "중간", "행동 전파 억제 효과"),
        ],
        "persistent": [
            ("종합 개입: 계도 + 과태료 강화 + 환경 정비", "최우선", "고착화 구간 해소"),
            ("CCTV 연동 + 자동 안내 시스템 + 흡연부스 설치", "최우선", "근본적 행동 전환"),
        ],
    },
    "parking": {
        "high_risk": [
            ("시간대별 단속 집중 + 대체주차 정보 제공", "높음", "불법주정차 35% 감소 예상"),
            ("이동식 CCTV 설치 + 반복 구간 경고 UX", "높음", "재발률 감소 예상"),
            ("상가 협업형 안내 + 야간 관리 강화", "높음", "민원 25% 감소 예상"),
        ],
        "emerging": [
            ("유도 표지 설치 + 주차 가능 구간 안내 강화", "중간", "상습화 사전 차단"),
            ("주차 수요 분석 + 시간제 규제 조정 검토", "중간", "교통 흐름 개선"),
        ],
        "persistent": [
            ("상시 단속 + 견인 조치 강화 + 주차장 확충 검토", "최우선", "고착화 구간 해소"),
            ("물리적 장벽 설치 + 주차 관제 시스템 도입", "최우선", "원천 차단 효과"),
        ],
    },
}


def create_interventions(db, scores):
    """Create intervention recommendations based on risk scores."""
    interventions = []
    priority_counter = 1

    # Sort by score descending
    sorted_scores = sorted(scores, key=lambda s: s.score, reverse=True)

    for rs in sorted_scores:
        if rs.label in ("low", "moderate"):
            continue

        behavior = rs.behavior_type
        label = rs.label
        actions = INTERVENTION_ACTIONS.get(behavior, {}).get(label, [])
        if not actions:
            continue

        action, urgency, effect = random.choice(actions)

        loc = next(
            ((n, la, ln, d, dn) for n, la, ln, d, dn in HOTSPOT_LOCATIONS + DISPERSED_LOCATIONS
             if generate_grid_id(la, ln) == rs.grid_id),
            None
        )
        loc_name = loc[0] if loc else rs.grid_id

        rationale = (
            f"{loc_name} 구간은 최근 {behavior} 관련 "
            f"{'신고가 반복적으로 발생하고 있으며' if rs.trend == 'increasing' else '지속적인 위반이 관찰되며'}, "
            f"위험도 {rs.score}점으로 {label.replace('_', ' ')} 수준입니다. "
            f"{'생활인구 밀집도가 높아 행동 전파 위험이 크므로' if rs.score > 60 else '구조적 취약성이 감지되어'} "
            f"선제적 개입이 필요합니다."
        )

        intervention = Intervention(
            grid_id=rs.grid_id,
            behavior_type=behavior,
            recommended_action=action,
            priority=priority_counter,
            rationale=rationale,
            expected_effect=effect,
            status="pending",
        )
        interventions.append(intervention)
        priority_counter += 1

    db.add_all(interventions)
    db.commit()
    return interventions


def seed_all():
    """Run full seed process."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        print("Creating grids...")
        grids = create_grids(db)
        print(f"  -> {len(grids)} grids created")

        print("Creating events...")
        events = create_events(db, grids)
        print(f"  -> {len(events)} events created")

        print("Computing risk scores...")
        scores = compute_risk_scores(db, grids)
        print(f"  -> {len(scores)} risk scores computed")

        print("Creating interventions...")
        interventions = create_interventions(db, scores)
        print(f"  -> {len(interventions)} interventions created")

        print("\nSeed complete!")
    finally:
        db.close()


if __name__ == "__main__":
    seed_all()
