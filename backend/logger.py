# The logging layer. Everything that should be remembered goes through here
# and is written to MySQL. The admin pages and the evaluation results read it back.

import json

import database as db
from state import state


def start_session(role, user_id, method):
    return db.execute("INSERT INTO sessions (role, user_id, login_method) VALUES (%s, %s, %s)",
                      (role, user_id, method))


def end_session(session_id):
    db.execute("UPDATE sessions SET ended_at = NOW() WHERE id = %s AND ended_at IS NULL", (session_id,))


def log_event(event_type, detail=None):
    """Writes one line to the events table for whoever is logged in now."""
    with state.lock:
        current = state.current
        session_id = state.session_id
    role = current["role"] if current else None
    user_id = current["id"] if current else None
    text = json.dumps(detail) if detail is not None else None
    db.execute("INSERT INTO events (session_id, user_role, user_id, event_type, detail) VALUES (%s, %s, %s, %s, %s)",
               (session_id, role, user_id, event_type, text))


def start_round(session_id, child_id, total_words):
    return db.execute("INSERT INTO rounds (session_id, child_id, total_words) VALUES (%s, %s, %s)",
                      (session_id, child_id, total_words))


def log_answer(round_id, word, submitted, correct, seconds):
    db.execute("INSERT INTO answers (round_id, word, submitted, is_correct, seconds_taken) VALUES (%s, %s, %s, %s, %s)",
               (round_id, word, submitted[:30], 1 if correct else 0, seconds))


def close_round(round_id):
    """Counts the answers of a round and stores the grade (percent)."""
    row = db.query_one("SELECT total_words FROM rounds WHERE id = %s", (round_id,))
    if row is None:
        return None
    stats = db.query_one(
        "SELECT COUNT(*) AS tries, COUNT(DISTINCT CASE WHEN is_correct = 1 THEN word END) AS correct "
        "FROM answers WHERE round_id = %s", (round_id,))
    total = row["total_words"] or 1
    percent = round(100.0 * stats["correct"] / total, 2)
    db.execute("UPDATE rounds SET ended_at = NOW(), correct_count = %s, tries = %s, percent = %s "
               "WHERE id = %s AND ended_at IS NULL", (stats["correct"], stats["tries"], percent, round_id))
    return percent


def log_mood(session_id, mood, confidence):
    db.execute("INSERT INTO mood_samples (session_id, mood, confidence) VALUES (%s, %s, %s)",
               (session_id, mood, round(confidence, 2)))


def add_gaze_hits(session_id, zones):
    """zones is a dictionary: zone name -> number of hits."""
    for zone, hits in zones.items():
        db.execute("INSERT INTO gaze_hits (session_id, zone, hits) VALUES (%s, %s, %s) "
                   "ON DUPLICATE KEY UPDATE hits = hits + VALUES(hits)", (session_id, str(zone)[:40], int(hits)))
