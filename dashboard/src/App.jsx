import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  Bell,
  CheckCircle2,
  FileText,
  Receipt,
  RefreshCw,
  ScanLine,
  Upload,
  Wallet,
  X,
} from "lucide-react";
import { api } from "./api";

const CATEGORY_COLORS = {
  Utilities: "#38bdf8",
  Groceries: "#10b981",
  Dining: "#f59e0b",
  Transport: "#a855f7",
  Software: "#6366f1",
  Other: "#94a3b8",
};

const SEVERITY_STYLES = {
  critical: "border-rose-500/40 bg-rose-500/10 text-rose-200",
  warning: "border-amber-500/40 bg-amber-500/10 text-amber-200",
  info: "border-sky-500/40 bg-sky-500/10 text-sky-200",
};

const CATEGORIES = ["Utilities", "Groceries", "Dining", "Transport", "Software", "Other"];

function formatPHP(amount) {
  return `₱${Number(amount || 0).toLocaleString("en-PH", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function KpiCard({ title, value, subtitle, icon: Icon, accent }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-5 shadow-lg shadow-slate-950/50">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">{title}</p>
          <p className="mt-2 text-3xl font-bold tracking-tight text-slate-50">{value}</p>
          <p className="mt-1 text-xs text-slate-400">{subtitle}</p>
        </div>
        <div className={`rounded-lg border p-2.5 ${accent}`}>
          <Icon className="h-5 w-5" />
        </div>
      </div>
    </div>
  );
}

function ReviewDrawer({ receipt, onClose, onSaved }) {
  const [merchant, setMerchant] = useState(receipt?.merchant_name || "");
  const [category, setCategory] = useState(receipt?.category || "Other");
  const [amount, setAmount] = useState(String(receipt?.total_amount ?? 0));
  const [receiptDate, setReceiptDate] = useState(receipt?.receipt_date || "");
  const [dueDate, setDueDate] = useState(receipt?.due_date || "");
  const [isPaid, setIsPaid] = useState(Boolean(receipt?.is_paid));
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!receipt) return;
    setMerchant(receipt.merchant_name || "");
    setCategory(receipt.category || "Other");
    setAmount(String(receipt.total_amount ?? 0));
    setReceiptDate(receipt.receipt_date || "");
    setDueDate(receipt.due_date || "");
    setIsPaid(Boolean(receipt.is_paid));
  }, [receipt]);

  if (!receipt) return null;

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.updateReceipt(receipt.id, {
        merchant_name: merchant,
        category,
        total_amount: parseFloat(amount) || 0,
        receipt_date: receiptDate || null,
        due_date: dueDate || null,
        is_paid: isPaid,
      });
      await onSaved();
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/75 backdrop-blur-sm">
      <div className="flex h-full w-full max-w-lg flex-col border-l border-slate-800 bg-slate-900 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-6 py-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-emerald-400">
              Human-in-the-Loop Verification
            </p>
            <h3 className="mt-0.5 text-base font-semibold text-slate-100">{receipt.filename}</h3>
          </div>
          <button
            onClick={onClose}
            aria-label="Close drawer"
            className="rounded-lg border border-slate-700 p-1.5 text-slate-400 hover:border-slate-500 hover:text-slate-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSave} className="flex-1 space-y-4 overflow-y-auto px-6 py-5 text-xs">
          <div>
            <label className="mb-1 block font-medium text-slate-400">Merchant Name</label>
            <input
              value={merchant}
              onChange={(e) => setMerchant(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 focus:border-emerald-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block font-medium text-slate-400">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 focus:border-emerald-500 focus:outline-none"
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block font-medium text-slate-400">Total Amount (₱)</label>
              <input
                type="number"
                step="0.01"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-slate-100 focus:border-emerald-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block font-medium text-slate-400">Receipt Date</label>
              <input
                type="date"
                value={receiptDate}
                onChange={(e) => setReceiptDate(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-slate-100 focus:border-emerald-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block font-medium text-slate-400">Due Date</label>
              <input
                type="date"
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-slate-100 focus:border-emerald-500 focus:outline-none"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-slate-200">
            <input
              type="checkbox"
              checked={isPaid}
              onChange={(e) => setIsPaid(e.target.checked)}
              className="h-4 w-4 rounded border-slate-600 bg-slate-950 accent-emerald-500"
            />
            Mark bill/receipt as Paid
          </label>

          <div>
            <p className="mb-1 font-medium text-slate-400">
              Raw Local Tesseract OCR Output (Confidence: {receipt.ocr_confidence.toFixed(1)}%)
            </p>
            <pre className="max-h-44 overflow-auto rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-[11px] text-slate-300">
              {receipt.raw_ocr_text || "(empty)"}
            </pre>
          </div>

          {receipt.corrections.length > 0 && (
            <div>
              <p className="mb-1 font-medium text-slate-400">
                Audit Log ({receipt.corrections.length} correction(s))
              </p>
              <div className="space-y-1.5">
                {receipt.corrections.map((c) => (
                  <div
                    key={c.id}
                    className="rounded border border-slate-800 bg-slate-950/70 px-3 py-1.5 font-mono text-[11px] text-slate-300"
                  >
                    <span className="text-amber-300">{c.field_name}</span>: {c.original_value} →{" "}
                    <span className="text-emerald-300">{c.corrected_value}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-700 px-4 py-2 font-medium text-slate-300 hover:border-slate-500"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-emerald-500 px-4 py-2 font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
            >
              {saving ? "Saving..." : "Save & Verify"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default function App() {
  const [summary, setSummary] = useState(null);
  const [receipts, setReceipts] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const fileInputRef = useRef(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumRes, recRes] = await Promise.all([api.summary(), api.receipts()]);
      setSummary(sumRes);
      setReceipts(recRes);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      await api.uploadReceipt(file);
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleResolveAlert = async (alertId) => {
    try {
      await api.resolveAlert(alertId);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800/90 bg-slate-950">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
              <ScanLine className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-slate-50">
                Smart Receipt Automator
              </h1>
              <p className="text-xs text-slate-400">
                Local Tesseract OCR · Automated Categorization · Due-Date Alerts · HITL Tracking
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 text-xs">
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              onChange={handleUpload}
              className="hidden"
            />
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-2 font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
            >
              <Upload className="h-3.5 w-3.5" />
              {uploading ? "Scanning OCR..." : "Upload Receipt"}
            </button>
            <button
              onClick={loadAll}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 font-medium text-slate-200 hover:border-slate-500"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-6">
        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
            {error}
          </div>
        )}

        {/* Row 1: KPI Cards */}
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard
            title="Total Spend (PHP)"
            value={summary ? formatPHP(summary.total_spend_php) : "—"}
            subtitle={
              summary
                ? `${summary.total_receipts} receipts · ${summary.verified_receipts} verified`
                : "Captured expenses"
            }
            icon={Wallet}
            accent="border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
          />
          <KpiCard
            title="Unpaid Bills"
            value={summary ? formatPHP(summary.unpaid_bills_total_php) : "—"}
            subtitle={
              summary
                ? `${summary.unpaid_bills_count} bill(s) awaiting payment`
                : "Upcoming & overdue obligations"
            }
            icon={Receipt}
            accent="border-amber-500/30 bg-amber-500/10 text-amber-400"
          />
          <KpiCard
            title="Active Alerts"
            value={summary ? summary.active_alerts_count : "—"}
            subtitle="Overdue, due-soon & high-spend rules"
            icon={Bell}
            accent="border-rose-500/30 bg-rose-500/10 text-rose-400"
          />
          <KpiCard
            title="OCR Accuracy"
            value={summary ? `${summary.ocr_accuracy_pct.toFixed(1)}%` : "—"}
            subtitle={
              summary
                ? `Avg confidence ${summary.avg_ocr_confidence.toFixed(1)}% · ${summary.corrections_count} HITL edit(s)`
                : "Field extraction fidelity"
            }
            icon={CheckCircle2}
            accent="border-sky-500/30 bg-sky-500/10 text-sky-400"
          />
        </section>

        {/* Row 2: Category Spending Chart + Active Alerts */}
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-5">
          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-5 lg:col-span-3">
            <h2 className="text-sm font-semibold text-slate-100">Spending by Category (₱)</h2>
            <p className="mb-4 text-xs text-slate-400">
              Automatically categorized from local Tesseract OCR extraction
            </p>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={summary?.category_breakdown || []}
                  margin={{ top: 8, right: 16, left: 4, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                  <XAxis
                    dataKey="category"
                    tick={{ fill: "#cbd5e1", fontSize: 12 }}
                    axisLine={{ stroke: "#334155" }}
                  />
                  <YAxis
                    tickFormatter={(v) => `₱${v.toLocaleString()}`}
                    tick={{ fill: "#94a3b8", fontSize: 11 }}
                    axisLine={{ stroke: "#334155" }}
                  />
                  <Tooltip
                    formatter={(val) => [formatPHP(val), "Total Spend"]}
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      borderRadius: "8px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="amount" radius={[6, 6, 0, 0]} isAnimationActive={false}>
                    {(summary?.category_breakdown || []).map((entry) => (
                      <Cell
                        key={entry.category}
                        fill={CATEGORY_COLORS[entry.category] || "#94a3b8"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-5 lg:col-span-2">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-sm font-semibold text-slate-100">Active Workflow Alerts</h2>
                <p className="text-xs text-slate-400">Automated due-date & threshold triggers</p>
              </div>
              <span className="rounded-full bg-rose-500/15 px-2.5 py-0.5 font-mono text-xs text-rose-300">
                {summary?.active_alerts_count || 0} open
              </span>
            </div>

            <div className="space-y-2.5">
              {(summary?.active_alerts || []).map((alert) => (
                <div
                  key={alert.id}
                  className={`rounded-lg border p-3 text-xs ${
                    SEVERITY_STYLES[alert.severity] || SEVERITY_STYLES.info
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-1.5 font-semibold uppercase tracking-wide">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                      <span>{alert.alert_type.replace("_", " ")}</span>
                    </div>
                    <button
                      onClick={() => handleResolveAlert(alert.id)}
                      className="rounded border border-current/30 px-2 py-0.5 text-[10px] font-semibold hover:bg-slate-950/30"
                    >
                      Resolve
                    </button>
                  </div>
                  <p className="mt-1.5 leading-relaxed">{alert.message}</p>
                </div>
              ))}
              {(summary?.active_alerts || []).length === 0 && (
                <p className="py-8 text-center text-xs text-slate-500">
                  All workflow alerts resolved.
                </p>
              )}
            </div>
          </div>
        </section>

        {/* Row 3: Receipts Ledger with HITL Review */}
        <section className="rounded-xl border border-slate-800 bg-slate-900/80 p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-100">
                Processed Receipts & Bills
              </h2>
              <p className="text-xs text-slate-400">
                Click any row to inspect raw Tesseract OCR output or submit human-in-the-loop
                corrections
              </p>
            </div>
            <FileText className="h-4 w-4 text-slate-500" />
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-[11px] uppercase tracking-wider text-slate-400">
                  <th className="pb-2.5 pr-4">Merchant</th>
                  <th className="pb-2.5 pr-4">Category</th>
                  <th className="pb-2.5 pr-4">Receipt Date</th>
                  <th className="pb-2.5 pr-4">Due Date</th>
                  <th className="pb-2.5 pr-4 text-right">Amount (₱)</th>
                  <th className="pb-2.5 pr-4 text-right">OCR Conf.</th>
                  <th className="pb-2.5 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {receipts.map((r) => (
                  <tr
                    key={r.id}
                    onClick={() => setSelected(r)}
                    className="cursor-pointer transition hover:bg-slate-800/50"
                  >
                    <td className="py-3 pr-4 font-medium text-slate-100">{r.merchant_name}</td>
                    <td className="py-3 pr-4">
                      <span className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 text-[11px] text-slate-300">
                        {r.category}
                      </span>
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-400">{r.receipt_date || "—"}</td>
                    <td className="py-3 pr-4 font-mono text-slate-400">{r.due_date || "—"}</td>
                    <td className="py-3 pr-4 text-right font-mono font-semibold text-emerald-300">
                      {formatPHP(r.total_amount)}
                    </td>
                    <td className="py-3 pr-4 text-right font-mono text-sky-300">
                      {r.ocr_confidence.toFixed(1)}%
                    </td>
                    <td className="py-3 text-right">
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase ${
                          r.is_paid
                            ? "border-emerald-500/30 bg-emerald-500/15 text-emerald-300"
                            : "border-amber-500/30 bg-amber-500/15 text-amber-300"
                        }`}
                      >
                        {r.is_paid ? "Paid" : "Unpaid"}
                      </span>
                    </td>
                  </tr>
                ))}
                {receipts.length === 0 && (
                  <tr>
                    <td colSpan={7} className="py-6 text-center text-slate-500">
                      No receipts uploaded yet. Click Upload Receipt or run the synthetic generator.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </main>

      <ReviewDrawer receipt={selected} onClose={() => setSelected(null)} onSaved={loadAll} />
    </div>
  );
}
