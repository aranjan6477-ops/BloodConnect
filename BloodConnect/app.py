"""BloodConnect — premium web interface for the original donor-management project."""
import hmac
import os
import secrets
import sqlite3
from functools import wraps
from datetime import datetime

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from dotenv import load_dotenv
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import check_password_hash

load_dotenv()

import validators
from blood_compatibility import DISCLAIMER, get_compatible_donor_groups
from database import Donor, get_session, get_statistics, initialize_database, is_persistent_database_configured

app = Flask(__name__, static_folder="public", static_url_path="")
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.environ.get("VERCEL")),
    PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
)

try:
    initialize_database()
except Exception:
    # Let the platform display its normal startup error if DB setup is misconfigured.
    raise


def _safe_next(value):
    if value and value.startswith("/") and not value.startswith("//"):
        return value
    return url_for("admin_dashboard")


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_authenticated"):
            return redirect(url_for("admin_login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def _csrf_value():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@app.before_request
def protect_post_requests():
    if request.method == "POST":
        supplied = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        if not supplied or not expected or not hmac.compare_digest(supplied, expected):
            abort(400, description="Your form session expired. Refresh the page and try again.")


@app.context_processor
def inject_template_values():
    return {
        "csrf_token": _csrf_value,
        "blood_groups": validators.VALID_BLOOD_GROUPS,
        "current_year": datetime.now().year,
        "admin_logged_in": bool(session.get("admin_authenticated")),
        "persistent_db": is_persistent_database_configured(),
    }


def _validate_donor_form(form):
    fields = {
        "full_name": (validators.validate_name, form.get("full_name", "")),
        "age": (validators.validate_age, form.get("age", "")),
        "gender": (validators.validate_gender, form.get("gender", "")),
        "blood_group": (validators.validate_blood_group, form.get("blood_group", "")),
        "mobile": (validators.validate_mobile, form.get("mobile", "")),
        "email": (validators.validate_email, form.get("email", "")),
        "city": (validators.validate_city, form.get("city", "")),
        "state": (validators.validate_state, form.get("state", "")),
        "address": (validators.validate_address, form.get("address", "")),
        "last_donation_date": (validators.validate_date, form.get("last_donation_date", "")),
        "availability": (validators.validate_availability, form.get("availability", "Available")),
    }
    cleaned, errors = {}, {}
    for field, (validator, raw) in fields.items():
        valid, result = validator(raw)
        if valid:
            cleaned[field] = result
        else:
            errors[field] = result
    cleaned["public_listing"] = form.get("public_listing") == "on"
    if form.get("acknowledge") != "on":
        errors["acknowledge"] = "Please confirm that the information is accurate and read the platform notice."
    return cleaned, errors


def _donor_query(session_db, public_only=False, blood_group="", city="", availability=""):
    query = session_db.query(Donor)
    if public_only:
        query = query.filter(Donor.public_listing.is_(True))
    if blood_group:
        query = query.filter(Donor.blood_group == blood_group)
    if city:
        query = query.filter(Donor.city.ilike(f"%{city}%"))
    if availability:
        query = query.filter(Donor.availability == availability)
    return query.order_by(Donor.full_name.asc())


@app.route("/")
def home():
    db = get_session()
    try:
        stats = get_statistics(db)
        groups = dict(stats["by_group"])
        return render_template("index.html", stats=stats, group_counts=groups)
    finally:
        db.close()


@app.route("/register", methods=["GET", "POST"])
def register():
    form_data = {}
    if request.method == "POST":
        form_data = request.form.to_dict()
        cleaned, errors = _validate_donor_form(request.form)
        db = get_session()
        try:
            if not errors and db.query(Donor).filter_by(mobile=cleaned["mobile"]).first():
                errors["mobile"] = "This mobile number is already registered."
            if errors:
                for message in errors.values():
                    flash(message, "error")
                return render_template("register.html", form_data=form_data, errors=errors), 400
            donor = Donor(**cleaned)
            db.add(donor)
            db.commit()
            donor_id = donor.donor_id
            flash(f"Registration received successfully. Your reference ID is BC-{donor_id:04d}.", "success")
            return redirect(url_for("register"))
        except IntegrityError:
            db.rollback()
            flash("This mobile number is already registered. Please check the number or contact the administrator.", "error")
        except SQLAlchemyError:
            db.rollback()
            app.logger.exception("Donor registration failed")
            flash("We could not save your registration. Please try again later.", "error")
        finally:
            db.close()
    return render_template("register.html", form_data=form_data, errors={})


@app.route("/donors")
def donors():
    blood_group = request.args.get("blood_group", "").strip().upper()
    city = request.args.get("city", "").strip()[:50]
    availability = request.args.get("availability", "Available").strip()
    if blood_group and blood_group not in validators.VALID_BLOOD_GROUPS:
        blood_group = ""
    if availability not in ("", "Available", "Unavailable"):
        availability = "Available"
    db = get_session()
    try:
        records = _donor_query(db, public_only=True, blood_group=blood_group, city=city, availability=availability).limit(100).all()
        return render_template("donors.html", donors=records, filters={"blood_group": blood_group, "city": city, "availability": availability})
    finally:
        db.close()


@app.route("/compatibility", methods=["GET", "POST"])
def compatibility():
    recipient = ""
    compatible_groups = []
    matching_donors = []
    if request.method == "POST":
        valid, result = validators.validate_blood_group(request.form.get("recipient_group", ""))
        if not valid:
            flash(result, "error")
        else:
            recipient = result
            compatible_groups = get_compatible_donor_groups(recipient)
            db = get_session()
            try:
                matching_donors = _donor_query(db, public_only=True, availability="Available").filter(Donor.blood_group.in_(compatible_groups)).limit(100).all()
            finally:
                db.close()
    return render_template("compatibility.html", recipient=recipient, compatible_groups=compatible_groups, donors=matching_donors, disclaimer=DISCLAIMER)


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("admin_authenticated"):
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        username = os.environ.get("ADMIN_USERNAME", "admin")
        expected_username = request.form.get("username", "")
        supplied_password = request.form.get("password", "")
        password_hash = os.environ.get("ADMIN_PASSWORD_HASH", "")
        plain_password = os.environ.get("ADMIN_PASSWORD", "")
        password_ok = False
        if password_hash:
            try:
                password_ok = check_password_hash(password_hash, supplied_password)
            except (ValueError, TypeError):
                password_ok = False
        elif plain_password:
            password_ok = hmac.compare_digest(supplied_password, plain_password)
        if hmac.compare_digest(expected_username, username) and password_ok:
            session.clear()
            session["admin_authenticated"] = True
            session["csrf_token"] = secrets.token_urlsafe(32)
            session.permanent = True
            flash("Welcome back. Your admin session is active.", "success")
            return redirect(_safe_next(request.args.get("next") or request.form.get("next")))
        flash("Invalid credentials or admin credentials have not been configured.", "error")
    return render_template("admin_login.html")


@app.post("/admin/logout")
@admin_required
def admin_logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))


@app.route("/admin")
@app.route("/admin/")
@admin_required
def admin_dashboard():
    db = get_session()
    try:
        stats = get_statistics(db)
        records = db.query(Donor).order_by(Donor.donor_id.desc()).limit(8).all()
        return render_template("admin_dashboard.html", stats=stats, recent_donors=records)
    finally:
        db.close()


@app.route("/admin/donors")
@admin_required
def admin_donors():
    search = request.args.get("q", "").strip()[:80]
    db = get_session()
    try:
        query = db.query(Donor)
        if search:
            query = query.filter((Donor.full_name.ilike(f"%{search}%")) | (Donor.mobile.ilike(f"%{search}%")) | (Donor.city.ilike(f"%{search}%")))
        records = query.order_by(Donor.donor_id.desc()).limit(250).all()
        return render_template("admin_donors.html", donors=records, search=search)
    finally:
        db.close()


@app.route("/admin/donors/<int:donor_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_edit_donor(donor_id):
    db = get_session()
    try:
        donor = db.get(Donor, donor_id)
        if donor is None:
            abort(404)
        if request.method == "POST":
            form_data = request.form.to_dict()
            cleaned, errors = _validate_donor_form(request.form)
            duplicate = db.query(Donor).filter(Donor.mobile == cleaned.get("mobile", ""), Donor.donor_id != donor_id).first() if not errors else None
            if duplicate:
                errors["mobile"] = "This mobile number is already used by another donor."
            if errors:
                for message in errors.values():
                    flash(message, "error")
                return render_template("admin_edit.html", donor=donor, form_data=form_data, errors=errors), 400
            for key, value in cleaned.items():
                setattr(donor, key, value)
            db.commit()
            flash(f"Donor BC-{donor_id:04d} was updated.", "success")
            return redirect(url_for("admin_donors"))
        return render_template("admin_edit.html", donor=donor, form_data={}, errors={})
    except IntegrityError:
        db.rollback()
        flash("The mobile number is already registered.", "error")
        return redirect(url_for("admin_edit_donor", donor_id=donor_id))
    finally:
        db.close()


@app.post("/admin/donors/<int:donor_id>/delete")
@admin_required
def admin_delete_donor(donor_id):
    db = get_session()
    try:
        donor = db.get(Donor, donor_id)
        if donor is None:
            flash("Donor record was not found.", "error")
        else:
            db.delete(donor)
            db.commit()
            flash(f"Donor BC-{donor_id:04d} was deleted.", "success")
    finally:
        db.close()
    return redirect(url_for("admin_donors"))


@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", code=400, message=getattr(error, "description", "Please refresh the page and try again.")), 400


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="The page or donor record you requested could not be found."), 404


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=os.environ.get("FLASK_DEBUG") == "1")
