"""Update the signed-in account."""
import re

from flask import Blueprint, g, jsonify, request
from sqlalchemy.exc import IntegrityError

from app import db, errors, limiter
from app.auth import bind_session, csrf_required, login_required
from app.models import User
from .auth import _check_password, _hash_password

bp = Blueprint("profile", __name__)


@bp.patch("/api/profile")
@login_required
@csrf_required
@limiter.limit("10 per minute")
def update_profile():
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or any(not isinstance(v, str) for v in body.values()):
        return errors.unprocessable("Data profil tidak valid.")
    user = g.user
    name = body.get("name", user.name).strip()
    phone = body.get("phone", user.phone).strip()
    if not 1 <= len(name) <= 100:
        return errors.unprocessable("Nama wajib 1-100 karakter.")
    if len(phone) > 20:
        return errors.unprocessable("Nomor HP maksimal 20 karakter.")

    email = body.get("email", "").strip()
    password = body.get("new_password", "")
    if "email" in body or "new_password" in body:
        if not _check_password(body.get("current_password", ""), user.password_hash):
            return errors.unprocessable("Kata sandi saat ini salah.")
    if "email" in body:
        if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+", email):
            return errors.unprocessable("Alamat email tidak valid.")
        if User.query.filter(User.id != user.id, db.or_(
                db.func.lower(User.username) == email.lower(),
                db.func.lower(User.contact) == email.lower())).first():
            return errors.conflict("Email sudah terdaftar.")
    if "new_password" in body:
        if len(password) < 8 or len(password.encode()) > 72:
            return errors.unprocessable("Kata sandi baru minimal 8 karakter dan maksimal 72 byte.")
        if password != body.get("password_confirmation"):
            return errors.unprocessable("Konfirmasi kata sandi tidak cocok.")

    user.name, user.phone = name, phone
    if email:
        user.username = user.contact = email
    if password:
        user.password_hash = _hash_password(password)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return errors.conflict("Email sudah terdaftar.")
    if password:
        bind_session(user)
    return jsonify({"user": user.safe_dict()})
