import React from "react";

export default function KpiCard({
  title,
  value,
  subtitle,
  icon: Icon,
  iconBg,
  accentColor,
  sparkColor,
}) {
  return (
    <div className="bg-white rounded-2xl p-4 shadow-card border border-slate-100 flex items-center justify-between gap-3">
      <div className="flex items-center gap-3.5 min-w-0">
        <div
          className={`w-12 h-12 rounded-full flex items-center justify-center shrink-0 ${iconBg}`}
        >
          <Icon className="w-6 h-6 text-white" />
        </div>
        <div className="min-w-0">
          <div className="text-2xl font-bold text-slate-900 leading-tight">
            {value}
          </div>
          <div className="text-xs font-semibold text-slate-500 truncate">
            {title}
          </div>
          <div className={`text-[11px] font-medium mt-0.5 ${accentColor}`}>
            {subtitle}
          </div>
        </div>
      </div>

      {/* Subtle sparkline matching reference card */}
      <svg
        viewBox="0 0 64 28"
        className="w-16 h-7 shrink-0 opacity-80 hidden sm:block"
        fill="none"
      >
        <path
          d="M2 24 C12 22, 16 14, 26 16 C36 18, 42 8, 52 10 C57 11, 60 5, 62 4"
          stroke={sparkColor}
          strokeWidth="2.2"
          strokeLinecap="round"
        />
      </svg>
    </div>
  );
}
