import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  CalendarCheck,
  CalendarClock,
  CalendarX,
  CreditCard,
  Stethoscope,
  Users,
} from "lucide-react";
import { dashboardApi } from "../services/healthcare";
import { extractApiError } from "../services/api";
import type { DashboardOverview } from "../types";

const STATUS_COLORS: Record<string, string> = {
  scheduled: "#0284c7",
  completed: "#0d9488",
  cancelled: "#e11d48",
  no_show: "#64748b",
};

export function OverviewPage() {
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    dashboardApi
      .overview()
      .then(setData)
      .catch((err) => setError(extractApiError(err, "Failed to load dashboard overview.")))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-medical-100 border-t-medical-600" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        {error ?? "No dashboard data available."}
      </div>
    );
  }

  const { kpis } = data;
  const kpiCards = [
    {
      label: "Total Patients",
      value: kpis.total_patients,
      icon: Users,
      tone: "bg-medical-50 text-medical-700",
    },
    {
      label: "Total Doctors",
      value: kpis.total_doctors,
      icon: Stethoscope,
      tone: "bg-tealcare-50 text-tealcare-700",
    },
    {
      label: "Total Appointments",
      value: kpis.total_appointments,
      icon: CalendarClock,
      tone: "bg-sky-50 text-sky-700",
    },
    {
      label: "Completed Appointments",
      value: kpis.completed_appointments,
      icon: CalendarCheck,
      tone: "bg-emerald-50 text-emerald-700",
    },
    {
      label: "Cancelled Appointments",
      value: kpis.cancelled_appointments,
      icon: CalendarX,
      tone: "bg-rose-50 text-rose-700",
    },
    {
      label: "Pending Payments",
      value: `₹${Number(kpis.pending_payments_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`,
      sub: `${kpis.pending_invoices_count} pending invoice(s)`,
      icon: CreditCard,
      tone: "bg-amber-50 text-amber-700",
    },
  ];

  const revenueData = data.monthly_revenue.map((item) => ({
    month: item.month,
    paid: Number(item.paid),
    pending: Number(item.pending),
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Dashboard Overview</h2>
          <p className="text-sm text-slate-500">
            Live database metrics — scope: <span className="font-medium capitalize text-medical-700">{data.scope}</span>
          </p>
        </div>
        <div className="rounded-xl bg-tealcare-50 px-3.5 py-2 text-xs font-medium text-tealcare-700">
          Paid Revenue: ₹{Number(kpis.paid_revenue_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
        </div>
      </div>

      {/* 6 KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {kpiCards.map(({ label, value, sub, icon: Icon, tone }) => (
          <div key={label} className="card-surface flex items-start justify-between p-5">
            <div>
              <p className="text-sm font-medium text-slate-500">{label}</p>
              <p className="mt-2 text-2xl font-bold text-slate-900">{value}</p>
              {sub && <p className="mt-1 text-xs text-slate-500">{sub}</p>}
            </div>
            <div className={`flex h-11 w-11 items-center justify-center rounded-xl ${tone}`}>
              <Icon className="h-5 w-5" />
            </div>
          </div>
        ))}
      </div>

      {/* 4 Recharts Visualizations */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card-surface p-5">
          <h3 className="mb-4 text-base font-semibold text-slate-900">Monthly Appointments</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.monthly_appointments}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="completed" fill="#0d9488" name="Completed" radius={[4, 4, 0, 0]} />
                <Bar dataKey="scheduled" fill="#0284c7" name="Scheduled" radius={[4, 4, 0, 0]} />
                <Bar dataKey="cancelled" fill="#e11d48" name="Cancelled" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="mb-4 text-base font-semibold text-slate-900">
            Appointment Status Distribution
          </h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.status_distribution}
                  dataKey="count"
                  nameKey="status"
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={95}
                  paddingAngle={3}
                  label={({ status, count }) => `${status.replace("_", " ")}: ${count}`}
                >
                  {data.status_distribution.map((entry) => (
                    <Cell
                      key={entry.status}
                      fill={STATUS_COLORS[entry.status] ?? "#64748b"}
                    />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="mb-4 text-base font-semibold text-slate-900">Monthly Revenue (₹)</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={revenueData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="paid" fill="#0d9488" name="Paid" radius={[4, 4, 0, 0]} />
                <Bar dataKey="pending" fill="#f59e0b" name="Pending" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="mb-4 text-base font-semibold text-slate-900">
            Appointment No-Show Trends (%)
          </h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.no_show_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis unit="%" tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="no_show_rate"
                  stroke="#0284c7"
                  strokeWidth={2.5}
                  dot={{ r: 4 }}
                  name="No-Show Rate (%)"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
