import React from "react";

const ORDER_STYLES = {
  Confirmed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  "Pending Review": "bg-amber-50 text-amber-700 border-amber-200",
  "Needs Clarification": "bg-rose-50 text-rose-700 border-rose-200",
  Draft: "bg-slate-100 text-slate-700 border-slate-200",
};

const VALIDATION_STYLES = {
  Valid: "bg-emerald-50 text-emerald-700 border-emerald-200",
  "Unknown Product": "bg-rose-50 text-rose-700 border-rose-200",
  "Invalid Unit": "bg-orange-50 text-orange-700 border-orange-200",
  "Ambiguous Match": "bg-amber-50 text-amber-700 border-amber-200",
  "Needs Review": "bg-amber-50 text-amber-700 border-amber-200",
};

export function OrderStatusBadge({ status }) {
  const cls =
    ORDER_STYLES[status] || "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cls}`}
    >
      {status}
    </span>
  );
}

export function ValidationStatusBadge({ status }) {
  const cls =
    VALIDATION_STYLES[status] || "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cls}`}
    >
      {status}
    </span>
  );
}
