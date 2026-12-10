# Lost & Found Detective

AI-powered Lost & Found recovery platform built with **React (Vite + Tailwind CSS)**, **Python FastAPI**, and **Firebase (Authentication, Cloud Firestore, Storage)**.

## Key Features

- **Report Lost & Found Items:** Upload photos, auto-extract descriptive AI tags, pin exact coordinates on an interactive Leaflet map, and record event timestamps.
- **Multi-Modal & Spatio-Temporal AI Matching:** Scores candidate pairs using visual similarity (Gemini Vision / RGB histogram), semantic text similarity, Haversine distance decay, and causal timestamp plausibility.
- **Secure Ownership Verification:** Finders set private security questions (AI-suggested or custom) stored strictly in backend-only `item_secrets`. Claimants answer them, AI evaluates semantic confidence, and finders approve before revealing contact details.
- **Real-Time Alerts:** Instant Firestore `onSnapshot` notification bell and toast alerts for potential matches and claim decisions.

## Project Structure

- `backend/` — FastAPI REST API (`auth`, `items`, `matches`, `claims`, `notifications`), Firebase Admin SDK, AI Matching & Verification services, and unit tests.
- `frontend/` — React SPA with Firebase Auth, Leaflet map picker, AI Match Inspector, Claims Review UI, and real-time notifications.
- `firestore.rules` — Security rules protecting `item_secrets` and restricting reads/writes appropriately.

## Setup & Running Locally

### 1. Configure Firebase
1. Create a Firebase project in [Firebase Console](https://console.firebase.google.com/).
2. Enable **Authentication** (**Email/Password** and **Google**).
3. Create a **Cloud Firestore** database and deploy `firestore.rules`.
4. **Backend key:** Download your Service Account private key from *Project Settings -> Service accounts* and save it as `backend/serviceAccountKey.json`.
5. **Frontend config:** Copy `frontend/.env.example` to `frontend/.env` and fill in your `VITE_FIREBASE_*` web app keys.
6. *(Optional)* Copy `backend/.env.example` to `backend/.env` and add `GEMINI_API_KEY` for Gemini Vision & Embeddings (if omitted, local Pillow/text-hashing AI fallbacks run automatically).

### 2. Start the Backend (FastAPI)
```powershell
cd backend
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```
API Docs: `http://localhost:8000/docs` | Health: `http://localhost:8000/health`

### 3. Start the Frontend (React)
```powershell
cd frontend
npm run dev
```
App URL: `http://localhost:5173`

## Running Tests & Build Checks
```powershell
# Backend unit tests
$env:PYTHONPATH="backend"; backend\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v

# Frontend production build
npm --prefix frontend run build
```
