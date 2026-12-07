```markdown
# AlphaBuild — Interactive Alphabet Word Builder

**AlphaBuild** is a playful, hands-on early literacy learning game designed for children aged **4–7** (as well as parents and teachers supporting them). Young learners explore letters, build simple words, and get immediate visual and encouraging feedback using physical plastic alphabet letters, printed fiducial markers, and hand gestures—all processed locally with zero personal data collection.

---

## ✨ Key Features & Learning Experience

* **Tactile Letter & Word Play:** Children place physical letters A–Z paired with printed fiducial markers in front of the camera to recognize letters and spell familiar words (with one physical copy per letter).
* **Gesture-Driven Interaction:** Natural hand movements are captured and classified to help children interact and submit answers without relying on traditional mouse or keyboard controls.
* **Short, Bite-Sized Sessions:** Designed around focused **5–10 minute** activities that progress from letter recognition to word building, with forgiving retry options.
* **Privacy & Safety First:** Camera processing runs locally, and the game does not require children's personal information.
* **Colorful Web Interface & Project Structure:**
  * `database/alphabuild.sql` — MySQL database setup script (run in MySQL Workbench)
  * `backend/` — Python modules handling camera capture, marker mapping, hand gesture recognition, and application communication
  * `web/` — HTML, CSS, JavaScript, and visual assets for the interactive interface
  * `AlphaBuild_Final_Guide.docx` — Step-by-step guide for installation, building, running, testing, and evaluation

---

## 🛠️ Tech Stack & Hardware

| Category | Tools & Components |
| :--- | :--- |
| **Hardware** | Laptop, laptop webcam or iPhone with **DroidCam**, physical plastic letters (A–Z), and printed fiducial markers |
| **Marker Tracking** | **reacTIVision** & **TUIO** (detecting markers and tracking IDs, position, and angle) |
| **Hand Gestures** | **MediaPipe** (hand detection & landmarks) & **dollarpy** (point-sequence gesture classification) |
| **Core Software** | **Python** & **Java** connected via **Socket Programming**, paired with the web interface and MySQL |

---

## 🎯 Who It's For

* **Young Learners (Ages 4–7):** Build letter recognition, vocabulary, and spelling confidence through visual prompts, physical objects, and immediate feedback.
* **Teachers & Parents:** Set up activities easily, guide or observe sessions at home or in the classroom, and support independent play without heavy setup.

---

## 🚀 Quick Start

*(Complete the one-time setup in `AlphaBuild_Final_Guide.docx` before your first session.)*

1. **Start Camera & Marker Tracking:** Launch **DroidCam** (phone and laptop client, if using a phone camera) and then start **reacTIVision** in a well-lit area with a clear view of the markers and child's hand.
2. **Run the Backend:** Open a terminal, navigate to `backend`, activate your virtual environment (`source venv/Scripts/activate`), and run:
   ```bash
   python run.py
   ```
3. **Open the App:** Visit `http://127.0.0.1:8000` in your browser.

### 🧪 Testing Without a Camera or Markers

Run the backend without a live camera in the first terminal:
```bash
python run.py --no-camera
```

Then, in a second terminal, simulate TUIO marker input:
```bash
python fake_tuio.py
```

---

## 🧩 How a Session Flows

* **Discover a Letter:** Place a marked letter (such as **A**) in view of the camera to identify it and see related prompts and imagery (like an apple).
* **Build & Submit a Word:** Place marked letters to spell a prompt (such as **C – A – T**) and perform the predefined hand gesture to submit—earning encouraging feedback or a friendly retry.

```