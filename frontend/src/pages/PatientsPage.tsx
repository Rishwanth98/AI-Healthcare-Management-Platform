import { useEffect, useState, type FormEvent } from "react";
import { Plus, Search, UserX } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { patientsApi } from "../services/healthcare";
import { extractApiError } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";
import type { Gender, Patient } from "../types";

export function PatientsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const isPatient = user?.role === "patient";

  const [patients, setPatients] = useState<Patient[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({
    full_name: "",
    age: 30,
    gender: "female" as Gender,
    email: "",
    phone: "",
    address: "",
    password: "",
  });

  const load = async (query = search) => {
    setLoading(true);
    setError(null);
    try {
      if (isPatient) {
        const own = await patientsApi.me();
        setPatients([own]);
      } else {
        const res = await patientsApi.list({ search: query || undefined, limit: 50 });
        setPatients(res.items);
      }
    } catch (err) {
      setError(extractApiError(err, "Unable to load patients."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isPatient]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await patientsApi.create({
        ...form,
        age: Number(form.age),
        password: form.password || undefined,
      });
      setShowModal(false);
      setForm({ full_name: "", age: 30, gender: "female", email: "", phone: "", address: "", password: "" });
      await load();
    } catch (err) {
      setError(extractApiError(err, "Could not create patient."));
    }
  };

  const handleDeactivate = async (patient: Patient) => {
    if (!window.confirm(`Deactivate patient ${patient.full_name}?`)) return;
    try {
      await patientsApi.deactivate(patient.id);
      await load();
    } catch (err) {
      setError(extractApiError(err, "Could not deactivate patient."));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">
            {isPatient ? "My Patient Profile" : "Patients"}
          </h2>
          <p className="text-sm text-slate-500">
            {isPatient
              ? "Your synthetic demonstration profile."
              : "Manage patient profiles, contact details, and status."}
          </p>
        </div>
        {isAdmin && (
          <button onClick={() => setShowModal(true)} className="btn-primary">
            <Plus className="h-4 w-4" /> Add Patient
          </button>
        )}
      </div>

      {!isPatient && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void load(search);
          }}
          className="flex max-w-md gap-2"
        >
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
            <input
              className="input-field pl-9"
              placeholder="Search name, code, email, phone…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <button type="submit" className="btn-secondary">
            Search
          </button>
        </form>
      )}

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="card-surface overflow-x-auto">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading patients…</div>
        ) : patients.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">No patients found.</div>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50/70 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Age / Gender</th>
                <th className="px-4 py-3">Contact</th>
                <th className="px-4 py-3">Registered</th>
                <th className="px-4 py-3">Status</th>
                {isAdmin && <th className="px-4 py-3 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {patients.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3 font-mono text-xs text-slate-600">{p.patient_code}</td>
                  <td className="px-4 py-3 font-medium text-slate-900">{p.full_name}</td>
                  <td className="px-4 py-3 capitalize text-slate-600">
                    {p.age} · {p.gender.replace(/_/g, " ")}
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    <div>{p.email}</div>
                    <div className="text-xs text-slate-400">{p.phone}</div>
                  </td>
                  <td className="px-4 py-3 text-slate-600">{p.registration_date}</td>
                  <td className="px-4 py-3">
                    <StatusBadge value={p.is_active ? "active" : "inactive"} />
                  </td>
                  {isAdmin && (
                    <td className="px-4 py-3 text-right">
                      {p.is_active && (
                        <button
                          onClick={() => handleDeactivate(p)}
                          className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-50"
                        >
                          <UserX className="h-3.5 w-3.5" /> Deactivate
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="card-surface w-full max-w-lg p-6">
            <h3 className="text-lg font-semibold text-slate-900">Add New Patient</h3>
            <form onSubmit={handleCreate} className="mt-4 grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-600">Full Name</label>
                <input required className="input-field" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Email</label>
                <input type="email" required className="input-field" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Phone</label>
                <input required className="input-field" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Age</label>
                <input type="number" min={0} max={125} required className="input-field" value={form.age} onChange={(e) => setForm({ ...form, age: Number(e.target.value) })} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Gender</label>
                <select className="input-field" value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value as Gender })}>
                  <option value="female">Female</option>
                  <option value="male">Male</option>
                  <option value="other">Other</option>
                  <option value="prefer_not_to_say">Prefer not to say</option>
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-600">Address</label>
                <input required className="input-field" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-600">Optional Login Password (min 8 chars)</label>
                <input type="password" minLength={8} className="input-field" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
              </div>
              <div className="mt-2 flex justify-end gap-2 sm:col-span-2">
                <button type="button" onClick={() => setShowModal(false)} className="btn-secondary">Cancel</button>
                <button type="submit" className="btn-primary">Create Patient</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
