# AI Face Recognition Attendance System

[![CI Build](https://github.com/deepmind/aura-ai-attendance/actions/workflows/ci.yml/badge.svg)](https://github.com/deepmind/aura-ai-attendance/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%20%7C%203.13-blue.svg)](https://www.python.org/)
[![Docker Image](https://img.shields.io/badge/docker-ready-blue.svg)](https://www.docker.com/)

A premium, production-ready, AI-powered biological verification attendance platform built with Python, Flask, SQLite, and OpenCV. Features a dark glassmorphism dashboard, real-time webcam face registration and recognition, automated absent tracking, customizable timing windows, and spreadsheet reporting exports.

---

## 🏗️ Architecture Overview

The system follows a clean MVC structure utilizing SQLite for data persistence, OpenCV for real-time video processing, and a dual-engine face recognition handler that seamlessly falls back to Local Binary Patterns Histograms (LBPH) on host systems unable to compile `dlib` (such as local Windows hosts).

```mermaid
graph TD
    Client[Browser UI / CDN Assets] <-->|HTTP / AJAX / Streams| Flask[Flask App app.py]
    Flask <-->|Data Model Objects| Models[Models models.py]
    Models <-->|SQLite Row Queries| DB[(SQLite database.db)]
    Flask <-->|Video Feed Request| FaceEngine[Face Handler face_handler.py]
    FaceEngine <-->|Haar Cascades / LBPH| OpenCV[OpenCV cv2]
    FaceEngine <-->|Facial Embeddings| Dlib[dlib / face_recognition]
```

---

## 🌟 Key Features

*   **Premium Glassmorphism UI**: Beautiful dark theme, interactive cards, sidebar navigation, custom hover interactions, and responsive layouts.
*   **Dual AI Engine**: Primary recognition via dlib (`face_recognition`) with automatic fallback to OpenCV (`LBPHFaceRecognizer`) for seamless local Windows deployments.
*   **Continuous Face Recognition**: Real-time webcam scanning with color-coded overlays (green for recognized, red for unknown).
*   **Live Clock Widget**: Real-time updating display showing Hours:Minutes:Seconds, current Day, and Date.
*   **Student Registry CRUD**: Full database student management with roll numbers, contact records, and profile listings.
*   **Integrated Face Scan Utility**: Opens webcam on the registration page, captures exactly 20 biometric sample photos, trains the classifier, and saves vectors.
*   **Automated Absent Management**: Self-healing check that marks remaining unmarked students as "Absent" once the daily attendance window closes.
*   **Advanced Analytics Dashboards**: Interactive charts (Weekly attendance rate, Monthly progress, and Department splits) built with Chart.js.
*   **Flexible Exports**: Filter, search, and instantly download excel spreadsheet files, CSV data, or trigger a printer-friendly layout for PDF conversion.
*   **Audit Trail Logs**: Logs administrative operations and security checkpoints.

---

## 📁 Repository Structure

```text
AI-Face-Attendance/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.md
│   │   └── feature_request.md
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/
│       └── ci.yml
├── instance/
│   └── database.db          # SQLite Database (Auto-created on start)
├── static/
│   ├── css/
│   │   └── styles.css       # Premium Glassmorphism Design System
│   ├── js/
│   │   └── app.js           # Clock, theme, responsiveness, Chart.js binders
│   └── faces/               # Enrolled facial images & trainers
├── templates/
│   ├── base.html            # Main grid layout
│   ├── index.html           # Landing page
│   ├── login.html           # Admin credentials panel
│   ├── dashboard.html       # Analytics metrics & charts
│   ├── students.html        # Registry lists & integrated face scan utility
│   ├── attendance.html      # Continuous recognition stream view
│   ├── reports.html         # Query filter logs & exports
│   └── settings.html        # AI and timing configuration parameters
├── tests/
│   └── test_app.py          # Unit test suites
├── app.py                   # Flask routing and controller processes
├── config.py                # Environment configurations and folder hooks
├── database.py              # SQLite Schema definition & default data seeding
├── models.py                # Data access wrappers
├── requirements.txt         # Package dependencies
├── Dockerfile               # Compiles OpenCV / dlib on container start
├── docker-compose.yml       # Orchestrates local docker containers
├── Procfile                 # Start instructions for Render/Heroku
└── runtime.txt              # locks python runtimes
```

---

## 🚀 Installation & Local Launch

### Prerequisites
*   Python 3.11 or 3.13
*   A connected webcam (Integrated or USB camera)

### 1. Clone & Set Up Directory
```powershell
git clone https://github.com/your-username/AI-Face-Attendance.git
cd AI-Face-Attendance
```

### 2. Install Dependencies
```powershell
pip install -r requirements.txt
```
*Note: If `dlib` fails to compile because Visual Studio C++ is missing, the system will automatically fall back to OpenCV LBPH mode. You do not need to install anything else.*

### 3. Run the App
```powershell
python app.py
```
*   Open your browser and navigate to `http://localhost:5000`
*   Landing page is accessible instantly.
*   Click **Admin Login** and authenticate:
    *   **Username**: `admin`
    *   **Password**: `admin123`

### 4. Running Tests
Ensure all functionalities are intact by executing:
```powershell
python -m unittest tests/test_app.py
```

---

## 🐳 Running with Docker

Docker handles all complex dependencies (like compiling `cmake`, `dlib`, and `face_recognition`) inside an isolated Linux container, ensuring dlib mode runs perfectly.

### 1. Build and Start Container
```bash
docker-compose up --build
```

### 2. View Server
Access the portal at `http://localhost:5000`. Database logs and face uploads will persist inside the local `./instance` and `./static/faces` directories.

---

## ☁️ Deployment Guide

### Render / Railway / Heroku
This codebase is fully pre-configured to deploy on cloud PaaS providers.
1.  **Repository**: Connect your GitHub repository to Render or Railway.
2.  **Runtime**: The system detects `runtime.txt` (Python 3.11) and installs packages.
3.  **Command**: The platform reads `Procfile` and launches via Gunicorn:
    ```text
    web: gunicorn app:app
    ```
4.  **Environment Variables**: Add the following config environment key:
    *   `SECRET_KEY` = `your-custom-production-secret-key-phrase`
5.  **Storage (Critical)**: Since SQLite files and uploaded photos are local files, define a **Persistent Disk/Volume** mapped to `/app/instance` and `/app/static/faces` inside the cloud console to prevent data loss when the container restarts.

---

## ⚙️ Administrative Calibration

1.  **Webcam Configuration**: If your webcam doesn't open, verify the index in **Settings**. Integrated webcams are usually `0`, external USB webcams are `1` or `2`.
2.  **Timing Slots**:
    *   *Start Time*: The daily hour when attendance verification opens (e.g., `09:00`).
    *   *Grace Time*: Logs marked after this slot (e.g., `09:30`) are categorized as **Late**.
    *   *End Time*: The daily close hour. After this limit, logs are locked and unmarked students are marked **Absent**.
3.  **Threshold Calibration**:
    *   Adjust the matching confidence slider in Settings. Recommended default is `60%`. Higher values demand stricter biometric alignments.

---

## 📄 License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
