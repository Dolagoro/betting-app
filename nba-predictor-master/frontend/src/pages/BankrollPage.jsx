import { useSearchParams } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { api } from "../api";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { SectionCard } from "../components/SectionCard";
import { StatCard } from "../components/StatCard";
import { TableShell } from "../components/TableShell";
import { useApiQuery } from "../hooks/useApiQuery";
import { AppShell } from "../layout/AppShell";

const COLORS = ["#58d6c5", "#f6b73c", "#ff7b68", "#8b9cff"];

export function BankrollPage() {
  const [params] = useSearchParams();
  const sport = params.get("sport") || "all";
  const bankrollQuery = useApiQuery(() => api.getBankroll(sport), [sport]);
  const historyQuery = useApiQuery(() => api.getHistory(sport), [sport]);

  const loading = bankrollQuery.loading || historyQuery.loading;
  const error = bankrollQuery.error || historyQuery.error;

  return (
    <AppShell title="Bankroll" subtitle="Track the shared bankroll across sports, with history, exposure, and performance filters that now include sport metadata.">
      {loading ? <LoadingState label="Loading bankroll performance..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {!loading && !error ? (
        <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Current Cash" value={`$${bankrollQuery.data.current_cash.toFixed(2)}`} />
            <StatCard label="Pending Exposure" value={`$${bankrollQuery.data.pending_exposure.toFixed(2)}`} tone="warning" />
            <StatCard label="Profit" value={`$${bankrollQuery.data.profit.toFixed(2)}`} tone={bankrollQuery.data.profit >= 0 ? "positive" : "danger"} />
            <StatCard label="Win Rate" value={`${(bankrollQuery.data.win_rate * 100).toFixed(1)}%`} />
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <SectionCard title="Bankroll Curve" eyebrow="Performance">
              <div className="h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={bankrollQuery.data.snapshots}>
                    <defs>
                      <linearGradient id="bankrollFill" x1="0" x2="0" y1="0" y2="1">
                        <stop offset="0%" stopColor="#58d6c5" stopOpacity={0.7} />
                        <stop offset="100%" stopColor="#58d6c5" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid stroke="rgba(255,255,255,0.08)" />
                    <XAxis dataKey="date" stroke="#94a3b8" />
                    <YAxis stroke="#94a3b8" />
                    <Tooltip />
                    <Area dataKey="value" stroke="#58d6c5" fill="url(#bankrollFill)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </SectionCard>

            <SectionCard title="Exposure Mix" eyebrow="By bet type">
              {bankrollQuery.data.by_type.length ? (
                <div className="grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie data={bankrollQuery.data.by_type} dataKey="amount" nameKey="market_type" innerRadius={60} outerRadius={90}>
                          {bankrollQuery.data.by_type.map((entry, index) => (
                            <Cell key={entry.market_type ?? entry.bet_type} fill={COLORS[index % COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="space-y-3">
                    {bankrollQuery.data.by_type.map((entry, index) => (
                      <div key={entry.market_type ?? entry.bet_type} className="rounded-2xl border border-white/10 bg-white/5 p-4">
                        <div className="flex items-center justify-between gap-4">
                          <div className="flex items-center gap-3">
                            <span className="h-3 w-3 rounded-full" style={{ backgroundColor: COLORS[index % COLORS.length] }} />
                            <p className="font-semibold capitalize text-white">{(entry.market_type ?? entry.bet_type).replace("_", " ")}</p>
                          </div>
                          <span className="text-sm text-slate-300">${entry.amount.toFixed(2)}</span>
                        </div>
                        <p className="mt-2 text-xs text-slate-400">Count {entry.count} · P&amp;L ${entry.pnl.toFixed(2)}</p>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <EmptyState title="No settled bet mix yet" description="Once the bankroll has settled wagers, the type mix and exposure panels will fill in here." />
              )}
            </SectionCard>
          </div>

          <SectionCard title="Daily Exposure" eyebrow="By day">
            {bankrollQuery.data.by_day.length ? (
              <div className="h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={bankrollQuery.data.by_day}>
                    <CartesianGrid stroke="rgba(255,255,255,0.08)" />
                    <XAxis dataKey="date" stroke="#94a3b8" />
                    <YAxis stroke="#94a3b8" />
                    <Tooltip />
                    <Bar dataKey="amount" fill="#f6b73c" radius={[8, 8, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <EmptyState title="No daily exposure yet" description="The existing bankroll JSON does not contain settled daily exposure data yet." />
            )}
          </SectionCard>

          <SectionCard title="Exposure By Sport" eyebrow="Portfolio mix">
            {bankrollQuery.data.by_sport.length ? (
              <div className="grid gap-3 md:grid-cols-2">
                {bankrollQuery.data.by_sport.map((entry, index) => (
                  <div key={entry.sport} className="rounded-2xl border border-white/10 bg-white/5 p-4">
                    <div className="flex items-center justify-between gap-4">
                      <div className="flex items-center gap-3">
                        <span className="h-3 w-3 rounded-full" style={{ backgroundColor: COLORS[index % COLORS.length] }} />
                        <p className="font-semibold text-white">{entry.sport.toUpperCase()}</p>
                      </div>
                      <span className="text-sm text-slate-300">${entry.amount.toFixed(2)}</span>
                    </div>
                    <p className="mt-2 text-xs text-slate-400">Count {entry.count} · P&amp;L ${entry.pnl.toFixed(2)}</p>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState title="No sport exposure yet" description="Once wagers exist, the bankroll page will break exposure out by sport." />
            )}
          </SectionCard>

          <SectionCard title="Bet History" eyebrow="Ledger">
            <TableShell
              columns={["Date", "Sport", "Game", "Bet", "Odds", "Amount", "Status", "P&L"]}
              rows={historyQuery.data ?? []}
              emptyLabel="No bet history has been recorded in bankroll_state.json."
              renderRow={(bet, index) => (
                <tr key={`${bet.id ?? index}-${bet.event_id}`} className="border-b border-white/5 text-slate-200">
                  <td className="px-3 py-4 text-xs text-slate-400">{bet.game_date ?? "-"}</td>
                  <td className="px-3 py-4">
                    {bet.sport.toUpperCase()} · {bet.league}
                  </td>
                  <td className="px-3 py-4">
                    {bet.away_team} @ {bet.home_team}
                  </td>
                  <td className="px-3 py-4">
                    {bet.selection} <span className="text-xs text-slate-400">({bet.market_type})</span>
                  </td>
                  <td className="px-3 py-4">{bet.odds > 0 ? `+${bet.odds}` : bet.odds}</td>
                  <td className="px-3 py-4">${bet.amount.toFixed(2)}</td>
                  <td className="px-3 py-4 capitalize">{bet.result ?? bet.status ?? "-"}</td>
                  <td className="px-3 py-4">{typeof bet.profit_loss === "number" ? `$${bet.profit_loss.toFixed(2)}` : "-"}</td>
                </tr>
              )}
            />
          </SectionCard>
        </>
      ) : null}
    </AppShell>
  );
}
