import { useEffect, useState } from "react";
import { CreditCard } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { billingApi } from "../services/healthcare";
import { extractApiError } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";
import type { BillingSummary, Invoice, Payment } from "../types";

export function BillingPage() {
  const { user } = useAuth();
  const canPay = user?.role === "admin" || user?.role === "patient";

  const [summary, setSummary] = useState<BillingSummary | null>(null);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [tab, setTab] = useState<"invoices" | "payments">("invoices");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumRes, invRes, payRes] = await Promise.all([
        billingApi.summary(),
        billingApi.invoices({ limit: 50 }),
        billingApi.payments({ limit: 50 }),
      ]);
      setSummary(sumRes);
      setInvoices(invRes.items);
      setPayments(payRes.items);
    } catch (err) {
      setError(extractApiError(err, "Unable to load billing data."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const handleSimulatedPay = async (invoice: Invoice) => {
    if (!window.confirm(`Record a simulated payment of ₹${invoice.total_amount} for ${invoice.invoice_number}?`)) {
      return;
    }
    try {
      await billingApi.recordPayment({
        invoice_id: invoice.id,
        payment_method: "simulated_card",
      });
      await load();
    } catch (err) {
      setError(extractApiError(err, "Failed to record simulated payment."));
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Billing & Simulated Payments</h2>
        <p className="text-sm text-slate-500">All payments are simulated demonstration records — no real gateway is connected.</p>
      </div>

      {summary && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="card-surface p-4">
            <div className="text-xs font-medium text-slate-500">Total Billed</div>
            <div className="mt-1 text-xl font-bold text-slate-900">₹{Number(summary.total_billed).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</div>
          </div>
          <div className="card-surface p-4">
            <div className="text-xs font-medium text-slate-500">Paid</div>
            <div className="mt-1 text-xl font-bold text-tealcare-700">₹{Number(summary.paid_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</div>
            <div className="text-xs text-slate-400">{summary.paid_count} invoice(s)</div>
          </div>
          <div className="card-surface p-4">
            <div className="text-xs font-medium text-slate-500">Pending</div>
            <div className="mt-1 text-xl font-bold text-amber-600">₹{Number(summary.pending_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</div>
            <div className="text-xs text-slate-400">{summary.pending_count} invoice(s)</div>
          </div>
          <div className="card-surface p-4">
            <div className="text-xs font-medium text-slate-500">Cancelled</div>
            <div className="mt-1 text-xl font-bold text-rose-600">₹{Number(summary.cancelled_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</div>
            <div className="text-xs text-slate-400">{summary.cancelled_count} invoice(s)</div>
          </div>
        </div>
      )}

      <div className="flex gap-2">
        <button onClick={() => setTab("invoices")} className={tab === "invoices" ? "btn-primary" : "btn-secondary"}>
          Invoices ({invoices.length})
        </button>
        <button onClick={() => setTab("payments")} className={tab === "payments" ? "btn-primary" : "btn-secondary"}>
          Payment History ({payments.length})
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      <div className="card-surface overflow-x-auto">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading billing records…</div>
        ) : tab === "invoices" ? (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50/70 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Invoice #</th>
                <th className="px-4 py-3">Patient</th>
                <th className="px-4 py-3">Doctor</th>
                <th className="px-4 py-3">Issued</th>
                <th className="px-4 py-3">Total</th>
                <th className="px-4 py-3">Status</th>
                {canPay && <th className="px-4 py-3 text-right">Action</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {invoices.map((inv) => (
                <tr key={inv.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3 font-mono text-xs text-slate-600">{inv.invoice_number}</td>
                  <td className="px-4 py-3 font-medium text-slate-900">{inv.patient_name}</td>
                  <td className="px-4 py-3 text-slate-600">{inv.doctor_name}</td>
                  <td className="px-4 py-3 text-slate-600">{inv.issued_date}</td>
                  <td className="px-4 py-3 font-semibold text-slate-900">₹{Number(inv.total_amount).toFixed(2)}</td>
                  <td className="px-4 py-3"><StatusBadge value={inv.status} /></td>
                  {canPay && (
                    <td className="px-4 py-3 text-right">
                      {inv.status === "pending" && (
                        <button onClick={() => handleSimulatedPay(inv)} className="inline-flex items-center gap-1 rounded-lg bg-tealcare-50 px-2.5 py-1.5 text-xs font-medium text-tealcare-700 hover:bg-tealcare-100">
                          <CreditCard className="h-3.5 w-3.5" /> Record Simulated Pay
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50/70 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Reference</th>
                <th className="px-4 py-3">Invoice #</th>
                <th className="px-4 py-3">Patient</th>
                <th className="px-4 py-3">Method</th>
                <th className="px-4 py-3">Amount</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {payments.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3 font-mono text-xs text-slate-600">{p.payment_reference}</td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-600">{p.invoice_number}</td>
                  <td className="px-4 py-3 font-medium text-slate-900">{p.patient_name}</td>
                  <td className="px-4 py-3 capitalize text-slate-600">{p.payment_method.replace(/_/g, " ")}</td>
                  <td className="px-4 py-3 font-semibold text-tealcare-700">₹{Number(p.amount_paid).toFixed(2)}</td>
                  <td className="px-4 py-3"><StatusBadge value={p.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
