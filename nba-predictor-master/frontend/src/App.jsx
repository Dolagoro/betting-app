import { Navigate, Route, Routes } from "react-router-dom";

import { BankrollPage } from "./pages/BankrollPage";
import { DashboardPage } from "./pages/DashboardPage";
import { GamesPage } from "./pages/GamesPage";
import { InsightsPage } from "./pages/InsightsPage";
import { PropsPage } from "./pages/PropsPage";
import { RecommendationsPage } from "./pages/RecommendationsPage";
import { SettingsPage } from "./pages/SettingsPage";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<DashboardPage />} />
      <Route path="/games" element={<GamesPage />} />
      <Route path="/props" element={<PropsPage />} />
      <Route path="/recommendations" element={<RecommendationsPage />} />
      <Route path="/bankroll" element={<BankrollPage />} />
      <Route path="/insights" element={<InsightsPage />} />
      <Route path="/settings" element={<SettingsPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
