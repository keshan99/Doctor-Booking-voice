"""Call doc-backend API for Realtime tool execution."""
import httpx

DOC_BACKEND_URL = "http://localhost:3001"


def get_ent_doctors() -> str:
    r = httpx.get(f"{DOC_BACKEND_URL}/doctors", params={"specialty": "ENT"}, timeout=10.0)
    r.raise_for_status()
    data = r.json()
    doctors = data.get("doctors", [])
    if not doctors:
        return "No ENT doctors found."
    lines = []
    for d in doctors:
        days = ", ".join(d.get("availableDays", []))
        lines.append(f"- {d.get('name')} (id: {d.get('id')}): available {days}, {d.get('slotsPerDay')} slots per day.")
    return "\n".join(lines)


def get_doctor_availability(doctor_id: str, date: str) -> str:
    r = httpx.get(
        f"{DOC_BACKEND_URL}/booking-state",
        params={"doctorId": doctor_id, "date": date},
        timeout=10.0,
    )
    r.raise_for_status()
    data = r.json()
    return (
        f"Slots per day: {data['slotsPerDay']}, "
        f"current bookings: {data['currentBookings']}, "
        f"openings: {data['openings']}."
    )


def create_booking(
    doctor_id: str,
    date: str,
    patient_name: str,
    address: str,
    phone: str,
) -> str:
    r = httpx.post(
        f"{DOC_BACKEND_URL}/appointments",
        json={
            "doctorId": doctor_id,
            "date": date,
            "patientName": patient_name,
            "address": address,
            "phone": phone,
            "source": "voice",
        },
        timeout=10.0,
    )
    r.raise_for_status()
    data = r.json()
    apt_num = data.get("appointmentNumber", "?")
    return f"Booked. Appointment number: {apt_num}."
