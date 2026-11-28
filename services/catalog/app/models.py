"""Catalog domain tables: problems, topics, and their links (Research/Database.png)."""

from pydantic import BaseModel
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


class Problem(Base):
    __tablename__ = "problems"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(300), nullable=False)
    lc_id = Column(String(200), nullable=False, unique=True)
    lc_url = Column(String(500), nullable=False)
    difficulty = Column(String(10), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "difficulty IN ('Easy', 'Medium', 'Hard')",
            name="check_problem_difficulty",
        ),
    )

    topic_links = relationship("ProblemTopic", back_populates="problem")


class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    topic_name = Column(String(100), nullable=False, unique=True)

    problem_links = relationship("ProblemTopic", back_populates="topic")


class ProblemTopic(Base):
    __tablename__ = "problem_topics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    problem_id = Column(
        Integer,
        ForeignKey("problems.id", ondelete="CASCADE"),
        nullable=False,
    )
    topic_id = Column(
        Integer,
        ForeignKey("topics.id", ondelete="CASCADE"),
        nullable=False,
    )

    __table_args__ = (UniqueConstraint("problem_id", "topic_id"),)

    problem = relationship("Problem", back_populates="topic_links")
    topic = relationship("Topic", back_populates="problem_links")


class HealthCheck(Base):
    """Row /health updates to prove this service can write its own database."""

    __tablename__ = "health_check"

    id = Column(Integer, primary_key=True, autoincrement=False)
    checked_at = Column(DateTime, nullable=True)


# --- HTTP request/response bodies -------------------------------------------------


class PickProblemsBody(BaseModel):
    count: int
    topics: list[str]
    difficulty: str


class ProblemOut(BaseModel):
    id: int
    title: str
    slug: str
    url: str
    difficulty: str


class TopicOut(BaseModel):
    name: str
    slug: str


class FiltersOut(BaseModel):
    difficulties: list[str]
    topics: list[TopicOut]


class HealthOut(BaseModel):
    status: str
    db: str
    version: str


class ErrorOut(BaseModel):
    detail: str

