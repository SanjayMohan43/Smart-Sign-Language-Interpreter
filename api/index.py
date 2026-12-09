"""Flask backend for Smart Sign Language Interpreter (Vercel + Localhost compatible)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from flask import Flask, jsonify, render_template, request, session

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import db  # noqa: E402

app = Flask(
    __name__,
    template_folder=str(ROOT_DIR / "templates"),
    static_folder=str(ROOT_DIR / "public"),
    static_url_path="",
)
app.secret_key = os.environ.get("SECRET_KEY", "smart-sign-language-interpreter-dev-key")

# Ensure SQLite DB is ready on startup
db.get_db_path()


@app.route("/")
def index():
    """Render the main Text-to-Avatar Sign Language Translator UI."""
    return render_template("index.html")


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok", **db.get_backend_status()})


@app.route("/translate", methods=["POST"])
def translate_text():
    """Translate input text into a sequence of sign language MP4 animations."""
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()
    dialect = str(data.get("dialect", "ASL")).strip().upper() or "ASL"

    result = db.translate_phrase_sequence(text, dialect=dialect)

    user_id = session.get("user_id")
    if user_id and text:
        db.record_history(user_id, text, result["dialect"], len(result["animations"]), direction="text_to_sign")

    return jsonify(result)


@app.route("/api/sign-vocabulary", methods=["GET"])
def sign_vocabulary():
    """Return sign metadata dictionary keyed by phrase for camera sign-to-text matching."""
    dialect = request.args.get("dialect", "ASL").strip().upper() or "ASL"
    mapping = db.get_sign_metadata_map(dialect=dialect)
    return jsonify({"dialect": dialect, "signs": mapping})


@app.route("/api/sign-to-text", methods=["POST"])
def sign_to_text():
    """Format recognized camera sign tokens into text/speech payload and optionally record history."""
    data = request.get_json(silent=True) or {}
    tokens = data.get("tokens") or []
    if not isinstance(tokens, list):
        tokens = []
    text = str(data.get("text", "")).strip()
    dialect = str(data.get("dialect", "ASL")).strip().upper() or "ASL"
    save_history = bool(data.get("save_history", False))

    result = db.build_sign_to_text_result(tokens=tokens, text=text, dialect=dialect)

    user_id = session.get("user_id")
    if save_history and user_id and result["text"]:
        db.record_history(
            user_id,
            result["text"],
            result["dialect"],
            len(result["tokens"]) or len(result["text"].split()),
            direction="sign_to_text",
        )

    return jsonify(result)


@app.route("/api/dictionary", methods=["GET", "POST"])
def dictionary_endpoint():
    """List sign dictionary entries or add/update a custom word-to-animation mapping."""
    if request.method == "GET":
        dialect = request.args.get("dialect", "ASL").upper()
        search = request.args.get("q", "")
        entries = db.list_dictionary(dialect=dialect, search=search)
        return jsonify({"dialect": dialect, "entries": entries})

    data = request.get_json(silent=True) or {}
    phrase = str(data.get("phrase", "")).strip()
    dialect = str(data.get("dialect", "ASL")).strip().upper()
    animation_file = str(data.get("animation_file", "default.mp4")).strip()
    description = str(data.get("description", "")).strip()

    try:
        entry = db.add_custom_mapping(
            phrase=phrase,
            dialect=dialect,
            animation_file=animation_file,
            description=description,
        )
        return jsonify({"entry": entry, "message": f"Saved mapping for '{entry['phrase']}'."}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/animations", methods=["GET"])
def list_available_animations():
    """Return available pre-rendered MP4 animation filenames for dictionary expansion."""
    anim_dir = ROOT_DIR / "public" / "static" / "animations"
    files = sorted(p.name for p in anim_dir.glob("*.mp4")) if anim_dir.exists() else []
    return jsonify({"animations": files})


@app.route("/api/register", methods=["POST"])
def register():
    """Create a user account for personalized dialect/history settings."""
    data = request.get_json(silent=True) or {}
    try:
        user = db.create_user(
            username=str(data.get("username", "")),
            email=str(data.get("email", "")),
            password=str(data.get("password", "")),
            preferred_dialect=str(data.get("preferred_dialect", "ASL")),
        )
        session["user_id"] = user["id"]
        return jsonify({"user": user}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/login", methods=["POST"])
def login():
    """Authenticate an existing user."""
    data = request.get_json(silent=True) or {}
    user = db.authenticate_user(
        identifier=str(data.get("identifier", "")),
        password=str(data.get("password", "")),
    )
    if not user:
        return jsonify({"error": "Invalid username/email or password."}), 401
    session["user_id"] = user["id"]
    return jsonify({"user": user})


@app.route("/api/logout", methods=["POST"])
def logout():
    """Clear current user session."""
    session.clear()
    return jsonify({"status": "logged_out"})


@app.route("/api/me", methods=["GET"])
def current_user():
    """Return logged-in user profile and recent translation history."""
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"user": None, "history": []})
    user = db.get_user_by_id(user_id)
    if not user:
        session.clear()
        return jsonify({"user": None, "history": []})
    history = db.get_user_history(user_id)
    return jsonify({"user": user, "history": history})


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
