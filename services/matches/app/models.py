"""Matches domain tables: rooms, players, dealt problems, submissions."""

import enum

from pydantic import BaseModel, field_validator
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.common import DIFFICULTIES
from app.database import Base


class Player(Base):
    __tablename__ = "players"

    id = Column(Integer, primary_key=True, autoincrement=True)
    lc_user = Column(String(100), nullable=False, unique=True)

    hosted_rooms = relationship("Room", back_populates="host")
    room_links = relationship("RoomPlayer", back_populates="player")
    submissions = relationship("Submission", back_populates="player")


class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, autoincrement=True)
    room_code = Column(String(16), nullable=False, unique=True)
    host_id = Column(Integer, ForeignKey("players.id"), nullable=False)
    current_status = Column(String(20), nullable=False, default="Created")
    duration_min = Column(Integer, nullable=False, default=30)
    problem_count = Column(Integer, nullable=False, default=0)
    creation_time = Column(String(40), nullable=False)
    start_time = Column(String(40))
    end_time = Column(String(40))
    last_polled_at = Column(String(40))
    poll_error = Column(Text)

    __table_args__ = (
        CheckConstraint(
            "current_status IN ('Created', 'Active', 'Inactive', 'Finished')",
            name="check_room_status",
        ),
    )

    host = relationship("Player", back_populates="hosted_rooms")
    submissions = relationship("Submission", back_populates="room")
    room_players = relationship("RoomPlayer", back_populates="room")
    room_problems = relationship("RoomProblem", back_populates="room")


class RoomProblem(Base):
    """Problems dealt into a room (Dealt_Problems in Research/Database.png)."""

    __tablename__ = "room_problems"

    id = Column(Integer, primary_key=True, autoincrement=True)
    room_id = Column(
        Integer,
        ForeignKey("rooms.id", ondelete="CASCADE"),
        nullable=False,
    )
    # Catalog's problems.id. A plain ID, not a foreign key: the problems table
    # belongs to the catalog domain, so the link is checked in code instead.
    problem_id = Column(Integer, nullable=False)
    display_order = Column(Integer, nullable=False)

    __table_args__ = (
        UniqueConstraint("room_id", "problem_id"),
        UniqueConstraint("room_id", "display_order"),
    )

    room = relationship("Room", back_populates="room_problems")


class RoomPlayer(Base):
    __tablename__ = "room_players"

    id = Column(Integer, primary_key=True, autoincrement=True)
    room_id = Column(
        Integer,
        ForeignKey("rooms.id", ondelete="CASCADE"),
        nullable=False,
    )
    player_id = Column(
        Integer,
        ForeignKey("players.id", ondelete="CASCADE"),
        nullable=False,
    )
    joined_at = Column(String(40), nullable=False)
    score = Column(Integer, nullable=False, default=0)
    result = Column(String(20), nullable=False, default="Created")

    __table_args__ = (
        UniqueConstraint("room_id", "player_id"),
        CheckConstraint(
            "result IN ('Created', 'In_Progress', 'Winner', 'Loser')",
            name="check_room_player_result",
        ),
    )

    room = relationship("Room", back_populates="room_players")
    player = relationship("Player", back_populates="room_links")


class Submission(Base):
    __tablename__ = "submissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    room_id = Column(
        Integer,
        ForeignKey("rooms.id", ondelete="CASCADE"),
        nullable=False,
    )
    player_id = Column(
        Integer,
        ForeignKey("players.id", ondelete="CASCADE"),
        nullable=False,
    )
    # Catalog's problems.id, kept as a plain ID for the same reason as RoomProblem.
    problem_id = Column(Integer, nullable=False)
    submitted_at = Column(String(40), nullable=False)
    current_status = Column(String(20), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "current_status IN ('Accepted', 'Wrong_Answer', 'Time_Limit', 'Pending')",
            name="check_submission_status",
        ),
    )

    room = relationship("Room", back_populates="submissions")
    player = relationship("Player", back_populates="submissions")


class HealthCheck(Base):
    """Row /health updates to prove this service can write its own database."""

    __tablename__ = "health_check"

    id = Column(Integer, primary_key=True, autoincrement=False)
    checked_at = Column(DateTime, nullable=True)


class CreateRoomModel(BaseModel):
    host_username: str
    duration: int
    problem_count: int
    difficulty: str
    topics: list[str]

    @field_validator("host_username")
    @classmethod
    def host_username_present(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("host_username is required")
        return cleaned

    @field_validator("duration")
    @classmethod
    def duration_in_range(cls, value: int) -> int:
        if value < 1 or value > 180:
            raise ValueError("duration must be between 1 and 180 minutes")
        return value

    @field_validator("problem_count")
    @classmethod
    def problem_count_in_range(cls, value: int) -> int:
        if value < 1 or value > 10:
            raise ValueError("problem_count must be between 1 and 10")
        return value

    @field_validator("difficulty")
    @classmethod
    def difficulty_choice(cls, value: str) -> str:
        cleaned = value.strip().capitalize()
        if cleaned not in DIFFICULTIES:
            raise ValueError("difficulty must be Easy, Medium, or Hard")
        return cleaned

    @field_validator("topics")
    @classmethod
    def topics_present(cls, value: list[str]) -> list[str]:
        cleaned = []
        for topic in value:
            name = topic.strip()
            if name and name not in cleaned:
                cleaned.append(name)
        if not cleaned:
            raise ValueError("at least one topic is required")
        return cleaned


class JoinRoomModel(BaseModel):
    username: str
    room_code: str


class StartRoomModel(BaseModel):
    player_id: int
    room_code: str


class GetRoomModel(BaseModel):
    room_code: str


class RoomStatus(str, enum.Enum):
    CREATED = "Created"
    ACTIVE = "Active"
    INACTIVE = "Inactive"
    FINISHED = "Finished"


# --- HTTP response bodies --------------------------------------------------------


class CreateRoomOut(BaseModel):
    room_code: str
    room_id: int
    host_id: int


class JoinRoomOut(BaseModel):
    message: str
    room_code: str
    player_id: int


class StartRoomOut(BaseModel):
    message: str
    room_code: str
    start_time: str
    end_time: str


class RoomPlayerOut(BaseModel):
    player_id: int
    username: str
    score: int
    result: str


class RoomProblemOut(BaseModel):
    title: str
    slug: str
    url: str
    difficulty: str
    display_order: int


class RoomStateOut(BaseModel):
    room_code: str
    status: str
    start_time: str | None
    end_time: str | None
    problem_count: int
    players: list[RoomPlayerOut]
    problems: list[RoomProblemOut]
    problems_unavailable: bool


class HealthOut(BaseModel):
    status: str
    db: str
    version: str


class ErrorOut(BaseModel):
    detail: str

