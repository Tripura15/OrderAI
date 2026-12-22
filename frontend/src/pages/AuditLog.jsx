import React, { useCallback, useEffect, useState } from "react";
import { History, RefreshCw, Search } from "lucide-react";
import AuditLogTable from "../components/AuditLogTable";
import { fetchAuditLogs } from "../services/api";

export default function AuditLog() {
  const [logs, setLogs] = useState([]);
  const [orderFilter, setOrderFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadLogs = useCallback(() => {
    setLoading(true);
    fetchAuditLogs({
      order_id: orderFilter.trim() || undefined,
    })
      .then((data) => {
        setLogs(data);
        setError("");
      })
      .catch(() => {
        setError("Unable to load audit logs from backend.");
        setLogs([]);
      })
      .finally(() => setLoading(false));
  }, [orderFilter]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  return (
    <div className="bg-white rounded-2xl p-5 shadow-card border border-slate-100 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center">
            <History className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-navy-900">Audit Log</h2>
            <p className="text-xs text-slate-500">
              Immutable trail of who changed what, when, old value, and new
              value.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={orderFilter}
              onChange={(e) => setOrderFilter(e.target.value)}
              placeholder="Filter by Order ID (e.g. ORD-1005)..."
              className="pl-9 pr-4 py-2 w-64 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
          <button
            type="button"
            onClick={loadLogs}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      <AuditLogTable logs={logs} loading={loading} error={error} />
    </div>
  );
}
