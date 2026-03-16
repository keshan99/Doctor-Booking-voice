# Zyshaire Private Channeling Center — AI Voice Booking

A prototype demonstrating how an AI voice agent can handle doctor appointment bookings in real time, with changes instantly reflected in the booking management UI.

## Architecture

```
┌──────────────────┐      WebSocket       ┌──────────────────┐     WebSocket      ┌──────────────┐
│  Voice Frontend  │ ◄──────────────────► │  Voice Backend   │ ◄───────────────► │ OpenAI       │
│  (HTML/JS :5001) │   audio + events     │  (FastAPI :8000) │   Realtime API    │ Realtime API │
└──────────────────┘                      └───────┬──────────┘                   └──────────────┘
                                                  │ HTTP (tools)
┌──────────────────┐      HTTP/REST       ┌───────▼──────────┐
│   Doc Frontend   │ ◄──────────────────► │   Doc Backend    │
│  (HTML/JS :5000) │   auto-refresh       │  (Express :3001) │
└──────────────────┘                      └──────────────────┘
                                                  │
                                           JSON files (DB)
```

## Features

- **AI Voice Agent** — Natural phone-call-style conversation using OpenAI Realtime API
- **Server VAD** — Automatic turn detection with interruption support
- **Tool Calling** — Voice agent queries doctors, checks availability, and creates bookings via API
- **Real-time UI Updates** — Booking management dashboard auto-refreshes every 3 seconds
- **Doctor Drawer** — Click any doctor card to see their appointments
- **Voice/App Badges** — Appointments tagged by source with green highlights for voice bookings

## Demo Flow

1. Open **Doc Frontend** (http://localhost:5000) — see doctors and current booking slots
2. Open **Voice Frontend** (http://localhost:5001) — click "Start call"
3. The AI greets: *"Hello, this is Zyshaire Private Channeling Center..."*
4. Ask for ENT doctors → AI lists available doctors
5. Ask about a specific doctor → AI checks availability
6. Confirm booking with name, address, phone → AI gives appointment number
7. Switch to Doc Frontend — see the new booking appear in real time

## Quick Start

### Prerequisites

- **Node.js** (v18+)
- **Python** (3.10+)
- **OpenAI API key** with Realtime API access

### Setup

1. Clone the repo:
   ```bash
   git clone <repo-url>
   cd voice1
   ```

2. Install doc-backend dependencies:
   ```bash
   cd doc-backend
   npm install
   cd ..
   ```

3. Install voice-backend dependencies:
   ```bash
   cd voice-backend
   pip install -r requirements.txt
   cd ..
   ```

4. Create the voice-backend `.env` file:
   ```bash
   # voice-backend/.env
   OPENAI_API_KEY=sk-your-key-here
   DOC_BACKEND_URL=http://localhost:3001
   REALTIME_MODEL=gpt-4o-mini-realtime-preview
   REALTIME_VOICE=alloy
   ```

5. Run everything:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\run-all.ps1
   ```

6. Open:
   - **Doc app:** http://localhost:5000
   - **Voice app:** http://localhost:5001

## Mock Data

- **5 doctors** (2 ENT, 1 Cardiologist, 1 Dermatologist, 1 GP)
- **22 pre-filled appointments** with Sri Lankan names and Colombo-area addresses
- Dates: March 16–18, 2026
- Dr. Kamal Perera (ENT) has 13/20 slots booked on March 18

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Voice Backend | Python, FastAPI, WebSockets |
| Voice Frontend | HTML/JS, Web Audio API |
| Doc Backend | Node.js, Express |
| Doc Frontend | HTML/JS (vanilla) |
| Voice AI | OpenAI Realtime API (gpt-4o-mini-realtime-preview) |
| Database | JSON files |

## API Endpoints (Doc Backend)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/doctors?specialty=ENT` | List doctors (optional filter) |
| GET | `/appointments?doctorId=&date=` | List appointments (optional filters) |
| GET | `/booking-state?doctorId=&date=` | Slots, bookings, openings for a doctor/date |
| POST | `/appointments` | Create appointment |
