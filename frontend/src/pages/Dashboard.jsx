import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  Clock,
  FileText,
  HelpCircle,
  Image as ImageIcon,
  MessageSquare,
  Pencil,
  ShieldCheck,
  ShoppingCart,
  Sparkles,
  Trash2,
} from "lucide-react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import KpiCard from "../components/KpiCard";
import {
  OrderStatusBadge,
  ValidationStatusBadge,
} from "../components/StatusBadge";
import WorkflowStepper from "../components/WorkflowStepper";
import {
  confirmOrder,
  fetchDashboardStats,
  fetchOrderById,
  resolveAssetUrl,
} from "../services/api";

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const navigate = useNavigate();

  const loadDashboard = () => {
    setLoading(true);
    fetchDashboardStats()
      .then((data) => {
        setStats(data);
        setSelectedOrder(data.latest_order || null);
        setError("");
      })
      .catch(() => {
        setError("Unable to load dashboard data from backend API.");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleConfirmSelected = async () => {
    if (!selectedOrder) return;
    setConfirming(true);
    setError("");
    setSuccessMsg("");
    try {
      const confirmed = await confirmOrder(selectedOrder.id);
      setSuccessMsg(
        `Order ${confirmed.order_number} confirmed and saved to SQLite.`
      );
      loadDashboard();
    } catch (err) {
      setError(err.response?.data?.detail || "Order confirmation blocked.");
    } finally {
      setConfirming(false);
    }
  };

  const handleSelectOrder = async (orderId) => {
    try {
      const detail = await fetchOrderById(orderId);
      setSelectedOrder(detail);
    } catch {
      // Keep current selection if fetch fails
    }
  };

  const dist = stats?.status_distribution || {
    confirmed: 0,
    pending: 0,
    clarification: 0,
    confirmed_pct: 0,
    pending_pct: 0,
    clarification_pct: 0,
  };

  const hasOrders = (stats?.total_orders || 0) > 0;
  const chartData = hasOrders
    ? [
        { name: "Confirmed", value: dist.confirmed, color: "#10B981" },
        { name: "Pending", value: dist.pending, color: "#F59E0B" },
        { name: "Clarification", value: dist.clarification, color: "#EF4444" },
      ].filter((d) => d.value > 0)
    : [{ name: "No Orders", value: 1, color: "#E2E8F0" }];

  const issuesList = (selectedOrder?.items || []).filter(
    (item) => item.validation_status !== "Valid"
  );

  return (
    <div className="space-y-5">
      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-700 px-4 py-3 rounded-xl text-sm flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-700 px-4 py-3 rounded-xl text-sm flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Row 1: 4 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Total Orders"
          value={loading ? "—" : stats?.total_orders ?? 0}
          subtitle="From SQLite database"
          icon={ShoppingCart}
          iconBg="bg-brand-500"
          accentColor="text-brand-600"
          sparkColor="#2563EB"
        />
        <KpiCard
          title="Confirmed"
          value={loading ? "—" : stats?.confirmed_orders ?? 0}
          subtitle={`${dist.confirmed_pct}% of total`}
          icon={CheckCircle2}
          iconBg="bg-emerald-500"
          accentColor="text-emerald-600"
          sparkColor="#10B981"
        />
        <KpiCard
          title="Need Attention"
          value={loading ? "—" : stats?.need_attention_orders ?? 0}
          subtitle="Pending or clarification"
          icon={Clock}
          iconBg="bg-amber-500"
          accentColor="text-amber-600"
          sparkColor="#F59E0B"
        />
        <KpiCard
          title="Today's Orders"
          value={loading ? "—" : stats?.todays_orders ?? 0}
          subtitle={`Ref: ${stats?.reference_date || "2026-12-22"}`}
          icon={HelpCircle}
          iconBg="bg-indigo-500"
          accentColor="text-indigo-600"
          sparkColor="#6366F1"
        />
      </div>

      {/* Row 2: 5-Step Order Intake Workflow */}
      <WorkflowStepper currentStep={selectedOrder?.workflow_step || 0} />

      {/* Row 3: 4-Column Operational Panels */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        {/* A. Customer Message */}
        <section className="bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden flex flex-col">
          <div className="bg-brand-600 text-white px-4 py-2.5 flex items-center gap-2 text-sm font-semibold">
            <MessageSquare className="w-4 h-4" />
            <span>Customer Message</span>
          </div>
          <div className="p-4 flex-1 flex flex-col justify-between gap-3">
            {selectedOrder ? (
              <div className="space-y-2.5">
                <div className="bg-slate-50 border border-slate-200 rounded-xl p-3 text-xs text-slate-700 whitespace-pre-wrap max-h-28 overflow-y-auto">
                  {selectedOrder.original_message}
                </div>
                {selectedOrder.source_type === "image" &&
                  selectedOrder.source_file_path && (
                    <img
                      src={resolveAssetUrl(selectedOrder.source_file_path)}
                      alt="Order document"
                      className="max-h-24 w-full object-contain rounded-lg border border-slate-200 bg-slate-50"
                    />
                  )}
                {selectedOrder.source_type === "pdf" &&
                  selectedOrder.source_file_path && (
                    <a
                      href={resolveAssetUrl(selectedOrder.source_file_path)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 text-xs text-brand-600 font-semibold hover:underline"
                    >
                      <FileText className="w-3.5 h-3.5" />
                      <span>View Uploaded PDF</span>
                    </a>
                  )}
              </div>
            ) : (
              <div className="bg-slate-50 border border-dashed border-slate-200 rounded-xl p-4 text-center text-xs text-slate-500">
                No order selected yet. Paste a WhatsApp message or upload an
                order image/PDF to start.
              </div>
            )}

            <div className="space-y-2.5">
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => navigate("/new-order?mode=image")}
                  className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <ImageIcon className="w-3.5 h-3.5 text-brand-500" />
                  <span>Upload Image</span>
                </button>
                <button
                  type="button"
                  onClick={() => navigate("/new-order?mode=pdf")}
                  className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <FileText className="w-3.5 h-3.5 text-brand-500" />
                  <span>Upload PDF</span>
                </button>
              </div>
              <button
                type="button"
                onClick={() => navigate("/new-order")}
                className="w-full flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold transition-colors"
              >
                <Sparkles className="w-4 h-4" />
                <span>Process Order</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </section>

        {/* B. Extracted Order Details */}
        <section className="bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden flex flex-col">
          <div className="bg-emerald-600 text-white px-4 py-2.5 flex items-center gap-2 text-sm font-semibold">
            <CheckCircle2 className="w-4 h-4" />
            <span>Extracted Order Details</span>
          </div>
          <div className="p-4 flex-1 flex flex-col justify-between gap-3">
            {selectedOrder ? (
              <>
                <dl className="space-y-2 text-xs">
                  <div className="flex justify-between gap-2">
                    <dt className="text-slate-500 font-medium">Customer Name:</dt>
                    <dd className="font-semibold text-slate-800 text-right">
                      {selectedOrder.customer_name}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-slate-500 font-medium">Customer ID:</dt>
                    <dd className="font-semibold text-slate-800">
                      {selectedOrder.customer_code || "Unmatched"}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-slate-500 font-medium">Delivery Date:</dt>
                    <dd className="font-semibold text-slate-800">
                      {selectedOrder.delivery_date || "Not specified"}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-slate-500 font-medium">Delivery Notes:</dt>
                    <dd className="font-medium text-slate-700 text-right">
                      {selectedOrder.delivery_notes || "None"}
                    </dd>
                  </div>
                </dl>
                <div className="bg-emerald-50 border border-emerald-200 text-emerald-700 px-3 py-2 rounded-xl text-xs font-medium flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  <span>
                    {selectedOrder.order_number} ({selectedOrder.status})
                  </span>
                </div>
              </>
            ) : (
              <div className="flex-1 flex flex-col items-center justify-center text-center py-6 text-xs text-slate-400">
                <CheckCircle2 className="w-8 h-8 text-slate-200 mb-2" />
                <p>Extracted customer, date, and line items will appear here.</p>
              </div>
            )}
          </div>
        </section>

        {/* C. Catalog Validation */}
        <section className="bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden flex flex-col">
          <div className="bg-amber-500 text-white px-4 py-2.5 flex items-center gap-2 text-sm font-semibold">
            <ShieldCheck className="w-4 h-4" />
            <span>Catalog Validation</span>
          </div>
          <div className="p-4 flex-1 flex flex-col justify-between gap-3">
            {selectedOrder && selectedOrder.items.length > 0 ? (
              <>
                <div className="space-y-2 max-h-44 overflow-y-auto pr-1">
                  {selectedOrder.items.map((item) => (
                    <div
                      key={item.id}
                      className="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-slate-50 border border-slate-100"
                    >
                      <div className="min-w-0">
                        <div className="text-xs font-semibold text-slate-800 truncate">
                          {item.product_name}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          SKU: {item.sku || "Unresolved"}
                        </div>
                      </div>
                      <ValidationStatusBadge status={item.validation_status} />
                    </div>
                  ))}
                </div>
                <div className="text-xs font-medium flex items-center gap-1.5 pt-1 border-t border-slate-100">
                  {issuesList.length === 0 ? (
                    <span className="text-emerald-600 flex items-center gap-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Issues Found: None
                    </span>
                  ) : (
                    <span className="text-rose-600 flex items-center gap-1.5">
                      <AlertCircle className="w-3.5 h-3.5" />
                      {issuesList.length} item(s) require review
                    </span>
                  )}
                </div>
              </>
            ) : (
              <div className="flex-1 flex flex-col items-center justify-center text-center py-6 text-xs text-slate-400">
                <ShieldCheck className="w-8 h-8 text-slate-200 mb-2" />
                <p>
                  Items will be validated against the 84-SKU fastener catalog.
                </p>
              </div>
            )}
          </div>
        </section>

        {/* D. Recent Orders */}
        <section className="bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden flex flex-col">
          <div className="bg-navy-800 text-white px-4 py-2.5 flex items-center justify-between text-sm font-semibold">
            <div className="flex items-center gap-2">
              <Clock className="w-4 h-4" />
              <span>Recent Orders</span>
            </div>
            <Link
              to="/orders"
              className="text-xs text-sky-300 hover:text-white font-medium"
            >
              View All →
            </Link>
          </div>
          <div className="p-4 flex-1">
            {stats?.recent_orders?.length > 0 ? (
              <div className="divide-y divide-slate-100">
                {stats.recent_orders.map((ord) => (
                  <button
                    key={ord.id}
                    type="button"
                    onClick={() => handleSelectOrder(ord.id)}
                    className={`w-full text-left py-2.5 px-2 rounded-lg flex items-center justify-between gap-2 hover:bg-slate-50 transition-colors ${
                      selectedOrder?.id === ord.id ? "bg-brand-50/70" : ""
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="text-xs font-bold text-navy-900">
                        {ord.order_number}
                      </div>
                      <div className="text-[11px] text-slate-500 truncate">
                        {ord.customer_name}
                      </div>
                    </div>
                    <OrderStatusBadge status={ord.status} />
                  </button>
                ))}
              </div>
            ) : (
              <div className="h-full flex flex-col items-center justify-center text-center py-6 text-xs text-slate-400">
                <ClipboardList className="w-8 h-8 text-slate-200 mb-2" />
                <p>No orders recorded yet.</p>
                <Link
                  to="/new-order"
                  className="mt-2 text-brand-600 font-semibold hover:underline"
                >
                  Create New Order →
                </Link>
              </div>
            )}
          </div>
        </section>
      </div>

      {/* Row 4: Order Summary (8 cols) + Order Analytics (4 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* E. Order Summary */}
        <section className="lg:col-span-8 bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden flex flex-col">
          <div className="bg-navy-800 text-white px-4 py-2.5 flex items-center justify-between text-sm font-semibold">
            <div className="flex items-center gap-2">
              <ClipboardList className="w-4 h-4" />
              <span>Order Summary</span>
            </div>
            {selectedOrder && (
              <span className="text-xs text-slate-300 font-normal">
                {selectedOrder.order_number}
              </span>
            )}
          </div>

          <div className="p-4 flex-1 flex flex-col justify-between gap-4">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500 uppercase tracking-wider text-[11px]">
                    <th className="py-2 pr-3 font-semibold">Product</th>
                    <th className="py-2 px-3 font-semibold">SKU</th>
                    <th className="py-2 px-3 font-semibold">Quantity</th>
                    <th className="py-2 px-3 font-semibold">Unit</th>
                    <th className="py-2 px-3 font-semibold">Status</th>
                    <th className="py-2 pl-3 font-semibold text-right">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {selectedOrder && selectedOrder.items.length > 0 ? (
                    selectedOrder.items.map((item) => (
                      <tr key={item.id} className="hover:bg-slate-50/70">
                        <td className="py-2.5 pr-3 font-medium text-slate-800">
                          {item.product_name}
                        </td>
                        <td className="py-2.5 px-3 font-mono text-slate-600">
                          {item.sku || "—"}
                        </td>
                        <td className="py-2.5 px-3 font-semibold text-slate-800">
                          {item.quantity ?? "—"}
                        </td>
                        <td className="py-2.5 px-3 text-slate-600">
                          {item.unit || "—"}
                        </td>
                        <td className="py-2.5 px-3">
                          <ValidationStatusBadge
                            status={item.validation_status}
                          />
                        </td>
                        <td className="py-2.5 pl-3 text-right">
                          <div className="inline-flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() =>
                                navigate(`/new-order?orderId=${selectedOrder.id}`)
                              }
                              className="text-brand-600 hover:text-brand-700"
                              title="Edit order"
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                navigate(`/new-order?orderId=${selectedOrder.id}`)
                              }
                              className="text-rose-500 hover:text-rose-600"
                              title="Edit/remove item"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td
                        colSpan={6}
                        className="py-8 text-center text-slate-400 text-xs"
                      >
                        No line items to display. Process an order to populate
                        the summary table.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            <div className="flex flex-wrap justify-end gap-2.5 pt-2 border-t border-slate-100">
              <button
                type="button"
                disabled={!selectedOrder}
                onClick={() =>
                  selectedOrder &&
                  navigate(`/new-order?orderId=${selectedOrder.id}`)
                }
                className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-40 text-white text-xs font-semibold transition-colors"
              >
                Edit Order
              </button>
              <button
                type="button"
                disabled={!selectedOrder}
                onClick={() =>
                  selectedOrder && navigate(`/orders/${selectedOrder.id}`)
                }
                className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 disabled:opacity-40 text-white text-xs font-semibold transition-colors"
              >
                Ask Clarification
              </button>
              <button
                type="button"
                disabled={
                  !selectedOrder ||
                  selectedOrder.status === "Confirmed" ||
                  confirming
                }
                onClick={handleConfirmSelected}
                className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-40 text-white text-xs font-semibold transition-colors"
              >
                {confirming ? "Confirming..." : "Confirm Order"}
              </button>
            </div>
          </div>
        </section>

        {/* F. Order Analytics */}
        <section className="lg:col-span-4 bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden flex flex-col">
          <div className="bg-navy-800 text-white px-4 py-2.5 flex items-center gap-2 text-sm font-semibold">
            <span>Order Analytics</span>
          </div>
          <div className="p-4 flex-1 flex items-center justify-between gap-4">
            <div className="relative w-36 h-36 shrink-0">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={chartData}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={40}
                    outerRadius={58}
                    paddingAngle={hasOrders ? 3 : 0}
                    stroke="none"
                  >
                    {chartData.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color} />
                    ))}
                  </Pie>
                  {hasOrders && <Tooltip />}
                </PieChart>
              </ResponsiveContainer>
              <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                <span className="text-xl font-bold text-navy-900">
                  {stats?.total_orders ?? 0}
                </span>
                <span className="text-[10px] font-medium text-slate-400">
                  Total
                </span>
              </div>
            </div>

            <div className="flex-1 space-y-2.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-slate-600">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
                  Confirmed
                </span>
                <span className="font-bold text-slate-800">
                  {dist.confirmed_pct}%
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-slate-600">
                  <span className="w-2.5 h-2.5 rounded-full bg-amber-500" />
                  Pending
                </span>
                <span className="font-bold text-slate-800">
                  {dist.pending_pct}%
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-slate-600">
                  <span className="w-2.5 h-2.5 rounded-full bg-rose-500" />
                  Clarification
                </span>
                <span className="font-bold text-slate-800">
                  {dist.clarification_pct}%
                </span>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
