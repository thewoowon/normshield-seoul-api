from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import get_db
from app.models.models import FeedbackReport
from app.schemas.schemas import FeedbackCreate

router = APIRouter(prefix="/api/feedback", tags=["feedback"])


@router.post("")
def create_feedback(body: FeedbackCreate, db: Session = Depends(get_db)):
    report = FeedbackReport(
        grid_id=body.grid_id,
        user_type=body.user_type,
        content=body.content,
        created_at=datetime.now(),
    )
    db.add(report)
    db.commit()
    return {"status": "ok", "message": "피드백이 접수되었습니다."}
