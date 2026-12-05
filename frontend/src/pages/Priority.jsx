import { useState } from "react";
import { LuShieldCheck } from "react-icons/lu";
import { useApi } from "../hooks/useApi.js";
import { Badge, Gate, Panel } from "../components/ui.jsx";
import { Bar } from "../components/charts.jsx";

const ACTION = {
  EXTEND_GREEN: "Extend bus green", EARLY_GREEN: "Early green (shorten cross green)", NO_PRIORITY: "Keep normal timing",
  NOT_NEEDED: "No change needed", WAIT: "No change yet", MONITOR: "Monitor approach", HOLD_PEDESTRIAN: "Hold: pedestrian phase", HOLD_CLEARANCE: "Hold: clearance interval",
  HOLD_MIN_GREEN: "Hold: minimum green", DENY_EMERGENCY: "Denied: emergency", DENY_COOLDOWN: "Denied: cooldown",
};

function Dial({ score, level, rules }) {
  const c = 2 * Math.PI * 52;
  const color = { High: "#f87171", Moderate: "#fbbf24", Normal: "#22d3ee" }[level];
  return (
    <div className="text-center">
      <svg viewBox="0 0 128 128" className="mx-auto w-40" role="img" aria-label={`Green Priority Score ${score} of 100`}>
        <circle cx="64" cy="64" r="52" fill="none" stroke="#15233a" strokeWidth="10" />
        <circle cx="64" cy="64" r="52" fill="none" stroke={color} strokeWidth="10" strokeLinecap="round" strokeDasharray={`${(score / 100) * c} ${c}`} transform="rotate(-90 64 64)" style={{ transition: "stroke-dasharray .7s" }} />
        <text x="64" y="68" textAnchor="middle" fontSize="30" fontWeight="600" fill="#e6eefb">{Math.round(score)}</text>
        <text x="64" y="86" textAnchor="middle" fontSize="10" fill="#8fa3c2">of 100</text>
      </svg>
      <Badge value={level}>{level} priority</Badge>
      <p className="mt-2 text-xs text-muted">High ≥ {rules.high_threshold} · Moderate ≥ {rules.moderate_threshold} · otherwise Normal</p>
    </div>
  );
}

export default function Priority() {
  const state = useApi("/priority", 1500);
  const [pick, setPick] = useState(null);
  return (
    <Gate state={state}>{(d) => {
      const e = d.evaluations.find((x) => x.bus_id === pick) || d.evaluations[0];
      return (
        <div className="space-y-4">
          <p className="flex items-center gap-2 rounded-lg border border-teal/30 px-4 py-2 text-sm text-teal"><LuShieldCheck />{d.notice}</p>
          <div className="flex flex-wrap gap-2">
            {d.evaluations.map((x) => <button key={x.bus_id} onClick={() => setPick(x.bus_id)} className={`rounded border px-3 py-1.5 text-sm transition-colors ${x.bus_id === e.bus_id ? "border-accent bg-raised" : "border-line hover:bg-raised"}`}>{x.bus_id} <span className="num text-muted">{Math.round(x.score)}</span></button>)}
            {pick && <button onClick={() => setPick(null)} className="px-2 text-sm text-accent hover:underline">Follow highest score</button>}
          </div>
          <div className="grid gap-4 lg:grid-cols-[16rem_1fr_22rem]">
            <Panel title="Green Priority Score" note={e.bus_id}><Dial score={e.score} level={e.level} rules={d.rules} /></Panel>
            <Panel title="Contributing factors" note="points earned / weight">
              <div className="space-y-3.5">{e.factors.map((f) => <Bar key={f.key} label={`${f.label} — ${f.value}`} value={`${f.points} / ${f.weight}`} fraction={f.normalised} />)}</div>
            </Panel>
            <Panel title="Recommended simulated signal action" className="glow">
              <div className="text-lg font-semibold text-accent">{ACTION[e.action]}{e.action_seconds ? ` · ${e.action_seconds} s` : ""}</div>
              <p className="mt-2 text-sm">{e.explanation}</p>
              <dl className="mt-3 divide-y divide-line text-sm">
                {[["Junction", e.signal_name], ["Distance", `${e.distance_m} m (${e.in_range ? "in range" : "out of range"})`], ["Predicted arrival", `${e.arrival_s} s`], ["Signal phase", `${e.signal_phase.replace("_", " ").toLowerCase()} · ${e.phase_remaining_s} s left`], ["Passengers", e.passengers], ["Bus delay", `${e.delay_min} min`], ["Congestion", e.congestion]].map(([k, v]) => <div key={k} className="flex justify-between gap-3 py-1.5"><dt className="text-muted">{k}</dt><dd className="num text-right">{v}</dd></div>)}
              </dl>
            </Panel>
          </div>
          <Panel title="Decision log" note="Final outcome for each junction approach, newest first">
            <div className="max-h-96 overflow-auto"><table>
              <thead><tr>{["Time", "Bus", "Junction", "Score", "Class", "Outcome", "Explanation"].map((h) => <th key={h}>{h}</th>)}</tr></thead>
              <tbody>{d.decisions.map((x, i) => <tr key={i}><td className="num">{x.time}</td><td>{x.bus_id}</td><td>{x.signal_name}</td><td className="num">{Math.round(x.score)}</td><td><Badge value={x.level} /></td><td><Badge tone={x.granted ? "accent" : "muted"}>{x.granted ? `Granted ${x.action_seconds} s` : ACTION[x.action]}</Badge></td><td className="wrap text-muted">{x.explanation}</td></tr>)}</tbody>
            </table></div>
          </Panel>
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="Safety constraints" note="checked before any benefit"><ul className="list-disc space-y-1.5 pl-4 text-sm">{d.rules.constraints.map((c) => <li key={c}>{c}</li>)}</ul></Panel>
            <Panel title="Simulated signals">
              <div className="grid gap-x-6 gap-y-1.5 text-sm sm:grid-cols-2">{d.signals.map((g) => <div key={g.id} className="flex justify-between gap-2"><span>{g.name}</span><span className={`num text-xs ${g.emergency ? "text-bad" : g.phase === "BUS_GREEN" ? "text-good" : "text-muted"}`}>{g.emergency ? "EMERGENCY" : g.phase.replace("_", " ").toLowerCase()} {g.remaining_s}s</span></div>)}</div>
            </Panel>
          </div>
        </div>
      );
    }}</Gate>
  );
}
