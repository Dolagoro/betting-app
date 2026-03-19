export function StatCard({ label, value, detail, tone = "default" }) {
  const toneClasses = {
    default: "from-white/10 to-white/5",
    positive: "from-emerald-400/20 to-teal-400/10",
    warning: "from-amber-400/20 to-orange-400/10",
    danger: "from-rose-400/20 to-red-400/10",
  };

  return (
    <div className={`glass-panel bg-gradient-to-br ${toneClasses[tone] || toneClasses.default} p-5`}>
      <p className="text-xs uppercase tracking-[0.22em] text-slate-400">{label}</p>
      <p className="mt-3 text-3xl font-extrabold text-white">{value}</p>
      {detail ? <p className="mt-2 text-sm text-slate-300">{detail}</p> : null}
    </div>
  );
}
