export function EmptyState({ title, description }) {
  return (
    <div className="glass-panel min-h-[220px] p-8">
      <p className="metric-chip">No data</p>
      <h3 className="mt-4 text-xl font-semibold text-white">{title}</h3>
      <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-300">{description}</p>
    </div>
  );
}
