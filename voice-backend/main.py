"""
Voice backend – WebSocket proxy to OpenAI Realtime API.
Uses server_vad with create_response + interrupt_response for automatic
turn management.  Function calls handled via response.function_call_arguments.done.
"""
import asyncio
import json
import os

import httpx
import websockets
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), override=True)

app = FastAPI(title="Voice Backend (Realtime)")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
DOC_BACKEND_URL = os.environ.get("DOC_BACKEND_URL", "http://localhost:3001").rstrip("/")
REALTIME_MODEL = os.environ.get("REALTIME_MODEL", "gpt-4o-mini-realtime-preview")
REALTIME_VOICE = os.environ.get("REALTIME_VOICE", "alloy")
REALTIME_URL = f"wss://api.openai.com/v1/realtime?model={REALTIME_MODEL}"

INTRO_LINE = "Hello, this is Zyshaire Private Channeling Center. How may I help you with your doctor appointment today?"

INSTRUCTIONS = (
    "You are the telephone receptionist of Zyshaire Private Channeling Center.\n"
    "Your FIRST reply in every new call MUST begin exactly with:\n"
    f'"{INTRO_LINE}"\n\n'
    "You ONLY help with channeling / doctor-booking services for this center.\n"
    "If the caller asks about anything unrelated, politely say you can only assist "
    "with Zyshaire channeling bookings.\n\n"
    "Available dates: 2026-03-16 (today), 2026-03-17 (tomorrow), 2026-03-18 (day after).\n"
    "Doctors: ENT - Dr. Kamal Perera (doc-1, Mar 17 & 18), Dr. Nimal Silva (doc-2, Mar 17).\n"
    "Also: Cardiologist, Dermatologist, GP — but only ENT bookable via voice for now.\n\n"
    "Rules:\n"
    "- Keep replies short, friendly, and professional.\n"
    "- When caller asks for ENT doctors, call get_ent_doctors tool.\n"
    "- For availability on a date, call get_doctor_availability tool.\n"
    "- To book: collect patient name, address, phone, then call create_booking.\n"
    "- After a successful booking, always read the appointment number aloud clearly.\n"
    "- Speak in English.\n"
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


def run_tool(name: str, arguments: dict) -> str:
    """Execute a tool by calling the doc-backend REST API."""
    if name == "get_ent_doctors":
        r = httpx.get(f"{DOC_BACKEND_URL}/doctors", params={"specialty": "ENT"}, timeout=10.0)
        r.raise_for_status()
        doctors = r.json().get("doctors", [])
        if not doctors:
            return "No ENT doctors found."
        rows = []
        for d in doctors:
            rows.append(
                f"{d['name']} (id={d['id']}), available: {', '.join(d.get('availableDays', []))}, "
                f"slots/day: {d.get('slotsPerDay')}"
            )
        return " | ".join(rows)

    if name == "get_doctor_availability":
        r = httpx.get(
            f"{DOC_BACKEND_URL}/booking-state",
            params={"doctorId": arguments.get("doctor_id", ""), "date": arguments.get("date", "")},
            timeout=10.0,
        )
        r.raise_for_status()
        s = r.json()
        return (
            f"slots_per_day={s.get('slotsPerDay')}, "
            f"current_bookings={s.get('currentBookings')}, "
            f"openings={s.get('openings')}"
        )

    if name == "create_booking":
        r = httpx.post(
            f"{DOC_BACKEND_URL}/appointments",
            json={
                "doctorId": arguments.get("doctor_id", ""),
                "date": arguments.get("date", ""),
                "patientName": arguments.get("patient_name", ""),
                "address": arguments.get("address", ""),
                "phone": arguments.get("phone", ""),
                "source": "voice",
            },
            timeout=10.0,
        )
        r.raise_for_status()
        return f"booking_created, appointment_number={r.json().get('appointmentNumber', '?')}"

    return f"unknown_tool={name}"


# ---------------------------------------------------------------------------
# OpenAI Realtime event processor
# ---------------------------------------------------------------------------

async def process_openai_event(openai_ws, client_ws: WebSocket, event: dict, state: dict):
    et = event.get("type", "")

    # -- Response lifecycle --------------------------------------------------

    if et == "response.created":
        state["current_response_id"] = event.get("response", {}).get("id")
        state["response_in_flight"] = True
        state["had_function_calls"] = False
        await client_ws.send_json({"type": "audio_reset"})
        return

    if et == "response.done":
        state["response_in_flight"] = False
        state["current_response_id"] = None
        if state.get("had_function_calls"):
            state["had_function_calls"] = False
            await openai_ws.send(json.dumps({"type": "response.create"}))
        return

    # -- Audio output --------------------------------------------------------

    if et == "response.output_audio.delta":
        if event.get("response_id") != state.get("current_response_id"):
            return
        delta = event.get("delta")
        if delta:
            await client_ws.send_json({"type": "audio_delta", "delta": delta})
        return

    # -- Transcript ----------------------------------------------------------

    if et == "response.output_audio_transcript.done":
        transcript = event.get("transcript", "")
        if transcript:
            await client_ws.send_json({"type": "transcript", "text": transcript})
        return

    # -- Function calls (tool use) -------------------------------------------

    if et == "response.function_call_arguments.done":
        call_id = event.get("call_id", "")
        name = event.get("name", "")
        arguments_text = event.get("arguments", "{}")
        try:
            arguments = json.loads(arguments_text) if arguments_text else {}
        except json.JSONDecodeError:
            arguments = {}

        try:
            tool_output = run_tool(name, arguments)
        except Exception as ex:
            tool_output = f"tool_error={ex}"

        await openai_ws.send(
            json.dumps(
                {
                    "type": "conversation.item.create",
                    "item": {
                        "type": "function_call_output",
                        "call_id": call_id,
                        "output": tool_output,
                    },
                }
            )
        )
        state["had_function_calls"] = True
        return

    # -- VAD events (server handles response creation / interruption) --------

    if et == "input_audio_buffer.speech_started":
        await client_ws.send_json({"type": "audio_reset"})
        return

    # -- Errors (suppress known benign ones) ---------------------------------

    if et == "error":
        err = event.get("error", {})
        code = err.get("code", "")
        if code in (
            "conversation_already_has_active_response",
            "response_cancel_not_active",
        ):
            return
        await client_ws.send_json({"type": "error", "message": json.dumps(event)})
        return


# ---------------------------------------------------------------------------
# Relay browser mic audio → OpenAI
# ---------------------------------------------------------------------------

async def relay_client_audio(client_ws: WebSocket, openai_ws):
    try:
        while True:
            msg = await client_ws.receive_text()
            payload = json.loads(msg)
            if payload.get("type") in ("input_audio_buffer.append", "input_audio_buffer.commit"):
                await openai_ws.send(json.dumps(payload))
    except (WebSocketDisconnect, Exception):
        pass


# ---------------------------------------------------------------------------
# Main WebSocket endpoint
# ---------------------------------------------------------------------------

@app.websocket("/ws/voice")
async def ws_voice(client_ws: WebSocket):
    await client_ws.accept()

    if not OPENAI_API_KEY:
        await client_ws.send_json({"type": "error", "message": "OPENAI_API_KEY is missing"})
        await client_ws.close()
        return

    state = {
        "response_in_flight": False,
        "current_response_id": None,
        "had_function_calls": False,
    }

    try:
        async with websockets.connect(
            REALTIME_URL,
            extra_headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
            ping_interval=20,
            ping_timeout=20,
        ) as openai_ws:

            # Configure session (format omitted → defaults to PCM 24 kHz)
            await openai_ws.send(
                json.dumps(
                    {
                        "type": "session.update",
                        "session": {
                            "type": "realtime",
                            "instructions": INSTRUCTIONS,
                            "tools": TOOLS,
                            "tool_choice": "auto",
                            "output_modalities": ["audio"],
                            "audio": {
                                "input": {
                                    "turn_detection": {
                                        "type": "server_vad",
                                        "create_response": True,
                                        "interrupt_response": True,
                                        "silence_duration_ms": 500,
                                        "threshold": 0.5,
                                        "prefix_padding_ms": 300,
                                    },
                                },
                                "output": {
                                    "voice": REALTIME_VOICE,
                                },
                            },
                        },
                    }
                )
            )

            # Kick off the call with the mandatory Zyshaire greeting
            await openai_ws.send(
                json.dumps(
                    {
                        "type": "response.create",
                        "response": {
                            "instructions": (
                                f"Start your reply EXACTLY with: \"{INTRO_LINE}\" "
                                "Do not add anything before it. "
                                "Then wait for the caller to speak."
                            ),
                        },
                    }
                )
            )

            async def openai_to_client():
                async for raw in openai_ws:
                    try:
                        ev = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    await process_openai_event(openai_ws, client_ws, ev, state)

            await asyncio.gather(
                openai_to_client(),
                relay_client_audio(client_ws, openai_ws),
            )

    except Exception as ex:
        try:
            await client_ws.send_json({"type": "error", "message": str(ex)})
        except Exception:
            pass
    finally:
        try:
            await client_ws.close()
        except Exception:
            pass


@app.get("/health")
def health():
    return {"status": "ok", "model": REALTIME_MODEL}
