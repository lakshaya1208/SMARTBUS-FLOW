export function Panel({ title, note, children, className = "" }) {
  return (
    <section className={`rounded-lg border border-line bg-panel ${className}`}>
      {title && (
        <header className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line px-4 py-2.5">
          <h2 className="text-sm font-semibold">{title}</h2>
          {note && <span className="text-xs text-muted">{note}</span>}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function StatStrip({ items }) {
  return (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-line bg-line md:grid-cols-3 xl:grid-cols-5">
      {items.map(({ label, value, unit, hint, icon: Icon }) => (
        <div key={label} className="bg-panel px-4 py-3 last:col-span-2 md:last:col-span-1">
          <div className="flex items-center gap-2 text-xs text-muted">{Icon && <Icon className="text-accent" />}{label}</div>
          <div className="num mt-1 text-2xl font-semibold">{value}<span className="ml-1 text-sm font-normal text-muted">{unit}</span></div>
          {hint && <div className="mt-0.5 text-xs text-muted">{hint}</div>}
        </div>
      ))}
    </div>
  );
}

const TONE = { Low: "good", Normal: "muted", Moderate: "warn", Medium: "warn", High: "bad" };
const CLS = {
  good: "border-good/40 text-good", warn: "border-warn/40 text-warn", bad: "border-bad/40 text-bad",
  muted: "border-line text-muted", accent: "border-accent/40 text-accent",
};

export function Badge({ value, tone, children }) {
  return <span className={`inline-block rounded border px-1.5 py-0.5 text-xs ${CLS[tone || TONE[value] || "muted"]}`}>{children || value}</span>;
}

export const STATUS_LABEL = { moving: "Moving", at_stop: "At stop", at_signal: "At red signal", layover: "Layover" };

export function Gate({ state, children }) {
  if (!state.data) return <p className="p-6 text-sm text-muted">{state.error ? `Cannot reach the backend: ${state.error}` : "Loading…"}</p>;
  return (
    <>
      {state.error && <p role="alert" className="mb-3 rounded border border-bad/40 px-3 py-2 text-sm text-bad">Connection problem: {state.error}. Showing the last data received.</p>}
      {children(state.data)}
    </>
  );
}
