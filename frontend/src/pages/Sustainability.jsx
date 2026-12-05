import { LuFuel, LuLeaf, LuTimer, LuUsers, LuCar } from "react-icons/lu";
import { useApi } from "../hooks/useApi.js";
import { Gate, Panel, StatStrip } from "../components/ui.jsx";
import { CompareBars, LineChart } from "../components/charts.jsx";

const SERIES = [{ key: "co2_conventional", label: "Conventional", color: "#d97706" }, { key: "co2_smartbus", label: "SMARTBUS FLOW", color: "#0891b2" }];

export default function Sustainability() {
  const state = useApi("/sustainability", 3000);
  return (
    <Gate state={state}>{(d) => {
      const c = d.comparison, a = c.conventional, b = c.smartbus, x = d.experiment;
      return (
        <div className="space-y-4">
          <p className="rounded-lg border border-warn/30 px-4 py-2 text-sm text-warn">{d.label}. Both scenarios run on identical simulated traffic and passenger demand.</p>
          <StatStrip items={[
            { icon: LuFuel, label: "Est. bus idle fuel", value: b.fuel_l, unit: "L", hint: `conventional ${a.fuel_l} L` },
            { icon: LuLeaf, label: "Est. bus idle CO₂", value: b.co2_kg, unit: "kg", hint: `conventional ${a.co2_kg} kg` },
            { icon: LuTimer, label: "Est. idling time", value: b.total_idle_min, unit: "bus-min", hint: `conventional ${a.total_idle_min}` },
            { icon: LuUsers, label: "Passenger wait at red avoided", value: c.passenger_wait_min_avoided, unit: "pax-min" },
            { icon: LuCar, label: "Est. net CO₂ avoided", value: c.net_co2_kg_avoided, unit: "kg", hint: "after cross-street penalty" },
          ]} />
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="Conventional vs SMARTBUS FLOW" note={`live run, up to ${d.sim_time.slice(0, 5)}`}>
              <CompareBars series={SERIES} rows={[
                { label: "Bus idling at red signals", unit: "min", values: [a.signal_idle_min, b.signal_idle_min] },
                { label: "Total bus idling (signals + stops)", unit: "min", values: [a.total_idle_min, b.total_idle_min] },
                { label: "Bus idle fuel", unit: "L", values: [a.fuel_l, b.fuel_l] },
                { label: "Bus idle CO₂", unit: "kg", values: [a.co2_kg, b.co2_kg] },
              ]} />
            </Panel>
            <div className="space-y-4">
              <Panel title="Cumulative bus idle CO₂" note="kg over simulated time"><LineChart data={d.history} series={SERIES} unit="kg" /></Panel>
              <Panel title="Estimated CO₂ balance">
                <table><tbody>
                  <tr><td>Bus idle CO₂ avoided</td><td className="num text-right">{c.bus_co2_kg_avoided} kg</td></tr>
                  <tr><td className="wrap">Cross-street penalty ({c.cross_street_penalty.green_time_taken_s} s of green taken, {c.cross_street_penalty.vehicle_delay_min} vehicle-min delay)</td><td className="num text-right">−{c.cross_street_penalty.co2_kg} kg</td></tr>
                  <tr className="font-semibold"><td>Net estimate</td><td className="num text-right">{c.net_co2_kg_avoided} kg</td></tr>
                </tbody></table>
                <p className="mt-2 text-xs text-muted">Negative values mean priority was estimated to add emissions overall in this run.</p>
              </Panel>
            </div>
          </div>
          {x && (
            <Panel title="Repeatability: paired experiment" note={`${x.runs} random seeds × ${x.simulated_minutes} simulated minutes`}>
              <div className="grid gap-4 lg:grid-cols-2">
                <div className="overflow-x-auto"><table>
                  <thead><tr><th>Per run</th><th>Mean</th><th>Lowest</th><th>Highest</th></tr></thead>
                  <tbody>{[["signal_idle_conventional_min", "Signal idling, conventional (min)"], ["signal_idle_smartbus_min", "Signal idling, SMARTBUS (min)"], ["passenger_wait_min_avoided", "Passenger wait avoided (pax-min)"], ["cross_vehicle_delay_min", "Cross-street delay added (veh-min)"], ["bus_co2_avoided_kg", "Bus CO₂ avoided (kg)"], ["net_co2_avoided_kg", "Net CO₂ avoided (kg)"]].map(([k, n]) => <tr key={k}><td>{n}</td>{["mean", "min", "max"].map((m) => <td key={m} className="num">{x.summary[k][m]}</td>)}</tr>)}</tbody>
                </table><p className="mt-2 text-xs text-muted">Bus CO₂ avoided was positive in {x.runs_with_positive_bus_co2_avoided} of {x.runs} runs; net CO₂ in {x.runs_with_positive_net_co2_avoided} of {x.runs}.</p></div>
                <div className="overflow-x-auto"><table>
                  <thead><tr><th>Assumed cross-street traffic (veh/s)</th><th>Mean net CO₂ avoided (kg)</th></tr></thead>
                  <tbody>{x.sensitivity.map((s) => <tr key={s.cross_arrival_veh_per_s}><td className="num">{s.cross_arrival_veh_per_s}</td><td className="num">{s.mean_net_co2_avoided_kg}</td></tr>)}</tbody>
                </table><p className="mt-2 text-xs text-muted">The net result depends strongly on how busy the cross street is.</p></div>
              </div>
            </Panel>
          )}
          <Panel title="Assumptions and methodology">
            <div className="grid gap-5 lg:grid-cols-2">
              <div className="overflow-x-auto"><table><thead><tr><th>Assumption</th><th>Value</th><th>Basis</th></tr></thead><tbody>{d.assumptions.map((s) => <tr key={s.name}><td>{s.name}</td><td className="num">{s.value}</td><td className="wrap text-muted">{s.source}</td></tr>)}</tbody></table></div>
              <div className="text-sm"><h3 className="font-semibold">Formulas</h3><ul className="mt-1 space-y-1 text-muted">{d.formulas.map((f) => <li key={f}>{f}</li>)}</ul><h3 className="mt-3 font-semibold">Limitations</h3><ul className="mt-1 list-disc space-y-1 pl-4 text-muted">{d.limitations.map((f) => <li key={f}>{f}</li>)}</ul></div>
            </div>
          </Panel>
        </div>
      );
    }}</Gate>
  );
}
