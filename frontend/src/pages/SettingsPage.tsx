import { ShieldCheck } from "lucide-react";
import { useAuth } from "../hooks/useAuth";

export function SettingsPage() {
  const { user } = useAuth();
  return (
    <div className="max-w-2xl space-y-5">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Settings</h2>
        <p className="text-sm text-slate-500">Account summary and platform demonstration notices.</p>
      </div>

      <div className="card-surface space-y-3 p-6 text-sm">
        <h3 className="text-base font-semibold text-slate-900">Account Details</h3>
        <div className="grid grid-cols-2 gap-3 pt-2">
          <div>
            <div className="text-xs text-slate-400">Full Name</div>
            <div className="font-medium text-slate-900">{user?.full_name}</div>
          </div>
          <div>
            <div className="text-xs text-slate-400">Email</div>
            <div className="font-medium text-slate-900">{user?.email}</div>
          </div>
          <div>
            <div className="text-xs text-slate-400">Role</div>
            <div className="font-medium capitalize text-medical-700">{user?.role}</div>
          </div>
          <div>
            <div className="text-xs text-slate-400">Account Status</div>
            <div className="font-medium text-tealcare-700">{user?.is_active ? "Active" : "Inactive"}</div>
          </div>
        </div>
      </div>

      <div className="flex items-start gap-3 rounded-2xl border border-tealcare-200 bg-tealcare-50/70 p-5 text-sm text-tealcare-800">
        <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-tealcare-600" />
        <div>
          <p className="font-semibold">Synthetic Data & Non-Clinical Notice</p>
          <p className="mt-1 text-tealcare-700">
            This platform uses synthetic demonstration data only. It does not process real patient
            records, real payments, or provide medical diagnoses or professional clinical advice.
          </p>
        </div>
      </div>
    </div>
  );
}
