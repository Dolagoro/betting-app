import { useLocation, useNavigate, useSearchParams } from "react-router-dom";

const OPTIONS = [
  { key: "all", label: "All Sports" },
  { key: "nba", label: "NBA" },
  { key: "soccer", label: "La Liga" },
];

export function SportSelector() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const location = useLocation();
  const sport = params.get("sport") || "all";

  function handleChange(nextSport) {
    const next = new URLSearchParams(params);
    if (nextSport === "all") {
      next.delete("sport");
    } else {
      next.set("sport", nextSport);
    }
    navigate(`${location.pathname}${next.toString() ? `?${next.toString()}` : ""}`);
  }

  return (
    <div className="rounded-full border border-white/10 bg-white/5 p-1">
      <div className="flex flex-wrap gap-1">
        {OPTIONS.map((option) => (
          <button
            key={option.key}
            className={`rounded-full px-4 py-2 text-sm font-semibold transition ${
              sport === option.key ? "bg-accent-gold text-slate-950" : "text-slate-200 hover:bg-white/10"
            }`}
            onClick={() => handleChange(option.key)}
          >
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}
