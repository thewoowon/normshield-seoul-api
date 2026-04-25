# NormShield Seoul — API Server

**도시 규범 붕괴 조기감지 및 행동 전파 차단 플랫폼 — Backend API**

2026 서울시 빅데이터 활용 경진대회 (창업 부문 · 제품·서비스개발) 출품작

> 이 레포는 NormShield Seoul의 **백엔드 API 서버**입니다.
> 프론트엔드: [normshield-seoul-web](https://github.com/thewoowon/normshield-seoul-web)

---

## 개요

서울시 공공데이터를 수집·집계해 도시 내 규범 위반 행동(불법흡연·불법주정차)의 위험도를 산출하고, 행동 전파 시뮬레이션 / 시계열 예측 / 개입 효과 분석 결과를 REST API로 제공합니다.

### 핵심 기능
- 위험 구간(Hotspot) 분류 및 조회
- 행동 전파 시뮬레이션 (10주 타임라인)
- 시계열 예측 (향후 4주)
- 개입 효과 시나리오 비교
- AI 내러티브 자동 생성
- 주간 리포트 자동 생성

---

## 기술 스택

| 영역 | 사용 기술 |
|------|----------|
| Framework | FastAPI 0.115 |
| ORM | SQLAlchemy 2.0 |
| Database | SQLite (데모) / PostgreSQL + PostGIS (프로덕션 대응) |
| Validation | Pydantic 2 |
| HTTP Client | httpx |
| Spatial | shapely, h3, geoalchemy2 |
| Server | Uvicorn |
| Runtime | Python 3.12 |

---

## 빠른 시작

### 1. 의존성 설치
```bash
pip install -r requirements.txt
```

### 2. 시드 데이터 생성 (최초 1회)
이미 `normshield.db` 파일이 동봉되어 있다면 건너뛰어도 됩니다.

```bash
PYTHONPATH=. python -m app.seed
```

### 3. 서버 실행
```bash
PYTHONPATH=. uvicorn app.main:app --reload --port 8000
```

브라우저에서 [http://localhost:8000](http://localhost:8000) → 서비스 메타정보
[http://localhost:8000/docs](http://localhost:8000/docs) → Swagger UI

---

## 프로젝트 구조

```
backend/
├── app/
│   ├── main.py             # FastAPI 진입점, CORS 설정
│   ├── database.py         # SQLAlchemy 엔진/세션
│   ├── seed.py             # 시드 데이터 생성기 (60개 구간, 3,159건 이벤트)
│   ├── api/
│   │   ├── hotspots.py     # GET /api/hotspots, /api/hotspots/{id}
│   │   ├── metrics.py      # GET /api/metrics/overview, /districts
│   │   ├── report.py       # GET /api/report/weekly
│   │   ├── simulation.py   # GET /api/simulation/{contagion,forecast,intervention-impact}
│   │   └── feedback.py     # POST /api/feedback
│   ├── models/
│   │   └── models.py       # SQLAlchemy ORM 모델
│   └── schemas/
│       └── schemas.py      # Pydantic 응답 스키마
├── data/                   # (예약) 정적 데이터 디렉토리
├── normshield.db           # SQLite 시드 DB (배포에 포함)
├── requirements.txt
├── Dockerfile              # Railway/Docker 배포용
├── Procfile                # Nixpacks/Heroku 배포용
├── railway.json            # Railway 빌드 설정
└── runtime.txt             # Python 버전 명시
```

---

## API 엔드포인트

### Hotspots
| Method | Path | 설명 |
|--------|------|------|
| GET | `/api/hotspots` | 위험 구간 목록 (필터: `behavior`, `risk_level`, `district`) |
| GET | `/api/hotspots/{grid_id}` | 단일 구간 상세 + 시계열 + AI 요약 + 추천 개입안 |

### Metrics
| Method | Path | 설명 |
|--------|------|------|
| GET | `/api/metrics/overview` | 전체 현황 (고위험·신규·고착·개선 카운트, 자치구 TOP 5) |
| GET | `/api/metrics/districts` | 자치구별 평균 위험도 랭킹 |

### Simulation (킬러 기능)
| Method | Path | 설명 |
|--------|------|------|
| GET | `/api/simulation/contagion` | 행동 전파 시뮬레이션 (10주 타임라인) |
| GET | `/api/simulation/forecast` | 시계열 예측 (향후 N주) |
| GET | `/api/simulation/intervention-impact` | 개입 시나리오 3종 효과 비교 |

### Report
| Method | Path | 설명 |
|--------|------|------|
| GET | `/api/report/weekly` | 주간 자동 리포트 (메트릭 카드 + 내러티브 + TOP 10) |

### Feedback
| Method | Path | 설명 |
|--------|------|------|
| POST | `/api/feedback` | 시민 제보 등록 |

상세 스키마는 `/docs` (Swagger UI)에서 확인.

---

## 데이터 모델

### `grids` — 공간 단위 (60개 행정구간)
- 좌표(center_lat/lng), 자치구/동
- 생활인구 평균/피크
- CCTV 수, 담배소매점 수, 금연구역 지정 여부, 상업 점수

### `events` — 사건/민원
- 행동 유형(smoking/parking), 출처(report/enforcement/cctv)
- 발생 시각, 좌표, 자치구/동, grid_id

### `risk_scores` — AI 산출 위험 점수
- 0~100 점, 라벨(high_risk/persistent/emerging/moderate/low)
- 추세(increasing/stable/decreasing)
- 모델 버전(v1.0 / v1.1-etl)

### `interventions` — 추천 개입안
- 우선순위, 권장 조치, AI 근거 텍스트, 예상 효과

### `feedback_reports` — 시민 제보

---

## Risk Score 산식

```
RiskScore = (
    0.30 × recent_event_freq      // 최근 사건 빈도
  + 0.20 × repeat_ratio            // 신고/단속 반복 비율
  + 0.20 × living_pop_pressure     // 생활인구 밀집도
  + 0.15 × environmental_exposure  // 환경 노출도
  - 0.15 × intervention_coverage   // 기존 개입 수단 (CCTV·금연구역)
) × 100
```

라벨 분류 임계값:
- ≥ 70 → `high_risk`
- 50~70 → `persistent` (반복 비율 높음) / `emerging`
- 30~50 → `moderate`
- < 30 → `low`

---

## 활용 공공데이터

ETL 파이프라인은 별도 디렉토리(`/etl`)에서 운영되며, 이 API 서버는 ETL이 적재한 SQLite DB를 읽어 제공합니다.

| # | 데이터셋 | 서비스 ID | 용도 |
|---|----------|-----------|------|
| 1 | 서울시 행정동 단위 서울 생활인구 | `SPOP_LOCAL_RESD_DONG` | grid 생활인구 평균/피크 |
| 2 | 서울시 공영주차장 안내정보 | `GetParkingInfo` | 주차 압력 이벤트 생성 |
| 3 | (확장) 서울시 금연구역 지정 현황 | TBD | 금연구역 근접도 |
| 4 | (확장) 서울시 불법주정차 단속현황 | TBD | 단속 이력 |
| 5 | (확장) 서울시 CCTV 설치현황 | TBD | intervention coverage |

API 키는 [data.seoul.go.kr](https://data.seoul.go.kr) 에서 발급.

---

## 배포 (Railway)

이 레포는 **Dockerfile 기반 빌드** 가 기본 설정입니다 (`railway.json` 참조).

### Railway 배포 절차
1. Railway에서 새 프로젝트 생성 → "Deploy from GitHub repo" 선택
2. 이 레포 연결
3. Root Directory: `/` (그대로)
4. 환경변수: 추가 설정 없음 (SQLite 내장)
5. 빌드/배포 자동 진행
6. 발급된 도메인 (`https://*.up.railway.app`) 확인 → 프론트엔드의 `NEXT_PUBLIC_API_URL` 환경변수에 입력

### CORS 도메인 추가
프론트엔드 도메인이 확정되면 [app/main.py](app/main.py) 의 `allow_origins` 에 추가하고 재배포:
```python
allow_origins=[
    "http://localhost:3000",
    "https://normshield-seoul-web.vercel.app",  # 추가
],
```

### 빌더 옵션 변경
- **Dockerfile (현재 기본, 권장)**: 공간 라이브러리(GEOS) 의존성 안정적
- **Nixpacks 자동 감지로 변경**: `railway.json` 삭제하면 됨. Procfile + runtime.txt 로 동작

---

## 라이선스

본 코드는 2026 서울시 빅데이터 활용 경진대회 출품용으로 작성되었습니다.

---

## 관련 링크

- 프론트엔드 레포: [normshield-seoul-web](https://github.com/thewoowon/normshield-seoul-web)
- 대회 정보: [서울 열린데이터광장 경진대회](https://data.seoul.go.kr/together/cpthb/cpthbNoti.do)
