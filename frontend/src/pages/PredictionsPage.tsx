import { useEffect, useState, type FormEvent } from "react";
import { AlertTriangle, BrainCircuit } from "lucide-react";
import { mlApi } from "../services/healthcare";
import { extractApiError } from "../services/api";

export function PredictionsPage() {
  const [noShowForm, setNoShowForm] = useState({
    patient_age: 34,
    previous_appointment_count: 5,
    previous_no_show_count: 1,
    days_between_booking_and_appointment: 12,
    appointment_weekday: 0,
    appointment_hour: 10,
    reminder_sent: true,
  });
  const [riskForm, setRiskForm] = useState({
    age: 42,
    missed_appointments_last_year: 2,
    pending_invoices_count: 1,
    avg_days_since_last_visit: 90,
    annual_visits: 4,
    reminder_response_rate: 0.65,
  });

  const [noShowResult, setNoShowResult] = useState<Awaited<ReturnType<typeof mlApi.predictNoShow>> | null>(null);
  const [riskResult, setRiskResult] = useState<Awaited<ReturnType<typeof mlApi.predictPatientRisk>> | null>(null);
  const [metrics, setMetrics] = useState<Awaited<ReturnType<typeof mlApi.metrics>> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    mlApi.metrics().then(setMetrics).catch(() => undefined);
  }, []);

  const submitNoShow = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await mlApi.predictNoShow({
        ...noShowForm,
        patient_age: Number(noShowForm.patient_age),
        previous_appointment_count: Number(noShowForm.previous_appointment_count),
        previous_no_show_count: Number(noShowForm.previous_no_show_count),
        days_between_booking_and_appointment: Number(noShowForm.days_between_booking_and_appointment),
        appointment_weekday: Number(noShowForm.appointment_weekday),
        appointment_hour: Number(noShowForm.appointment_hour),
      });
      setNoShowResult(res);
    } catch (err) {
      setError(extractApiError(err, "No-show prediction failed."));
    }
  };

  const submitRisk = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await mlApi.predictPatientRisk({
        ...riskForm,
        age: Number(riskForm.age),
        missed_appointments_last_year: Number(riskForm.missed_appointments_last_year),
        pending_invoices_count: Number(riskForm.pending_invoices_count),
        avg_days_since_last_visit: Number(riskForm.avg_days_since_last_visit),
        annual_visits: Number(riskForm.annual_visits),
        reminder_response_rate: Number(riskForm.reminder_response_rate),
      });
      setRiskResult(res);
    } catch (err) {
      setError(extractApiError(err, "Risk demo prediction failed."));
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">AI Predictions</h2>
        <p className="text-sm text-slate-500">
          Two independent Random Forest workflows trained on synthetic demonstration data.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="grid gap-6 xl:grid-cols-2">
        {/* Model 1 */}
        <div className="card-surface p-6">
          <div className="flex items-center gap-2.5">
            <BrainCircuit className="h-5 w-5 text-medical-600" />
            <h3 className="text-lg font-semibold text-slate-900">
              1. Appointment No-Show Prediction
            </h3>
          </div>
          {metrics?.no_show && (
            <p className="mt-1 text-xs text-slate-500">
              Test Accuracy: {(metrics.no_show.accuracy * 100).toFixed(1)}% · F1: {metrics.no_show.f1_score} · ROC-AUC: {metrics.no_show.roc_auc}
            </p>
          )}

          <form onSubmit={submitNoShow} className="mt-4 grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Patient Age</label>
              <input type="number" className="input-field" value={noShowForm.patient_age} onChange={(e) => setNoShowForm({ ...noShowForm, patient_age: Number(e.target.value) })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Days Lead Time</label>
              <input type="number" className="input-field" value={noShowForm.days_between_booking_and_appointment} onChange={(e) => setNoShowForm({ ...noShowForm, days_between_booking_and_appointment: Number(e.target.value) })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Previous Appointments</label>
              <input type="number" min={0} className="input-field" value={noShowForm.previous_appointment_count} onChange={(e) => setNoShowForm({ ...noShowForm, previous_appointment_count: Number(e.target.value) })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Previous No-Shows</label>
              <input type="number" min={0} className="input-field" value={noShowForm.previous_no_show_count} onChange={(e) => setNoShowForm({ ...noShowForm, previous_no_show_count: Number(e.target.value) })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Weekday (0=Mon..5=Sat)</label>
              <input type="number" min={0} max={6} className="input-field" value={noShowForm.appointment_weekday} onChange={(e) => setNoShowForm({ ...noShowForm, appointment_weekday: Number(e.target.value) })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Appointment Hour</label>
              <input type="number" min={0} max={23} className="input-field" value={noShowForm.appointment_hour} onChange={(e) => setNoShowForm({ ...noShowForm, appointment_hour: Number(e.target.value) })} />
            </div>
            <label className="flex items-center gap-2 text-sm text-slate-700 sm:col-span-2">
              <input type="checkbox" checked={noShowForm.reminder_sent} onChange={(e) => setNoShowForm({ ...noShowForm, reminder_sent: e.target.checked })} />
              Reminder sent to patient
            </label>
            <div className="sm:col-span-2">
              <button type="submit" className="btn-primary w-full">Predict No-Show Probability</button>
            </div>
          </form>

          {noShowResult && (
            <div className="mt-5 space-y-2 rounded-xl border border-medical-200 bg-medical-50/50 p-4 text-sm">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-900">
                  Prediction: <span className="capitalize text-medical-700">{noShowResult.predicted_label.replace("_", " ")}</span>
                </span>
                <span className="font-bold text-medical-700">
                  {(noShowResult.no_show_probability * 100).toFixed(1)}%
                </span>
              </div>
              <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
                <div className="h-full bg-medical-600" style={{ width: `${noShowResult.no_show_probability * 100}%` }} />
              </div>
              <p className="text-xs text-slate-600">{noShowResult.explanation}</p>
            </div>
          )}
        </div>

        {/* Model 2 */}
        <div className="card-surface p-6">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="h-5 w-5 text-amber-500" />
            <h3 className="text-lg font-semibold text-slate-900">
              2. Patient Risk Classification (Demo Only)
            </h3>
          </div>
          {metrics?.patient_risk_demo && (
            <p className="mt-1 text-xs text-slate-500">
              Test Accuracy: {(metrics.patient_risk_demo.accuracy * 100).toFixed(1)}% · Macro-F1: {metrics.patient_risk_demo.f1_macro}
            </p>
          )}

          <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs text-amber-800">
            <strong>Non-clinical educational demo:</strong> Synthetic, clinically unvalidated tiers only. Never use for diagnosis or treatment decisions.
          </div>

          <form onSubmit={submitRisk} className="mt-4 grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Age</label>
              <input type="number" className="input-field" value={riskForm.age} onChange={(e) => setRiskForm({ ...riskForm, age: Number(e.target.value) })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Missed Appts (1 yr)</label>
              <input type="number" min={0} className="input-field" value={riskForm.missed_appointments_last_year} onChange={(e) => setRiskForm({ ...riskForm, missed_appointments_last_year: Number(e.target.value) })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Pending Invoices</label>
              <input type="number" min={0} className="input-field" value={riskForm.pending_invoices_count} onChange={(e) => setRiskForm({ ...riskForm, pending_invoices_count: Number(e.target.value) })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Avg Days Since Visit</label>
              <input type="number" min={0} className="input-field" value={riskForm.avg_days_since_last_visit} onChange={(e) => setRiskForm({ ...riskForm, avg_days_since_last_visit: Number(e.target.value) })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Annual Visits</label>
              <input type="number" min={0} className="input-field" value={riskForm.annual_visits} onChange={(e) => setRiskForm({ ...riskForm, annual_visits: Number(e.target.value) })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Reminder Response (0–1)</label>
              <input type="number" min={0} max={1} step={0.05} className="input-field" value={riskForm.reminder_response_rate} onChange={(e) => setRiskForm({ ...riskForm, reminder_response_rate: Number(e.target.value) })} />
            </div>
            <div className="sm:col-span-2">
              <button type="submit" className="btn-teal w-full">Run Educational Demo Classifier</button>
            </div>
          </form>

          {riskResult && (
            <div className="mt-5 space-y-2 rounded-xl border border-tealcare-200 bg-tealcare-50/50 p-4 text-sm">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-900">
                  Demo Category: <span className="capitalize text-tealcare-700">{riskResult.predicted_category.replace(/_/g, " ")}</span>
                </span>
                <span className="font-bold text-tealcare-700">
                  {(riskResult.confidence * 100).toFixed(1)}% conf.
                </span>
              </div>
              <div className="space-y-1 pt-1 text-xs text-slate-600">
                {riskResult.important_features.slice(0, 4).map((f) => (
                  <div key={f.feature} className="flex justify-between">
                    <span>{f.feature}</span>
                    <span className="font-mono">{(f.importance * 100).toFixed(1)}%</span>
                  </div>
                ))}
              </div>
              <p className="text-[11px] text-amber-800">{riskResult.disclaimer}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
