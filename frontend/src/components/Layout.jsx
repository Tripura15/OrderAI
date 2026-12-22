import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Bell,
  Bot,
  Calendar,
  ChevronDown,
  ClipboardList,
  Hexagon,
  History,
  LayoutDashboard,
  Menu,
  Package,
  PlusCircle,
  Search,
  Settings,
  Users,
  X,
} from "lucide-react";
import { fetchDashboardStats } from "../services/api";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/new-order", label: "New Order", icon: PlusCircle },
  { to: "/orders", label: "Orders", icon: ClipboardList },
  { to: "/catalog", label: "Product Catalog", icon: Package },
  { to: "/customers", label: "Customers", icon: Users },
  { to: "/audit-logs", label: "Audit Log", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
];

export default function Layout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [attentionCount, setAttentionCount] = useState(0);
  const [refDate, setRefDate] = useState("2026-12-22");
  const navigate = useNavigate();

  useEffect(() => {
    fetchDashboardStats()
      .then((data) => {
        setAttentionCount(data.need_attention_orders || 0);
        if (data.reference_date) setRefDate(data.reference_date);
      })
      .catch(() => {});
  }, []);

  const handleSearch = (e) => {
    e.preventDefault();
    const q = searchQuery.trim();
    navigate(q ? `/orders?search=${encodeURIComponent(q)}` : "/orders");
  };

  const formattedDate = (() => {
    try {
      const d = new Date(`${refDate}T00:00:00`);
      return d.toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      });
    } catch {
      return refDate;
    }
  })();

  const SidebarContent = () => (
    <div className="flex flex-col h-full bg-gradient-to-b from-navy-900 via-navy-800 to-[#0B1C3D] text-white w-60">
      {/* Brand */}
      <div className="px-5 py-5 flex items-center justify-between border-b border-white/10">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-brand-500 to-sky-400 flex items-center justify-center shadow-md">
            <Hexagon className="w-6 h-6 text-white" />
          </div>
          <div>
            <div className="text-lg font-bold tracking-tight leading-none">
              OrderAI
            </div>
            <div className="text-[10px] text-slate-300 mt-1 leading-tight">
              Smart B2B Order
              <br />
              Intake Assistant
            </div>
          </div>
        </div>
        <button
          onClick={() => setSidebarOpen(false)}
          className="lg:hidden text-slate-300 hover:text-white"
          aria-label="Close navigation"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-5 space-y-1.5 overflow-y-auto">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                isActive
                  ? "bg-brand-500 text-white shadow-md shadow-brand-600/30"
                  : "text-slate-300 hover:bg-white/10 hover:text-white"
              }`
            }
          >
            <Icon className="w-4 h-4 shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      {/* Bottom AI Promo Card matching reference */}
      <div className="p-3.5">
        <div className="rounded-2xl bg-navy-700/80 border border-white/10 p-4 text-center">
          <div className="w-12 h-12 mx-auto mb-2.5 rounded-full bg-brand-500/20 border border-sky-400/30 flex items-center justify-center">
            <Bot className="w-7 h-7 text-sky-300" />
          </div>
          <div className="text-xs font-bold text-white leading-snug">
            AI-Powered
            <br />
            Order Processing
          </div>
          <div className="text-[10px] text-slate-300 mt-1">
            Faster. Smarter. Error-Free.
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#F1F4FB]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block shrink-0">
        <div className="sticky top-0 h-screen">
          <SidebarContent />
        </div>
      </aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/50"
            onClick={() => setSidebarOpen(false)}
          />
          <div className="relative z-10 h-full">
            <SidebarContent />
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Header */}
        <header className="bg-white/80 backdrop-blur border-b border-slate-200/70 px-4 sm:px-6 py-3.5 sticky top-0 z-30">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                onClick={() => setSidebarOpen(true)}
                className="lg:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
                aria-label="Open navigation"
              >
                <Menu className="w-5 h-5" />
              </button>
              <div>
                <h1 className="text-lg sm:text-xl font-bold text-navy-900 leading-tight">
                  Smart B2B Order Intake Assistant
                </h1>
                <p className="text-xs text-slate-500 font-medium">
                  Capture • Validate • Confirm
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2.5 sm:gap-4">
              <form onSubmit={handleSearch} className="relative hidden md:block">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search orders..."
                  className="pl-9 pr-4 py-1.5 w-56 rounded-full bg-[#F1F4FB] border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </form>

              <button
                onClick={() => navigate("/orders?status=Needs%20Clarification")}
                className="relative p-2 rounded-full hover:bg-slate-100 text-slate-600"
                title="Orders needing attention"
              >
                <Bell className="w-5 h-5" />
                {attentionCount > 0 && (
                  <span className="absolute -top-0.5 -right-0.5 w-4 h-4 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center">
                    {attentionCount}
                  </span>
                )}
              </button>

              <div className="hidden sm:flex items-center gap-1.5 text-xs font-semibold text-slate-600 bg-slate-100 px-3 py-1.5 rounded-full">
                <Calendar className="w-3.5 h-3.5 text-navy-700" />
                <span>{formattedDate}</span>
              </div>

              <div className="flex items-center gap-2 pl-1">
                <div className="w-8 h-8 rounded-full bg-navy-800 text-white text-xs font-bold flex items-center justify-center">
                  OM
                </div>
                <span className="hidden sm:inline text-xs font-semibold text-slate-700">
                  Order Manager
                </span>
                <ChevronDown className="w-3.5 h-3.5 text-slate-400 hidden sm:inline" />
              </div>
            </div>
          </div>
        </header>

        {/* Page Outlet */}
        <main className="flex-1 p-4 sm:p-6 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
