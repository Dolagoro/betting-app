import { useSearchParams } from "react-router-dom";

import { api } from "../api";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { SectionCard } from "../components/SectionCard";
import { TableShell } from "../components/TableShell";
import { useApiQuery } from "../hooks/useApiQuery";
import { AppShell } from "../layout/AppShell";

export function InsightsPage() {
  const [params] = useSearchParams();
  const sport = params.get("sport") || "all";
  const { data, loading, error } = useApiQuery(() => api.getInsights(sport), [sport]);

  return (
    <AppShell title="Model Insights" subtitle="See which factors move the selected sport model most, plus the health status of each upstream data source.">
      {loading ? <LoadingState label="Loading factor breakdown..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {!loading && !error ? (
        <div className="grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
          <SectionCard title="Factor Summary" eyebrow="Model drivers">
            <div className="mb-5 rounded-2xl border border-amber-300/20 bg-amber-400/10 p-4 text-sm leading-6 text-amber-50/90">
              The current model is best treated as a directional ranking engine, not a calibrated forecast. Several displayed factors, especially head-to-head, travel, referee, and sharp-money overlays, are heuristic and should not be read as precise causal weights.
            </div>
            {data?.factor_summary?.length ? (
              <TableShell
                columns={["Factor", "Avg Impact", "Avg Abs Impact", "Strongest Game"]}
                rows={data.factor_summary}
                renderRow={(factor) => (
                  <tr key={factor.factor} className="border-b border-white/5 text-slate-200">
                    <td className="px-3 py-4 font-semibold capitalize text-white">{factor.factor.replace("_", " ")}</td>
                    <td className="px-3 py-4">
                      {factor.average_impact > 0 ? "+" : ""}
                      {factor.average_impact.toFixed(4)}
                    </td>
                    <td className="px-3 py-4">{factor.average_absolute_impact.toFixed(4)}</td>
                    <td className="px-3 py-4">{factor.strongest_game ?? "-"}</td>
                  </tr>
                )}
              />
            ) : (
              <EmptyState title="No factor data" description="Refresh the model to populate today's factor summary." />
            )}
          </SectionCard>

          <SectionCard title="Source Status" eyebrow="Integrations">
            <div className="space-y-3">
              {Object.entries(data?.source_status ?? {}).map(([name, status]) => (
                <div key={name} className="rounded-2xl border border-white/10 bg-white/5 p-4">
                  <div className="flex items-center justify-between gap-4">
                    <p className="font-semibold capitalize text-white">{name.replace("_", " ")}</p>
                    <span className={`metric-chip ${String(status).startsWith("ok") ? "text-emerald-200" : "text-amber-200"}`}>{status}</span>
                  </div>
                </div>
              ))}
            </div>
          </SectionCard>
        </div>
      ) : null}
    </AppShell>
  );
}
