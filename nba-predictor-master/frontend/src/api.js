const JSON_HEADERS = {
  "Content-Type": "application/json",
};

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: JSON_HEADERS,
    ...options,
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed with ${response.status}`);
  }

  if (response.status === 204) {
    return null;
  }

  return response.json();
}

function withSport(path, sport) {
  if (!sport || sport === "all") {
    return path;
  }
  const join = path.includes("?") ? "&" : "?";
  return `${path}${join}sport=${encodeURIComponent(sport)}`;
}

export const api = {
  getDashboard: (sport = "all") => request(withSport("/api/dashboard", sport)),
  getGames: (sport = "all") => request(withSport("/api/games/today", sport)),
  getPicks: (sport = "all") => request(withSport("/api/picks/today", sport)),
  getProps: (sport = "all") => request(withSport("/api/props/today", sport)),
  getBankroll: (sport = "all") => request(withSport("/api/bankroll", sport)),
  getHistory: (sport = "all") => request(withSport("/api/bets/history", sport)),
  getInsights: (sport = "all") => request(withSport("/api/model/insights", sport)),
  getSettings: () => request("/api/settings"),
  getHealth: () => request("/api/health"),
  refresh: (sport = "all") => request(withSport("/api/refresh", sport), { method: "POST" }),
  getLaLigaFixtures: () => request("/api/soccer/la-liga/fixtures"),
  getLaLigaPicks: () => request("/api/soccer/la-liga/picks"),
};
