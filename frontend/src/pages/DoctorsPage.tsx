import { useEffect, useState, type FormEvent } from "react";
import { Plus, Search, Stethoscope } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { doctorsApi } from "../services/healthcare";
import { extractApiError } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";
import type { Doctor } from "../types";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function DoctorsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [search, setSearch] = useState("");
  const [specialization, setSpecialization] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({
    full_name: "",
    specialization: "",
    email: "",
    phone: "",
    consultation_fee: 800,
    experience_years: 5,
    bio: "",
  });

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await doctorsApi.list({
        search: search || undefined,
        specialization: specialization || undefined,
        limit: 50,
      });
      setDoctors(res.items);
    } catch (err) {
      setError(extractApiError(err, "Unable to load doctors."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await doctorsApi.create({
        ...form,
        consultation_fee: Number(form.consultation_fee),
        experience_years: Number(form.experience_years),
      });
      setShowModal(false);
      setForm({ full_name: "", specialization: "", email: "", phone: "", consultation_fee: 800, experience_years: 5, bio: "" });
      await load();
    } catch (err) {
      setError(extractApiError(err, "Could not add doctor."));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Doctors</h2>
          <p className="text-sm text-slate-500">Browse specialists, consultation fees, and weekly availability.</p>
        </div>
        {isAdmin && (
          <button onClick={() => setShowModal(true)} className="btn-primary">
            <Plus className="h-4 w-4" /> Add Doctor
          </button>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          void load();
        }}
        className="flex flex-wrap gap-2"
      >
        <div className="relative min-w-[220px] flex-1 max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
          <input
            className="input-field pl-9"
            placeholder="Search doctor name or code…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <input
          className="input-field max-w-xs"
          placeholder="Filter specialization (e.g. Cardiology)"
          value={specialization}
          onChange={(e) => setSpecialization(e.target.value)}
        />
        <button type="submit" className="btn-secondary">Filter</button>
      </form>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {loading ? (
        <div className="card-surface p-8 text-center text-sm text-slate-500">Loading doctors…</div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {doctors.map((doc) => (
            <div key={doc.id} className="card-surface flex flex-col justify-between p-5">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-tealcare-50 text-tealcare-700">
                      <Stethoscope className="h-5 w-5" />
                    </div>
                    <div>
                      <h3 className="font-semibold text-slate-900">{doc.full_name}</h3>
                      <p className="text-xs font-medium text-medical-700">{doc.specialization}</p>
                    </div>
                  </div>
                  <StatusBadge value={doc.is_active ? "active" : "inactive"} />
                </div>
                {doc.bio && <p className="mt-3 text-xs leading-relaxed text-slate-500">{doc.bio}</p>}
                <div className="mt-4 grid grid-cols-2 gap-2 rounded-xl bg-slate-50 p-3 text-xs">
                  <div>
                    <div className="text-slate-400">Experience</div>
                    <div className="font-semibold text-slate-800">{doc.experience_years} yrs</div>
                  </div>
                  <div>
                    <div className="text-slate-400">Consultation Fee</div>
                    <div className="font-semibold text-slate-800">₹{Number(doc.consultation_fee).toFixed(2)}</div>
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {doc.availability_slots.map((slot) => (
                    <span
                      key={slot.id}
                      className="rounded-lg bg-medical-50 px-2 py-0.5 text-[11px] font-medium text-medical-700"
                    >
                      {DAYS[slot.day_of_week]} {slot.start_time.slice(0, 5)}–{slot.end_time.slice(0, 5)}
                    </span>
                  ))}
                </div>
              </div>
              <div className="mt-4 border-t border-slate-100 pt-3 text-xs text-slate-500">
                {doc.email} · {doc.phone}
              </div>
            </div>
          ))}
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="card-surface w-full max-w-lg p-6">
            <h3 className="text-lg font-semibold text-slate-900">Add New Doctor</h3>
            <form onSubmit={handleCreate} className="mt-4 grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-600">Full Name</label>
                <input required className="input-field" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Specialization</label>
                <input required className="input-field" value={form.specialization} onChange={(e) => setForm({ ...form, specialization: e.target.value })} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Experience (yrs)</label>
                <input type="number" min={0} required className="input-field" value={form.experience_years} onChange={(e) => setForm({ ...form, experience_years: Number(e.target.value) })} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Email</label>
                <input type="email" required className="input-field" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Phone</label>
                <input required className="input-field" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-600">Consultation Fee (₹)</label>
                <input type="number" min={0} required className="input-field" value={form.consultation_fee} onChange={(e) => setForm({ ...form, consultation_fee: Number(e.target.value) })} />
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-600">Bio</label>
                <textarea rows={2} className="input-field" value={form.bio} onChange={(e) => setForm({ ...form, bio: e.target.value })} />
              </div>
              <div className="mt-2 flex justify-end gap-2 sm:col-span-2">
                <button type="button" onClick={() => setShowModal(false)} className="btn-secondary">Cancel</button>
                <button type="submit" className="btn-primary">Create Doctor</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
