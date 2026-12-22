import { useEffect, useState, type FormEvent } from "react";
import { Plus, Search } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { appointmentsApi, doctorsApi, patientsApi } from "../services/healthcare";
import { extractApiError } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";
import type { Appointment, AppointmentStatus, Doctor, Patient } from "../types";

export function AppointmentsPage() {
  const { user } = useAuth();
  const isStaff = user?.role === "admin" || user?.role === "doctor";

  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [doctorFilter, setDoctorFilter] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);

  const [form, setForm] = useState({
    patient_id: "",
    doctor_id: "",
    appointment_date: "",
    start_time: "10:00",
    reason: "",
  });

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [apptRes, docRes] = await Promise.all([
        appointmentsApi.list({
          search: search || undefined,
          status: (statusFilter as AppointmentStatus) || undefined,
          doctor_id: doctorFilter ? Number(doctorFilter) : undefined,
          limit: 50,
        }),
        doctorsApi.list({ limit: 50 }),
      ]);
      setAppointments(apptRes.items);
      setDoctors(docRes.items);
      if (isStaff) {
        const patRes = await patientsApi.list({ limit: 50 });
        setPatients(patRes.items);
      }
    } catch (err) {
      setError(extractApiError(err, "Unable to load appointments."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleBook = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await appointmentsApi.book({
        patient_id: isStaff ? Number(form.patient_id) : undefined,
        doctor_id: Number(form.doctor_id),
        appointment_date: form.appointment_date,
        start_time: `${form.start_time}:00`,
        reason: form.reason,
      });
      setShowModal(false);
      setForm({ patient_id: "", doctor_id: "", appointment_date: "", start_time: "10:00", reason: "" });
      await load();
    } catch (err) {
      setError(extractApiError(err, "Could not book appointment."));
    }
  };

  const handleCancel = async (id: number) => {
    if (!window.confirm("Cancel this appointment and release the time slot?")) return;
    try {
      await appointmentsApi.cancel(id);
      await load();
    } catch (err) {
      setError(extractApiError(err, "Could not cancel appointment."));
    }
  };

  const handleStatusChange = async (id: number, status: AppointmentStatus) => {
    try {
      await appointmentsApi.updateStatus(id, status);
      await load();
    } catch (err) {
      setError(extractApiError(err, "Could not update status."));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Appointments</h2>
          <p className="text-sm text-slate-500">Schedule, filter, and manage appointments with double-booking prevention.</p>
        </div>
        <button onClick={() => setShowModal(true)} className="btn-primary">
          <Plus className="h-4 w-4" /> Book Appointment
        </button>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          void load();
        }}
        className="flex flex-wrap gap-2"
      >
        <div className="relative min-w-[200px] flex-1 max-w-xs">
          <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
          <input className="input-field pl-9" placeholder="Search code, patient, reason…" value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <select className="input-field max-w-[180px]" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All statuses</option>
          <option value="scheduled">Scheduled</option>
          <option value="completed">Completed</option>
          <option value="cancelled">Cancelled</option>
          <option value="no_show">No-show</option>
        </select>
        <select className="input-field max-w-[200px]" value={doctorFilter} onChange={(e) => setDoctorFilter(e.target.value)}>
          <option value="">All doctors</option>
          {doctors.map((d) => (
            <option key={d.id} value={d.id}>{d.full_name}</option>
          ))}
        </select>
        <button type="submit" className="btn-secondary">Apply</button>
      </form>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      <div className="card-surface overflow-x-auto">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading appointments…</div>
        ) : appointments.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">No appointments found.</div>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50/70 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3">Date / Time</th>
                <th className="px-4 py-3">Patient</th>
                <th className="px-4 py-3">Doctor</th>
                <th className="px-4 py-3">Reason</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {appointments.map((a) => (
                <tr key={a.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3 font-mono text-xs text-slate-600">{a.appointment_code}</td>
                  <td className="px-4 py-3 text-slate-800">
                    <div>{a.appointment_date}</div>
                    <div className="text-xs text-slate-500">{a.start_time.slice(0, 5)}–{a.end_time.slice(0, 5)}</div>
                  </td>
                  <td className="px-4 py-3 font-medium text-slate-900">{a.patient_name}</td>
                  <td className="px-4 py-3">
                    <div className="text-slate-900">{a.doctor_name}</div>
                    <div className="text-xs text-medical-700">{a.doctor_specialization}</div>
                  </td>
                  <td className="px-4 py-3 text-slate-600">{a.reason}</td>
                  <td className="px-4 py-3"><StatusBadge value={a.status} /></td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex justify-end gap-2">
                      {isStaff && a.status === "scheduled" && (
                        <>
                          <button onClick={() => handleStatusChange(a.id, "completed")} className="rounded-lg px-2 py-1 text-xs font-medium text-tealcare-700 hover:bg-tealcare-50">
                            Complete
                          </button>
                          <button onClick={() => handleStatusChange(a.id, "no_show")} className="rounded-lg px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100">
                            No-show
                          </button>
                        </>
                      )}
                      {a.status === "scheduled" && (
                        <button onClick={() => handleCancel(a.id)} className="rounded-lg px-2 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50">
                          Cancel
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="card-surface w-full max-w-md p-6">
            <h3 className="text-lg font-semibold text-slate-900">Book Appointment</h3>
            <form onSubmit={handleBook} className="mt-4 space-y-3">
              {isStaff && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Patient</label>
                  <select required className="input-field" value={form.patient_id} onChange={(e) => setForm({ ...form, patient_id: e.target.value })}>
                    <option value="">Select patient…</option>
                    {patients.map((p) => (
                      <option key={p.id} value={p.id}>{p.full_name} ({p.patient_code})</option>
                    ))}
                  </select>
                </div>
              )}
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Doctor</label>
                <select required className="input-field" value={form.doctor_id} onChange={(e) => setForm({ ...form, doctor_id: e.target.value })}>
                  <option value="">Select doctor…</option>
                  {doctors.map((d) => (
                    <option key={d.id} value={d.id}>{d.full_name} — {d.specialization}</option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Date</label>
                  <input type="date" required className="input-field" value={form.appointment_date} onChange={(e) => setForm({ ...form, appointment_date: e.target.value })} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Start Time</label>
                  <input type="time" required className="input-field" value={form.start_time} onChange={(e) => setForm({ ...form, start_time: e.target.value })} />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Reason</label>
                <input required className="input-field" placeholder="e.g. Routine consultation" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowModal(false)} className="btn-secondary">Cancel</button>
                <button type="submit" className="btn-primary">Confirm Booking</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
