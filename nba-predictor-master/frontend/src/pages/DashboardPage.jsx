import { useSearchParams } from "react-router-dom";

import { api } from "../api";
import { CautionList } from "../components/CautionList";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { SectionCard } from "../components/SectionCard";
import { StatCard } from "../components/StatCard";
import { TableShell } from "../components/TableShell";
import { TrustBadge } from "../components/TrustBadge";
import { useApiQuery } from "../hooks/useApiQuery";
import { AppShell } from "../layout/AppShell";

export function DashboardPage() {
  const [params] = useSearchParams();
  const sport = params.get("sport") || "all";
  const { data, loading, error } = useApiQuery(() => api.getDashboard(sport), [sport]);

  if (loading) {
    return (
      <AppShell title="Dashboard" subtitle="Today's command center for the multi-sport model, recommendations, and bankroll.">
        <LoadingState />
      </AppShell>
    );
  }

  if (error) {
    return (
      <AppShell title="Dashboard" subtitle="Today's command center for the multi-sport model, recommendations, and bankroll.">
        <ErrorState message={error} />
      </AppShell>
    );
  }

  const summaryCards = data?.summary_cards ?? [];
  const featuredPicks = data?.featured_picks ?? [];
  const featuredGames = data?.featured_events ?? [];
  const bankroll = data?.bankroll;

  return (
    <AppShell
      title="Dashboard"
      subtitle="A web-first view across NBA and La Liga: today's fixtures, top edges, bankroll health, and what the models think matters most."
    >
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {summaryCards.map((card) => (
          <StatCard key={card.label} {...card} />
        ))}
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
        <SectionCard title="Top Recommendations" eyebrow="Bet board">
          {featuredPicks.length ? (
            <div className="space-y-4">
              {featuredPicks.map((pick) => (
                <article key={`${pick.sport}-${pick.rank}-${pick.selection}`} className="rounded-3xl border border-white/10 bg-white/5 p-5">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="metric-chip">#{pick.rank}</span>
                    <span className="metric-chip">{pick.market_type}</span>
                    <span className="metric-chip">{pick.edge ? `${(pick.edge * 100).toFixed(1)}% edge` : "watch"}</span>
                    <TrustBadge level={pick.trust_level} />
                  </div>
                  <h3 className="mt-4 text-xl font-bold text-white">{pick.selection}</h3>
                  <p className="mt-1 text-sm text-slate-300">
                    {pick.away_team} @ {pick.home_team}
                  </p>
                  <p className="mt-4 text-sm leading-6 text-slate-300">{pick.rationale}</p>
                  <p className="mt-3 text-sm font-medium text-slate-200">{pick.trust_summary}</p>
                  <CautionList flags={pick.caution_flags} />
                  <div className="mt-4 flex flex-wrap gap-3 text-sm text-slate-200">
                    <span className="metric-chip">{pick.sport.toUpperCase()}</span>
                    <span className="metric-chip">{pick.league}</span>
                    <span className="metric-chip">Stake ${pick.recommended_stake.toFixed(2)}</span>
                    <span className="metric-chip">Odds {pick.odds > 0 ? `+${pick.odds}` : pick.odds}</span>
                    <span className="metric-chip">Confidence {(pick.confidence * 100).toFixed(1)}%</span>
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <EmptyState title="No recommended bets yet" description="Run a refresh once your API keys are configured to populate the board." />
          )}
        </SectionCard>

        <SectionCard title="Bankroll Snapshot" eyebrow="Performance">
          {bankroll ? (
            <div className="grid gap-4 sm:grid-cols-2">
              <StatCard label="Current Cash" value={`$${bankroll.current_cash.toFixed(2)}`} />
              <StatCard label="ROI" value={`${(bankroll.roi * 100).toFixed(1)}%`} tone={bankroll.roi >= 0 ? "positive" : "danger"} />
              <StatCard label="Record" value={`${bankroll.wins}-${bankroll.losses}-${bankroll.pushes}`} />
              <StatCard label="Total Value" value={`$${bankroll.total_value.toFixed(2)}`} />
            </div>
          ) : (
            <EmptyState title="No bankroll data" description="The app reads bankroll history from bankroll_state.json." />
          )}
        </SectionCard>
      </div>

      <SectionCard title="Today's Games" eyebrow="Preview slate">
        <TableShell
          columns={["Matchup", "Model", "Margin", "Recommendation", "Edge", "Confidence"]}
          rows={featuredGames}
          emptyLabel="No games found for the current slate."
          renderRow={(game) => (
            <tr key={game.event_id} className="border-b border-white/5 text-slate-200">
              <td className="px-3 py-4">
                <p className="font-semibold text-white">
                  {game.away_team} @ {game.home_team}
                </p>
                <p className="text-xs text-slate-400">{new Date(game.event_time).toLocaleString()}</p>
                <p className="mt-1 text-xs text-slate-500">
                  {game.sport.toUpperCase()} - {game.league}
                </p>
              </td>
              <td className="px-3 py-4">
                {game.model_snapshot.home_probability !== undefined
                  ? `${(game.model_snapshot.home_probability * 100).toFixed(1)}% ${game.home_team}`
                  : "See market view"}
              </td>
              <td className="px-3 py-4">
                {typeof game.model_snapshot.predicted_margin === "number"
                  ? `${game.model_snapshot.predicted_margin > 0 ? "+" : ""}${game.model_snapshot.predicted_margin}`
                  : typeof game.model_snapshot.projected_total_goals === "number"
                    ? `${game.model_snapshot.projected_total_goals.toFixed(2)} goals`
                    : "-"}
              </td>
              <td className="px-3 py-4">{game.recommendation?.selection ?? "No play"}</td>
              <td className="px-3 py-4">
                <div className="space-y-1">
                  <p>{game.recommendation ? `${(game.recommendation.edge * 100).toFixed(1)}%` : "-"}</p>
                  <TrustBadge level={game.trust_level} />
                </div>
              </td>
              <td className="px-3 py-4">
                <div className="space-y-1">
                  <p>{(game.confidence * 100).toFixed(1)}%</p>
                  <p className="text-xs text-slate-400">{game.trust_summary}</p>
                </div>
              </td>
            </tr>
          )}
        />
      </SectionCard>
    </AppShell>
  );
}
