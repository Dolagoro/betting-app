export function CautionList({ flags = [] }) {
  if (!flags.length) return null;

  return (
    <div className="mt-4 rounded-2xl border border-amber-300/20 bg-amber-400/10 p-4">
      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-amber-100">Use Caution</p>
      <div className="mt-2 space-y-1 text-sm text-amber-50/90">
        {flags.slice(0, 3).map((flag) => (
          <p key={flag}>- {flag}</p>
        ))}
      </div>
    </div>
  );
}
