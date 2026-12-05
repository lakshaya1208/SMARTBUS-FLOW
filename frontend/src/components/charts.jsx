import { useState } from "react";

const W = 600, H = 200, L = 44, R = 12, T = 10, B = 24;

export function Legend({ series }) {
  return (
    <div className="mb-2 flex flex-wrap gap-4 text-xs text-muted">
      {series.map((s) => <span key={s.label} className="flex items-center gap-1.5"><span className="h-0.5 w-4" style={{ background: s.color }} />{s.label}</span>)}
    </div>
  );
}

export function LineChart({ data, series, unit = "", zero = true, integer = false }) {
  const [hover, setHover] = useState(null);
  if (!data || data.length < 2) return <p className="text-sm text-muted">Collecting simulated history…</p>;
  const values = data.flatMap((d) => series.map((s) => d[s.key]));
  const max = integer ? Math.max(2, Math.ceil(Math.max(...values) / 2) * 2) : Math.max(...values) * 1.1 || 1;
  const min = zero ? Math.min(0, ...values) : Math.min(...values) * 0.9;
  const x = (i) => L + (i / (data.length - 1)) * (W - L - R);
  const y = (v) => T + (1 - (v - min) / (max - min || 1)) * (H - T - B);
  const move = (e) => {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    setHover(Math.max(0, Math.min(data.length - 1, Math.round(((px - L) / (W - L - R)) * (data.length - 1)))));
  };
  const at = hover !== null && hover < data.length ? data[hover] : null;
  return (
    <div>
      {series.length > 1 && <Legend series={series} />}
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" onMouseMove={move} onMouseLeave={() => setHover(null)} role="img" aria-label={series.map((s) => s.label).join(", ")}>
        {[0, 0.5, 1].map((f) => {
          const v = min + f * (max - min);
          return <g key={f}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="#203252" /><text x={L - 6} y={y(v) + 4} textAnchor="end" fontSize="11" fill="#8fa3c2">{v.toFixed(max < 10 ? 1 : 0)}</text></g>;
        })}
        {[0, Math.floor((data.length - 1) / 2), data.length - 1].map((i, k) => <text key={k} x={x(i)} y={H - 6} fontSize="11" fill="#8fa3c2" textAnchor={["start", "middle", "end"][k]}>{data[i].time}</text>)}
        {series.map((s) => <polyline key={s.key} fill="none" stroke={s.color} strokeWidth="2" strokeLinejoin="round" points={data.map((d, i) => `${x(i)},${y(d[s.key])}`).join(" ")} />)}
        {at && <g><line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} stroke="#8fa3c2" strokeDasharray="3 3" />{series.map((s) => <circle key={s.key} cx={x(hover)} cy={y(at[s.key])} r="4" fill={s.color} stroke="#0f1a2b" strokeWidth="2" />)}</g>}
      </svg>
      <div className="num h-4 text-xs text-muted">{at && `${at.time} · ${series.map((s) => `${s.label}: ${at[s.key]} ${unit}`).join(" · ")}`}</div>
    </div>
  );
}

export function CompareBars({ rows, series }) {
  return (
    <div>
      <Legend series={series} />
      <div className="space-y-4">
        {rows.map((r) => {
          const max = Math.max(...r.values, 0.001);
          return (
            <div key={r.label}>
              <div className="mb-1 text-xs text-muted">{r.label}</div>
              {r.values.map((v, i) => (
                <div key={i} className="mb-0.5 flex items-center gap-2" title={`${series[i].label}: ${v} ${r.unit}`}>
                  <div className="flex-1"><div className="h-3.5 rounded-r transition-all duration-700" style={{ width: `${(v / max) * 100}%`, minWidth: 2, background: series[i].color }} /></div>
                  <span className="num w-24 text-right text-xs">{v} {r.unit}</span>
                </div>
              ))}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function Bar({ fraction, label, value }) {
  return (
    <div>
      <div className="flex justify-between gap-3 text-xs"><span>{label}</span><span className="num text-muted">{value}</span></div>
      <div className="mt-1 h-1.5 rounded bg-raised"><div className="h-full rounded bg-accent transition-all duration-700" style={{ width: `${Math.max(0, Math.min(1, fraction)) * 100}%` }} /></div>
    </div>
  );
}
