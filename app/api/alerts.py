from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import AlertRead
from app.services.stats import list_alerts

router = APIRouter(tags=["alerts"])


@router.get("/alerts", response_model=list[AlertRead])
def get_alerts(db: Annotated[Session, Depends(get_db)]) -> list[AlertRead]:
    """Items whose latest price is at or below their target price, biggest discount first."""
    return list_alerts(db)
