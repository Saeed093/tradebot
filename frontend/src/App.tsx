import { Routes, Route, Navigate } from "react-router-dom";
import Sidebar from "./components/layout/Sidebar";
import IngestPage from "./pages/IngestPage";
import ChartsPage from "./pages/ChartsPage";
import TrainingPage from "./pages/TrainingPage";
import JournalPage from "./pages/JournalPage";
import LivePage from "./pages/LivePage";
import MarketPulsePage from "./pages/MarketPulsePage";

export default function App() {
  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />
      <main className="flex-1 overflow-y-auto p-6">
        <Routes>
          <Route path="/" element={<Navigate to="/market" replace />} />
          <Route path="/market" element={<MarketPulsePage />} />
          <Route path="/ingest" element={<IngestPage />} />
          <Route path="/charts" element={<ChartsPage />} />
          <Route path="/training" element={<TrainingPage />} />
          <Route path="/journal" element={<JournalPage />} />
          <Route path="/live" element={<LivePage />} />
        </Routes>
      </main>
    </div>
  );
}
