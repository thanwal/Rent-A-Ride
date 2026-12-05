# controllers/provider_routes.py
from datetime import datetime, timedelta, timezone
import jwt
from flask import Blueprint, request, jsonify
from werkzeug.security import check_password_hash

from config import Config
from controllers.auth_routes import token_required
from database.db_connection import redis_client
from database.repositories import (
    UserRepository, StandRepository, CycleRepository, TransactionRepository, AdminRepository
)
from models.users import Provider

provider_bp = Blueprint("provider", __name__, url_prefix="/api")


def to_utc_iso(dt):
    if not dt:
        return None
    return dt.isoformat() + ("Z" if dt.tzinfo is None else "")


# --- Provider Routes ---
@provider_bp.route("/provider/cycles", methods=["GET"])
@token_required("student")
def list_my_cycles():
    provider = UserRepository.get_by_id(request.user_id, cls=Provider)
    cycles = CycleRepository.get_by_owner(provider.student_id)
    return jsonify({
        "total_earnings": provider.total_earnings,
        "cycles": [
            {
                "cycle_id": c.cycle_id,
                "stand_id": c.stand_id,
                "status": c.status,
                "model_name": c.model_name,
                "frame_tag": c.frame_tag,
                "damage_note": c.damage_note
            }
            for c in cycles
        ]
    }), 200


@provider_bp.route("/provider/cycles", methods=["POST"])
@token_required("student")
def register_cycle():
    data = request.get_json() or {}
    stand_id = data.get("stand_id")
    model_name = str(data.get("model_name", "")).strip() or None
    frame_tag = str(data.get("frame_tag", "")).strip() or None

    stand = StandRepository.get_by_id(stand_id)
    if not stand:
        return jsonify({"error": "Cycle stand not found"}), 404

    try:
        stand.add_cycle()
        cycle = CycleRepository.create_cycle(
            owner_id=request.user_id,
            stand_id=stand.stand_id,
            model_name=model_name,
            frame_tag=frame_tag
        )
        StandRepository.update_inventory(stand)
        return jsonify({
            "message": "Cycle registered on MNIT network",
            "cycle_id": cycle.cycle_id,
            "stand_id": stand.stand_id
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@provider_bp.route("/provider/cycles/<int:cycle_id>/repair", methods=["PATCH"])
@token_required("student")
def mark_cycle_repaired(cycle_id):
    cycle = CycleRepository.get_by_id(cycle_id)
    if not cycle or cycle.owner_id != request.user_id:
        return jsonify({"error": "Cycle not found or unauthorized"}), 404

    if cycle.status != "Maintenance":
        return jsonify({"error": "Cycle is not currently in Maintenance"}), 400

    cycle.update_status("Available", new_stand_id=cycle.stand_id, damage_note=None)
    CycleRepository.update_cycle(cycle)
    return jsonify({"message": "Cycle marked as Available again"}), 200


@provider_bp.route("/provider/cycles/<int:cycle_id>/status", methods=["PATCH"])
@token_required("student")
def toggle_owner_cycle_status(cycle_id):
    data = request.get_json() or {}
    target_status = data.get("status")

    cycle = CycleRepository.get_by_id(cycle_id)
    if not cycle or cycle.owner_id != request.user_id:
        return jsonify({"error": "Cycle not found or unauthorized"}), 404

    if cycle.status == "In_Transit":
        return jsonify({"error": "Cannot change status while a student is actively renting this cycle"}), 400

    try:
        if target_status == "Owner_Use":
            if cycle.status in ("Available", "Maintenance") and cycle.stand_id:
                stand = StandRepository.get_by_id(cycle.stand_id)
                if stand and stand.current_inventory > 0:
                    stand.remove_cycle()
                    StandRepository.update_inventory(stand)

            cycle.update_status("Owner_Use", new_stand_id=None, damage_note=None)
            CycleRepository.update_cycle(cycle)
            return jsonify({"message": "Cycle switched to Personal Use (paused from renting)"}), 200

        elif target_status == "Available":
            stand_id = data.get("stand_id")
            stand = StandRepository.get_by_id(stand_id)
            if not stand:
                return jsonify({"error": "Select a valid stand to park your cycle"}), 404

            if cycle.status == "Owner_Use":
                stand.add_cycle()
                StandRepository.update_inventory(stand)

            cycle.update_status("Available", new_stand_id=stand.stand_id, damage_note=None)
            CycleRepository.update_cycle(cycle)
            return jsonify({"message": f"Cycle is now Available for rent at {stand.location_name}"}), 200

        return jsonify({"error": "Invalid target status"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@provider_bp.route("/provider/cycles/<int:cycle_id>", methods=["DELETE"])
@token_required("student")
def deregister_cycle(cycle_id):
    cycle = CycleRepository.get_by_id(cycle_id)
    if not cycle or cycle.owner_id != request.user_id:
        return jsonify({"error": "Cycle not found or unauthorized"}), 404

    if cycle.status == "In_Transit":
        return jsonify({"error": "Cannot deregister a cycle currently In_Transit"}), 400

    stand = StandRepository.get_by_id(cycle.stand_id)
    if stand and stand.current_inventory > 0:
        stand.remove_cycle()
        StandRepository.update_inventory(stand)

    CycleRepository.delete_cycle(cycle_id)
    return jsonify({"message": "Cycle deregistered successfully"}), 200


@provider_bp.route("/provider/rides", methods=["GET"])
@token_required("student")
def list_provider_rides():
    rows = TransactionRepository.get_rides_for_provider(request.user_id)
    rides = [
        {
            "transaction_id": r["transaction_id"],
            "cycle_id": r["cycle_id"],
            "model_name": r["model_name"],
            "frame_tag": r["frame_tag"],
            "pickup_stand": r["pickup_stand"] or "Unknown Stand",
            "dropoff_stand": r["dropoff_stand"] or ("In Transit" if r["status"] == "Ongoing" else "-"),
            "start_time": to_utc_iso(r["start_time"]),
            "end_time": to_utc_iso(r["end_time"]),
            "cost": float(r["cost"] or 0),
            "provider_share": round(float(r["cost"] or 0) * 0.80, 2),
            "status": r["status"],
            "damage_reported": bool(r["damage_reported"]),
            "damage_note": r["damage_note"]
        }
        for r in rows
    ]
    return jsonify({"rides": rides}), 200


# --- Admin Routes ---
@provider_bp.route("/admin/login", methods=["POST"])
def admin_login():
    data = request.get_json() or {}
    admin = AdminRepository.get_by_email(data.get("admin_email", "").strip().lower())
    if not admin or not check_password_hash(admin.password_hash, data.get("password", "")):
        return jsonify({"error": "Invalid admin credentials"}), 401

    exp = datetime.now(timezone.utc) + timedelta(seconds=Config.JWT_ACCESS_TOKEN_EXPIRES)
    token = jwt.encode(
        {"sub": str(admin.admin_id), "email": admin.admin_email, "role": "admin", "exp": exp},
        Config.JWT_SECRET_KEY,
        algorithm="HS256"
    )
    return jsonify({"token": token, "admin_email": admin.admin_email}), 200


@provider_bp.route("/admin/logout", methods=["POST"])
@token_required("admin")
def admin_logout():
    redis_client.setex(f"blacklist:{request.token}", Config.JWT_ACCESS_TOKEN_EXPIRES, "1")
    return jsonify({"message": "Admin logged out"}), 200


@provider_bp.route("/admin/overview", methods=["GET"])
@token_required("admin")
def admin_overview():
    stands = StandRepository.get_all()
    users = UserRepository.get_all_with_stats()
    cycles = CycleRepository.get_all_admin_view()

    return jsonify({
        "stands": [
            {
                "stand_id": s.stand_id,
                "location_name": s.location_name,
                "max_capacity": s.max_capacity,
                "current_inventory": s.current_inventory,
                "lat": s.lat,
                "lng": s.lng
            }
            for s in stands
        ],
        "users": [
            {
                "student_id": u["student_id"],
                "mnit_email": u["mnit_email"],
                "full_name": u["full_name"],
                "mobile_number": u["mobile_number"],
                "wallet_balance": float(u["wallet_balance"] or 0),
                "total_earnings": float(u["total_earnings"] or 0),
                "is_blocked": bool(u["is_blocked"]),
                "cycle_count": int(u["cycle_count"] or 0)
            }
            for u in users
        ],
        "cycles": [
            {
                "cycle_id": c["cycle_id"],
                "owner_id": c["owner_id"],
                "owner_email": c["owner_email"] or "MNIT Institute Fleet",
                "stand_id": c["stand_id"],
                "stand_name": c["stand_name"] or ("In Transit" if c["status"] == "In_Transit" else "With Owner"),
                "status": c["status"],
                "model_name": c["model_name"],
                "frame_tag": c["frame_tag"],
                "damage_note": c["damage_note"]
            }
            for c in cycles
        ]
    }), 200


@provider_bp.route("/admin/stands", methods=["POST"])
@token_required("admin")
def add_stand():
    data = request.get_json() or {}
    try:
        name = str(data.get("location_name", "")).strip()
        cap = int(data.get("max_capacity", 0))
        lat = float(data.get("lat"))
        lng = float(data.get("lng"))
        if not name or cap <= 0:
            return jsonify({"error": "Stand name and positive capacity are required"}), 400
        stand = StandRepository.create_stand(name, cap, lat, lng)
        return jsonify({"message": f"Stand '{stand.location_name}' created", "stand_id": stand.stand_id}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    
    
@provider_bp.route("/admin/stands/<int:stand_id>", methods=["PATCH"])
@token_required("admin")
def update_stand(stand_id):
    data = request.get_json() or {}
    stand = StandRepository.get_by_id(stand_id)
    if not stand:
        return jsonify({"error": "Stand not found"}), 404

    try:
        name = str(data.get("location_name", stand.location_name)).strip()
        cap = int(data.get("max_capacity", stand.max_capacity))
        lat = float(data.get("lat", stand.lat))
        lng = float(data.get("lng", stand.lng))

        if not name or cap <= 0:
            return jsonify({"error": "Stand name and positive capacity are required"}), 400
        if cap < stand.current_inventory:
            return jsonify({"error": f"Capacity cannot be less than current inventory ({stand.current_inventory})"}), 400

        updated = StandRepository.update_stand(stand_id, name, cap, lat, lng)
        return jsonify({"message": f"Stand '{updated.location_name}' updated"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@provider_bp.route("/admin/stands/<int:stand_id>", methods=["DELETE"])
@token_required("admin")
def delete_stand(stand_id):
    stand = StandRepository.get_by_id(stand_id)
    if not stand:
        return jsonify({"error": "Stand not found"}), 404

    if stand.current_inventory > 0:
        return jsonify({"error": f"Cannot delete '{stand.location_name}' while {stand.current_inventory} cycle(s) are parked there"}), 400

    try:
        StandRepository.delete_stand(stand_id)
        return jsonify({"message": f"Stand '{stand.location_name}' deleted"}), 200
    except Exception:
        return jsonify({
            "error": f"Cannot delete '{stand.location_name}' because past rental records reference it. Use Edit to fix its coordinates instead."
        }), 409


@provider_bp.route("/admin/cycles", methods=["POST"])
@token_required("admin")
def admin_add_campus_cycle():
    data = request.get_json() or {}
    stand_id = data.get("stand_id")
    model_name = str(data.get("model_name", "")).strip() or "MNIT Fleet 26T"
    frame_tag = str(data.get("frame_tag", "")).strip() or None

    stand = StandRepository.get_by_id(stand_id)
    if not stand:
        return jsonify({"error": "Target stand not found"}), 404

    try:
        stand.add_cycle()
        cycle = CycleRepository.create_cycle(
            owner_id=None,
            stand_id=stand.stand_id,
            model_name=model_name,
            frame_tag=frame_tag
        )
        StandRepository.update_inventory(stand)
        return jsonify({"message": f"Campus cycle #{cycle.cycle_id} deployed to {stand.location_name}"}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@provider_bp.route("/admin/cycles/<int:cycle_id>/repair", methods=["PATCH"])
@token_required("admin")
def admin_repair_cycle(cycle_id):
    cycle = CycleRepository.get_by_id(cycle_id)
    if not cycle:
        return jsonify({"error": "Cycle not found"}), 404
    if cycle.status != "Maintenance":
        return jsonify({"error": "Cycle is not in Maintenance"}), 400

    cycle.update_status("Available", new_stand_id=cycle.stand_id, damage_note=None)
    CycleRepository.update_cycle(cycle)
    return jsonify({"message": f"Cycle #{cycle.cycle_id} cleared from Maintenance"}), 200


@provider_bp.route("/admin/users/<int:student_id>/block", methods=["PATCH"])
@token_required("admin")
def toggle_block_user(student_id):
    data = request.get_json() or {}
    is_blocked = bool(data.get("is_blocked", True))
    UserRepository.set_blocked(student_id, is_blocked)
    return jsonify({
        "message": f"Student #{student_id} {'blocked' if is_blocked else 'unblocked'}"
    }), 200