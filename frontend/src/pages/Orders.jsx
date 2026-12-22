import React, { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertCircle, ClipboardList, Download, Search, Trash2 } from "lucide-react";
import { OrderStatusBadge } from "../components/StatusBadge";
import { deleteOrder, exportOrdersFile, fetchOrders } from "../services/api";

const STATUS_TABS = [
  "All",
  "Draft",
  "Pending Review",
  "Needs Clarification",
  "Confirmed",
];

export default function Orders() {
  const [searchParams] = useSearchParams();
  const [orders, setOrders] = useState([]);
  const [statusFilter, setStatusFilter] = useState(
    searchParams.get("status") || "All"
  );
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState(null);

  const loadOrders = useCallback(() => {
    setLoading(true);
    fetchOrders({
      status: statusFilter === "All" ? undefined : statusFilter,
      search: search.trim() || undefined,
    })
      .then((data) => {
        setOrders(data);
        setError("");
      })
      .catch(() => setOrders([]))
      .finally(() => setLoading(false));
  }, [statusFilter, search]);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  const handleExport = async (fmt) => {
    setError("");
    if (orders.length === 0) {
      setError("No orders available to export for the current filter.");
      return;
    }
    try {
      await exportOrdersFile(fmt, {
        status: statusFilter === "All" ? undefined : statusFilter,
      });
    } catch {
      setError(`Failed to export orders as ${fmt.toUpperCase()}.`);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setError("");
    try {
      await deleteOrder(deleteTarget.id);
      setDeleteTarget(null);
      loadOrders();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to delete draft order.");
      setDeleteTarget(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-2xl p-5 shadow-card border border-slate-100">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="text-lg font-bold text-navy-900">Orders</h2>
            <p className="text-xs text-slate-500">
              All customer orders stored in SQLite.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search order ID or customer..."
                className="pl-9 pr-4 py-2 w-64 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
            <button
              type="button"
              onClick={() => handleExport("csv")}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export CSV</span>
            </button>
            <button
              type="button"
              onClick={() => handleExport("xlsx")}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-navy-800 hover:bg-navy-900 text-white text-xs font-semibold"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export Excel</span>
            </button>
          </div>
        </div>

        {error && (
          <div className="mb-4 bg-rose-50 border border-rose-200 text-rose-700 px-4 py-2.5 rounded-xl text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {deleteTarget && (
          <div className="mb-4 bg-rose-50 border border-rose-200 rounded-xl p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
            <span className="text-rose-800 font-medium">
              Delete draft order <strong>{deleteTarget.order_number}</strong>? This cannot be undone.
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="px-3 py-1.5 rounded-lg bg-white border border-slate-200 text-slate-700 font-semibold"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                className="px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-semibold"
              >
                Confirm Delete
              </button>
            </div>
          </div>
        )}

        <div className="flex flex-wrap gap-2 mb-4">
          {STATUS_TABS.map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setStatusFilter(tab)}
              className={`px-3 py-1.5 rounded-full text-xs font-semibold transition-colors ${
                statusFilter === tab
                  ? "bg-brand-600 text-white"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase tracking-wider text-[11px]">
                <th className="py-2.5 pr-3 font-semibold">Order ID</th>
                <th className="py-2.5 px-3 font-semibold">Customer</th>
                <th className="py-2.5 px-3 font-semibold">Delivery Date</th>
                <th className="py-2.5 px-3 font-semibold">Items</th>
                <th className="py-2.5 px-3 font-semibold">Status</th>
                <th className="py-2.5 px-3 font-semibold">Last Updated</th>
                <th className="py-2.5 pl-3 font-semibold text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-slate-400">
                    Loading orders...
                  </td>
                </tr>
              ) : orders.length > 0 ? (
                orders.map((ord) => (
                  <tr key={ord.id} className="hover:bg-slate-50">
                    <td className="py-3 pr-3 font-bold text-navy-900">
                      {ord.order_number}
                    </td>
                    <td className="py-3 px-3 text-slate-700">
                      {ord.customer_name}
                    </td>
                    <td className="py-3 px-3 text-slate-600">
                      {ord.delivery_date || "Not set"}
                    </td>
                    <td className="py-3 px-3 font-semibold">
                      {ord.items_count}
                    </td>
                    <td className="py-3 px-3">
                      <OrderStatusBadge status={ord.status} />
                    </td>
                    <td className="py-3 px-3 text-slate-500">
                      {new Date(ord.updated_at).toLocaleString()}
                    </td>
                    <td className="py-3 pl-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <Link
                          to={`/orders/${ord.id}`}
                          className="px-3 py-1 rounded-lg bg-brand-50 text-brand-700 hover:bg-brand-100 font-semibold"
                        >
                          {ord.status === "Confirmed" ? "View" : "Review / Follow-up"}
                        </Link>
                        {ord.status !== "Confirmed" && (
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(ord)}
                            className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-50 hover:text-rose-700"
                            title="Delete draft"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={6} className="py-12 text-center">
                    <ClipboardList className="w-9 h-9 text-slate-300 mx-auto mb-2" />
                    <p className="text-sm font-semibold text-slate-600">
                      No orders found
                    </p>
                    <p className="text-xs text-slate-400 mt-1">
                      Submit a customer message or document on the New Order
                      page to create your first order.
                    </p>
                    <Link
                      to="/new-order"
                      className="inline-block mt-3 px-4 py-2 rounded-xl bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700"
                    >
                      Go to New Order
                    </Link>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
