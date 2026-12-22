import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Clock,
  Download,
  History,
  Loader2,
  MessageSquare,
  Send,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import {
  OrderStatusBadge,
  ValidationStatusBadge,
} from "../components/StatusBadge";
import AuditLogTable from "../components/AuditLogTable";
import WorkflowStepper from "../components/WorkflowStepper";
import {
  confirmOrder,
  deleteOrder,
  exportOrdersFile,
  fetchAuditLogs,
  fetchOrderById,
  fetchOrderChanges,
  fetchOrderMessages,
  submitClarificationReply,
  submitFollowUp,
} from "../services/api";

const FOLLOWUP_EXAMPLES = [
  "Change quantity to 100",
  "Add 20 Plain Washer M10 MS nos",
  "Change delivery date to Friday",
  "Quantity 50 nunchi 100 cheyyi",
  "M10 kakunda M12 kavali",
];

export default function OrderDetail() {
  const { orderId } = useParams();
  const navigate = useNavigate();
  const [order, setOrder] = useState(null);
  const [messages, setMessages] = useState([]);
  const [changes, setChanges] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");

  const [clarifyReply, setClarifyReply] = useState("");
  const [followUpText, setFollowUpText] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [ord, msgs, chgs, audits] = await Promise.all([
        fetchOrderById(orderId),
        fetchOrderMessages(orderId),
        fetchOrderChanges(orderId),
        fetchAuditLogs({ order_id: orderId }),
      ]);
      setOrder(ord);
      setMessages(msgs);
      setChanges(chgs);
      setAuditLogs(audits);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load order details.");
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleClarifySubmit = async (e) => {
    e.preventDefault();
    if (!clarifyReply.trim()) return;
    setSubmitting(true);
    setError("");
    setFeedback("");
    try {
      const res = await submitClarificationReply(orderId, clarifyReply.trim());
      setOrder(res.order);
      setClarifyReply("");
      setFeedback(
        `Clarification applied (intent: ${res.detected_intent}, changes: ${res.changes.length}).`
      );
      const [msgs, chgs, audits] = await Promise.all([
        fetchOrderMessages(orderId),
        fetchOrderChanges(orderId),
        fetchAuditLogs({ order_id: orderId }),
      ]);
      setMessages(msgs);
      setChanges(chgs);
      setAuditLogs(audits);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Failed to process clarification reply."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleFollowUpSubmit = async (e) => {
    e.preventDefault();
    if (!followUpText.trim()) return;
    setSubmitting(true);
    setError("");
    setFeedback("");
    try {
      const res = await submitFollowUp(orderId, followUpText.trim());
      setOrder(res.order);
      setFollowUpText("");
      setFeedback(
        `Follow-up processed (intent: ${res.detected_intent}, changes: ${res.changes.length}).`
      );
      const [msgs, chgs, audits] = await Promise.all([
        fetchOrderMessages(orderId),
        fetchOrderChanges(orderId),
        fetchAuditLogs({ order_id: orderId }),
      ]);
      setMessages(msgs);
      setChanges(chgs);
      setAuditLogs(audits);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Failed to process follow-up message."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmOrder = async () => {
    setConfirming(true);
    setError("");
    setFeedback("");
    try {
      const confirmed = await confirmOrder(orderId);
      setOrder(confirmed);
      setFeedback(
        `Order ${confirmed.order_number} confirmed and locked in SQLite.`
      );
      const [msgs, chgs, audits] = await Promise.all([
        fetchOrderMessages(orderId),
        fetchOrderChanges(orderId),
        fetchAuditLogs({ order_id: orderId }),
      ]);
      setMessages(msgs);
      setChanges(chgs);
      setAuditLogs(audits);
    } catch (err) {
      setError(err.response?.data?.detail || "Order confirmation failed.");
    } finally {
      setConfirming(false);
    }
  };

  const handleDeleteOrder = async () => {
    setDeleting(true);
    setError("");
    try {
      await deleteOrder(orderId);
      navigate("/orders");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to delete draft order.");
      setShowDeleteConfirm(false);
    } finally {
      setDeleting(false);
    }
  };

  const handleExport = async (fmt) => {
    setError("");
    try {
      await exportOrdersFile(fmt, { order_id: orderId });
    } catch {
      setError(`Failed to export order as ${fmt.toUpperCase()}.`);
    }
  };

  if (loading) {
    return (
      <div className="bg-white rounded-2xl p-10 text-center text-sm text-slate-500">
        Loading order {orderId}...
      </div>
    );
  }

  if (!order) {
    return (
      <div className="bg-white rounded-2xl p-8 text-center space-y-3">
        <p className="text-sm text-rose-600 font-semibold">{error || "Order not found."}</p>
        <Link to="/orders" className="text-xs text-brand-600 underline">
          Back to Orders
        </Link>
      </div>
    );
  }

  const issueItems = order.items.filter(
    (it) => it.validation_status !== "Valid"
  );
  const isConfirmed = order.status === "Confirmed";

  return (
    <div className="space-y-5 max-w-6xl">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to="/orders"
            className="p-2 rounded-xl bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"
          >
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="text-lg font-bold text-navy-900">
                {order.order_number}
              </h2>
              <OrderStatusBadge status={order.status} />
            </div>
            <p className="text-xs text-slate-500">
              {order.customer_name}
              {order.customer_code ? ` (${order.customer_code})` : ""} •
              Delivery: {order.delivery_date || "Not specified"}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => handleExport("csv")}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export CSV</span>
          </button>
          <button
            type="button"
            onClick={() => handleExport("xlsx")}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export Excel</span>
          </button>
          {!isConfirmed && (
            <>
              <Link
                to={`/new-order?orderId=${order.id}`}
                className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-navy-800 hover:bg-slate-50"
              >
                Edit Draft
              </Link>
              <button
                type="button"
                onClick={() => setShowDeleteConfirm(true)}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-700 hover:bg-rose-100"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>Delete Draft</span>
              </button>
              <button
                type="button"
                onClick={handleConfirmOrder}
                disabled={confirming}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-xs font-semibold"
              >
                {confirming ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <ShieldCheck className="w-3.5 h-3.5" />
                )}
                <span>Confirm Order</span>
              </button>
            </>
          )}
        </div>
      </div>

      {showDeleteConfirm && !isConfirmed && (
        <div className="bg-rose-50 border border-rose-200 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="text-rose-800 font-medium">
            Permanently delete draft <strong>{order.order_number}</strong> and its conversation history?
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowDeleteConfirm(false)}
              className="px-3 py-1.5 rounded-lg bg-white border border-slate-200 text-slate-700 font-semibold"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleDeleteOrder}
              disabled={deleting}
              className="px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-semibold"
            >
              {deleting ? "Deleting..." : "Confirm Delete"}
            </button>
          </div>
        </div>
      )}

      <WorkflowStepper currentStep={order.workflow_step} />

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-700 px-4 py-3 rounded-xl text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {feedback && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-700 px-4 py-3 rounded-xl text-xs flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{feedback}</span>
        </div>
      )}

      {/* Clarification & Follow-up Panels */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Clarification Panel */}
        <section className="bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden flex flex-col">
          <div className="bg-amber-500 text-white px-4 py-2.5 flex items-center gap-2 text-sm font-semibold">
            <AlertTriangle className="w-4 h-4" />
            <span>Clarification Management</span>
          </div>
          <div className="p-4 flex-1 flex flex-col justify-between gap-3">
            {order.clarification_question || issueItems.length > 0 ? (
              <div className="space-y-3">
                {order.clarification_question && (
                  <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 text-xs text-amber-900">
                    <div className="font-bold mb-1">
                      Question for Customer:
                    </div>
                    <p>{order.clarification_question}</p>
                  </div>
                )}
                {issueItems.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-[11px] font-bold uppercase text-slate-500">
                      Missing / Ambiguous Details
                    </div>
                    {issueItems.map((it) => (
                      <div
                        key={it.id}
                        className="flex items-center justify-between gap-2 text-xs bg-slate-50 px-3 py-2 rounded-lg border border-slate-100"
                      >
                        <div className="min-w-0">
                          <span className="font-semibold text-slate-800">
                            {it.raw_product_name || it.product_name}
                          </span>
                          <div className="text-[11px] text-slate-500">
                            {it.validation_message}
                          </div>
                        </div>
                        <ValidationStatusBadge status={it.validation_status} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3 text-xs text-emerald-700 flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>All product specifications and customer details are valid.</span>
              </div>
            )}

            <form onSubmit={handleClarifySubmit} className="space-y-2 pt-2">
              <label className="block text-xs font-semibold text-slate-700">
                Customer Clarification Reply
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={clarifyReply}
                  onChange={(e) => setClarifyReply(e.target.value)}
                  disabled={submitting || isConfirmed}
                  placeholder="e.g. Sri Balaji Engineering Works, 40mm length, M10 washer"
                  className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-brand-500 disabled:bg-slate-50"
                />
                <button
                  type="submit"
                  disabled={submitting || isConfirmed || !clarifyReply.trim()}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 disabled:opacity-40 text-white text-xs font-semibold"
                >
                  {submitting ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Send className="w-3.5 h-3.5" />
                  )}
                  <span>Apply Reply</span>
                </button>
              </div>
            </form>
          </div>
        </section>

        {/* Follow-up Message Panel */}
        <section className="bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden flex flex-col">
          <div className="bg-brand-600 text-white px-4 py-2.5 flex items-center gap-2 text-sm font-semibold">
            <MessageSquare className="w-4 h-4" />
            <span>Follow-up Message</span>
          </div>
          <div className="p-4 flex-1 flex flex-col justify-between gap-3">
            <div className="space-y-2.5">
              <p className="text-xs text-slate-500">
                Send follow-up instructions (English, Hindi, Telugu, or mixed)
                to update this existing order without creating a duplicate.
              </p>
              <div className="flex flex-wrap gap-1.5">
                {FOLLOWUP_EXAMPLES.map((ex) => (
                  <button
                    key={ex}
                    type="button"
                    disabled={isConfirmed}
                    onClick={() => setFollowUpText(ex)}
                    className="px-2.5 py-1 rounded-full bg-brand-50 text-brand-700 hover:bg-brand-100 text-[11px] font-medium disabled:opacity-40"
                  >
                    {ex}
                  </button>
                ))}
              </div>
            </div>

            <form onSubmit={handleFollowUpSubmit} className="space-y-2 pt-2">
              <label className="block text-xs font-semibold text-slate-700">
                Follow-up Instruction
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={followUpText}
                  onChange={(e) => setFollowUpText(e.target.value)}
                  disabled={submitting || isConfirmed}
                  placeholder="e.g. Make hex bolts 100, delivery Friday"
                  className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-brand-500 disabled:bg-slate-50"
                />
                <button
                  type="submit"
                  disabled={submitting || isConfirmed || !followUpText.trim()}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-40 text-white text-xs font-semibold"
                >
                  {submitting ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Send className="w-3.5 h-3.5" />
                  )}
                  <span>Send Follow-up</span>
                </button>
              </div>
              {isConfirmed && (
                <p className="text-[11px] text-rose-600 font-medium">
                  Confirmed orders cannot be modified via follow-up messages.
                </p>
              )}
            </form>
          </div>
        </section>
      </div>

      {/* Updated Order Summary */}
      <section className="bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden">
        <div className="bg-navy-800 text-white px-4 py-2.5 text-sm font-semibold">
          Updated Order Summary
        </div>
        <div className="p-4 overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase text-[11px]">
                <th className="py-2 pr-3">Product</th>
                <th className="py-2 px-3">SKU</th>
                <th className="py-2 px-3">Quantity</th>
                <th className="py-2 px-3">Unit</th>
                <th className="py-2 px-3">Status</th>
                <th className="py-2 pl-3">Validation Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {order.items.map((it) => (
                <tr key={it.id}>
                  <td className="py-2.5 pr-3 font-medium text-slate-800">
                    {it.product_name}
                  </td>
                  <td className="py-2.5 px-3 font-mono text-slate-600">
                    {it.sku || "—"}
                  </td>
                  <td className="py-2.5 px-3 font-semibold">
                    {it.quantity ?? "—"}
                  </td>
                  <td className="py-2.5 px-3">{it.unit || "—"}</td>
                  <td className="py-2.5 px-3">
                    <ValidationStatusBadge status={it.validation_status} />
                  </td>
                  <td className="py-2.5 pl-3 text-slate-500">
                    {it.validation_message || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Conversation Timeline & Change History */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Conversation Timeline */}
        <section className="bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden">
          <div className="bg-navy-800 text-white px-4 py-2.5 flex items-center gap-2 text-sm font-semibold">
            <Clock className="w-4 h-4" />
            <span>Conversation Timeline ({messages.length})</span>
          </div>
          <div className="p-4 space-y-3 max-h-80 overflow-y-auto">
            {messages.map((m) => (
              <div
                key={m.id}
                className="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-1 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span className="px-2 py-0.5 rounded-full bg-navy-800 text-white text-[10px] font-semibold uppercase">
                      {m.message_type}
                    </span>
                    {m.detected_intent && (
                      <span className="px-2 py-0.5 rounded-full bg-brand-50 text-brand-700 text-[10px] font-semibold">
                        {m.detected_intent}
                      </span>
                    )}
                  </div>
                  <span className="text-[10px] text-slate-400">
                    {new Date(m.created_at).toLocaleString()}
                  </span>
                </div>
                <p className="text-slate-700 whitespace-pre-wrap">{m.message}</p>
                {m.changes_summary && (
                  <p className="text-[11px] text-emerald-700 font-medium">
                    {m.changes_summary}
                  </p>
                )}
              </div>
            ))}
          </div>
        </section>

        {/* Order Change History */}
        <section className="bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden">
          <div className="bg-navy-800 text-white px-4 py-2.5 flex items-center gap-2 text-sm font-semibold">
            <History className="w-4 h-4" />
            <span>Order Change History</span>
          </div>
          <div className="p-4 space-y-3 max-h-80 overflow-y-auto">
            {changes.filter((c) => c.changes.length > 0).length > 0 ? (
              changes
                .filter((c) => c.changes.length > 0)
                .map((entry) => (
                  <div
                    key={entry.message_id}
                    className="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-2 text-xs"
                  >
                    <div className="flex items-center justify-between text-[11px] text-slate-500">
                      <span className="font-semibold text-navy-900">
                        {entry.detected_intent || entry.message_type}
                      </span>
                      <span>{new Date(entry.created_at).toLocaleString()}</span>
                    </div>
                    <div className="space-y-1">
                      {entry.changes.map((chg, i) => (
                        <div
                          key={i}
                          className="flex flex-wrap items-center gap-1.5 text-xs"
                        >
                          <span className="font-semibold text-slate-700">
                            {chg.field}:
                          </span>
                          <span className="px-1.5 py-0.5 rounded bg-rose-50 text-rose-700 line-through">
                            {chg.before}
                          </span>
                          <ArrowRight className="w-3 h-3 text-slate-400" />
                          <span className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 font-semibold">
                            {chg.after}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))
            ) : (
              <div className="py-8 text-center text-xs text-slate-400">
                No modifications recorded yet.
              </div>
            )}
          </div>
        </section>
      </div>
      {/* Audit Trail */}
      <section className="bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden">
        <div className="bg-navy-800 text-white px-4 py-2.5 flex items-center gap-2 text-sm font-semibold">
          <History className="w-4 h-4" />
          <span>Order Audit Trail ({auditLogs.length})</span>
        </div>
        <div className="p-4">
          <AuditLogTable logs={auditLogs} />
        </div>
      </section>
    </div>
  );
}
