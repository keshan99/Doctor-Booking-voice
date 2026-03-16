const express = require('express');
const cors = require('cors');
const fs = require('fs');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 3001;
const DATA_DIR = path.join(__dirname, 'data');
const DOCTORS_PATH = path.join(DATA_DIR, 'doctors.json');
const APPOINTMENTS_PATH = path.join(DATA_DIR, 'appointments.json');

app.use(cors());
app.use(express.json());

function readJson(filePath) {
  const data = fs.readFileSync(filePath, 'utf8');
  return JSON.parse(data);
}

function writeJson(filePath, obj) {
  fs.writeFileSync(filePath, JSON.stringify(obj, null, 2), 'utf8');
}

// GET /doctors — list doctors, optional ?specialty=ENT
app.get('/doctors', (req, res) => {
  try {
    const { doctors } = readJson(DOCTORS_PATH);
    const specialty = req.query.specialty;
    let list = doctors;
    if (specialty) {
      list = doctors.filter(d => d.specialty && d.specialty.toLowerCase() === specialty.toLowerCase());
    }
    res.json({ doctors: list });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// GET /appointments — list all (admin) or filter by doctorId & date
app.get('/appointments', (req, res) => {
  try {
    const { appointments } = readJson(APPOINTMENTS_PATH);
    const { doctorId, date } = req.query;
    let list = appointments;
    if (doctorId) list = list.filter(a => a.doctorId === doctorId);
    if (date) list = list.filter(a => a.date === date);
    res.json({ appointments: list });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// GET /booking-state — for a doctor and date: slotsPerDay, currentBookings, openings
app.get('/booking-state', (req, res) => {
  try {
    const { doctorId, date } = req.query;
    if (!doctorId || !date) {
      return res.status(400).json({ error: 'doctorId and date required' });
    }
    const { doctors } = readJson(DOCTORS_PATH);
    const { appointments } = readJson(APPOINTMENTS_PATH);
    const doctor = doctors.find(d => d.id === doctorId);
    if (!doctor) return res.status(404).json({ error: 'Doctor not found' });
    const currentBookings = appointments.filter(a => a.doctorId === doctorId && a.date === date).length;
    const slotsPerDay = doctor.slotsPerDay || 0;
    res.json({
      doctorId,
      date,
      slotsPerDay,
      currentBookings,
      openings: Math.max(0, slotsPerDay - currentBookings),
    });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// POST /appointments — create appointment (voice or app)
app.post('/appointments', (req, res) => {
  try {
    const { doctorId, date, patientName, address, phone, source = 'app' } = req.body;
    if (!doctorId || !date || !patientName || !address || !phone) {
      return res.status(400).json({ error: 'doctorId, date, patientName, address, phone required' });
    }
    const data = readJson(APPOINTMENTS_PATH);
    const doctorsData = readJson(DOCTORS_PATH);
    const doctor = doctorsData.doctors.find(d => d.id === doctorId);
    if (!doctor) return res.status(404).json({ error: 'Doctor not found' });

    const nextNum = data.appointments.length + 1;
    const appointmentNumber = `APT-${String(nextNum).padStart(3, '0')}`;
    const id = `apt-${String(nextNum).padStart(3, '0')}`;
    const appointment = {
      id,
      appointmentNumber,
      doctorId,
      doctorName: doctor.name,
      date,
      patientName,
      address,
      phone,
      createdAt: new Date().toISOString(),
      source: source === 'voice' ? 'voice' : 'app',
    };
    data.appointments.push(appointment);
    writeJson(APPOINTMENTS_PATH, data);
    res.status(201).json({ id: appointment.id, appointmentNumber: appointment.appointmentNumber, appointment });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.listen(PORT, () => {
  console.log(`Doc backend running at http://localhost:${PORT}`);
});
