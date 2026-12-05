# controllers/auth_routes.py
import random
import re
import smtplib
from email.message import EmailMessage
from datetime import datetime, timedelta, timezone
from functools import wraps
import jwt
from flask import Blueprint, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

from config import Config
from database.db_connection import redis_client
from database.repositories import UserRepository, AdminRepository
from models.users import Student

auth_bp = Blueprint("auth", __name__, url_prefix="/api")


def send_otp_email(recipient_email, otp):
    print(f"\n[OTP] Email: {recipient_email} -> OTP: {otp}\n")
    if Config.SMTP_EMAIL == "your_sender_email@gmail.com":
        return

    try:
        msg = EmailMessage()
        msg["Subject"] = "Rent-A-Ride MNIT - Verification OTP"
        msg["From"] = Config.SMTP_EMAIL
        msg["To"] = recipient_email
        msg.set_content(f"Your Rent-A-Ride MNIT verification code is: {otp}\n\nThis code expires in 5 minutes.")

        with smtplib.SMTP(Config.SMTP_SERVER, Config.SMTP_PORT, timeout=5) as server:
            server.starttls()
            server.login(Config.SMTP_EMAIL, Config.SMTP_PASSWORD)
            server.send_message(msg)
    except Exception as e:
        print(f"[SMTP FALLBACK] {e}")


def serialize_student(student: Student):
    return {
        "student_id": student.student_id,
        "mnit_email": student.mnit_email,
        "full_name": student.full_name,
        "mobile_number": student.mobile_number,
        "wallet_balance": student.wallet_balance,
        "total_earnings": student.total_earnings
    }


def token_required(role="student"):
    """JWT Middleware verifying token signature and Redis logout blacklist."""
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                return jsonify({"error": "Missing or invalid Authorization header"}), 401

            token = auth_header.split(" ")[1]
            if redis_client.get(f"blacklist:{token}"):
                return jsonify({"error": "Token has been revoked. Please log in again."}), 401

            try:
                payload = jwt.decode(token, Config.JWT_SECRET_KEY, algorithms=["HS256"])
                if payload.get("role") != role:
                    return jsonify({"error": "Unauthorized role"}), 403
                request.user_id = int(payload["sub"])
                request.token = token
            except jwt.ExpiredSignatureError:
                return jsonify({"error": "Token expired"}), 401
            except jwt.InvalidTokenError:
                return jsonify({"error": "Invalid token"}), 401

            return f(*args, **kwargs)
        return wrapper
    return decorator


@auth_bp.route("/auth/request-otp", methods=["POST"])
def request_otp():
    data = request.get_json() or {}
    email = data.get("mnit_email", "").strip().lower()

    if not re.match(r"^[a-zA-Z0-9._%+-]+@mnit\.ac\.in$", email):
        return jsonify({"error": "Must use a valid @mnit.ac.in email address"}), 400

    if UserRepository.get_by_email(email):
        return jsonify({"error": "Email already registered"}), 409

    otp = str(random.randint(100000, 999999))
    redis_client.setex(f"otp:{email}", 300, otp)
    send_otp_email(email, otp)

    return jsonify({"message": "OTP sent! Check your email or server console."}), 200


@auth_bp.route("/auth/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    email = data.get("mnit_email", "").strip().lower()
    password = data.get("password", "")
    otp = str(data.get("otp", "")).strip()

    saved_otp = redis_client.get(f"otp:{email}")
    if not saved_otp or saved_otp != otp:
        return jsonify({"error": "Invalid or expired OTP"}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400

    try:
        pw_hash = generate_password_hash(password)
        student = UserRepository.create_student(email, pw_hash)
        redis_client.delete(f"otp:{email}")
        return jsonify({
            "message": "Registration successful",
            "student_id": student.student_id,
            "mnit_email": student.mnit_email
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@auth_bp.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    email = data.get("mnit_email", "").strip().lower()
    password = data.get("password", "")

    student = UserRepository.get_by_email(email)
    if not student or not check_password_hash(student.password_hash, password):
        return jsonify({"error": "Invalid email or password"}), 401

    if student.is_blocked:
        return jsonify({"error": "Account is blocked by MNIT Admin"}), 403

    exp = datetime.now(timezone.utc) + timedelta(seconds=Config.JWT_ACCESS_TOKEN_EXPIRES)
    token = jwt.encode(
        {"sub": str(student.student_id), "email": student.mnit_email, "role": "student", "exp": exp},
        Config.JWT_SECRET_KEY,
        algorithm="HS256"
    )
    return jsonify({
        "token": token,
        "student": serialize_student(student)
    }), 200


@auth_bp.route("/auth/logout", methods=["POST"])
@token_required("student")
def logout():
    redis_client.setex(f"blacklist:{request.token}", Config.JWT_ACCESS_TOKEN_EXPIRES, "1")
    return jsonify({"message": "Logged out successfully"}), 200


@auth_bp.route("/users/me", methods=["GET"])
@token_required("student")
def get_my_profile():
    student = UserRepository.get_by_id(request.user_id, cls=Student)
    if not student:
        return jsonify({"error": "Student not found"}), 404
    return jsonify({"student": serialize_student(student)}), 200


@auth_bp.route("/users/profile", methods=["PATCH"])
@token_required("student")
def update_my_profile():
    data = request.get_json() or {}
    full_name = str(data.get("full_name", "")).strip()
    mobile_number = str(data.get("mobile_number", "")).strip()

    if not full_name:
        return jsonify({"error": "Full name is required"}), 400
    if not re.match(r"^[0-9]{10}$", mobile_number):
        return jsonify({"error": "Mobile number must be 10 digits"}), 400

    student = UserRepository.update_profile(request.user_id, full_name, mobile_number)
    return jsonify({
        "message": "Profile details saved",
        "student": serialize_student(student)
    }), 200


@auth_bp.route("/wallet/recharge", methods=["POST"])
@token_required("student")
def recharge_wallet():
    data = request.get_json() or {}
    try:
        amount = float(data.get("amount", 0))
        student = UserRepository.get_by_id(request.user_id, cls=Student)
        new_balance = student.recharge_wallet(amount)
        UserRepository.update_balances(student)
        return jsonify({"message": "Wallet recharged", "wallet_balance": new_balance}), 200
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    
@auth_bp.route("/auth/forgot-password", methods=["POST"])
def forgot_password():
    data = request.get_json() or {}
    email = data.get("mnit_email", "").strip().lower()

    if not re.match(r"^[a-zA-Z0-9._%+-]+@mnit\.ac\.in$", email):
        return jsonify({"error": "Must use a valid @mnit.ac.in email address"}), 400

    student = UserRepository.get_by_email(email)
    if not student:
        return jsonify({"error": "No account found with this MNIT email"}), 404

    otp = str(random.randint(100000, 999999))
    redis_client.setex(f"reset_otp:{email}", 300, otp)
    send_otp_email(email, otp)

    return jsonify({"message": "Password reset OTP sent! Check your email or server console."}), 200


@auth_bp.route("/auth/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json() or {}
    email = data.get("mnit_email", "").strip().lower()
    otp = str(data.get("otp", "")).strip()
    new_password = data.get("new_password", "")

    saved_otp = redis_client.get(f"reset_otp:{email}")
    if not saved_otp or saved_otp != otp:
        return jsonify({"error": "Invalid or expired reset OTP"}), 400

    if len(new_password) < 6:
        return jsonify({"error": "New password must be at least 6 characters"}), 400

    student = UserRepository.get_by_email(email)
    if not student:
        return jsonify({"error": "Student account not found"}), 404

    UserRepository.update_password(student.student_id, generate_password_hash(new_password))
    redis_client.delete(f"reset_otp:{email}")
    return jsonify({"message": "Password reset successful! Please log in."}), 200