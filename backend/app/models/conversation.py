"""Conversation, message, and evaluation persistence models."""

from __future__ import annotations

from app.extensions import db
from app.models.user import utcnow


class Conversation(db.Model):
    __tablename__ = "conversations"

    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.String(36),
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(200), nullable=False, default="New Genie Order")
    context_json = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user = db.relationship("User", back_populates="conversations")
    messages = db.relationship(
        "ConversationMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ConversationMessage.created_at.asc()",
    )


class ConversationMessage(db.Model):
    __tablename__ = "conversation_messages"

    id = db.Column(db.String(36), primary_key=True)
    conversation_id = db.Column(
        db.String(36),
        db.ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = db.Column(db.String(24), nullable=False)  # user, assistant, tool, system
    content = db.Column(db.Text, nullable=False, default="")
    tool_trace = db.Column(db.JSON, nullable=True)
    metadata_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    conversation = db.relationship("Conversation", back_populates="messages")


class EvaluationRun(db.Model):
    __tablename__ = "evaluation_runs"

    id = db.Column(db.String(36), primary_key=True)
    mode = db.Column(db.String(64), nullable=False)  # deterministic | llm:<provider>:<model>
    total_tasks = db.Column(db.Integer, nullable=False, default=0)
    successful_tasks = db.Column(db.Integer, nullable=False, default=0)
    task_success_rate = db.Column(db.Float, nullable=False, default=0.0)
    constraint_violation_rate = db.Column(db.Float, nullable=False, default=0.0)
    metrics_json = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    results = db.relationship(
        "EvaluationResult", back_populates="run", cascade="all, delete-orphan"
    )


class EvaluationResult(db.Model):
    __tablename__ = "evaluation_results"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    run_id = db.Column(
        db.String(36),
        db.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    intent_id = db.Column(db.Integer, nullable=False)
    intent_text = db.Column(db.Text, nullable=False)
    passed = db.Column(db.Boolean, nullable=False, default=False)
    violations_json = db.Column(db.JSON, nullable=False, default=list)
    tool_calls_count = db.Column(db.Integer, nullable=False, default=0)
    latency_ms = db.Column(db.Float, nullable=False, default=0.0)
    details_json = db.Column(db.JSON, nullable=False, default=dict)

    run = db.relationship("EvaluationRun", back_populates="results")
