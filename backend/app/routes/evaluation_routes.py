"""Evaluation run persistence and reporting routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.auth.security import auth_required
from app.services.evaluation_service import (
    get_evaluation_run,
    list_evaluation_runs,
    save_evaluation_run,
)

evaluation_bp = Blueprint("evaluations", __name__, url_prefix="/api/evaluations")


@evaluation_bp.route("", methods=["GET"])
def list_runs_route():
    return jsonify({"runs": list_evaluation_runs()}), 200


@evaluation_bp.route("/<run_id>", methods=["GET"])
def get_run_route(run_id: str):
    return jsonify(get_evaluation_run(run_id)), 200


@evaluation_bp.route("", methods=["POST"])
@auth_required
def create_run_route():
    body = request.get_json(silent=True) or {}
    return jsonify(save_evaluation_run(body)), 201
