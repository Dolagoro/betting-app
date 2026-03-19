import { Sidebar } from "../components/Sidebar";
import { SportSelector } from "../components/SportSelector";

export function AppShell({ title, subtitle, actions, children }) {
  return (
    <div className="mx-auto max-w-7xl px-4 py-4 sm:px-6 lg:px-8 lg:py-6">
      <div className="grid gap-6 lg:grid-cols-[280px_minmax(0,1fr)]">
        <Sidebar />
        <main className="space-y-6">
          <header className="glass-panel overflow-hidden bg-scoreboard-grid bg-[size:28px_28px] p-6 sm:p-8">
            <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
              <div>
                <p className="metric-chip">Multi-Sport Predictor Web App</p>
                <h1 className="section-title mt-4 text-5xl leading-none text-white sm:text-6xl">{title}</h1>
                <p className="mt-4 max-w-3xl text-sm leading-6 text-slate-300 sm:text-base">{subtitle}</p>
              </div>
              <div className="flex flex-col items-start gap-3 lg:items-end">
                <SportSelector />
                {actions ? <div className="flex flex-wrap gap-3">{actions}</div> : null}
              </div>
            </div>
          </header>
          {children}
        </main>
      </div>
    </div>
  );
}
