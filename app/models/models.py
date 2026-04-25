from sqlalchemy import Column, Integer, String, Float, DateTime, JSON, Text
from app.database import Base


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String, index=True)  # smoking, parking
    source_type = Column(String)  # report, enforcement, cctv
    occurred_at = Column(DateTime)
    lat = Column(Float)
    lng = Column(Float)
    district = Column(String, index=True)
    dong = Column(String)
    grid_id = Column(String, index=True)
    raw_address = Column(String)
    metadata_json = Column(JSON, nullable=True)


class Grid(Base):
    __tablename__ = "grids"

    grid_id = Column(String, primary_key=True, index=True)
    center_lat = Column(Float)
    center_lng = Column(Float)
    district = Column(String, index=True)
    dong = Column(String)
    living_pop_avg = Column(Float, default=0)
    living_pop_peak = Column(Float, default=0)
    cctv_count = Column(Integer, default=0)
    tobacco_shop_count = Column(Integer, default=0)
    no_smoking_zone = Column(Integer, default=0)  # boolean
    commercial_score = Column(Float, default=0)


class RiskScore(Base):
    __tablename__ = "risk_scores"

    id = Column(Integer, primary_key=True, index=True)
    grid_id = Column(String, index=True)
    behavior_type = Column(String, index=True)  # smoking, parking
    score = Column(Float)
    label = Column(String)  # high_risk, emerging, persistent, low
    trend = Column(String)  # increasing, stable, decreasing
    prediction_date = Column(String)
    model_version = Column(String, default="v1.0")


class Intervention(Base):
    __tablename__ = "interventions"

    id = Column(Integer, primary_key=True, index=True)
    grid_id = Column(String, index=True)
    behavior_type = Column(String)
    recommended_action = Column(String)
    priority = Column(Integer)  # 1=highest
    rationale = Column(Text)
    expected_effect = Column(String)
    status = Column(String, default="pending")  # pending, in_progress, completed


class FeedbackReport(Base):
    __tablename__ = "feedback_reports"

    id = Column(Integer, primary_key=True, index=True)
    grid_id = Column(String)
    user_type = Column(String)  # citizen, admin
    content = Column(Text)
    created_at = Column(DateTime)
