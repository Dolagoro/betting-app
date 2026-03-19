const STYLES = {
  high: "bg-emerald-400/15 text-emerald-200 border-emerald-300/20",
  medium: "bg-amber-400/15 text-amber-100 border-amber-300/20",
  low: "bg-rose-400/15 text-rose-100 border-rose-300/20",
};

export function TrustBadge({ level = "low" }) {
  return (
    <span className={`metric-chip border ${STYLES[level] || STYLES.low}`}>
      {level === "high" ? "Higher trust" : level === "medium" ? "Moderate trust" : "Low trust"}
    </span>
  );
}
