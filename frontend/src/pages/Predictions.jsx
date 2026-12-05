import { useApi } from "../hooks/useApi.js";
import { Badge, Gate, Panel } from "../components/ui.jsx";
import { Bar } from "../components/charts.jsx";

const pct = (v) => `${(v * 100).toFixed(1)}%`;

function Evaluation({ evaluation: e, regression }) {
  const rows = [["Random Forest", e.model], ...Object.entries(e.baselines).map(([k, v]) => [`Baseline: ${k}`, v])];
  const top = Object.entries(e.feature_importance).sort((a, b) => b[1] - a[1]).slice(0, 4);
  return (
    <div className="mt-4 grid gap-4 border-t border-line pt-3 lg:grid-cols-2">
      <div className="overflow-x-auto">
        <table>
          <thead><tr><th>Held-out evaluation</th><th>{regression ? "MAE (min)" : "Accuracy"}</th><th>{regression ? "RMSE (min)" : "Macro F1"}</th></tr></thead>
          <tbody>{rows.map(([n, m], i) => <tr key={n} className={i ? "text-muted" : ""}><td className="wrap">{n}</td><td className="num">{regression ? m.mae : pct(m.accuracy)}</td><td className="num">{regression ? m.rmse : m.macro_f1.toFixed(3)}</td></tr>)}</tbody>
        </table>
        <p className="mt-2 text-xs text-muted">{e.train_rows} training / {e.test_rows} test rows. {e.note}</p>
      </div>
      <div className="space-y-2"><div className="text-xs text-muted">Most influential features</div>{top.map(([k, v]) => <Bar key={k} label={k.replaceAll("_", " ")} value={pct(v)} fraction={v} />)}</div>
    </div>
  );
}

export default function Predictions() {
  const eta = useApi("/predictions/eta"), con = useApi("/predictions/congestion"), bun = useApi("/predictions/bunching");
  return (
    <div className="space-y-4">
      <Panel title="ETA prediction" note="Random Forest Regression">
        <Gate state={eta}>{(d) => (
          <>
            <h3 className="text-xs font-semibold text-accent">PREDICTIONS (model output)</h3>
            <div className="overflow-x-auto"><table>
              <thead><tr>{["Bus", "Next stop", "ETA", "Destination", "ETA", "Naive baseline", "Distance", "Stops left", "Congestion ahead"].map((h, i) => <th key={i}>{h}</th>)}</tr></thead>
              <tbody>{d.predictions.map((p) => <tr key={p.bus_id}><td className="font-semibold">{p.bus_id}</td><td>{p.next_stop}</td><td className="num">{p.eta_next_stop_min} min</td><td>{p.destination}</td><td className="num">{p.eta_destination_min} min</td><td className="num text-muted">{p.baseline_destination_min} min</td><td className="num">{p.distance_remaining_km} km</td><td className="num">{p.stops_remaining}</td><td><Badge value={p.congestion_ahead} /></td></tr>)}</tbody>
            </table></div>
            <h3 className="mt-5 text-xs font-semibold text-teal">OBSERVATIONS (what then happened in the simulation)</h3>
            {d.observed_arrivals.length === 0 ? <p className="mt-1 text-sm text-muted">No completed trips yet. Rows appear as buses reach a terminus.</p> : (
              <>
                <p className="mt-1 text-sm">Over {d.live_error.arrivals} completed trips: model mean error <b className="num">{d.live_error.model_mae_min} min</b>, naive baseline <b className="num">{d.live_error.baseline_mae_min} min</b>. Signal priority can change a trip after the prediction was made.</p>
                <div className="overflow-x-auto"><table>
                  <thead><tr>{["Bus", "Predicted at", "Arrived", "Predicted", "Simulated actual", "Error"].map((h) => <th key={h}>{h}</th>)}</tr></thead>
                  <tbody>{d.observed_arrivals.slice(0, 6).map((a, i) => <tr key={i}><td>{a.bus_id}</td><td className="num">{a.predicted_at}</td><td className="num">{a.arrived_at}</td><td className="num">{a.predicted_min} min</td><td className="num">{a.actual_min} min</td><td className="num">{a.error_min > 0 ? "+" : ""}{a.error_min} min</td></tr>)}</tbody>
                </table></div>
              </>
            )}
            <Evaluation evaluation={d.evaluation} regression />
          </>
        )}</Gate>
      </Panel>
      <Panel title="Traffic congestion prediction" note="Random Forest Classification">
        <Gate state={con}>{(d) => (
          <>
            <div className="overflow-x-auto"><table>
              <thead><tr>{["Route", "Segment", "Density (veh/km)", "Avg speed", "Historical index", "Predicted", "Confidence", "Simulated observation"].map((h) => <th key={h}>{h}</th>)}</tr></thead>
              <tbody>{d.segments.map((s) => <tr key={s.route_id + s.segment}><td>{s.route_id}</td><td>{s.name}</td><td className="num">{s.vehicle_density}</td><td className="num">{s.avg_speed_kmh} km/h</td><td className="num">{s.historical_index}</td><td><Badge value={s.predicted_level} /></td><td className="num">{pct(s.confidence)}</td><td className="text-muted">{s.observed_level}{s.observed_level === s.predicted_level ? "" : " (differs)"}</td></tr>)}</tbody>
            </table></div>
            <Evaluation evaluation={d.evaluation} />
          </>
        )}</Gate>
      </Panel>
      <Panel title="Bus bunching risk" note="Random Forest Classification · risk of a short headway about 10 minutes ahead">
        <Gate state={bun}>{(d) => (
          <>
            <div className="overflow-x-auto"><table>
              <thead><tr>{["Following bus", "Leader", "Gap now", "Scheduled", "Predicted time to close gap", "Speeds (follow / lead)", "Risk", "Recommendation"].map((h) => <th key={h}>{h}</th>)}</tr></thead>
              <tbody>{d.pairs.map((p) => <tr key={p.follower}><td className="font-semibold">{p.follower}</td><td>{p.leader}</td><td className="num">{p.time_gap_min} min</td><td className="num">{p.scheduled_headway_min} min</td><td className="num">{p.predicted_gap_min} min</td><td className="num">{p.follower_speed_kmh} / {p.leader_speed_kmh}</td><td><Badge value={p.risk}>{p.risk} · {pct(p.confidence)}</Badge></td><td className="wrap">{p.recommendation}</td></tr>)}</tbody>
            </table></div>
            <Evaluation evaluation={d.evaluation} />
          </>
        )}</Gate>
      </Panel>
    </div>
  );
}
