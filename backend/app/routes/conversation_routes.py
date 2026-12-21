"""Private per-user Genie conversation persistence routes."""

from __future__ import annotations

import uuid

from flask import Blueprint, jsonify, request

from app.auth.security import auth_required, get_current_user
from app.extensions import db
from app.models.conversation import Conversation, ConversationMessage
from app.services.delivery_service import ServiceError

conversation_bp = Blueprint("conversations", __name__, url_prefix="/api/conversations")


def _serialize_conversation(conv: Conversation, include_messages: bool = False) -> dict:
    data = {
        "id": conv.id,
        "title": conv.title,
        "context": conv.context_json or {},
        "created_at": conv.created_at.isoformat() if conv.created_at else None,
        "updated_at": conv.updated_at.isoformat() if conv.updated_at else None,
    }
    if include_messages:
        data["messages"] = [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "tool_trace": m.tool_trace,
                "metadata": m.metadata_json,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in conv.messages
        ]
    return data


@conversation_bp.route("", methods=["GET"])
@auth_required
def list_conversations():
    user = get_current_user()
    convs = (
        Conversation.query.filter_by(user_id=user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(50)
        .all()
    )
    return jsonify({"conversations": [_serialize_conversation(c) for c in convs]}), 200


@conversation_bp.route("", methods=["POST"])
@auth_required
def create_conversation():
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    conv = Conversation(
        id=str(uuid.uuid4()),
        user_id=user.id,
        title=str(body.get("title") or "New Genie Order")[:200],
        context_json=body.get("context") or {},
    )
    db.session.add(conv)
    db.session.commit()
    return jsonify(_serialize_conversation(conv, include_messages=True)), 201


@conversation_bp.route("/<conv_id>", methods=["GET"])
@auth_required
def get_conversation(conv_id: str):
    user = get_current_user()
    conv = db.session.get(Conversation, conv_id)
    if not conv:
        raise ServiceError("Conversation not found.", code="NOT_FOUND", status_code=404)
    if conv.user_id != user.id:
        raise ServiceError("Forbidden: cannot access another user's conversation.", code="FORBIDDEN", status_code=403)
    return jsonify(_serialize_conversation(conv, include_messages=True)), 200


@conversation_bp.route("/<conv_id>", methods=["PATCH", "PUT"])
@auth_required
def update_conversation(conv_id: str):
    user = get_current_user()
    conv = db.session.get(Conversation, conv_id)
    if not conv:
        raise ServiceError("Conversation not found.", code="NOT_FOUND", status_code=404)
    if conv.user_id != user.id:
        raise ServiceError("Forbidden: cannot update another user's conversation.", code="FORBIDDEN", status_code=403)
    body = request.get_json(silent=True) or {}
    if "title" in body and body["title"]:
        conv.title = str(body["title"])[:200]
    if "context" in body and isinstance(body["context"], dict):
        conv.context_json = body["context"]
    db.session.commit()
    return jsonify(_serialize_conversation(conv, include_messages=False)), 200


@conversation_bp.route("/<conv_id>/messages", methods=["POST"])
@auth_required
def add_message(conv_id: str):
    user = get_current_user()
    conv = db.session.get(Conversation, conv_id)
    if not conv:
        raise ServiceError("Conversation not found.", code="NOT_FOUND", status_code=404)
    if conv.user_id != user.id:
        raise ServiceError("Forbidden: cannot write to another user's conversation.", code="FORBIDDEN", status_code=403)
    body = request.get_json(silent=True) or {}
    role = str(body.get("role", "user"))
    if role not in {"user", "assistant", "tool", "system"}:
        return jsonify({"error": "Invalid message role.", "code": "VALIDATION_ERROR"}), 400
    msg = ConversationMessage(
        id=str(uuid.uuid4()),
        conversation_id=conv.id,
        role=role,
        content=str(body.get("content") or ""),
        tool_trace=body.get("tool_trace"),
        metadata_json=body.get("metadata"),
    )
    db.session.add(msg)
    if isinstance(body.get("context"), dict):
        conv.context_json = body["context"]
    db.session.commit()
    return jsonify(
        {
            "id": msg.id,
            "role": msg.role,
            "content": msg.content,
            "tool_trace": msg.tool_trace,
            "metadata": msg.metadata_json,
            "created_at": msg.created_at.isoformat() if msg.created_at else None,
        }
    ), 201


@conversation_bp.route("/<conv_id>", methods=["DELETE"])
@auth_required
def delete_conversation(conv_id: str):
    user = get_current_user()
    conv = db.session.get(Conversation, conv_id)
    if not conv:
        raise ServiceError("Conversation not found.", code="NOT_FOUND", status_code=404)
    if conv.user_id != user.id:
        raise ServiceError("Forbidden: cannot delete another user's conversation.", code="FORBIDDEN", status_code=403)
    db.session.delete(conv)
    db.session.commit()
    return jsonify({"message": "Conversation deleted."}), 200
