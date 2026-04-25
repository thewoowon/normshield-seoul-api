# NormShield Seoul API — Railway Dockerfile
FROM python:3.12-slim

# 시스템 패키지 (geoalchemy2/shapely용 GEOS 등)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgeos-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 의존성 먼저 설치 (캐시 최적화)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 앱 코드 + 시드 DB 복사
COPY . .

# Railway는 $PORT 환경변수를 자동 주입
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app
ENV PORT=8000

EXPOSE 8000

# sh -c 로 감싸서 $PORT 셸 확장 보장 + 시작 로그 출력
CMD echo "Starting NormShield API on port ${PORT:-8000}" && \
    exec uvicorn app.main:app \
        --host 0.0.0.0 \
        --port ${PORT:-8000} \
        --log-level info \
        --access-log
