const STYLES: Record<string, string> = {
  scheduled: "bg-medical-50 text-medical-700 border-medical-200",
  completed: "bg-tealcare-50 text-tealcare-700 border-tealcare-200",
  paid: "bg-tealcare-50 text-tealcare-700 border-tealcare-200",
  pending: "bg-amber-50 text-amber-700 border-amber-200",
  cancelled: "bg-rose-50 text-rose-700 border-rose-200",
  no_show: "bg-slate-100 text-slate-700 border-slate-300",
  active: "bg-tealcare-50 text-tealcare-700 border-tealcare-200",
  inactive: "bg-slate-100 text-slate-600 border-slate-200",
};

export function StatusBadge({ value }: { value: string }) {
  const normalized = value.toLowerCase();
  const classes = STYLES[normalized] ?? "bg-slate-100 text-slate-700 border-slate-200";
  const label = normalized.replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${classes}`}
    >
      {label}
    </span>
  );
}
