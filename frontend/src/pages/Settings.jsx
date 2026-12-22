import React, { useEffect, useState } from "react";
import { CheckCircle2, Database, Settings as SettingsIcon, Shield } from "lucide-react";
import { fetchHealth, fetchSettings } from "../services/api";

export default function Settings() {
  const [health, setHealth] = useState(null);
  const [config, setConfig] = useState(null);

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => {});
    fetchSettings().then(setConfig).catch(() => {});
  }, []);

  return (
    <div className="space-y-4 max-w-3xl">
      <div className="bg-white rounded-2xl p-6 shadow-card border border-slate-100 space-y-5">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center">
            <SettingsIcon className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-navy-900">
              System Settings & Status
            </h2>
            <p className="text-xs text-slate-500">
              Backend configuration and imported master database status.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
            <div className="flex items-center gap-2 font-bold text-navy-900">
              <Database className="w-4 h-4 text-brand-600" />
              <span>Database Status</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Engine:</span>
              <span className="font-semibold">
                {config?.database_type || "SQLite"}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Connection:</span>
              <span className="font-semibold text-emerald-600 flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5" />
                {health?.database || "Checking..."}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Master Products:</span>
              <span className="font-semibold">
                {health?.products_count ?? "—"}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Master Customers:</span>
              <span className="font-semibold">
                {health?.customers_count ?? "—"}
              </span>
            </div>
          </div>

          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
            <div className="flex items-center gap-2 font-bold text-navy-900">
              <Shield className="w-4 h-4 text-brand-600" />
              <span>AI & Date Configuration</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Reference Date:</span>
              <span className="font-semibold">
                {config?.reference_date || "2026-12-22"}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Gemini Model:</span>
              <span className="font-semibold">
                {config?.gemini_model || "gemini-3.5-flash-lite"}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Gemini API Key:</span>
              <span
                className={`font-semibold ${
                  config?.gemini_configured
                    ? "text-emerald-600"
                    : "text-amber-600"
                }`}
              >
                {config?.gemini_configured ? "Configured" : "Not configured"}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Max Upload Size:</span>
              <span className="font-semibold">
                {config?.max_upload_size_mb ?? 10} MB
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
