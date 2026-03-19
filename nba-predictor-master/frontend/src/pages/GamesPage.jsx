import { useSearchParams } from "react-router-dom";

import { api } from "../api";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { SectionCard } from "../components/SectionCard";
import { TableShell } from "../components/TableShell";
import { TrustBadge } from "../components/TrustBadge";
import { useApiQuery } from "../hooks/useApiQuery";
import { AppShell } from "../layout/AppShell";

export function GamesPage() {
  const [params] = useSearchParams();
  const sport = params.get("sport") || "all";
  const { data, loading, error } = useApiQuery(() => api.getGames(sport), [sport]);

  return (
    <AppShell title="Games" subtitle="Every matchup across the selected sports view with odds, model lean, trust rating, and factor-driven recommendations.">
      {loading ? <LoadingState label="Loading today's slate..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {!loading && !error ? (
        <SectionCard title="Today's Matchups" eyebrow="Games">
          {!data?.length ? (
            <EmptyState title="No fixtures available" description="The selected sport view did not return any upcoming events." />
          ) : (
            <TableShell
              columns={["Matchup", "Markets", "Model", "Trust", "Confidence", "Top Drivers"]}
              rows={data}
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
                    <div className="space-y-1 text-xs text-slate-300">
                      {game.markets.slice(0, 3).map((market) => (
                        <p key={market.market_type}>{market.label}</p>
                      ))}
                    </div>
                  </td>
                  <td className="px-3 py-4">
                    {game.model_snapshot.home_probability !== undefined ? (
                      <div>
                        <p>
                          {(game.model_snapshot.home_probability * 100).toFixed(1)}% {game.home_team}
                        </p>
                        {game.model_snapshot.draw_probability !== undefined ? (
                          <p className="text-xs text-slate-400">Draw {(game.model_snapshot.draw_probability * 100).toFixed(1)}%</p>
                        ) : null}
                      </div>
                    ) : (
                      <p>{game.recommendation?.selection ?? "No play"}</p>
                    )}
                  </td>
                  <td className="px-3 py-4">
                    <div className="space-y-1">
                      <TrustBadge level={game.trust_level} />
                      <p className="text-xs text-slate-400">{game.recommendation ? `${(game.recommendation.edge * 100).toFixed(1)}% edge` : "No play"}</p>
                    </div>
                  </td>
                  <td className="px-3 py-4">
                    <p>{(game.confidence * 100).toFixed(1)}%</p>
                    <p className="mt-1 text-xs text-slate-400">{game.trust_summary}</p>
                  </td>
                  <td className="px-3 py-4">
                    <div className="flex flex-wrap gap-2">
                      {game.insights.map((factor) => (
                        <span key={factor.factor} className="metric-chip">
                          {factor.factor}{" "}
                          {typeof factor.impact === "number" ? `${factor.impact > 0 ? "+" : ""}${factor.impact.toFixed(3)}` : factor.impact}
                        </span>
                      ))}
                    </div>
                  </td>
                </tr>
              )}
            />
          )}
        </SectionCard>
      ) : null}
    </AppShell>
  );
}
