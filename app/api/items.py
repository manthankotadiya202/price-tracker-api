from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Item
from app.schemas import (
    ItemCreate,
    ItemPage,
    ItemRead,
    ItemUpdate,
    PriceCreate,
    PriceRead,
    PriceStats,
)
from app.security import require_api_key
from app.services import items as service
from app.services.stats import get_stats

router = APIRouter(prefix="/items", tags=["items"])

DbSession = Annotated[Session, Depends(get_db)]
WriteAccess = Depends(require_api_key)

NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "Item not found"}}
WRITE_ERRORS: dict[int | str, dict[str, Any]] = {401: {"description": "Missing or invalid API key"}}


def _not_found(item_id: int) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Item {item_id} not found.")


@router.get("", response_model=ItemPage)
def list_items(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    q: Annotated[str | None, Query(max_length=100, description="Search name or URL")] = None,
) -> ItemPage:
    items, total = service.list_items(db, limit=limit, offset=offset, query=q)
    return ItemPage(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "",
    response_model=ItemRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[WriteAccess],
    responses=WRITE_ERRORS,
)
def create_item(data: ItemCreate, db: DbSession, response: Response) -> ItemRead:
    item = service.create_item(db, data)
    response.headers["Location"] = f"/items/{item.id}"
    return item


@router.get("/{item_id}", response_model=ItemRead, responses=NOT_FOUND)
def get_item(item_id: int, db: DbSession) -> ItemRead:
    item = service.get_item(db, item_id)
    if item is None:
        raise _not_found(item_id)
    return item


@router.patch(
    "/{item_id}",
    response_model=ItemRead,
    dependencies=[WriteAccess],
    responses={**NOT_FOUND, **WRITE_ERRORS},
)
def update_item(item_id: int, data: ItemUpdate, db: DbSession) -> ItemRead:
    item = service.update_item(db, item_id, data)
    if item is None:
        raise _not_found(item_id)
    return item


@router.delete(
    "/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[WriteAccess],
    responses={**NOT_FOUND, **WRITE_ERRORS},
)
def delete_item(item_id: int, db: DbSession) -> Response:
    if not service.delete_item(db, item_id):
        raise _not_found(item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{item_id}/prices",
    response_model=PriceRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[WriteAccess],
    responses={**NOT_FOUND, **WRITE_ERRORS},
)
def add_price(item_id: int, data: PriceCreate, db: DbSession) -> PriceRead:
    point = service.add_price(db, item_id, data)
    if point is None:
        raise _not_found(item_id)
    return PriceRead.model_validate(point)


@router.get("/{item_id}/prices", response_model=list[PriceRead], responses=NOT_FOUND)
def list_prices(
    item_id: int,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    since: Annotated[
        AwareDatetime | None, Query(description="Only prices seen at or after this time")
    ] = None,
) -> list[PriceRead]:
    if service.get_item(db, item_id) is None:
        raise _not_found(item_id)
    since_value: datetime | None = since
    return [
        PriceRead.model_validate(p)
        for p in service.list_prices(db, item_id, limit=limit, since=since_value)
    ]


@router.get("/{item_id}/stats", response_model=PriceStats, responses=NOT_FOUND)
def item_stats(
    item_id: int,
    db: DbSession,
    days: Annotated[int, Query(ge=1, le=365, description="Window size in days")] = 30,
) -> PriceStats:
    """Lowest, highest, average and latest price over the last `days` days."""
    item = db.get(Item, item_id)
    if item is None:
        raise _not_found(item_id)
    return get_stats(db, item, days=days)
