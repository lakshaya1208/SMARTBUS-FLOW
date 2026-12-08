import { useEffect, useRef, useState } from "react";
import { LuSignal, LuGauge, LuRoute, LuClock, LuTarget } from "react-icons/lu";
import { api } from "../services/api.js";
import { useApi } from "../hooks/useApi.js";
import { loadLeaflet } from "../components/FleetMap.jsx";
import { Badge, Gate, Panel, StatStrip } from "../components/ui.jsx";

function LiveMap({ state, onPick }) {
  const el = useRef(null), map = useRef(null), layer = useRef(null), fitted = useRef(false), pick = useRef(onPick);
  const [lib, setLib] = useState(undefined);
  pick.current = onPick;
  useEffect(() => { loadLeaflet().then((L) => setLib(() => L), () => setLib(null)); }, []);
  useEffect(() => {
    if (!lib) return;
    map.current = lib.map(el.current).setView([12.8406, 80.1534], 13);
    lib.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "© OpenStreetMap contributors", maxZoom: 18 }).addTo(map.current);
    layer.current = lib.layerGroup().addTo(map.current);
    map.current.on("click", (e) => pick.current(e.latlng.lat, e.latlng.lng));
    return () => map.current.remove();
  }, [lib]);
  useEffect(() => {
    if (!lib || !layer.current) return;
    const g = layer.current;
    g.clearLayers();
    if (state.trail.length > 1) lib.polyline(state.trail, { color: "#22d3ee", weight: 4 }).addTo(g);
    if (state.last) {
      lib.circleMarker([state.last.lat, state.last.lon], { radius: 9, color: "#e6eefb", weight: 3, fillColor: "#22d3ee", fillOpacity: 1 }).bindTooltip("Real device", { permanent: true, direction: "top" }).addTo(g);
      if (!fitted.current) { map.current.setView([state.last.lat, state.last.lon], 16); fitted.current = true; }
    }
    if (state.destination) lib.circleMarker([state.destination.lat, state.destination.lon], { radius: 9, color: "#fbbf24", weight: 3, fillColor: "#0a111f", fillOpacity: 1 }).bindTooltip(state.destination.name, { permanent: true, direction: "top" }).addTo(g);
  }, [lib, state]);
  if (lib === null) return <p className="p-4 text-sm text-muted">The street map needs internet. Position data below still updates.</p>;
  return <div ref={el} className="h-[26rem] w-full rounded" />;
}

const SOURCES = [
  ["Chennai MTC performance data (OpenCity)", "https://data.opencity.in/dataset/chennai-mtc-performance-data", "Yearly operator figures, CSV, public domain. Context only; not per-bus GPS."],
  ["Bus idling events dataset (arXiv 2403.03489)", "https://arxiv.org/abs/2403.03489v5", "Idling location and duration for many cities. Download link not confirmed."],
  ["ZTBus city bus driving missions", "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10564774/", "Time-resolved bus data. Fields and licence not yet checked."],
  ["Chennai OSM bus route mapping", "https://wiki.openstreetmap.org/wiki/Chennai/Bus_Route_mapping_project/Manual_Mapping", "Route geometry project. Download not confirmed."],
];

export default function RealData() {
  const state = useApi("/live", 2000);
  const [msg, setMsg] = useState(null);
  const call = async (path, body) => {
    try { await api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: body && JSON.stringify(body) }); setMsg(null); state.reload(); }
    catch (e) { setMsg(e.message); }
  };
  return (
    <Gate state={state}>{(d) => {
      const v = d.validation, p = d.latest_prediction;
      return (
        <div className="space-y-4">
          <p className="rounded-lg border border-accent/30 px-4 py-2 text-sm text-accent">REAL DATA: positions come from a real device. This page is separate from the simulation, and nothing here feeds the simulated fleet.</p>
          <StatStrip items={[
            { icon: LuSignal, label: "Device status", value: d.status, hint: d.age_s == null ? "no fixes yet" : `last fix ${Math.round(d.age_s)} s ago` },
            { icon: LuGauge, label: "Speed", value: d.last ? d.last.speed.toFixed(1) : "-", unit: "km/h", hint: `${d.points} fixes logged` },
            { icon: LuRoute, label: "Distance travelled", value: d.distance_km, unit: "km" },
            { icon: LuTarget, label: "To destination", value: d.distance_to_destination_m ?? "-", unit: "m", hint: d.arrived ? "arrived" : d.destination ? d.destination.name : "click the map to set one" },
            { icon: LuClock, label: "Predicted ETA", value: p ? p.pred_min : "-", unit: "min", hint: p ? `naive: ${p.naive_min} min` : "needs a destination and movement" },
          ]} />
          <div className="grid gap-4 xl:grid-cols-[1fr_22rem]">
            <Panel title="Real device map" note="Click the map to set the destination">
              <LiveMap state={d} onPick={(lat, lon) => call("/live/destination", { lat, lon, name: "Destination" })} />
            </Panel>
            <div className="space-y-4">
              <Panel title="How to send real GPS">
                <ol className="list-decimal space-y-1.5 pl-4 text-sm">
                  <li>Open <a className="text-accent hover:underline" href="/track.html" target="_blank" rel="noreferrer">/track.html</a> on a phone, using the <b>https</b> address of this site.</li>
                  <li>Allow location, then press Start.</li>
                  <li>Click the map here to choose a destination, then travel there.</li>
                  <li>When you arrive, predictions are checked against what really happened.</li>
                </ol>
                <p className="mt-2 text-xs text-muted">A phone cannot send GPS to an http:// address on your Wi-Fi: browsers block location on insecure pages. ESP32 hardware can post to <code>/api/live/position</code> directly.</p>
                <div className="mt-3 flex flex-wrap gap-2 text-sm">
                  <a className="rounded border border-accent/50 px-3 py-1.5 text-accent hover:bg-raised" href="/api/live/export.csv">Download CSV</a>
                  <button className="rounded border border-line px-3 py-1.5 hover:bg-raised" onClick={() => call("/live/reset")}>Clear tracking</button>
                </div>
                {msg && <p role="alert" className="mt-2 text-sm text-bad">{msg}</p>}
              </Panel>
              <Panel title="Assumptions"><ul className="list-disc space-y-1 pl-4 text-xs text-muted">{d.assumptions.map((a) => <li key={a}>{a}</li>)}</ul></Panel>
            </div>
          </div>
          <Panel title="Prediction vs what really happened" note="Computed after arrival">
            {!v ? <p className="text-sm text-muted">Set a destination, travel to it, and the results appear here. Each row compares an ETA predicted earlier on the trip with the real remaining time.</p> : (
              <>
                <p className="text-sm">{v.n} {v.n === 1 ? "prediction" : "predictions"}: Random Forest mean error <b className="num">{v.model_mae_min} min</b>, naive distance/speed <b className="num">{v.naive_mae_min} min</b>. The model was trained on simulated data, so a large error is expected and is itself a finding.</p>
                <div className="overflow-x-auto"><table>
                  <thead><tr>{["Distance left", "Speed", "Predicted", "Naive", "Real remaining", "Model error"].map((h) => <th key={h}>{h}</th>)}</tr></thead>
                  <tbody>{v.rows.map((r, i) => <tr key={i}><td className="num">{r.dist_km} km</td><td className="num">{r.speed} km/h</td><td className="num">{r.pred_min} min</td><td className="num text-muted">{r.naive_min} min</td><td className="num">{r.actual_min} min</td><td className="num">{r.model_error > 0 ? "+" : ""}{r.model_error} min</td></tr>)}</tbody>
                </table></div>
              </>
            )}
          </Panel>
          <Panel title="Real datasets to look into" note="Reference only: none of these are loaded into the app">
            <ul className="divide-y divide-line text-sm">{SOURCES.map(([n, u, t]) => <li key={u} className="py-2"><a className="text-accent hover:underline" href={u} target="_blank" rel="noreferrer">{n}</a><p className="text-muted">{t}</p></li>)}</ul>
            <div className="mt-2"><Badge tone="warn">Check each licence and cite it</Badge></div>
          </Panel>
        </div>
      );
    }}</Gate>
  );
}
