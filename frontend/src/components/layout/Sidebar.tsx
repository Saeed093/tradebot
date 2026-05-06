import { NavLink } from "react-router-dom";
import {
  Upload,
  BarChart3,
  Brain,
  BookOpen,
  Radio,
  Activity,
} from "lucide-react";

const navItems = [
  { to: "/market", label: "Market Pulse", icon: Activity },
  { to: "/ingest", label: "Data Ingestion", icon: Upload },
  { to: "/charts", label: "Chart Analysis", icon: BarChart3 },
  { to: "/training", label: "Training", icon: Brain },
  { to: "/journal", label: "Trade Journal", icon: BookOpen },
  { to: "/live", label: "Live Trading", icon: Radio },
];

export default function Sidebar() {
  return (
    <aside className="w-64 bg-surface-800 border-r border-surface-600 flex flex-col">
      <div className="p-4 border-b border-surface-600">
        <h1 className="text-xl font-bold text-blue-400">SMC Trading Bot</h1>
        <p className="text-xs text-gray-500 mt-1">Powered by Qwen2.5-VL</p>
      </div>
      <nav className="flex-1 p-3 space-y-1">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                isActive
                  ? "bg-blue-600/20 text-blue-400"
                  : "text-gray-400 hover:text-gray-200 hover:bg-surface-700"
              }`
            }
          >
            <Icon size={18} />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="p-4 border-t border-surface-600">
        <div className="flex items-center gap-2">
          <div className="w-2 h-2 rounded-full bg-green-500"></div>
          <span className="text-xs text-gray-500">Model: Not loaded</span>
        </div>
      </div>
    </aside>
  );
}
