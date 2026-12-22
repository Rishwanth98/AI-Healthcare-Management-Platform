import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Activity, AlertCircle } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { extractApiError } from "../services/api";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(extractApiError(err, "Invalid email or password."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-medical-50 via-white to-tealcare-50 p-4">
      <div className="card-surface w-full max-w-md p-8">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-medical-600 to-tealcare-600 text-white shadow-sm">
            <Activity className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900">CarePulse AI</h1>
            <p className="text-xs font-medium text-tealcare-600">
              Healthcare Management Platform
            </p>
          </div>
        </div>

        <h2 className="text-lg font-semibold text-slate-900">Sign in to your account</h2>
        <p className="mt-1 text-sm text-slate-500">
          Access appointments, billing, analytics, and your AI assistant.
        </p>

        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">Email</label>
            <input
              type="email"
              required
              className="input-field"
              placeholder="admin@healthcare.demo"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">Password</label>
            <input
              type="password"
              required
              className="input-field"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <button type="submit" disabled={submitting} className="btn-primary w-full">
            {submitting ? "Signing in…" : "Sign in"}
          </button>
        </form>

        <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-600">
          <p className="font-semibold text-slate-800">Synthetic demo accounts</p>
          <p className="mt-1">Admin: <code>admin@healthcare.demo</code></p>
          <p>Doctor: <code>aanya.sharma@healthcare.demo</code> / <code>DoctorDemo!123</code></p>
          <p>Patient: <code>arjun.verma@example.demo</code> / <code>PatientDemo!123</code></p>
        </div>

        <p className="mt-5 text-center text-sm text-slate-500">
          New patient?{" "}
          <Link to="/register" className="font-semibold text-medical-600 hover:text-medical-700">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
