import { useState } from "react";

import { api } from "../api";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { SectionCard } from "../components/SectionCard";
import { useApiQuery } from "../hooks/useApiQuery";
import { AppShell } from "../layout/AppShell";
import { useSearchParams } from "react-router-dom";

export function SettingsPage() {
  const [params] = useSearchParams();
  const sport = params.get("sport") || "all";
  const { data, loading, error } = useApiQuery(api.getSettings, []);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshMessage, setRefreshMessage] = useState("");

  async function handleRefresh() {
    setRefreshing(true);
    setRefreshMessage("");
    try {
      const response = await api.refresh(sport);
      const details = response.sports.map((item) => `${item.sport}: ${item.events} events / ${item.picks} picks`).join(" | ");
      setRefreshMessage(`Refresh complete: ${details}`);
    } catch (err) {
      setRefreshMessage(err instanceof Error ? err.message : "Refresh failed.");
    } finally {
      setRefreshing(false);
    }
  }

  return (
    <AppShell
      title="Settings"
      subtitle="Configuration guidance for API keys, multi-sport refresh behavior, and leftover email settings from the original automation flow."
      actions={[
        <button
          key="refresh"
          className="rounded-full bg-accent-teal px-5 py-3 text-sm font-bold text-slate-950 transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-60"
          disabled={refreshing}
          onClick={handleRefresh}
        >
          {refreshing ? "Refreshing..." : "Run Refresh"}
        </button>,
      ]}
    >
      {loading ? <LoadingState label="Loading settings..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {!loading && !error ? (
        <div className="grid gap-6 xl:grid-cols-[1fr_0.95fr]">
          <SectionCard title="Current Configuration" eyebrow="Backend settings">
            <div className="grid gap-3">
              {Object.entries(data.configuration).map(([key, value]) => (
                <div key={key} className="flex items-center justify-between rounded-2xl border border-white/10 bg-white/5 px-4 py-3">
                  <span className="text-sm font-semibold capitalize text-white">{key.replaceAll("_", " ")}</span>
                  <span className="text-sm text-slate-300">{String(value)}</span>
                </div>
              ))}
            </div>
            {refreshMessage ? <p className="mt-4 text-sm text-slate-300">{refreshMessage}</p> : null}
          </SectionCard>

          <SectionCard title="Environment Variables" eyebrow="Setup">
            <div className="space-y-3">
              {data.environment_variables.map((item) => (
                <div key={item} className="rounded-2xl border border-white/10 bg-slate-950/40 px-4 py-3 text-sm text-slate-200">
                  {item}
                </div>
              ))}
            </div>
            <div className="mt-6 space-y-3 text-sm leading-6 text-slate-300">
              {data.notes.map((note) => (
                <p key={note}>{note}</p>
              ))}
            </div>
          </SectionCard>
        </div>
      ) : null}
    </AppShell>
  );
}
