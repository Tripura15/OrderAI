import React, { useEffect, useMemo, useState } from "react";
import { Search, Users } from "lucide-react";
import { fetchCustomers } from "../services/api";

export default function Customers() {
  const [customers, setCustomers] = useState([]);
  const [search, setSearch] = useState("");
  const [language, setLanguage] = useState("All");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    fetchCustomers()
      .then(setCustomers)
      .catch(() => setCustomers([]))
      .finally(() => setLoading(false));
  }, []);

  const languages = useMemo(
    () => [
      "All",
      ...new Set(customers.map((c) => c.preferred_language).filter(Boolean)),
    ],
    [customers]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return customers.filter((c) => {
      if (language !== "All" && c.preferred_language !== language) return false;
      if (!q) return true;
      return (
        c.customer_id.toLowerCase().includes(q) ||
        c.company.toLowerCase().includes(q) ||
        (c.contact_person || "").toLowerCase().includes(q) ||
        (c.city || "").toLowerCase().includes(q)
      );
    });
  }, [customers, search, language]);

  return (
    <div className="bg-white rounded-2xl p-5 shadow-card border border-slate-100 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center">
            <Users className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-navy-900">Customers</h2>
            <p className="text-xs text-slate-500">
              {filtered.length} of {customers.length} master customers from{" "}
              <code>T1 Data</code>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search ID, company, contact, city..."
              className="pl-9 pr-4 py-2 w-64 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
            aria-label="Filter by preferred language"
          >
            {languages.map((lang) => (
              <option key={lang} value={lang}>
                {lang === "All" ? "All Languages" : lang}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="border-b border-slate-200 text-slate-500 uppercase tracking-wider text-[11px]">
              <th className="py-2.5 pr-3 font-semibold">Customer ID</th>
              <th className="py-2.5 px-3 font-semibold">Company</th>
              <th className="py-2.5 px-3 font-semibold">Contact Person</th>
              <th className="py-2.5 px-3 font-semibold">City</th>
              <th className="py-2.5 pl-3 font-semibold">Preferred Language</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr>
                <td colSpan={5} className="py-10 text-center text-slate-400">
                  Loading customers...
                </td>
              </tr>
            ) : filtered.length > 0 ? (
              filtered.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50">
                  <td className="py-3 pr-3 font-mono font-bold text-navy-900">
                    {c.customer_id}
                  </td>
                  <td className="py-3 px-3 font-semibold text-slate-800">
                    {c.company}
                  </td>
                  <td className="py-3 px-3 text-slate-600">
                    {c.contact_person || "Unavailable"}
                  </td>
                  <td className="py-3 px-3 text-slate-600">
                    {c.city || "Unavailable"}
                  </td>
                  <td className="py-3 pl-3">
                    <span className="px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 font-semibold text-[11px]">
                      {c.preferred_language || "Unavailable"}
                    </span>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={5} className="py-10 text-center text-slate-400">
                  No matching customers found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
