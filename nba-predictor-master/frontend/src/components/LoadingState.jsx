export function LoadingState({ label = "Loading dashboard..." }) {
  return (
    <div className="glass-panel flex min-h-[220px] items-center justify-center p-8 text-center">
      <div>
        <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-white/10 border-t-accent-teal" />
        <p className="mt-4 text-sm text-slate-300">{label}</p>
      </div>
    </div>
  );
}
