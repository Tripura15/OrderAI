import React, { useEffect, useMemo, useState } from "react";
import { Package, Search } from "lucide-react";
import { fetchProducts } from "../services/api";

export default function ProductCatalog() {
  const [products, setProducts] = useState([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("All");
  const [material, setMaterial] = useState("All");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    fetchProducts()
      .then(setProducts)
      .catch(() => setProducts([]))
      .finally(() => setLoading(false));
  }, []);

  const categories = useMemo(
    () => ["All", ...new Set(products.map((p) => p.category))],
    [products]
  );
  const materials = useMemo(
    () => ["All", ...new Set(products.map((p) => p.material))],
    [products]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return products.filter((p) => {
      if (category !== "All" && p.category !== category) return false;
      if (material !== "All" && p.material !== material) return false;
      if (!q) return true;
      return (
        p.sku.toLowerCase().includes(q) ||
        p.item_name.toLowerCase().includes(q) ||
        p.category.toLowerCase().includes(q) ||
        p.size.toLowerCase().includes(q) ||
        (p.common_nicknames || "").toLowerCase().includes(q)
      );
    });
  }, [products, search, category, material]);

  return (
    <div className="bg-white rounded-2xl p-5 shadow-card border border-slate-100 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center">
            <Package className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-navy-900">Product Catalog</h2>
            <p className="text-xs text-slate-500">
              Showing {filtered.length} of {products.length} master SKUs from{" "}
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
              placeholder="Search SKU, name, size, nickname..."
              className="pl-9 pr-4 py-2 w-64 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
            aria-label="Filter by category"
          >
            {categories.map((c) => (
              <option key={c} value={c}>
                {c === "All" ? "All Categories" : c}
              </option>
            ))}
          </select>
          <select
            value={material}
            onChange={(e) => setMaterial(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white"
            aria-label="Filter by material"
          >
            {materials.map((m) => (
              <option key={m} value={m}>
                {m === "All" ? "All Materials" : m}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="border-b border-slate-200 text-slate-500 uppercase tracking-wider text-[11px]">
              <th className="py-2.5 pr-3 font-semibold">SKU</th>
              <th className="py-2.5 px-3 font-semibold">Product Name</th>
              <th className="py-2.5 px-3 font-semibold">Category</th>
              <th className="py-2.5 px-3 font-semibold">Material / Grade</th>
              <th className="py-2.5 px-3 font-semibold">Finish</th>
              <th className="py-2.5 px-3 font-semibold">Size / Len</th>
              <th className="py-2.5 px-3 font-semibold">Valid Units</th>
              <th className="py-2.5 pl-3 font-semibold">Aliases</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr>
                <td colSpan={8} className="py-10 text-center text-slate-400">
                  Loading catalog...
                </td>
              </tr>
            ) : filtered.length > 0 ? (
              filtered.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50">
                  <td className="py-2.5 pr-3 font-mono font-semibold text-navy-900 whitespace-nowrap">
                    {p.sku}
                  </td>
                  <td className="py-2.5 px-3 font-medium text-slate-800">
                    {p.item_name}
                  </td>
                  <td className="py-2.5 px-3 text-slate-600">{p.category}</td>
                  <td className="py-2.5 px-3 text-slate-600">
                    {p.material}
                    {p.grade ? ` (${p.grade})` : ""}
                  </td>
                  <td className="py-2.5 px-3 text-slate-600">{p.finish}</td>
                  <td className="py-2.5 px-3 text-slate-700 whitespace-nowrap">
                    {p.size}
                    {p.length_mm ? ` × ${p.length_mm} mm` : ""}
                  </td>
                  <td className="py-2.5 px-3">
                    <div className="flex flex-wrap gap-1">
                      {p.valid_units_list.map((u) => (
                        <span
                          key={u}
                          className="px-2 py-0.5 rounded-md bg-brand-50 text-brand-700 font-semibold text-[11px]"
                        >
                          {u}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="py-2.5 pl-3 text-slate-500">
                    {p.common_nicknames || "Unavailable"}
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={8} className="py-10 text-center text-slate-400">
                  No matching products found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
