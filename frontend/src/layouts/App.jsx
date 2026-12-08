import { useCallback, useEffect, useState } from "react";
import { LuLayoutDashboard, LuMap, LuBrainCircuit, LuTrafficCone, LuLeaf, LuInfo, LuPlay, LuPause, LuMapPin } from "react-icons/lu";
import { api } from "../services/api.js";
import { useApi } from "../hooks/useApi.js";
import Overview from "../pages/Overview.jsx";
import LiveFleet from "../pages/LiveFleet.jsx";
import Predictions from "../pages/Predictions.jsx";
import Priority from "../pages/Priority.jsx";
import Sustainability from "../pages/Sustainability.jsx";
import SystemInfo from "../pages/SystemInfo.jsx";
import RealData from "../pages/RealData.jsx";

const NAV = [
  ["overview", "Overview", LuLayoutDashboard, Overview], ["fleet", "Live Fleet", LuMap, LiveFleet],
  ["predictions", "AI Predictions", LuBrainCircuit, Predictions], ["priority", "Green Priority", LuTrafficCone, Priority],
  ["sustainability", "Sustainability", LuLeaf, Sustainability], ["real", "Real Data", LuMapPin, RealData],
  ["system", "System Information", LuInfo, SystemInfo],
];
const route = () => window.location.hash.replace("#/", "") || "overview";

export default function App() {
  const [page, setPage] = useState(route());
  const [selected, setSelected] = useState(null);
  const [actionError, setActionError] = useState(null);
  const sim = useApi("/simulation/status", 2000);
  const routes = useApi("/routes", 0), stops = useApi("/stops", 0);
  useEffect(() => {
    const on = () => { setPage(route()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  // retry the static network data if the backend was not ready on first load
  useEffect(() => {
    if (sim.data && routes.error) routes.reload();
    if (sim.data && stops.error) stops.reload();
  }, [sim.data]);
  const onSelect = useCallback((id) => setSelected(id), []);
  const [, title, , Page] = NAV.find((n) => n[0] === page) || NAV[0];
  const net = routes.data && stops.data ? { routes: routes.data, stops: stops.data } : null;
  const running = sim.data?.running;
  const toggle = async () => {
    try {
      await api(`/simulation/${running ? "stop" : "start"}`, { method: "POST" });
      setActionError(null);
      sim.reload();
    } catch (e) { setActionError(e.message); }
  };
  return (
    <div className="min-h-screen md:flex">
      <aside className="border-b border-line bg-panel md:sticky md:top-0 md:h-screen md:w-56 md:shrink-0 md:border-r md:border-b-0">
        <div className="px-4 py-4"><div className="text-sm font-bold tracking-widest text-accent">SMARTBUS FLOW</div><div className="mt-0.5 text-xs text-muted">Intelligent urban mobility</div></div>
        <nav className="flex gap-1 overflow-x-auto px-2 pb-2 md:block md:space-y-1">
          {NAV.map(([id, label, Icon]) => <a key={id} href={`#/${id}`} aria-current={page === id ? "page" : undefined} className={`flex items-center gap-2.5 rounded px-3 py-2 text-sm whitespace-nowrap transition-colors ${page === id ? "bg-raised text-accent" : "text-muted hover:bg-raised hover:text-ink"}`}><Icon />{label}</a>)}
        </nav>
      </aside>
      <main className="min-w-0 flex-1 p-4 md:p-5">
        <header className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-xl font-semibold">{title}</h1>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            {page === "real" ? <span className="rounded border border-accent/40 px-2 py-0.5 text-xs text-accent">REAL DEVICE DATA (simulation runs separately)</span> : <span className="rounded border border-warn/40 px-2 py-0.5 text-xs text-warn">SIMULATED DATA</span>}
            <span className="num flex items-center gap-2 text-muted"><span className={`h-2 w-2 rounded-full ${running ? "bg-good" : "bg-muted"}`} />Sim time {sim.data?.sim_time || "--:--:--"}</span>
            <button onClick={toggle} disabled={!sim.data} className="flex items-center gap-1.5 rounded border border-accent/50 px-3 py-1.5 text-accent transition-colors hover:bg-raised disabled:opacity-40">{running ? <LuPause /> : <LuPlay />}{running ? "Pause simulation" : "Start simulation"}</button>
          </div>
        </header>
        {(actionError || sim.data?.last_error) && <p role="alert" className="mb-3 text-sm text-bad">{actionError || sim.data.last_error}</p>}
        <Page net={net} selected={selected} onSelect={onSelect} />
      </main>
    </div>
  );
}
