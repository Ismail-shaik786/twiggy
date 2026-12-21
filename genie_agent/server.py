"""Flask SSE HTTP service for Genie AI Agent (Service C, port 8002)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, request, stream_with_context
from flask_cors import CORS

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv(ROOT_DIR / ".env")

from genie_agent.agent import GenieAgent  # noqa: E402
from genie_agent.llm_providers import resolve_provider_config  # noqa: E402
from genie_agent.mcp_client import get_mcp_url  # noqa: E402


def create_genie_app() -> Flask:
    app = Flask(__name__)
    origins = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if o.strip()
    ]
    CORS(
        app,
        resources={r"/api/*": {"origins": origins}},
        supports_credentials=True,
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.route("/health", methods=["GET"])
    @app.route("/api/genie/status", methods=["GET"])
    def status():
        cfg = resolve_provider_config()
        return jsonify(
            {
                "status": "ok",
                "service": "twiggy-genie-agent",
                "mode": cfg["mode"],
                "provider": cfg["provider"],
                "model": cfg["model"],
                "mcp_server_url": get_mcp_url(),
            }
        )

    @app.route("/api/genie/chat", methods=["POST"])
    def chat_sse():
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "Authorization: Bearer <token> required.", "code": "UNAUTHORIZED"}), 401
        token = auth_header[len("Bearer ") :].strip()
        if not token:
            return jsonify({"error": "Empty Bearer token.", "code": "UNAUTHORIZED"}), 401

        body = request.get_json(silent=True) or {}
        message = str(body.get("message") or "").strip()
        if not message:
            return jsonify({"error": "Message cannot be empty.", "code": "VALIDATION_ERROR"}), 400
        conversation_id = body.get("conversation_id")
        persist = bool(body.get("persist", True))
        provider_override = body.get("provider")

        agent = GenieAgent(bearer_token=token, provider_override=provider_override)

        # If client asks for JSON instead of SSE
        if body.get("stream") is False or "application/json" in request.headers.get("Accept", "") and "text/event-stream" not in request.headers.get("Accept", ""):
            try:
                return jsonify(agent.run_turn(message, conversation_id=conversation_id, persist=persist)), 200
            except Exception as exc:
                return jsonify({"error": str(exc), "code": "GENIE_ERROR"}), 500

        def generate():
            try:
                for event_name, payload in agent.stream_turn(
                    message, conversation_id=conversation_id, persist=persist
                ):
                    yield f"event: {event_name}\ndata: {json.dumps(payload, default=str)}\n\n"
            except Exception as exc:
                yield f"event: error\ndata: {json.dumps({'error': str(exc)})}\n\n"

        return Response(
            stream_with_context(generate()),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    return app


app = create_genie_app()

if __name__ == "__main__":
    host = os.getenv("GENIE_HOST", "0.0.0.0")
    port = int(os.getenv("GENIE_PORT", "8002"))
    app.run(host=host, port=port, debug=False, threaded=True)
