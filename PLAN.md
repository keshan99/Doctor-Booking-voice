# AI Voice Agent + Doctor Booking System — Prototype Plan

## Overview

Prototype to demonstrate how an AI voice agent can drive a doctor booking flow (inspired by Sri Lankan-style booking e.g. doc.lk). After a booking is made via voice, it appears in the doc reservation app UI. No full production backend/frontend — minimal scope for demo.

---

## Architecture

```
┌─────────────────────┐     ┌─────────────────────┐
│  Voice Frontend     │     │  Doc App Frontend    │
│  (voice UI)         │     │  (reservation UI)    │
└─────────┬───────────┘     └─────────┬────────────┘
          │                           │
          ▼                           ▼
┌─────────────────────┐     ┌─────────────────────┐
│  Voice Backend      │     │  Doc App Backend     │
│  Python / FastAPI   │◄───►│  JavaScript         │
└─────────┬───────────┘     └─────────┬────────────┘
          │                           │
          └───────────┬───────────────┘
                      ▼
              ┌───────────────┐
              │  JSON DB      │
              │  (backend)    │
              └───────────────┘
```

- **Voice backend** (Python/FastAPI): Handles voice/LLM flow, calls doc backend to read doctors & create bookings.
- **Doc backend** (JS): Serves doctors, slots, and appointments; reads/writes JSON file.
- **JSON file**: Single source of truth for doctors, slots, and appointments; kept on backend(s). Voice backend can read/write via doc backend API or shared file.

---

## Components

| Component            | Tech           | Role |
|---------------------|----------------|------|
| Voice frontend      | Web            | Mic in, play agent audio; optional transcript display. Connects to Voice backend or directly to OpenAI Realtime (see below). |
| Doc app frontend    | Web            | Client view (ENT details, today/tomorrow state) + Admin view (appointments list) |
| Doc app backend     | JavaScript (Node/Express) | CRUD for doctors, slots, appointments; serves JSON |
| Voice backend       | Python FastAPI | **OpenAI Realtime**: WebSocket (or proxy) to Realtime API; runs **tools** by calling doc backend. Streams audio to/from frontend. |
| DB                  | JSON file(s)   | Stored in backend; e.g. `data/doctors.json`, `data/appointments.json` |

---

## Voice: OpenAI Realtime Model

The voice agent uses **OpenAI's Realtime API** for low-latency, **speech-to-speech** conversation (no separate ASR/TTS).

- **Model:** Realtime speech model (e.g. `gpt-4o-realtime-preview` or current name in [Realtime API docs](https://developers.openai.com/docs/api-reference/realtime)) — processes **audio in, audio out** natively.
- **Connection options:**
  - **WebSocket (server):** Voice backend holds the WebSocket to OpenAI; frontend sends audio to backend, backend forwards to OpenAI and streams responses back. **Tools run on Voice backend** (calls doc backend).
  - **WebRTC (browser):** Frontend can connect to OpenAI Realtime via WebRTC for best client latency; then **tool calls** must be handled by frontend (call doc backend) or by a backend that receives tool requests from the client.
- **Recommended for this prototype:** Voice backend (FastAPI) maintains the **WebSocket to OpenAI Realtime**. Frontend sends raw audio to Voice backend, backend forwards to Realtime; when the model emits a **function_call**, Voice backend executes it (HTTP to doc backend) and sends **function_call_output** back to Realtime. Agent replies (including TTS) come back as audio + optional transcript.
- **Session configuration:**
  - **Instructions:** System prompt describing the doctor-booking agent (ENT, today/tomorrow/day_after_tomorrow, collect name/address/phone, say appointment number).
  - **Input/output:** Audio (e.g. PCM 16-bit 24kHz mono) or as per [Realtime API](https://developers.openai.com/docs/api-reference/realtime).
  - **Tools (function calling):** Expose doc-backend capabilities so the model can drive the demo flow:
    - `get_ent_doctors` — list ENT doctors and their `availableDays` (calls `GET /doctors?specialty=ENT`).
    - `get_doctor_availability` — for a doctor and day, return slots per day and current booking count (calls doc backend to get appointments count).
    - `create_booking` — create appointment with doctor, date, patient name, address, phone; return appointment number (calls `POST /appointments`).
- **API key:** Stored only on Voice backend (env var); never exposed to frontend.

---

## Data Model (JSON)

### 1. Doctors (`doctors.json`)

```json
{
  "doctors": [
    {
      "id": "doc-1",
      "name": "Dr. Kamal Perera",
      "specialty": "ENT",
      "availableDays": ["tomorrow", "day_after_tomorrow"],
      "slotsPerDay": 20,
      "phone": "+94 11 234 5678"
    },
    {
      "id": "doc-2",
      "name": "Dr. Nimal Silva",
      "specialty": "ENT",
      "availableDays": ["tomorrow"],
      "slotsPerDay": 15,
      "phone": "+94 11 345 6789"
    }
  ]
}
```

- `availableDays`: relative — "today", "tomorrow", "day_after_tomorrow" for demo.

### 2. Appointments (`appointments.json`)

```json
{
  "appointments": [
    {
      "id": "apt-001",
      "appointmentNumber": "APT-001",
      "doctorId": "doc-1",
      "doctorName": "Dr. Kamal Perera",
      "date": "day_after_tomorrow",
      "patientName": "John Doe",
      "address": "123 Main St, Colombo",
      "phone": "0771234567",
      "createdAt": "2025-03-15T10:30:00Z",
      "source": "voice"
    }
  ]
}
```

- `source`: "voice" or "app" for demo tracking.

### 3. Booking state (derived per doctor/date)

- **Slots per day**: from `doctors.slotsPerDay`.
- **Current bookings**: count of `appointments` for that `doctorId` + `date`.
- **Openings**: `slotsPerDay - count`.

---

## Demo Flow (Step-by-Step)

### Phase 1 — Before voice: Doc app (client view)

1. User opens **doc app frontend (client side)**.
2. UI shows:
   - ENT doctor details (name, specialty, contact).
   - **Today**: e.g. "No ENT doctors today" or list.
   - **Tomorrow**: e.g. Dr. Kamal, Dr. Nimal — and current booking counts (e.g. 0/15, 0/20).
3. **Day after tomorrow**: e.g. Dr. Kamal — 20 slots, 13 already booked → 7 open.

So user sees current state for today and tomorrow (and optionally day after) with mock data.

---

### Phase 2 — Voice flow

1. User opens **voice frontend** and starts conversation.
2. **User:** "I need an ENT doctor."
   - **AI:** "Tomorrow we have Dr. Kamal Perera and Dr. Nimal Silva. Day after tomorrow we have Dr. Kamal Perera."
3. **User:** "What about Dr. [another name]?"
   - **AI:** "Dr. [name] is not available today but is available tomorrow." (or "we don't have that doctor" — use mock logic.)
4. **User:** "I want to book with Dr. Kamal."
   - **AI:** "Dr. Kamal has 20 openings for day after tomorrow. Currently 13 bookings. Do you want to book?"
5. **User:** "Yes, book it."
   - **AI:** "Please give your name, address, and phone number."
6. **User:** "Name: [X], Address: [Y], Phone: [Z]."
   - **AI:** Confirms and says: "Your appointment number is **APT-XXX**."
7. Voice backend calls doc backend to create appointment; doc backend writes to `appointments.json`.

---

### Phase 3 — After voice: Admin + Client UI

1. **Admin side (doc app):**
   - Open "admin" or "doctor" view.
   - List all appointments (from JSON).
   - New voice booking appears with: name, address, phone, doctor, date, appointment number.
2. **Client side (doc app):**
   - Same ENT / today & tomorrow view.
   - **Day after tomorrow** for Dr. Kamal now shows **14** bookings (13 + 1) — no client details, just count.
   - So "14 is done" = 14 bookings for that doctor/date.

---

## Mock Data (Initial State)

- **Doctors:** 2–3 ENT doctors (e.g. Dr. Kamal, Dr. Nimal). One only tomorrow, one tomorrow + day after. Slots: e.g. 20 and 15.
- **Appointments:** 13 existing bookings for "day_after_tomorrow" for Dr. Kamal (so after one voice booking → 14).
- **Dates:** Use relative labels only: `today`, `tomorrow`, `day_after_tomorrow` to keep demo date-agnostic.

---

## File / Folder Structure (Suggested)

```
voice1/
├── PLAN.md                    # This file
├── doc-backend/               # JS backend for doc app
│   ├── package.json
│   ├── server.js (or index.js)
│   ├── data/
│   │   ├── doctors.json
│   │   └── appointments.json
│   └── routes/ or handlers for doctors, appointments
├── voice-backend/             # Python FastAPI
│   ├── requirements.txt
│   ├── main.py
│   ├── data/                  # optional: copy or symlink; or call doc-backend API only
│   └── (voice/LLM logic)
├── doc-frontend/              # Doc reservation app (client + admin)
│   ├── index.html (or SPA)
│   ├── client view (ENT, today/tomorrow state)
│   └── admin view (appointments list)
└── voice-frontend/            # Voice UI
    └── (simple page with mic + chat or prompts)
```

- JSON files live under **doc-backend** (or shared). Voice backend gets/creates bookings via **HTTP API** from doc backend.

---

## API (Doc Backend — Minimal)

- `GET /doctors` — list doctors (for ENT filter on frontend and voice).
- `GET /doctors?specialty=ENT` — optional filter.
- `GET /appointments` — list appointments (admin: full; client: only counts or public info).
- `GET /appointments?doctorId=doc-1&date=day_after_tomorrow` — for "current bookings" count.
- `POST /appointments` — body: `doctorId, date, patientName, address, phone` → create, return `appointmentNumber` and `id`.

Voice backend will call `POST /appointments` after user provides name, address, phone.

---

## Voice Backend (FastAPI) — OpenAI Realtime

- **Role:** Hold **WebSocket connection to OpenAI Realtime API**; relay audio to/from frontend; execute **tools** by calling doc backend.
- **Endpoints (examples):**
  - `GET /session` or `POST /session` — return ephemeral session/config if using client-direct Realtime (optional).
  - **WebSocket** e.g. `/ws/voice` — client connects, sends binary audio; backend forwards to OpenAI Realtime and streams back response audio (and events). When Realtime sends `conversation.item.added` with type `function_call`, backend runs the tool (HTTP to doc backend), then sends `function_call_output` into the Realtime session.
- **Tool implementation:** For each Realtime function call, map to doc backend:
  - `get_ent_doctors` → `GET {DOC_BACKEND}/doctors?specialty=ENT`
  - `get_doctor_availability` → `GET {DOC_BACKEND}/appointments?doctorId=&date=` then compute count vs slots from doctors.
  - `create_booking` → `POST {DOC_BACKEND}/appointments` with `doctorId, date, patientName, address, phone`; return `appointmentNumber` in the output string.
- **Config:** `OPENAI_API_KEY`, `DOC_BACKEND_URL`; Realtime session **instructions** = doctor-booking agent prompt; declare the three tools in session tools (Realtime API tool schema).
- **Audio format:** Match Realtime API input/output (e.g. PCM 16-bit 24kHz mono); document in API so frontend can send correct format.

---

## Implementation Checklist

- [ ] **Doc backend (JS)**
  - [ ] Init project, add routes for doctors and appointments.
  - [ ] Create `data/doctors.json` and `data/appointments.json` with mock data (13 bookings for Dr. Kamal day_after_tomorrow).
  - [ ] Implement GET/POST and read/write JSON.
- [ ] **Voice backend (Python FastAPI + OpenAI Realtime)**
  - [ ] Init project; WebSocket endpoint that connects to OpenAI Realtime API (WebSocket).
  - [ ] Session: set instructions (doctor-booking agent), register tools `get_ent_doctors`, `get_doctor_availability`, `create_booking`.
  - [ ] On Realtime `function_call` events: call doc backend (HTTP), then send `function_call_output` back to Realtime.
  - [ ] Relay audio: frontend → backend → Realtime; Realtime response audio → backend → frontend.
- [ ] **Doc frontend**
  - [ ] Client view: ENT doctors, today/tomorrow (and day_after_tomorrow) with booking counts; no client details.
  - [ ] Admin view: list appointments with name, address, phone, doctor, date, appointment number.
  - [ ] Use mock data first, then point to doc backend API.
- [ ] **Voice frontend**
  - [ ] UI: mic capture, send audio to Voice backend WebSocket; play response audio; optional transcript display.
  - [ ] Use correct audio format (e.g. PCM 16-bit 24kHz) for Realtime; show appointment number when present in transcript or response.
- [ ] **End-to-end demo**
  - [ ] Run doc backend + voice backend.
  - [ ] Show client view → then run voice flow → then show admin (new appointment) and client (14 done).

---

## Success Criteria for Demo

1. Client view shows ENT details and booking state for today and tomorrow (and day after) with mock data.
2. Voice: user asks for ENT → gets list; asks for another doc → gets "not today, tomorrow"; asks to book → gets "20 openings, 13 booked"; gives name/address/phone → gets appointment number.
3. Doc backend has new row in `appointments.json` with `source: "voice"`.
4. Admin view shows the new appointment with full details.
5. Client view shows 14 bookings for that doctor/date (no client details).

---

## Notes

- **doc.lk reference:** Same idea — see doctors, slots, book. We only mimic "ENT + today/tomorrow + booking count + book by voice."
- **JSON only:** No real DB; restart resets unless we persist the JSON file and don't overwrite it.
- **CORS:** Enable CORS on doc backend for doc frontend and (if needed) voice frontend.
- **Voice:** Uses **OpenAI Realtime API** for real speech-to-speech (no separate Whisper/TTS). See [Realtime API](https://developers.openai.com/docs/api-reference/realtime) and [Voice agents](https://platform.openai.com/docs/guides/voice-agents) for WebSocket/WebRTC and tool-calling details.

Use this plan as the single reference to implement the prototype step by step.
