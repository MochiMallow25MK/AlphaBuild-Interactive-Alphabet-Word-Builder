# AlphaBuild - final project (web version)

Children learn letters and spelling with plastic letters, printed markers (reacTIVision), hand gestures,
their face (login, mood and gaze) and a colorful web interface. A teacher page manages profiles and content.

- `database/alphabuild.sql`   the MySQL database (run it in MySQL Workbench)
- `backend/`                  Python: web server, markers, gestures, face, mood, gaze, logging
- `web/`                      the web pages (HTML, CSS, JavaScript) and the pictures
- `AlphaBuild_Final_Guide.docx`  step-by-step guide (install, build, run, test, evaluate)

## Quick start (after the one-time setup in the guide)
1. Start DroidCam (phone and laptop client), then reacTIVision.
2. In a terminal:  `cd backend`, activate the environment (`venv\Scripts\activate`), then `python run.py`
3. The browser opens http://127.0.0.1:8000

Teacher login for the demo data: user `admin`, PIN `1234` (change it in Settings).

No camera or markers? `python run.py --no-camera` and, in a second terminal, `python fake_tuio.py`.
