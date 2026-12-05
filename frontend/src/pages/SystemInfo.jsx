import { useApi } from "../hooks/useApi.js";
import { Gate, Panel } from "../components/ui.jsx";

const ENDPOINTS = ["GET /api/health", "GET /api/buses", "GET /api/buses/{bus_id}", "GET /api/routes", "GET /api/stops", "GET /api/predictions/eta", "GET /api/predictions/congestion", "GET /api/predictions/bunching", "GET /api/priority", "GET /api/sustainability", "GET /api/simulation/status", "POST /api/simulation/start", "POST /api/simulation/stop", "GET /api/recommendations"];

const Rows = ({ items }) => <dl className="divide-y divide-line text-sm">{items.map(([k, v]) => <div key={k} className="flex justify-between gap-4 py-1.5"><dt className="text-muted">{k}</dt><dd className="num text-right">{String(v)}</dd></div>)}</dl>;

export default function SystemInfo() {
  const health = useApi("/health", 5000), sim = useApi("/simulation/status", 2000);
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Panel title="Backend"><Gate state={health}>{(h) => <Rows items={[["Health", h.status], ["Web framework", h.framework], ["Storage (SQLite)", h.database], ["Data", h.data_label]]} />}</Gate></Panel>
      <Panel title="Simulation"><Gate state={sim}>{(s) => <Rows items={[["State", s.running ? "Running" : "Stopped"], ["Simulated time", s.sim_time], ["Updates so far", s.ticks], ["Time step", `${s.tick_sim_seconds} sim-s every ${s.tick_real_seconds} s`], ["Buses / routes", `${s.buses} / ${s.routes}`], ["Last error", s.last_error || "none"]]} />}</Gate></Panel>
      <Panel title="About this project">
        <p className="text-sm">SMARTBUS FLOW is a simulation-based, passenger-aware and carbon-conscious public transport priority system built for academic study.</p>
        <ul className="mt-2 list-disc space-y-1 pl-4 text-sm text-muted"><li>All positions, traffic, passengers and training data are simulated.</li><li>No GPS hardware and no real traffic signals are connected.</li><li>Routes and coordinates are approximate samples, not official services.</li><li>Model scores describe synthetic data only.</li></ul>
      </Panel>
      <Panel title="API endpoints"><ul className="space-y-1 font-mono text-xs">{ENDPOINTS.map((e) => { const [m, p] = e.split(" "); return <li key={e}><span className="inline-block w-11 text-teal">{m}</span>{m === "GET" && !p.includes("{") ? <a className="hover:text-accent hover:underline" href={p} target="_blank" rel="noreferrer">{p}</a> : p}</li>; })}</ul></Panel>
    </div>
  );
}
