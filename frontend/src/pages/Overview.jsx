import { LuBus, LuClock, LuTrafficCone, LuTriangleAlert, LuLeaf } from "react-icons/lu";
import { useApi } from "../hooks/useApi.js";
import { Badge, Gate, Panel, StatStrip } from "../components/ui.jsx";
import { LineChart } from "../components/charts.jsx";
import FleetMap from "../components/FleetMap.jsx";
import { BusDetails, FleetTable } from "../components/BusViews.jsx";

export default function Overview({ net, selected, onSelect }) {
  const fleet = useApi("/buses"), traffic = useApi("/predictions/congestion"), recs = useApi("/recommendations", 3000);
  return (
    <Gate state={fleet}>{({ buses, summary: s }) => {
      const bus = buses.find((b) => b.id === selected);
      return (
        <div className="space-y-4">
          <StatStrip items={[
            { icon: LuBus, label: "Active buses", value: s.active_buses, hint: "simulated fleet" },
            { icon: LuClock, label: "Avg predicted ETA", value: s.avg_eta_next_stop_min, unit: "min", hint: "to next stop (ML)" },
            { icon: LuTrafficCone, label: "Congestion status", value: s.congestion_status, hint: `${s.congestion_counts.High} of ${Object.values(s.congestion_counts).reduce((a, b) => a + b, 0)} segments High` },
            { icon: LuTriangleAlert, label: "Bunching alerts", value: s.bunching_alerts, hint: "Medium or High risk" },
            { icon: LuLeaf, label: "Est. net CO₂ avoided", value: s.net_co2_kg_avoided, unit: "kg", hint: `bus idling only: ${s.bus_co2_kg_avoided} kg` },
          ]} />
          <div className={bus ? "grid gap-4 xl:grid-cols-[1fr_22rem]" : ""}>
            <Panel title="Network map" note="Simulated positions · sample routes around VIT Chennai">
              {net ? <FleetMap {...net} buses={buses} segments={traffic.data?.segments || []} selected={selected} onSelect={onSelect} /> : <p className="text-sm text-muted">Loading network…</p>}
            </Panel>
            {bus && <BusDetails bus={bus} />}
          </div>
          <Panel title="Fleet status"><FleetTable buses={buses} selected={selected} onSelect={onSelect} /></Panel>
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="Recent system recommendations" note="Advisory only">
              <ul className="max-h-96 divide-y divide-line overflow-y-auto text-sm">
                {(recs.data?.items || []).map((r, i) => <li key={i} className="flex gap-3 py-2"><span className="num text-xs text-muted">{r.time.slice(0, 5)}</span><div><Badge tone={{ bunching: "warn", priority: "accent", eco: "good" }[r.type]}>{r.type} · {r.bus_id}</Badge><p className="mt-1">{r.message}</p></div></li>)}
              </ul>
            </Panel>
            <div className="space-y-4">
              <Panel title="Average traffic speed" note="km/h, simulated observation"><LineChart zero={false} data={traffic.data?.history} unit="km/h" series={[{ key: "avg_traffic_speed", label: "Speed", color: "#0891b2" }]} /></Panel>
              <Panel title="Segments predicted High congestion" note="count over simulated time"><LineChart integer data={traffic.data?.history} unit="segments" series={[{ key: "high_segments", label: "High segments", color: "#0891b2" }]} /></Panel>
            </div>
          </div>
        </div>
      );
    }}</Gate>
  );
}
