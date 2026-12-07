# Starts the whole AlphaBuild system:  python run.py
#   python run.py --no-camera    runs without the webcam (markers, web page and database only)
#
# Start reacTIVision first (iPhone camera with the markers), then run this file.

import sys
import threading
import webbrowser

import cv2
import uvicorn

import config
import database
import server
from expression import ExpressionReader
from hub import hub
from state import state
from tuio_listener import MarkerTracker
from vision import VisionLoop


def main():
    use_camera = "--no-camera" not in sys.argv

    if not database.is_available():
        print("Could not connect to MySQL. Check DB_USER and DB_PASSWORD in config.py")
        print("and make sure you ran database/alphabuild.sql in MySQL Workbench.")
        return

    # ----- markers from reacTIVision
    def on_letters(word):
        print("Letters on the table:", word if word else "(none)")
        hub.broadcast({"type": "letters", "letters": word})

    def on_markers(markers):
        state.markers = markers
        hub.broadcast({"type": "markers", "markers": markers})

    tracker = MarkerTracker(on_letters, on_markers)
    tracker.start()
    server.tracker = tracker

    # ----- expression model
    reader = ExpressionReader()
    if reader.is_ready():
        server.controller.expression = reader
    else:
        print("Expression model missing. Run download_models.py (mood will be off).")
    if not server.controller.identifier.is_ready():
        print("Face model missing. Run download_models.py (face login will be off).")

    # ----- webcam (gestures, face, expression, gaze)
    if use_camera:
        capture = cv2.VideoCapture(config.CAMERA_INDEX)
        if capture.isOpened():
            loop = VisionLoop(capture, server.controller)
            server.vision = loop
            loop.start()
        else:
            print("Cannot open camera number", config.CAMERA_INDEX,
                  "- run check_cameras.py and fix CAMERA_INDEX in config.py")
            print("The system still works with the keyboard instead of gestures.")
    else:
        print("Running without the webcam.")

    url = "http://%s:%d" % (config.WEB_HOST, config.WEB_PORT)
    print("Open", url, "in your browser. Press Ctrl+C to stop.")
    threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    web = uvicorn.Server(uvicorn.Config(server.app, host=config.WEB_HOST, port=config.WEB_PORT,
                                        log_level="warning", timeout_graceful_shutdown=2))
    server.stop_requested = lambda: web.should_exit      # lets the camera stream end when we stop
    web.run()


main()
