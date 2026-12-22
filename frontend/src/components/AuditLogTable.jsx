import React from "react";
import { AlertCircle, ArrowRight, History, Loader2 } from "lucide-react";

export default function AuditLogTable({
  logs = [],
  loading = false,
  error = "",
}) {
  if (loading) {
    return (
      <div className="py-10 flex items-center justify-center gap-2 text-xs text-slate-500">
        <Loader2 className="w-4 h-4 animate-spin text-brand-500" />
        <span>Loading audit trail...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-rose-50 border border-rose-200 text-rose-700 px-4 py-3 rounded-xl text-xs flex items-center gap-2">
        <AlertCircle className="w-4 h-4 shrink-0" />
        <span>{error}</span>
      </div>
    );
  }

  if (!logs.length) {
    return (
      <div className="py-10 text-center text-xs text-slate-400">
        <History className="w-8 h-8 text-slate-200 mx-auto mb-2" />
        <p>No audit log entries found.</p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left border-collapse text-xs">
        <thead>
          <tr className="border-b border-slate-200 text-slate-500 uppercase tracking-wider text-[11px]">
            <th className="py-2.5 pr-3 font-semibold">Timestamp</th>
            <th className="py-2.5 px-3 font-semibold">Order ID</th>
            <th className="py-2.5 px-3 font-semibold">Action</th>
            <th className="py-2.5 px-3 font-semibold">Field</th>
            <th className="py-2.5 px-3 font-semibold">Old Value → New Value</th>
            <th className="py-2.5 px-3 font-semibold">Changed By</th>
            <th className="py-2.5 pl-3 font-semibold">Source</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {logs.map((log) => (
            <tr key={log.id} className="hover:bg-slate-50/70 align-top">
              <td className="py-2.5 pr-3 text-slate-500 whitespace-nowrap">
                {new Date(log.created_at).toLocaleString()}
              </td>
              <td className="py-2.5 px-3 font-mono font-semibold text-navy-900 whitespace-nowrap">
                {log.order_number || (log.order_id ? `#${log.order_id}` : "—")}
              </td>
              <td className="py-2.5 px-3">
                <div className="font-semibold text-slate-800">
                  {log.action_type}
                </div>
                <div className="text-[11px] text-slate-400 mt-0.5 max-w-xs">
                  {log.description}
                </div>
              </td>
              <td className="py-2.5 px-3 text-slate-600 whitespace-nowrap">
                {log.field_name || "—"}
              </td>
              <td className="py-2.5 px-3">
                {log.old_value !== null || log.new_value !== null ? (
                  <div className="flex flex-wrap items-center gap-1.5">
                    {log.old_value !== null && (
                      <span className="px-1.5 py-0.5 rounded bg-rose-50 text-rose-700 line-through">
                        {log.old_value}
                      </span>
                    )}
                    {log.old_value !== null && log.new_value !== null && (
                      <ArrowRight className="w-3 h-3 text-slate-400 shrink-0" />
                    )}
                    {log.new_value !== null && (
                      <span className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 font-semibold">
                        {log.new_value}
                      </span>
                    )}
                  </div>
                ) : (
                  <span className="text-slate-400">—</span>
                )}
              </td>
              <td className="py-2.5 px-3 text-slate-600 whitespace-nowrap">
                {log.changed_by}
              </td>
              <td className="py-2.5 pl-3 whitespace-nowrap">
                <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[11px] font-medium">
                  {log.source}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
