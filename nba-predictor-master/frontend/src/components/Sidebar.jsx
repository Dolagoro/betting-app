import { NavLink, useSearchParams } from "react-router-dom";

const navItems = [
  ["Dashboard", "/"],
  ["Games", "/games"],
  ["Props", "/props"],
  ["Recommendations", "/recommendations"],
  ["Bankroll", "/bankroll"],
  ["Model Insights", "/insights"],
  ["Settings", "/settings"],
];

export function Sidebar() {
  const [params] = useSearchParams();
  const search = params.toString();

  return (
    <aside className="glass-panel h-fit p-5 lg:sticky lg:top-6">
      <div className="border-b border-white/10 pb-5">
        <p className="section-title text-4xl text-white">Sports IQ</p>
        <p className="mt-2 text-sm text-slate-300">
          Multi-sport dashboard on top of the existing Python predictor stack.
        </p>
      </div>
      <nav className="mt-5 space-y-2">
        {navItems.map(([label, href]) => (
          <NavLink
            key={href}
            to={`${href}${search ? `?${search}` : ""}`}
            className={({ isActive }) =>
              `block rounded-2xl px-4 py-3 text-sm font-semibold transition ${
                isActive
                  ? "bg-accent-gold text-slate-950"
                  : "bg-white/5 text-slate-200 hover:bg-white/10"
              }`
            }
          >
            {label}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}
