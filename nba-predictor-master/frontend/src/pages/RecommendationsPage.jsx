import { api } from "../api";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { SectionCard } from "../components/SectionCard";
import { TrustBadge } from "../components/TrustBadge";
import { CautionList } from "../components/CautionList";
import { useApiQuery } from "../hooks/useApiQuery";
import { AppShell } from "../layout/AppShell";
import { useSearchParams } from "react-router-dom";

export function RecommendationsPage() {
  const [params] = useSearchParams();
  const sport = params.get("sport") || "all";
  const { data, loading, error } = useApiQuery(() => api.getPicks(sport), [sport]);

  return (
      <AppShell title="Recommendations" subtitle="The top-ranked picks for the day across NBA and La Liga, with sport badges, stake sizing, rationale, and trust labels.">
      {loading ? <LoadingState label="Loading top recommendations..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {!loading && !error ? (
        <SectionCard title="Top Picks" eyebrow="Bet slip">
          {!data?.length ? (
            <EmptyState title="No recommendations" description="Run a refresh after configuring your data providers to generate the daily pick board." />
          ) : (
            <div className="space-y-5">
              {data.map((pick) => (
                <article key={`${pick.sport}-${pick.rank}-${pick.selection}`} className="rounded-3xl border border-white/10 bg-gradient-to-br from-white/10 to-white/5 p-6">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="metric-chip">#{pick.rank}</span>
                    <span className="metric-chip">{pick.sport.toUpperCase()}</span>
                    <span className="metric-chip">{pick.league}</span>
                    <span className="metric-chip">Odds {pick.odds > 0 ? `+${pick.odds}` : pick.odds}</span>
                    <TrustBadge level={pick.trust_level} />
                  </div>
                  <div className="mt-4 grid gap-6 lg:grid-cols-[1.2fr_0.8fr]">
                    <div>
                      <h3 className="text-2xl font-bold text-white">{pick.selection}</h3>
                      <p className="mt-1 text-sm text-slate-300">{pick.away_team} @ {pick.home_team}</p>
                      <p className="mt-4 text-sm leading-7 text-slate-300">{pick.rationale}</p>
                      <p className="mt-3 text-sm font-medium text-slate-200">{pick.trust_summary}</p>
                      <CautionList flags={pick.caution_flags} />
                    </div>
                    <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-1">
                      <div className="rounded-2xl border border-white/10 bg-slate-950/40 p-4">
                        <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Stake</p>
                        <p className="mt-2 text-2xl font-bold text-white">${pick.recommended_stake.toFixed(2)}</p>
                      </div>
                      <div className="rounded-2xl border border-white/10 bg-slate-950/40 p-4">
                        <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Edge</p>
                        <p className="mt-2 text-2xl font-bold text-emerald-300">{(pick.edge * 100).toFixed(1)}%</p>
                      </div>
                      <div className="rounded-2xl border border-white/10 bg-slate-950/40 p-4">
                        <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Confidence</p>
                        <p className="mt-2 text-2xl font-bold text-white">{(pick.confidence * 100).toFixed(1)}%</p>
                      </div>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </SectionCard>
      ) : null}
    </AppShell>
  );
}
