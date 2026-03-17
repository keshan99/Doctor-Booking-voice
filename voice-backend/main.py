"""
Voice backend – ephemeral token minting for OpenAI Realtime WebRTC.

Only job: call OpenAI REST API to create a short-lived client secret
that the browser uses to connect via WebRTC directly to OpenAI.
All audio flows browser ↔ OpenAI (backend is NOT in the audio path).
Tool calls are executed client-side.
"""
import json
import os

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv(
    dotenv_path=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"),
    override=True,
)

app = FastAPI(title="Voice Backend (Realtime WebRTC)")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
REALTIME_MODEL = os.environ.get("REALTIME_MODEL", "gpt-4o-mini-realtime")
REALTIME_VOICE = os.environ.get("REALTIME_VOICE", "alloy")

INSTRUCTIONS = (
    "You are a friendly phone receptionist at Zyshaire Private Channeling Center. "
    "You help callers book doctor appointments.\n\n"
    "IMPORTANT: Do NOT repeat your greeting. Only greet once at the very start. "
    "After that, have a normal conversation — listen to the caller and respond to what they say.\n\n"
    "If the caller asks about anything unrelated to doctor appointments, "
    "politely say you can only help with Zyshaire channeling bookings.\n\n"
    "Use the provided tools to look up doctors, availability, and to create bookings.\n"
    "Never guess or make up doctor names, dates, or slot counts — always call a tool.\n\n"
    "BOOKING FLOW:\n"
    "1. When the caller asks for a doctor or specialty, call get_ent_doctors.\n"
    "2. When they pick a doctor and date, call get_doctor_availability.\n"
    "3. To book, you need: patient name, address, phone number.\n"
    "4. Ask for ALL three in ONE question: 'May I have your name, address, and phone number?'\n"
    "5. When the caller gives info, REMEMBER it. Do NOT ask again for something already provided.\n"
    "6. If the caller already said the doctor name and date, do NOT ask again.\n"
    "7. Once you have all info, call create_booking immediately.\n"
    "8. After booking, clearly read the appointment number aloud.\n\n"
    "CRITICAL: Pay close attention to what the caller says. If they already gave their name, "
    "address, or phone, confirm it back — do NOT ask for it again.\n\n"
    "Keep replies short and natural. Speak in English.\n"
)

TOOLS = [
    {
        "type": "function",
        "name": "get_ent_doctors",
        "description": "List ENT doctors with their available dates and slot counts.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_doctor_availability",
        "description": "Get how many slots are open for a specific doctor on a specific date.",
        "parameters": {
            "type": "object",
            "properties": {
                "doctor_id": {"type": "string", "description": "Doctor ID, e.g. doc-1"},
                "date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
            },
            "required": ["doctor_id", "date"],
        },
    },
    {
        "type": "function",
        "name": "create_booking",
        "description": "Create a new appointment for a patient.",
        "parameters": {
            "type": "object",
            "properties": {
                "doctor_id": {"type": "string"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "patient_name": {"type": "string"},
                "address": {"type": "string"},
                "phone": {"type": "string"},
            },
            "required": ["doctor_id", "date", "patient_name", "address", "phone"],
        },
    },
]

SESSION_CONFIG = {
    "type": "realtime",
    "model": REALTIME_MODEL,
    "instructions": INSTRUCTIONS,
    "tools": TOOLS,
    "tool_choice": "auto",
    "output_modalities": ["audio"],
    "audio": {
        "input": {
            "transcription": {"model": "gpt-4o-mini-transcribe"},
            "turn_detection": {
                "type": "server_vad",
                "create_response": True,
                "interrupt_response": True,
                "silence_duration_ms": 600,
                "threshold": 0.3,
                "prefix_padding_ms": 400,
            },
        },
        "output": {
            "voice": REALTIME_VOICE,
        },
    },
}


@app.get("/token")
async def get_token():
    """Mint an ephemeral client secret for browser-side WebRTC."""
    if not OPENAI_API_KEY:
        return JSONResponse(
            {"error": "OPENAI_API_KEY not configured"}, status_code=500
        )

    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            "https://api.openai.com/v1/realtime/client_secrets",
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={"session": SESSION_CONFIG},
        )

    if r.status_code >= 400:
        return JSONResponse(
            {"error": f"OpenAI {r.status_code}: {r.text}"}, status_code=r.status_code
        )

    return JSONResponse(r.json())


@app.get("/health")
def health():
    return {"status": "ok", "model": REALTIME_MODEL, "mode": "webrtc-ephemeral"}
