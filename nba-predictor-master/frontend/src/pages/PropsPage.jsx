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

export function PropsPage() {
  const [params] = useSearchParams();
  const sport = params.get("sport") || "all";
  const { data, loading, error } = useApiQuery(() => api.getProps(sport), [sport]);

  return (
    <AppShell title="Props" subtitle="NBA player props remain available inside the new multi-sport app. Soccer props are not modeled yet, so this page will naturally thin out outside NBA mode.">
      {loading ? <LoadingState label="Loading prop recommendations..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {!loading && !error ? (
        <SectionCard title="Player Props" eyebrow="Props board">
          {!data?.length ? (
            <EmptyState title="No prop edges surfaced" description="Either there are no NBA props for the selected view or the model did not find lines above the configured edge threshold." />
          ) : (
            <TableShell
              columns={["Selection", "Matchup", "Sport", "Edge", "Trust", "Stake", "Rationale"]}
              rows={data}
              renderRow={(prop, index) => (
                <tr key={`${prop.selection}-${index}`} className="border-b border-white/5 text-slate-200">
                  <td className="px-3 py-4 font-semibold text-white">{prop.selection}</td>
                  <td className="px-3 py-4">
                    {prop.away_team} @ {prop.home_team}
                  </td>
                  <td className="px-3 py-4">
                    {prop.sport.toUpperCase()} · {prop.market_type}
                  </td>
                  <td className="px-3 py-4">{(prop.edge * 100).toFixed(1)}%</td>
                  <td className="px-3 py-4">
                    <div className="space-y-1">
                      <TrustBadge level={prop.trust_level} />
                      <p className="text-xs text-slate-400">{prop.league}</p>
                    </div>
                  </td>
                  <td className="px-3 py-4">${prop.recommended_stake.toFixed(2)}</td>
                  <td className="px-3 py-4 text-xs leading-6 text-slate-300">
                    <p>{prop.rationale}</p>
                    <p className="mt-2 text-amber-100/80">{prop.trust_summary}</p>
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
