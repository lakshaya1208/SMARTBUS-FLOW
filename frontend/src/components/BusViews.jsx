import { Badge, Panel, STATUS_LABEL } from "./ui.jsx";
import { Bar } from "./charts.jsx";

export function FleetTable({ buses, selected, onSelect }) {
  return (
    <div className="overflow-x-auto">
      <table>
        <thead><tr>{["Bus", "Route", "Status", "Speed", "Passengers", "Delay", "Next stop", "Predicted ETA", "Congestion", "Priority"].map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>
          {buses.map((b) => (
            <tr key={b.id} className={`transition-colors hover:bg-raised ${b.id === selected ? "bg-raised" : ""}`}>
              <td><button className="font-semibold text-accent hover:underline" onClick={() => onSelect(b.id)}>{b.id}</button></td>
              <td>{b.route_id}</td><td>{STATUS_LABEL[b.status]}</td>
              <td className="num">{b.speed_kmh} km/h</td><td className="num">{b.passengers}/{b.capacity}</td>
              <td className="num">{b.delay_min > 0 ? "+" : ""}{b.delay_min} min</td>
              <td>{b.next_stop}</td><td className="num">{b.eta_next_stop_min} min</td>
              <td><Badge value={b.congestion} /></td><td><Badge value={b.priority_level}>{b.priority_level} {Math.round(b.priority_score)}</Badge></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function BusDetails({ bus }) {
  if (!bus) return <Panel title="Bus details"><p className="text-sm text-muted">Select a bus on the map or in the table.</p></Panel>;
  const rows = [
    ["Route", bus.route_name], ["Status", STATUS_LABEL[bus.status]], ["Heading to", bus.destination],
    ["Current segment", bus.segment_name], ["Speed (simulated)", `${bus.speed_kmh} km/h`],
    ["Delay vs timetable", `${bus.delay_min} min`], ["Predicted ETA, next stop", `${bus.eta_next_stop_min} min (${bus.next_stop})`],
    ["Predicted ETA, destination", `${bus.eta_destination_min} min`], ["Time stopped at red so far", `${bus.signal_idle_min} min`],
  ];
  return (
    <Panel title={bus.id} note="Selected bus" className="glow">
      <Bar label="Passenger load" value={`${bus.passengers} of ${bus.capacity}`} fraction={bus.passengers / bus.capacity} />
      <dl className="mt-3 divide-y divide-line text-sm">
        {rows.map(([k, v]) => <div key={k} className="flex justify-between gap-4 py-1.5"><dt className="text-muted">{k}</dt><dd className="num text-right">{v}</dd></div>)}
      </dl>
      <div className="mt-2 flex flex-wrap gap-2">
        <Badge value={bus.congestion}>Congestion {bus.congestion}</Badge><Badge value={bus.bunching_risk}>Bunching {bus.bunching_risk}</Badge><Badge value={bus.priority_level}>Priority {bus.priority_level}</Badge>
      </div>
      <h3 className="mt-4 text-xs font-semibold text-teal">Eco-driving suggestions (advisory)</h3>
      <ul className="mt-1 list-disc space-y-1 pl-4 text-sm">{bus.eco.map((t) => <li key={t}>{t}</li>)}</ul>
    </Panel>
  );
}
