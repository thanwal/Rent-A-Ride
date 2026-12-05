# controllers/rental_routes.py
from flask import Blueprint, request, jsonify
from controllers.auth_routes import token_required
from database.repositories import (
    UserRepository, StandRepository, CycleRepository, TransactionRepository
)
from models.users import Renter, Provider

rental_bp = Blueprint("rentals", __name__, url_prefix="/api")


@rental_bp.route("/stands", methods=["GET"])
def get_stands():
    """Returns all MNIT stands with coordinates and live inventory for Leaflet.js."""
    stands = StandRepository.get_all()
    return jsonify([
        {
            "stand_id": s.stand_id,
            "location_name": s.location_name,
            "max_capacity": s.max_capacity,
            "current_inventory": s.current_inventory,
            "lat": s.lat,
            "lng": s.lng
        }
        for s in stands
    ]), 200


@rental_bp.route("/stands/<int:stand_id>/cycles", methods=["GET"])
def get_stand_cycles(stand_id):
    cycles = CycleRepository.get_available_at_stand(stand_id)
    return jsonify([
        {
            "cycle_id": c.cycle_id,
            "owner_id": c.owner_id,
            "status": c.status,
            "model_name": c.model_name,
            "frame_tag": c.frame_tag
        }
        for c in cycles
    ]), 200


@rental_bp.route("/rentals/active", methods=["GET"])
@token_required("student")
def get_active_rental():
    tx = TransactionRepository.get_active_by_renter(request.user_id)
    if not tx:
        return jsonify({"active_rental": None}), 200

    stand = StandRepository.get_by_id(tx.pickup_stand_id)
    return jsonify({
        "active_rental": {
            "transaction_id": tx.transaction_id,
            "cycle_id": tx.cycle_id,
            "pickup_stand_id": tx.pickup_stand_id,
            "pickup_stand": stand.location_name if stand else f"Stand #{tx.pickup_stand_id}",
            "start_time": tx.start_time.isoformat()
        }
    }), 200


@rental_bp.route("/rentals/history", methods=["GET"])
@token_required("student")
def get_rental_history():
    rows = TransactionRepository.get_history_by_renter(request.user_id)
    rides = [
        {
            "transaction_id": r["transaction_id"],
            "cycle_id": r["cycle_id"],
            "model_name": r["model_name"],
            "pickup_stand": r["pickup_stand"] or "Unknown Stand",
            "dropoff_stand": r["dropoff_stand"] or ("In Transit" if r["status"] == "Ongoing" else "-"),
            "start_time": r["start_time"].isoformat() if r["start_time"] else None,
            "end_time": r["end_time"].isoformat() if r["end_time"] else None,
            "cost": float(r["cost"] or 0),
            "status": r["status"],
            "damage_reported": bool(r["damage_reported"]),
            "damage_note": r["damage_note"]
        }
        for r in rows
    ]
    return jsonify({"rides": rides}), 200


@rental_bp.route("/rentals/rent", methods=["POST"])
@token_required("student")
def rent_cycle():
    data = request.get_json() or {}
    stand_id = data.get("stand_id")
    cycle_id = data.get("cycle_id")

    renter = UserRepository.get_by_id(request.user_id, cls=Renter)
    if not renter.can_rent(minimum_balance=20.0):
        return jsonify({"error": "Insufficient balance (min ₹20 required) or account blocked"}), 400

    if TransactionRepository.get_active_by_renter(renter.student_id):
        return jsonify({"error": "You already have an active cycle rental"}), 400

    stand = StandRepository.get_by_id(stand_id)
    cycle = CycleRepository.get_by_id(cycle_id)

    if not stand or not cycle or cycle.stand_id != stand.stand_id or cycle.status != "Available":
        return jsonify({"error": "Selected cycle is not available at this stand"}), 400

    try:
        stand.remove_cycle()
        cycle.update_status("In_Transit", new_stand_id=None)

        StandRepository.update_inventory(stand)
        CycleRepository.update_cycle(cycle)
        tx = TransactionRepository.create_transaction(renter.student_id, cycle.cycle_id, stand.stand_id)

        return jsonify({
            "message": "Cycle unlocked! ₹20 for first hour, ₹10/hr after.",
            "transaction_id": tx.transaction_id,
            "cycle_id": cycle.cycle_id,
            "pickup_stand": stand.location_name,
            "start_time": tx.start_time.isoformat()
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@rental_bp.route("/rentals/return", methods=["POST"])
@token_required("student")
def return_cycle():
    data = request.get_json() or {}
    dropoff_stand_id = data.get("dropoff_stand_id")
    damage_reported = bool(data.get("damage_reported", False))
    damage_note = str(data.get("damage_note", "")).strip() or None

    if damage_reported and not damage_note:
        return jsonify({"error": "Please describe the cycle damage before submitting."}), 400

    renter = UserRepository.get_by_id(request.user_id, cls=Renter)
    tx = TransactionRepository.get_active_by_renter(renter.student_id)
    if not tx:
        return jsonify({"error": "No active rental found"}), 404

    dropoff_stand = StandRepository.get_by_id(dropoff_stand_id)
    if not dropoff_stand:
        return jsonify({"error": "Invalid dropoff stand"}), 404

    cycle = CycleRepository.get_by_id(tx.cycle_id)

    try:
        dropoff_stand.add_cycle()
        tx.end_transaction(
            dropoff_stand.stand_id,
            damage_reported=damage_reported,
            damage_note=damage_note
        )
        fare = tx.calculate_fare()

        renter.deduct_fare(fare)

        # Flag cycle as Maintenance if damage was reported so next rider doesn't unlock it
        next_cycle_status = "Maintenance" if damage_reported else "Available"
        cycle.update_status(
            next_cycle_status,
            new_stand_id=dropoff_stand.stand_id,
            damage_note=damage_note if damage_reported else None
        )

        # Peer-to-Peer revenue share: credit 80% of fare to student Provider
        if cycle.owner_id and cycle.owner_id != renter.student_id:
            provider = UserRepository.get_by_id(cycle.owner_id, cls=Provider)
            if provider:
                provider.add_earnings(round(fare * 0.80, 2))
                UserRepository.update_balances(provider)

        StandRepository.update_inventory(dropoff_stand)
        CycleRepository.update_cycle(cycle)
        TransactionRepository.complete_transaction(tx)
        UserRepository.update_balances(renter)

        return jsonify({
            "message": "Cycle returned & damage report logged." if damage_reported else "Cycle returned successfully",
            "fare_charged": fare,
            "remaining_balance": renter.wallet_balance,
            "dropoff_stand": dropoff_stand.location_name,
            "damage_reported": damage_reported
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 400