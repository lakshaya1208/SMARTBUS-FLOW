import { useApi } from "../hooks/useApi.js";
import { Gate, Panel } from "../components/ui.jsx";
import FleetMap from "../components/FleetMap.jsx";
import { BusDetails, FleetTable } from "../components/BusViews.jsx";

export default function LiveFleet({ net, selected, onSelect }) {
  const fleet = useApi("/buses", 1500), traffic = useApi("/predictions/congestion", 3000);
  return (
    <Gate state={fleet}>{({ buses }) => (
      <div className="space-y-4">
        <div className="grid gap-4 xl:grid-cols-[1fr_22rem]">
          <Panel title="Live fleet" note="Click a bus marker for details">
            {net ? <FleetMap {...net} buses={buses} segments={traffic.data?.segments || []} selected={selected} onSelect={onSelect} /> : <p className="text-sm text-muted">Loading network…</p>}
          </Panel>
          <BusDetails bus={buses.find((b) => b.id === selected)} />
        </div>
        <Panel title="Fleet status"><FleetTable buses={buses} selected={selected} onSelect={onSelect} /></Panel>
      </div>
    )}</Gate>
  );
}
