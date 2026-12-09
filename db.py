"""Database layer (Supabase REST + SQLite fallback) for Smart Sign Language Interpreter."""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
SEED_DB_PATH = BASE_DIR / "sign_language.db"
_SUPABASE_SEEDED = False


class SupabaseTableMissingError(RuntimeError):
    """Raised when Supabase is reachable but required tables do not exist yet."""


class SupabaseConflictError(RuntimeError):
    """Raised when a Supabase insert violates a unique constraint."""


def _load_local_env() -> None:
    """Populate os.environ from .env without overriding already-set variables."""
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


_load_local_env()


def _get_supabase_config() -> tuple[str, str] | None:
    """Return normalized (supabase_url, service_or_anon_key) if configured."""
    raw_url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    key = (
        os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or os.environ.get("SUPABASE_KEY")
        or os.environ.get("SUPABASE_ANON_KEY")
        or ""
    ).strip()
    if not raw_url or not key:
        return None
    if "." not in raw_url and not raw_url.startswith("http"):
        raw_url = f"https://{raw_url}.supabase.co"
    elif not raw_url.startswith("http"):
        raw_url = f"https://{raw_url}"
    return raw_url, key


def _supabase_request(
    method: str,
    path: str,
    payload: Any = None,
    extra_headers: dict[str, str] | None = None,
) -> Any:
    """Execute a JSON request against Supabase PostgREST."""
    cfg = _get_supabase_config()
    if not cfg:
        raise RuntimeError("Supabase is not configured.")
    base_url, api_key = cfg

    headers: dict[str, str] = {
        "apikey": api_key,
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }
    data_bytes: bytes | None = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data_bytes = json.dumps(payload).encode("utf-8")
    if extra_headers:
        headers.update(extra_headers)

    req = urllib.request.Request(
        f"{base_url}/rest/v1/{path.lstrip('/')}",
        data=data_bytes,
        headers=headers,
        method=method.upper(),
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            body = resp.read().decode("utf-8").strip()
            return json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        if exc.code == 404 or "PGRST205" in err_body or "Could not find the table" in err_body:
            raise SupabaseTableMissingError(err_body) from exc
        if exc.code == 409 or '"23505"' in err_body or "duplicate key" in err_body.lower():
            raise SupabaseConflictError(err_body) from exc
        raise RuntimeError(f"Supabase HTTP {exc.code}: {err_body}") from exc


def _supabase_ensure_seeded() -> bool:
    """Ensure Supabase sign_mappings table exists and has initial seed data."""
    global _SUPABASE_SEEDED
    if not _get_supabase_config():
        return False
    if _SUPABASE_SEEDED:
        return True

    try:
        existing = _supabase_request("GET", "sign_mappings?select=id&limit=1")
        if not existing:
            rows = [
                {
                    "phrase": phrase,
                    "dialect": dialect,
                    "animation_file": anim,
                    "thumbnail_file": thumb,
                    "category": category,
                    "description": desc,
                    "is_custom": 0,
                }
                for phrase, dialect, anim, thumb, category, desc in _build_seed_rows()
            ]
            _supabase_request(
                "POST",
                "sign_mappings?on_conflict=phrase,dialect",
                payload=rows,
                extra_headers={"Prefer": "resolution=ignore-duplicates,return=minimal"},
            )
        _SUPABASE_SEEDED = True
        return True
    except (SupabaseTableMissingError, urllib.error.URLError, TimeoutError, OSError):
        return False


def get_backend_status() -> dict[str, Any]:
    """Report which database backend is currently active."""
    cfg = _get_supabase_config()
    if not cfg:
        return {"backend": "sqlite", "supabase_configured": False}
    if _supabase_ensure_seeded():
        return {"backend": "supabase", "supabase_configured": True, "url": cfg[0]}
    return {
        "backend": "sqlite",
        "supabase_configured": True,
        "url": cfg[0],
        "note": "Supabase tables missing or unreachable; run supabase_schema.sql in Supabase SQL Editor.",
    }

# Core words & multi-word phrases with dedicated MP4 avatar animations
CORE_SIGNS: list[tuple[str, str, str, str, str]] = [
    # (phrase, dialect, animation_file, category, description)
    ("hello", "ASL", "hello.mp4", "greetings", "Open palm raised near forehead and moved outward in a friendly wave."),
    ("hi", "ASL", "hello.mp4", "greetings", "Friendly raised open-hand greeting wave."),
    ("welcome", "ASL", "welcome.mp4", "greetings", "Open hand sweeps inward toward the chest in a welcoming motion."),
    ("goodbye", "ASL", "goodbye.mp4", "greetings", "Open hand fingers fold down and back up in a farewell wave."),
    ("bye", "ASL", "goodbye.mp4", "greetings", "Open hand farewell wave."),
    ("thank you", "ASL", "thank_you.mp4", "courtesy", "Flat fingertips touch the chin and extend smoothly forward."),
    ("thanks", "ASL", "thank_you.mp4", "courtesy", "Flat fingertips move forward from the chin."),
    ("please", "ASL", "please.mp4", "courtesy", "Open palm rests on the chest and moves in a gentle circle."),
    ("sorry", "ASL", "sorry.mp4", "courtesy", "Closed fist circles gently over the center of the chest."),
    ("yes", "ASL", "yes.mp4", "responses", "Closed fist nods forward like a nodding head."),
    ("no", "ASL", "no.mp4", "responses", "Index and middle fingers tap closed against the thumb."),
    ("help", "ASL", "help.mp4", "essential", "Thumbs-up fist rests on the opposite open palm and lifts upward."),
    ("good", "ASL", "good.mp4", "common", "Flat hand moves down from the chin into the opposite open palm."),
    ("morning", "ASL", "morning.mp4", "common", "Flat hand rises upward from the crook of the opposite arm like sunrise."),
    ("good morning", "ASL", "good_morning.mp4", "greetings", "Chin-to-palm 'good' followed by rising 'morning' gesture."),
    ("how are you", "ASL", "how_are_you.mp4", "greetings", "Curved hands rotate forward, then index finger points outward."),
    ("name", "ASL", "name.mp4", "common", "Two-fingered 'H' hands tap gently across one another."),
    ("water", "ASL", "water.mp4", "daily", "'W' handshape taps lightly against the chin."),
    ("food", "ASL", "food.mp4", "daily", "Flattened 'O' fingertips tap toward the mouth."),
    ("eat", "ASL", "food.mp4", "daily", "Flattened 'O' fingertips tap toward the mouth."),
    ("friend", "ASL", "friend.mp4", "social", "Hooked index fingers link together and alternate."),
    ("family", "ASL", "family.mp4", "social", "'F' hands circle outward until pinky sides meet."),
    ("love", "ASL", "love.mp4", "social", "Arms cross snugly over the chest in an embrace."),
    ("learn", "ASL", "learn.mp4", "education", "Fingertips lift knowledge from open palm up toward the forehead."),
    ("school", "ASL", "school.mp4", "education", "Open hands clap twice rhythmically."),
    ("understand", "ASL", "understand.mp4", "education", "Index finger flicks upward beside the forehead like a lightbulb."),
    ("stop", "ASL", "stop.mp4", "essential", "Flat hand edge strikes firmly onto the opposite open palm."),
    ("wait", "ASL", "wait.mp4", "essential", "Wiggling fingers held steady with palms facing upward."),
    ("repeat", "ASL", "repeat.mp4", "essential", "Curved hand arcs forward into the opposite open palm."),
    ("doctor", "ASL", "doctor.mp4", "healthcare", "Curved 'D' fingertips tap the inside wrist pulse point."),
    ("hospital", "ASL", "hospital.mp4", "healthcare", "'H' fingers trace a cross on the upper arm."),
    ("emergency", "ASL", "emergency.mp4", "healthcare", "'E' hand shakes briskly side-to-side to signal urgency."),
    ("default", "ASL", "default.mp4", "system", "Neutral ready pose when no specific gesture is matched."),
]

# ISL (Indian Sign Language) dialect entries supporting multi-dialect scalability
ISL_SIGNS: list[tuple[str, str, str, str, str]] = [
    ("hello", "ISL", "hello.mp4", "greetings", "ISL greeting: open palm raised beside the head."),
    ("namaste", "ISL", "welcome.mp4", "greetings", "ISL respectful greeting with welcoming hand motion."),
    ("welcome", "ISL", "welcome.mp4", "greetings", "ISL welcoming gesture sweeping inward."),
    ("thank you", "ISL", "thank_you.mp4", "courtesy", "ISL expression of gratitude from chin outward."),
    ("help", "ISL", "help.mp4", "essential", "ISL support sign lifting closed fist on open palm."),
    ("please", "ISL", "please.mp4", "courtesy", "ISL polite request palm circle on chest."),
    ("sorry", "ISL", "sorry.mp4", "courtesy", "ISL apology circular fist gesture."),
    ("yes", "ISL", "yes.mp4", "responses", "ISL affirmative nodding fist."),
    ("no", "ISL", "no.mp4", "responses", "ISL negative finger snap/shake."),
    ("water", "ISL", "water.mp4", "daily", "ISL water sign near mouth/chin."),
    ("doctor", "ISL", "doctor.mp4", "healthcare", "ISL doctor pulse-check sign on wrist."),
    ("emergency", "ISL", "emergency.mp4", "healthcare", "ISL urgent alert hand shake."),
    ("default", "ISL", "default.mp4", "system", "Neutral ready pose."),
]


def get_db_path() -> Path:
    """Return a writable SQLite path for both local dev and Vercel serverless."""
    is_vercel = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
    if is_vercel or not os.access(BASE_DIR, os.W_OK):
        tmp_db = Path("/tmp/sign_language.db")
        if not tmp_db.exists():
            if SEED_DB_PATH.exists():
                shutil.copy2(SEED_DB_PATH, tmp_db)
            else:
                init_db(tmp_db)
        return tmp_db

    if not SEED_DB_PATH.exists():
        init_db(SEED_DB_PATH)
    return SEED_DB_PATH


def _ensure_history_direction_column(conn: sqlite3.Connection) -> None:
    """Add direction column to translation_history on existing databases if missing."""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(translation_history)").fetchall()}
    if "direction" not in cols:
        conn.execute(
            "ALTER TABLE translation_history ADD COLUMN direction TEXT NOT NULL DEFAULT 'text_to_sign'"
        )


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with row dictionary access."""
    target = db_path or get_db_path()
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _build_seed_rows() -> list[tuple[str, str, str, str, str, str]]:
    """Build complete seed tuples: (phrase, dialect, animation_file, thumbnail_file, category, description)."""
    rows: list[tuple[str, str, str, str, str, str]] = []
    for phrase, dialect, anim, category, desc in CORE_SIGNS + ISL_SIGNS:
        thumb = anim.replace(".mp4", ".png")
        rows.append((phrase, dialect, anim, thumb, category, desc))

    # Add A-Z and 0-9 fingerspelling entries for both ASL and ISL
    for dialect in ("ASL", "ISL"):
        for ch in "abcdefghijklmnopqrstuvwxyz":
            rows.append((
                ch,
                dialect,
                f"{ch}.mp4",
                f"{ch}.png",
                "alphabet",
                f"{dialect} manual alphabet fingerspelling for letter '{ch.upper()}'.",
            ))
        for digit in "0123456789":
            rows.append((
                digit,
                dialect,
                f"{digit}.mp4",
                f"{digit}.png",
                "number",
                f"{dialect} number sign for '{digit}'.",
            ))
    return rows


def init_db(db_path: Path | None = None) -> Path:
    """Create tables and populate default sign mappings if empty."""
    target = db_path or SEED_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sign_mappings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phrase TEXT NOT NULL,
                dialect TEXT NOT NULL DEFAULT 'ASL',
                animation_file TEXT NOT NULL,
                thumbnail_file TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'general',
                description TEXT NOT NULL DEFAULT '',
                is_custom INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(phrase, dialect)
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                preferred_dialect TEXT NOT NULL DEFAULT 'ASL',
                playback_speed REAL NOT NULL DEFAULT 1.0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS translation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                input_text TEXT NOT NULL,
                dialect TEXT NOT NULL DEFAULT 'ASL',
                animation_count INTEGER NOT NULL DEFAULT 0,
                direction TEXT NOT NULL DEFAULT 'text_to_sign',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
            """
        )
        _ensure_history_direction_column(conn)

        seed_rows = _build_seed_rows()
        conn.executemany(
            """
            INSERT OR IGNORE INTO sign_mappings
                (phrase, dialect, animation_file, thumbnail_file, category, description, is_custom)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            """,
            seed_rows,
        )
        conn.commit()
    finally:
        conn.close()
    return target


def _normalize_words(text: str) -> list[str]:
    """Extract alphanumeric words in lowercase while keeping apostrophes stripped cleanly."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return [tok for tok in cleaned.split() if tok]


def _fetch_dialect_mappings(dialect: str) -> dict[str, dict[str, Any]]:
    """Fetch phrase->metadata dictionary for dialect with ASL fallback."""
    clean_dialect = dialect.upper() if dialect and dialect.upper() in ("ASL", "ISL") else "ASL"

    if _supabase_ensure_seeded():
        cols = "phrase,dialect,animation_file,thumbnail_file,category,description,is_custom"
        asl_rows = _supabase_request("GET", f"sign_mappings?dialect=eq.ASL&select={cols}") or []
        dialect_rows = (
            _supabase_request(
                "GET",
                f"sign_mappings?dialect=eq.{urllib.parse.quote(clean_dialect)}&select={cols}",
            )
            or []
            if clean_dialect != "ASL"
            else []
        )
    else:
        conn = get_connection()
        try:
            asl_rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT phrase, dialect, animation_file, thumbnail_file, category, description, is_custom FROM sign_mappings WHERE dialect = 'ASL'"
                ).fetchall()
            ]
            dialect_rows = (
                [
                    dict(r)
                    for r in conn.execute(
                        "SELECT phrase, dialect, animation_file, thumbnail_file, category, description, is_custom FROM sign_mappings WHERE dialect = ?",
                        (clean_dialect,),
                    ).fetchall()
                ]
                if clean_dialect != "ASL"
                else []
            )
        finally:
            conn.close()

    mapping: dict[str, dict[str, Any]] = {}
    for r in asl_rows:
        mapping[r["phrase"].lower()] = dict(r)
    for r in dialect_rows:
        mapping[r["phrase"].lower()] = dict(r)
    return mapping


def translate_phrase_sequence(text: str, dialect: str = "ASL") -> dict[str, Any]:
    """Translate input text into sequential sign animation items.

    Matches longest multi-word phrases first, then single words, and falls back to
    character-by-character fingerspelling (A-Z, 0-9) or default.mp4.
    """
    dialect = dialect.upper() if dialect else "ASL"
    if dialect not in ("ASL", "ISL"):
        dialect = "ASL"

    words = _normalize_words(text)
    if not words:
        return {"text": text, "dialect": dialect, "animations": [], "items": []}

    mapping = _fetch_dialect_mappings(dialect)

    max_phrase_len = max((len(k.split()) for k in mapping), default=1)
    items: list[dict[str, Any]] = []
    animations: list[str] = []

    i = 0
    while i < len(words):
        matched_len = 0
        matched_key = ""

        # Greedy longest-phrase match (e.g. "thank you", "good morning", "how are you")
        for span in range(min(max_phrase_len, len(words) - i), 0, -1):
            candidate = " ".join(words[i : i + span])
            if candidate in mapping and not (span == 1 and len(candidate) == 1 and mapping[candidate]["category"] in ("alphabet", "number")):
                matched_len = span
                matched_key = candidate
                break
            if span == 1 and candidate in mapping:
                matched_len = 1
                matched_key = candidate
                break

        if matched_len > 0:
            entry = mapping[matched_key]
            anim_file = entry["animation_file"]
            thumb_file = entry["thumbnail_file"]
            sign_type = "phrase" if matched_len > 1 else (
                entry["category"] if entry["category"] in ("alphabet", "number") else "word"
            )
            animations.append(anim_file)
            items.append({
                "token": matched_key,
                "display": matched_key.upper(),
                "file": anim_file,
                "url": f"/static/animations/{anim_file}",
                "thumbnail": f"/static/thumbnails/{thumb_file}",
                "type": sign_type,
                "category": entry["category"],
                "description": entry["description"],
            })
            i += matched_len
        else:
            # Fingerspell unknown word character-by-character
            word = words[i]
            for ch in word:
                entry = mapping.get(ch) or mapping.get("default")
                anim_file = entry["animation_file"] if entry else "default.mp4"
                thumb_file = entry["thumbnail_file"] if entry else "default.png"
                animations.append(anim_file)
                items.append({
                    "token": ch,
                    "display": ch.upper(),
                    "source_word": word.upper(),
                    "file": anim_file,
                    "url": f"/static/animations/{anim_file}",
                    "thumbnail": f"/static/thumbnails/{thumb_file}",
                    "type": "fingerspell",
                    "category": "alphabet" if ch.isalpha() else "number",
                    "description": entry["description"] if entry else f"Fingerspell '{ch.upper()}'",
                })
            i += 1

    return {
        "text": text,
        "dialect": dialect,
        "animations": animations,
        "items": items,
    }


def list_dictionary(dialect: str = "ASL", search: str = "") -> list[dict[str, Any]]:
    """Return dictionary mappings ordered with words/phrases first, then alphabet/numbers."""
    clean_dialect = dialect.upper() if dialect else "ASL"
    if _supabase_ensure_seeded():
        cols = "id,phrase,dialect,animation_file,thumbnail_file,category,description,is_custom"
        rows = (
            _supabase_request(
                "GET",
                f"sign_mappings?dialect=eq.{urllib.parse.quote(clean_dialect)}&select={cols}",
            )
            or []
        )
        needle = search.strip().lower()
        if needle:
            rows = [
                r
                for r in rows
                if needle in r["phrase"].lower() or needle in r["category"].lower()
            ]
        rows.sort(
            key=lambda r: (
                -int(r.get("is_custom", 0)),
                1 if r.get("category") in ("alphabet", "number", "system") else 0,
                r.get("phrase", "").lower(),
            )
        )
        return rows

    conn = get_connection()
    try:
        query = """
            SELECT id, phrase, dialect, animation_file, thumbnail_file, category, description, is_custom
            FROM sign_mappings
            WHERE dialect = ?
        """
        params: list[Any] = [clean_dialect]
        if search.strip():
            query += " AND (LOWER(phrase) LIKE ? OR LOWER(category) LIKE ?)"
            like = f"%{search.strip().lower()}%"
            params.extend([like, like])
        query += """
            ORDER BY
                is_custom DESC,
                CASE WHEN category IN ('alphabet', 'number', 'system') THEN 1 ELSE 0 END ASC,
                phrase ASC
        """
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def add_custom_mapping(
    phrase: str,
    dialect: str,
    animation_file: str,
    description: str = "",
    category: str = "custom",
) -> dict[str, Any]:
    """Insert or update a custom phrase-to-animation mapping."""
    clean_phrase = " ".join(_normalize_words(phrase))
    if not clean_phrase:
        raise ValueError("Phrase must contain at least one alphanumeric word.")
    clean_dialect = dialect.upper() if dialect in ("ASL", "ISL") else "ASL"
    clean_anim = os.path.basename(animation_file.strip()) or "default.mp4"
    if not clean_anim.endswith(".mp4"):
        clean_anim += ".mp4"
    clean_thumb = clean_anim.replace(".mp4", ".png")
    clean_desc = description.strip() or f"Custom mapping for '{clean_phrase}' using {clean_anim}."

    if _supabase_ensure_seeded():
        inserted = _supabase_request(
            "POST",
            "sign_mappings?on_conflict=phrase,dialect",
            payload={
                "phrase": clean_phrase,
                "dialect": clean_dialect,
                "animation_file": clean_anim,
                "thumbnail_file": clean_thumb,
                "category": category,
                "description": clean_desc,
                "is_custom": 1,
            },
            extra_headers={"Prefer": "resolution=merge-duplicates,return=representation"},
        )
        return inserted[0]

    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO sign_mappings
                (phrase, dialect, animation_file, thumbnail_file, category, description, is_custom)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            ON CONFLICT(phrase, dialect) DO UPDATE SET
                animation_file = excluded.animation_file,
                thumbnail_file = excluded.thumbnail_file,
                category = excluded.category,
                description = excluded.description,
                is_custom = 1
            """,
            (clean_phrase, clean_dialect, clean_anim, clean_thumb, category, clean_desc),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM sign_mappings WHERE phrase = ? AND dialect = ?",
            (clean_phrase, clean_dialect),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def create_user(username: str, email: str, password: str, preferred_dialect: str = "ASL") -> dict[str, Any]:
    """Register a new user account."""
    clean_user = username.strip()
    clean_email = email.strip().lower()
    if len(clean_user) < 2 or not clean_email or len(password) < 4:
        raise ValueError("Username (min 2 chars), valid email, and password (min 4 chars) are required.")

    pw_hash = generate_password_hash(password)
    dialect = preferred_dialect.upper() if preferred_dialect in ("ASL", "ISL") else "ASL"

    if _supabase_ensure_seeded():
        try:
            inserted = _supabase_request(
                "POST",
                "users?select=id,username,email,preferred_dialect,playback_speed",
                payload={
                    "username": clean_user,
                    "email": clean_email,
                    "password_hash": pw_hash,
                    "preferred_dialect": dialect,
                    "playback_speed": 1.0,
                },
                extra_headers={"Prefer": "return=representation"},
            )
            return inserted[0]
        except SupabaseConflictError as exc:
            raise ValueError("Username or email is already registered.") from exc

    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO users (username, email, password_hash, preferred_dialect)
            VALUES (?, ?, ?, ?)
            """,
            (clean_user, clean_email, pw_hash, dialect),
        )
        conn.commit()
        row = conn.execute(
            "SELECT id, username, email, preferred_dialect, playback_speed FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()
        return dict(row)
    except sqlite3.IntegrityError as exc:
        raise ValueError("Username or email is already registered.") from exc
    finally:
        conn.close()


def authenticate_user(identifier: str, password: str) -> dict[str, Any] | None:
    """Verify username/email and password, returning safe user dict or None."""
    clean = identifier.strip()
    if not clean:
        return None

    if _supabase_ensure_seeded():
        encoded = urllib.parse.quote(clean, safe="")
        rows = (
            _supabase_request(
                "GET",
                f"users?or=(email.ilike.{encoded},username.ilike.{encoded})&select=id,username,email,password_hash,preferred_dialect,playback_speed",
            )
            or []
        )
        row = next(
            (
                r
                for r in rows
                if r["email"].lower() == clean.lower() or r["username"].lower() == clean.lower()
            ),
            None,
        )
        if not row or not check_password_hash(row["password_hash"], password):
            return None
        return {
            "id": row["id"],
            "username": row["username"],
            "email": row["email"],
            "preferred_dialect": row["preferred_dialect"],
            "playback_speed": row["playback_speed"],
        }

    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT id, username, email, password_hash, preferred_dialect, playback_speed
            FROM users
            WHERE LOWER(email) = LOWER(?) OR LOWER(username) = LOWER(?)
            """,
            (clean, clean),
        ).fetchone()
        if not row or not check_password_hash(row["password_hash"], password):
            return None
        return {
            "id": row["id"],
            "username": row["username"],
            "email": row["email"],
            "preferred_dialect": row["preferred_dialect"],
            "playback_speed": row["playback_speed"],
        }
    finally:
        conn.close()


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    """Fetch user profile by ID."""
    if _supabase_ensure_seeded():
        rows = (
            _supabase_request(
                "GET",
                f"users?id=eq.{int(user_id)}&select=id,username,email,preferred_dialect,playback_speed&limit=1",
            )
            or []
        )
        return rows[0] if rows else None

    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, username, email, preferred_dialect, playback_speed FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def record_history(
    user_id: int | None,
    text: str,
    dialect: str,
    animation_count: int,
    direction: str = "text_to_sign",
) -> None:
    """Save a translation event for signed-in users."""
    if not user_id or not text.strip():
        return
    clean_direction = direction if direction in ("text_to_sign", "sign_to_text") else "text_to_sign"

    if _supabase_ensure_seeded():
        _supabase_request(
            "POST",
            "translation_history",
            payload={
                "user_id": int(user_id),
                "input_text": text.strip(),
                "dialect": dialect,
                "animation_count": int(animation_count),
                "direction": clean_direction,
            },
            extra_headers={"Prefer": "return=minimal"},
        )
        return

    conn = get_connection()
    try:
        _ensure_history_direction_column(conn)
        conn.execute(
            """
            INSERT INTO translation_history (user_id, input_text, dialect, animation_count, direction)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, text.strip(), dialect, animation_count, clean_direction),
        )
        conn.commit()
    finally:
        conn.close()


def get_user_history(user_id: int, limit: int = 12) -> list[dict[str, Any]]:
    """Fetch recent translations for a user."""
    if _supabase_ensure_seeded():
        return (
            _supabase_request(
                "GET",
                f"translation_history?user_id=eq.{int(user_id)}&select=id,input_text,dialect,animation_count,direction,created_at&order=id.desc&limit={int(limit)}",
            )
            or []
        )

    conn = get_connection()
    try:
        _ensure_history_direction_column(conn)
        rows = conn.execute(
            """
            SELECT id, input_text, dialect, animation_count, direction, created_at
            FROM translation_history
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_sign_metadata_map(dialect: str = "ASL") -> dict[str, dict[str, Any]]:
    """Return a phrase-keyed dictionary of sign metadata (with ASL fallback)."""
    return _fetch_dialect_mappings(dialect)


def build_sign_to_text_result(tokens: list[str], text: str = "", dialect: str = "ASL") -> dict[str, Any]:
    """Resolve recognized sign tokens into formatted text and thumbnail metadata."""
    clean_dialect = dialect.upper() if dialect and dialect.upper() in ("ASL", "ISL") else "ASL"
    mapping = get_sign_metadata_map(clean_dialect)

    cleaned_tokens = [str(t).strip().lower() for t in tokens if str(t).strip()]
    resolved_items: list[dict[str, Any]] = []
    for tok in cleaned_tokens:
        entry = mapping.get(tok) or mapping.get("default")
        thumb_file = entry["thumbnail_file"] if entry else "default.png"
        anim_file = entry["animation_file"] if entry else "default.mp4"
        category = entry["category"] if entry else "custom"
        desc = entry["description"] if entry else f"Detected sign '{tok.upper()}'."
        resolved_items.append({
            "token": tok,
            "display": tok.upper(),
            "file": anim_file,
            "url": f"/static/animations/{anim_file}",
            "thumbnail": f"/static/thumbnails/{thumb_file}",
            "category": category,
            "description": desc,
        })

    formatted_text = text.strip() if text.strip() else " ".join(cleaned_tokens)
    return {
        "text": formatted_text,
        "dialect": clean_dialect,
        "tokens": cleaned_tokens,
        "items": resolved_items,
    }
