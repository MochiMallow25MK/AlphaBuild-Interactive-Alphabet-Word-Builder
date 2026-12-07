# The web server: serves the web pages, the REST API (profiles, content, history...)
# and the WebSocket that carries live messages (markers, gestures, mood, gaze).

import asyncio
import csv
import io
import json
import os
import re
import time
from contextlib import asynccontextmanager
from datetime import datetime

import cv2
import numpy as np
from fastapi import (Depends, FastAPI, File, Header, HTTPException, Query, UploadFile,
                     WebSocket, WebSocketDisconnect)
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel

import auth
import config
import database as db
from controller import Controller, public_user
from hub import hub
from state import state


@asynccontextmanager
async def lifespan(app):
    hub.loop = asyncio.get_running_loop()
    yield


app = FastAPI(title="AlphaBuild", lifespan=lifespan)
controller = Controller(hub)
vision = None            # the webcam loop, set by run.py
stop_requested = lambda: False      # run.py replaces this, so open streams end when the server stops
tracker = None           # the marker tracker, set by run.py


# =====================================================================
# Helpers
# =====================================================================
def current_token_user(authorization: str = Header(None)):
    token = (authorization or "").replace("Bearer ", "").strip()
    user = auth.get_user(token)
    if user is None:
        raise HTTPException(401, "Please log in first.")
    return user


def require_admin(user=Depends(current_token_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Only the admin can do this.")
    return user


def require_admin_query(token: str = Query("")):
    user = auth.get_user(token)
    if user is None or user["role"] != "admin":
        raise HTTPException(403, "Only the admin can do this.")
    return user


def media_path(relative):
    """Turns a path stored in the database into a file path on the disk."""
    if relative and relative.startswith("uploads/"):
        return os.path.join(config.UPLOAD_DIR, relative[len("uploads/"):])
    return os.path.join(config.WEB_DIR, relative or "")


def save_image(upload, folder, name, keep_alpha=False):
    """Saves an uploaded picture (resized to at most 512 pixels). Returns the path for the database."""
    try:
        picture = Image.open(io.BytesIO(upload.file.read()))
        picture = picture.convert("RGBA" if keep_alpha else "RGB")
    except Exception:
        raise HTTPException(400, "This file is not a picture.")
    picture.thumbnail((512, 512))
    os.makedirs(os.path.join(config.UPLOAD_DIR, folder), exist_ok=True)
    extension = "png" if keep_alpha else "jpg"
    filename = "%s_%d.%s" % (name, int(time.time()), extension)
    picture.save(os.path.join(config.UPLOAD_DIR, folder, filename))
    return "uploads/%s/%s" % (folder, filename)


def check_child(data):
    if not data.full_name.strip():
        raise HTTPException(422, "The full name is required.")
    try:
        datetime.strptime(data.date_of_birth, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(422, "The date of birth must look like 2019-03-14.")
    if data.gender not in ("male", "female"):
        raise HTTPException(422, "The gender must be male or female.")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", data.favorite_color):
        raise HTTPException(422, "The favorite color must look like #3B82F6.")
    if data.parent_email and "@" not in data.parent_email:
        raise HTTPException(422, "The parent email does not look right.")


def check_word(word):
    word = word.strip().upper()
    if not re.fullmatch(r"[A-Z]{2,10}", word):
        raise HTTPException(422, "A word uses only the letters A to Z (2 to 10 letters).")
    repeated = sorted({c for c in word if word.count(c) > 1})
    if repeated:
        raise HTTPException(422, "Each letter can be used only once in a word (repeated: %s)." % ", ".join(repeated))
    return word


# =====================================================================
# Data shapes
# =====================================================================
class AdminLogin(BaseModel):
    username: str
    pin: str


class ChildIn(BaseModel):
    full_name: str
    date_of_birth: str
    gender: str
    favorite_color: str = "#3B82F6"
    hobby: str = ""
    parent_email: str = ""
    parent_phone: str = ""
    school_name: str = ""


class LetterIn(BaseModel):
    example_word: str
    sentence: str


class WordIn(BaseModel):
    word: str
    is_active: bool = True


class FeedbackIn(BaseModel):
    child_id: int | None = None
    tester_name: str
    tester_role: str = "child"
    rating: int
    comment: str = ""


class PinIn(BaseModel):
    pin: str


# =====================================================================
# State and login
# =====================================================================
@app.get("/api/state")
def get_state():
    with state.lock:
        current = state.current
    return {"user": current["public"] if current else None,
            "token": current["token"] if current else None,
            "camera": state.camera_ok,
            "face_models": controller.identifier.is_ready() and controller.expression is not None,
            "gestures_ready": os.path.exists(config.TEMPLATES_FILE)}


@app.post("/api/admin/login")
def admin_login(data: AdminLogin):
    row = db.query_one("SELECT * FROM admins WHERE username = %s", (data.username.strip(),))
    if row is None or not auth.verify_pin(data.pin, row["pin_hash"]):
        raise HTTPException(401, "Wrong username or PIN.")
    token = controller.login_user("admin", row, "pin")
    return {"token": token, "user": public_user("admin", row, "pin")}


@app.post("/api/logout")
def logout(user=Depends(current_token_user)):
    controller.logout()
    return {"ok": True}


@app.post("/api/admin/play-as/{child_id}")
def play_as(child_id: int, user=Depends(require_admin)):
    row = db.query_one("SELECT * FROM children WHERE id = %s", (child_id,))
    if row is None:
        raise HTTPException(404, "Child not found.")
    token = controller.login_user("child", row, "teacher")
    return {"token": token, "user": public_user("child", row, "teacher")}


# =====================================================================
# Children (Create, Read, Update, Delete)
# =====================================================================
CHILD_LIST_SQL = (
    "SELECT c.id, c.full_name, c.date_of_birth, c.gender, c.favorite_color, c.hobby, c.parent_email, "
    "c.parent_phone, c.school_name, c.photo_path, (c.face_embeddings IS NOT NULL) AS has_face, "
    "(SELECT r.percent FROM rounds r WHERE r.child_id = c.id AND r.ended_at IS NOT NULL "
    " ORDER BY r.id DESC LIMIT 1) AS last_percent "
    "FROM children c")


@app.get("/api/children")
def list_children(user=Depends(require_admin)):
    return db.query(CHILD_LIST_SQL + " ORDER BY c.full_name")


@app.get("/api/children/{child_id}")
def get_child(child_id: int, user=Depends(require_admin)):
    row = db.query_one(CHILD_LIST_SQL + " WHERE c.id = %s", (child_id,))
    if row is None:
        raise HTTPException(404, "Child not found.")
    return row


@app.post("/api/children")
def create_child(data: ChildIn, user=Depends(require_admin)):
    check_child(data)
    new_id = db.execute(
        "INSERT INTO children (full_name, date_of_birth, gender, favorite_color, hobby, parent_email, "
        "parent_phone, school_name, photo_path) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (data.full_name.strip(), data.date_of_birth, data.gender, data.favorite_color, data.hobby,
         data.parent_email, data.parent_phone, data.school_name,
         "images/avatars/boy.png" if data.gender == "male" else "images/avatars/girl.png"))
    return {"id": new_id}


@app.put("/api/children/{child_id}")
def update_child(child_id: int, data: ChildIn, user=Depends(require_admin)):
    check_child(data)
    db.execute(
        "UPDATE children SET full_name = %s, date_of_birth = %s, gender = %s, favorite_color = %s, hobby = %s, "
        "parent_email = %s, parent_phone = %s, school_name = %s WHERE id = %s",
        (data.full_name.strip(), data.date_of_birth, data.gender, data.favorite_color, data.hobby,
         data.parent_email, data.parent_phone, data.school_name, child_id))
    return {"ok": True}


@app.delete("/api/children/{child_id}")
def delete_child(child_id: int, user=Depends(require_admin)):
    db.execute("DELETE FROM sessions WHERE role = 'child' AND user_id = %s", (child_id,))
    db.execute("DELETE FROM children WHERE id = %s", (child_id,))
    return {"ok": True}


@app.post("/api/children/{child_id}/photo")
def upload_child_photo(child_id: int, file: UploadFile = File(...), user=Depends(require_admin)):
    path = save_image(file, "children", "child%d" % child_id)
    db.execute("UPDATE children SET photo_path = %s WHERE id = %s", (path, child_id))
    return {"photo_path": path}


def enroll_from_photo(table, row_id):
    row = db.query_one("SELECT photo_path FROM " + table + " WHERE id = %s", (row_id,))
    if row is None:
        raise HTTPException(404, "Not found.")
    try:
        image = cv2.imdecode(np.fromfile(media_path(row["photo_path"]), dtype=np.uint8), cv2.IMREAD_COLOR)
    except OSError:
        image = None
    if image is None:
        raise HTTPException(422, "The picture file could not be read.")
    if not controller.identifier.is_ready():
        raise HTTPException(503, "The face model is missing. Run download_models.py.")
    found = controller.identifier.embeddings_from_picture(image)
    if not found:
        raise HTTPException(422, "No face was found in the picture. Use a clear picture of the face.")
    db.execute("UPDATE " + table + " SET face_embeddings = %s WHERE id = %s", (json.dumps(found), row_id))
    return {"ok": True, "samples": len(found)}


@app.post("/api/children/{child_id}/enroll-face")
def enroll_child_face(child_id: int, source: str = "photo", user=Depends(require_admin)):
    if source == "webcam":
        if not state.camera_ok:
            raise HTTPException(503, "The webcam is not available.")
        controller.start_enroll("child", child_id)
        return {"started": True}
    return enroll_from_photo("children", child_id)


@app.delete("/api/children/{child_id}/face")
def clear_child_face(child_id: int, user=Depends(require_admin)):
    db.execute("UPDATE children SET face_embeddings = NULL WHERE id = %s", (child_id,))
    return {"ok": True}


# =====================================================================
# Admin accounts (only reading, PIN, picture and face)
# =====================================================================
@app.get("/api/admins")
def list_admins(user=Depends(require_admin)):
    return db.query("SELECT id, username, full_name, photo_path, (face_embeddings IS NOT NULL) AS has_face "
                    "FROM admins ORDER BY id")


@app.post("/api/admins/{admin_id}/photo")
def upload_admin_photo(admin_id: int, file: UploadFile = File(...), user=Depends(require_admin)):
    path = save_image(file, "children", "admin%d" % admin_id)
    db.execute("UPDATE admins SET photo_path = %s WHERE id = %s", (path, admin_id))
    return {"photo_path": path}


@app.post("/api/admins/{admin_id}/enroll-face")
def enroll_admin_face(admin_id: int, source: str = "photo", user=Depends(require_admin)):
    if source == "webcam":
        if not state.camera_ok:
            raise HTTPException(503, "The webcam is not available.")
        controller.start_enroll("admin", admin_id)
        return {"started": True}
    return enroll_from_photo("admins", admin_id)


@app.post("/api/admins/{admin_id}/pin")
def change_admin_pin(admin_id: int, data: PinIn, user=Depends(require_admin)):
    if not re.fullmatch(r"\d{4,8}", data.pin):
        raise HTTPException(422, "The PIN must have 4 to 8 digits.")
    db.execute("UPDATE admins SET pin_hash = %s WHERE id = %s", (auth.hash_pin(data.pin), admin_id))
    return {"ok": True}


# =====================================================================
# Learning content: letters and words (Create, Read, Update, Delete)
# =====================================================================
@app.get("/api/content")
def get_content():
    letters = db.query("SELECT letter, example_word, sentence, image_path FROM letters ORDER BY letter")
    words = db.query("SELECT id, word, image_path FROM words WHERE is_active = 1 ORDER BY word")
    return {"letters": letters, "words": words}


@app.put("/api/letters/{letter}")
def update_letter(letter: str, data: LetterIn, user=Depends(require_admin)):
    if not data.example_word.strip() or not data.sentence.strip():
        raise HTTPException(422, "The example word and the sentence cannot be empty.")
    db.execute("UPDATE letters SET example_word = %s, sentence = %s WHERE letter = %s",
               (data.example_word.strip(), data.sentence.strip(), letter.upper()))
    return {"ok": True}


@app.post("/api/letters/{letter}/image")
def upload_letter_image(letter: str, file: UploadFile = File(...), user=Depends(require_admin)):
    path = save_image(file, "content", "letter_" + letter.upper(), keep_alpha=True)
    db.execute("UPDATE letters SET image_path = %s WHERE letter = %s", (path, letter.upper()))
    return {"image_path": path}


@app.get("/api/words")
def list_words(user=Depends(require_admin)):
    return db.query("SELECT id, word, image_path, is_active FROM words ORDER BY word")


@app.post("/api/words")
def create_word(data: WordIn, user=Depends(require_admin)):
    word = check_word(data.word)
    if db.query_one("SELECT id FROM words WHERE word = %s", (word,)):
        raise HTTPException(409, "This word already exists.")
    new_id = db.execute("INSERT INTO words (word, image_path, is_active) VALUES (%s, %s, %s)",
                        (word, "images/words/placeholder.png", 1 if data.is_active else 0))
    return {"id": new_id}


@app.put("/api/words/{word_id}")
def update_word(word_id: int, data: WordIn, user=Depends(require_admin)):
    word = check_word(data.word)
    other = db.query_one("SELECT id FROM words WHERE word = %s AND id <> %s", (word, word_id))
    if other:
        raise HTTPException(409, "Another word already uses this spelling.")
    db.execute("UPDATE words SET word = %s, is_active = %s WHERE id = %s",
               (word, 1 if data.is_active else 0, word_id))
    return {"ok": True}


@app.delete("/api/words/{word_id}")
def delete_word(word_id: int, user=Depends(require_admin)):
    db.execute("DELETE FROM words WHERE id = %s", (word_id,))
    return {"ok": True}


@app.post("/api/words/{word_id}/image")
def upload_word_image(word_id: int, file: UploadFile = File(...), user=Depends(require_admin)):
    path = save_image(file, "content", "word%d" % word_id, keep_alpha=True)
    db.execute("UPDATE words SET image_path = %s WHERE id = %s", (path, word_id))
    return {"image_path": path}


# =====================================================================
# Progress and history
# =====================================================================
def progress_for(child_id):
    rounds = db.query("SELECT id, ended_at, correct_count, total_words, tries, percent FROM rounds "
                      "WHERE child_id = %s AND ended_at IS NOT NULL ORDER BY id DESC LIMIT 20", (child_id,))
    totals = db.query_one("SELECT COUNT(*) AS rounds, COALESCE(SUM(correct_count), 0) AS stars, "
                          "COALESCE(AVG(percent), 0) AS average, COALESCE(MAX(percent), 0) AS best "
                          "FROM rounds WHERE child_id = %s AND ended_at IS NOT NULL", (child_id,))
    rounds.reverse()
    last = rounds[-1]["percent"] if rounds else None
    return {"rounds": rounds, "last_percent": last, "total_rounds": totals["rounds"],
            "stars": int(totals["stars"]), "average": float(totals["average"]), "best": float(totals["best"])}


@app.get("/api/me/progress")
def my_progress(user=Depends(current_token_user)):
    if user["role"] != "child":
        raise HTTPException(403, "Only children have a progress page.")
    return progress_for(user["id"])


@app.get("/api/children/{child_id}/history")
def child_history(child_id: int, user=Depends(require_admin)):
    sessions = db.query(
        "SELECT s.id, s.login_method, s.started_at, s.ended_at, "
        "(SELECT COUNT(*) FROM rounds r WHERE r.session_id = s.id) AS rounds, "
        "(SELECT COALESCE(AVG(r.percent), 0) FROM rounds r WHERE r.session_id = s.id AND r.ended_at IS NOT NULL) AS average "
        "FROM sessions s WHERE s.role = 'child' AND s.user_id = %s ORDER BY s.id DESC LIMIT 15", (child_id,))
    moods = db.query("SELECT m.mood, COUNT(*) AS n FROM mood_samples m JOIN sessions s ON s.id = m.session_id "
                     "WHERE s.role = 'child' AND s.user_id = %s GROUP BY m.mood", (child_id,))
    gaze = db.query("SELECT g.zone, SUM(g.hits) AS hits FROM gaze_hits g JOIN sessions s ON s.id = g.session_id "
                    "WHERE s.role = 'child' AND s.user_id = %s GROUP BY g.zone ORDER BY hits DESC", (child_id,))
    wrong = db.query("SELECT a.word, COUNT(*) AS wrong FROM answers a JOIN rounds r ON r.id = a.round_id "
                     "WHERE r.child_id = %s AND a.is_correct = 0 GROUP BY a.word ORDER BY wrong DESC LIMIT 5", (child_id,))
    return {"progress": progress_for(child_id), "sessions": sessions, "moods": moods,
            "gaze": [{"zone": g["zone"], "hits": int(g["hits"])} for g in gaze], "hard_words": wrong}


# =====================================================================
# Evaluation: feedback and results
# =====================================================================
@app.get("/api/feedback")
def list_feedback(user=Depends(require_admin)):
    return db.query("SELECT f.id, f.child_id, c.full_name AS child_name, f.tester_name, f.tester_role, "
                    "f.rating, f.comment, f.created_at FROM feedback f LEFT JOIN children c ON c.id = f.child_id "
                    "ORDER BY f.id DESC")


@app.post("/api/feedback")
def add_feedback(data: FeedbackIn, user=Depends(require_admin)):
    if not 1 <= data.rating <= 5:
        raise HTTPException(422, "The rating must be from 1 to 5.")
    if data.tester_role not in ("child", "teacher", "parent", "other"):
        raise HTTPException(422, "Unknown tester role.")
    if not data.tester_name.strip():
        raise HTTPException(422, "The tester name is required.")
    new_id = db.execute("INSERT INTO feedback (child_id, tester_name, tester_role, rating, comment) "
                        "VALUES (%s, %s, %s, %s, %s)",
                        (data.child_id, data.tester_name.strip(), data.tester_role, data.rating, data.comment))
    return {"id": new_id}


@app.delete("/api/feedback/{feedback_id}")
def delete_feedback(feedback_id: int, user=Depends(require_admin)):
    db.execute("DELETE FROM feedback WHERE id = %s", (feedback_id,))
    return {"ok": True}


@app.get("/api/results/summary")
def results_summary(user=Depends(require_admin)):
    totals = db.query_one(
        "SELECT (SELECT COUNT(*) FROM children) AS children, "
        "(SELECT COUNT(*) FROM sessions WHERE role = 'child') AS sessions, "
        "(SELECT COUNT(*) FROM rounds WHERE ended_at IS NOT NULL) AS rounds, "
        "(SELECT COALESCE(AVG(percent), 0) FROM rounds WHERE ended_at IS NOT NULL) AS average_percent, "
        "(SELECT COALESCE(AVG(seconds_taken), 0) FROM answers WHERE is_correct = 1) AS average_seconds, "
        "(SELECT COUNT(*) FROM answers) AS answers, "
        "(SELECT COALESCE(AVG(rating), 0) FROM feedback) AS average_rating, "
        "(SELECT COUNT(*) FROM feedback) AS feedback_count")
    counts = {}
    for row in db.query("SELECT detail FROM events WHERE event_type = 'gesture'"):
        try:
            detail = json.loads(row["detail"])
        except (TypeError, ValueError):
            continue
        entry = counts.setdefault(detail.get("name", "?"), {"n": 0, "accepted": 0})
        entry["n"] += 1
        if detail.get("accepted"):
            entry["accepted"] += 1
    gestures = [{"name": name, "n": v["n"], "accepted": v["accepted"]} for name, v in sorted(counts.items())]
    moods = db.query("SELECT mood, COUNT(*) AS n FROM mood_samples GROUP BY mood")
    gaze = db.query("SELECT zone, SUM(hits) AS hits FROM gaze_hits GROUP BY zone ORDER BY hits DESC")
    per_child = db.query(
        "SELECT c.id, c.full_name, COUNT(r.id) AS rounds, COALESCE(AVG(r.percent), 0) AS average, "
        "COALESCE(MAX(r.percent), 0) AS best FROM children c "
        "LEFT JOIN rounds r ON r.child_id = c.id AND r.ended_at IS NOT NULL GROUP BY c.id, c.full_name ORDER BY c.full_name")
    return {"totals": totals,
            "gestures": gestures,
            "moods": moods,
            "gaze": [{"zone": g["zone"], "hits": int(g["hits"])} for g in gaze],
            "per_child": per_child}


EXPORTS = {
    "rounds": "SELECT r.id AS round_id, c.full_name AS child, r.started_at, r.ended_at, r.correct_count, "
              "r.total_words, r.tries, r.percent FROM rounds r JOIN children c ON c.id = r.child_id ORDER BY r.id",
    "answers": "SELECT a.id, c.full_name AS child, a.word, a.submitted, a.is_correct, a.seconds_taken, a.created_at "
               "FROM answers a JOIN rounds r ON r.id = a.round_id JOIN children c ON c.id = r.child_id ORDER BY a.id",
    "moods": "SELECT m.id, c.full_name AS child, m.mood, m.confidence, m.created_at FROM mood_samples m "
             "JOIN sessions s ON s.id = m.session_id JOIN children c ON c.id = s.user_id ORDER BY m.id",
    "gaze": "SELECT c.full_name AS child, g.session_id, g.zone, g.hits FROM gaze_hits g "
            "JOIN sessions s ON s.id = g.session_id JOIN children c ON c.id = s.user_id ORDER BY g.session_id, g.zone",
    "feedback": "SELECT id, child_id, tester_name, tester_role, rating, comment, created_at FROM feedback ORDER BY id",
    "events": "SELECT id, session_id, user_role, user_id, event_type, detail, created_at FROM events ORDER BY id",
}


@app.get("/api/results/export/{name}.csv")
def export_csv(name: str, user=Depends(require_admin_query)):
    if name not in EXPORTS:
        raise HTTPException(404, "Unknown table.")
    rows = db.query(EXPORTS[name])
    buffer = io.StringIO()
    if rows:
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return Response(buffer.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=alphabuild_%s.csv" % name})


# =====================================================================
# Calibration and camera preview
# =====================================================================
@app.get("/api/calibration/status")
def calibration_status(user=Depends(require_admin)):
    import settings_store
    return {"rotation_offset": settings_store.get("rotation_offset", 0.0),
            "gaze_calibrated": settings_store.get("gaze_calibration") is not None,
            "markers": state.markers,
            "camera": state.camera_ok}


@app.post("/api/calibration/rotation-zero")
def calibrate_rotation(user=Depends(require_admin)):
    if tracker is None:
        raise HTTPException(503, "The marker tracker is not running.")
    offset = tracker.calibrate_zero()
    if offset is None:
        raise HTTPException(422, "Put one letter on the table first.")
    return {"offset": offset}


@app.post("/api/calibration/gaze")
def calibrate_gaze(user=Depends(require_admin)):
    if not state.camera_ok:
        raise HTTPException(503, "The webcam is not available.")
    controller.start_gaze_calibration()
    return {"started": True}


@app.get("/api/camera.mjpg")
async def camera_stream():
    async def frames():
        last = None
        try:
            while not stop_requested():
                jpeg = vision.latest_jpeg if vision is not None else None
                if jpeg is not None and jpeg is not last:
                    last = jpeg
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
                await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            return                    # the server is stopping
    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")


# =====================================================================
# WebSocket: live messages
# =====================================================================
@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    hub.clients.add(ws)
    try:
        await ws.send_text(json.dumps({"type": "hello", "camera": state.camera_ok}))
        while True:
            text = await ws.receive_text()
            try:
                message = json.loads(text)
            except ValueError:
                continue
            await asyncio.to_thread(controller.on_client_message, message)
    except (WebSocketDisconnect, asyncio.CancelledError):
        pass                          # the page was closed, or the server is stopping
    finally:
        hub.clients.discard(ws)


# =====================================================================
# The web pages (must be last)
# =====================================================================
os.makedirs(config.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=config.UPLOAD_DIR), name="uploads")
app.mount("/", StaticFiles(directory=config.WEB_DIR, html=True), name="web")
