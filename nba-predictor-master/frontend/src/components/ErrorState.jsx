export function ErrorState({ message, actionLabel, onAction }) {
  return (
    <div className="glass-panel min-h-[220px] p-8">
      <p className="metric-chip bg-red-500/10 text-red-200">Data error</p>
      <h3 className="mt-4 text-xl font-semibold text-white">The dashboard could not load.</h3>
      <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-300">{message}</p>
      {onAction ? (
        <button
          className="mt-6 rounded-full bg-accent-coral px-4 py-2 text-sm font-semibold text-slate-950 transition hover:opacity-90"
          onClick={onAction}
        >
          {actionLabel || "Try again"}
        </button>
      ) : null}
    </div>
  );
}
