from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.catalog_client import CatalogUnavailable
from app.config import GIT_SHA
from app.database import get_db
from app.models import (
    CreateRoomModel,
    CreateRoomOut,
    ErrorOut,
    GetRoomModel,
    HealthOut,
    JoinRoomModel,
    JoinRoomOut,
    RoomStateOut,
    StartRoomModel,
    StartRoomOut,
)
from app.services import create_room, get_room, join_room, start_room

router = APIRouter()


class JoinRoomBody(BaseModel):
    username: str


class StartRoomBody(BaseModel):
    player_id: int


@router.post(
    "/rooms/create",
    response_model=CreateRoomOut,
    responses={
        400: {"model": ErrorOut, "description": "Invalid room settings or not enough problems"},
        502: {"model": ErrorOut, "description": "LeetCode API error"},
        503: {"model": ErrorOut, "description": "Problem catalog is unavailable"},
    },
)
def create_room_route(model: CreateRoomModel, db: Session = Depends(get_db)):
    try:
        return create_room(db, model)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except CatalogUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail="The problem catalog is unavailable right now. Try again in a moment.",
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post(
    "/rooms/{room_code}/join",
    response_model=JoinRoomOut,
    responses={
        400: {"model": ErrorOut, "description": "Room inactive, finished, or invalid username"},
        404: {"model": ErrorOut, "description": "Room not found"},
        502: {"model": ErrorOut, "description": "LeetCode API error"},
    },
)
def join_room_route(
    room_code: str,
    body: JoinRoomBody,
    db: Session = Depends(get_db),
):
    model = JoinRoomModel(username=body.username, room_code=room_code)
    try:
        return join_room(db, model)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post(
    "/rooms/{room_code}/start",
    response_model=StartRoomOut,
    responses={
        400: {"model": ErrorOut, "description": "Cannot start room"},
        404: {"model": ErrorOut, "description": "Room not found"},
    },
)
def start_room_route(
    room_code: str,
    body: StartRoomBody,
    db: Session = Depends(get_db),
):
    model = StartRoomModel(player_id=body.player_id, room_code=room_code)
    return start_room(db, model)


@router.get(
    "/rooms/{room_code}",
    response_model=RoomStateOut,
    responses={404: {"model": ErrorOut, "description": "Room not found"}},
)
def get_room_route(room_code: str, db: Session = Depends(get_db)):
    return get_room(db, GetRoomModel(room_code=room_code))


@router.get(
    "/health",
    response_model=HealthOut,
    responses={503: {"model": HealthOut, "description": "Cannot read and write its own database"}},
)
def health(db: Session = Depends(get_db)):
    try:
        now = datetime.now(UTC).replace(tzinfo=None)
        db.execute(text("UPDATE health_check SET checked_at = :now WHERE id = 1"), {"now": now})
        db.execute(text("SELECT checked_at FROM health_check WHERE id = 1")).one()
        db.commit()
        return {"status": "ok", "db": "ok", "version": GIT_SHA}
    except SQLAlchemyError:
        db.rollback()
        return JSONResponse(status_code=503, content={"status": "error", "db": "unavailable", "version": GIT_SHA})
