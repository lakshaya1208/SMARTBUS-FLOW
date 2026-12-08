import { useEffect, useRef, useState } from "react";

const CDN = "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet";
const RING = { moving: "#e6eefb", at_stop: "#fbbf24", at_signal: "#f87171", layover: "#64748b" };
const HALO = { Moderate: "#fbbf24", High: "#f87171" };
let loader;

// Leaflet is loaded from a free CDN; if that fails (offline) the built-in schematic map is used.
export function loadLeaflet() {
  if (window.L) return Promise.resolve(window.L);
  loader ||= new Promise((resolve, reject) => {
    const css = Object.assign(document.createElement("link"), { rel: "stylesheet", href: `${CDN}.min.css` });
    const js = Object.assign(document.createElement("script"), { src: `${CDN}.min.js` });
    const timer = setTimeout(() => reject(new Error("timeout")), 6000);
    js.onload = () => { clearTimeout(timer); resolve(window.L); };
    js.onerror = () => { clearTimeout(timer); reject(new Error("unavailable")); };
    document.head.append(css, js);
  });
  return loader;
}

function LeafletMap({ L, routes, stops, buses, segments, selected, onSelect }) {
  const el = useRef(null), map = useRef(null), layer = useRef(null);
  useEffect(() => {
    map.current = L.map(el.current, { scrollWheelZoom: false });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "© OpenStreetMap contributors", maxZoom: 18 }).addTo(map.current);
    map.current.fitBounds(stops.map((s) => [s.lat, s.lon]), { padding: [30, 30] });
    layer.current = L.layerGroup().addTo(map.current);
    return () => map.current.remove();
  }, [L]);
  useEffect(() => {
    const g = layer.current;
    g.clearLayers();
    segments.filter((s) => HALO[s.predicted_level]).forEach((s) => L.polyline(s.coordinates, { color: HALO[s.predicted_level], weight: 12, opacity: 0.35 }).bindTooltip(`${s.name}: ${s.predicted_level} congestion (predicted)`).addTo(g));
    routes.forEach((r) => L.polyline(r.coordinates, { color: r.color, weight: 4 }).bindTooltip(r.name).addTo(g));
    stops.forEach((s) => L.circleMarker([s.lat, s.lon], { radius: 4, color: "#e6eefb", weight: 1.5, fillColor: "#0a111f", fillOpacity: 1 }).bindTooltip(s.name).addTo(g));
    buses.forEach((b) => {
      const color = routes.find((r) => r.id === b.route_id)?.color;
      L.circleMarker([b.lat, b.lon], { radius: b.id === selected ? 12 : 9, color: RING[b.status], weight: 3, fillColor: color, fillOpacity: 1 })
        .bindTooltip(b.id.replace("BUS-", ""), { permanent: true, direction: "top", offset: [0, -8] }).on("click", () => onSelect(b.id)).addTo(g);
    });
  }, [L, routes, stops, buses, segments, selected, onSelect]);
  return <div ref={el} className="h-[30rem] w-full rounded" />;
}

function SchematicMap({ routes, stops, buses, segments, selected, onSelect }) {
  const W = 1000, H = 600, P = 60;
  const lats = stops.map((s) => s.lat), lons = stops.map((s) => s.lon);
  const k = Math.cos((12.85 * Math.PI) / 180);
  const x0 = Math.min(...lons), x1 = Math.max(...lons), y0 = Math.min(...lats), y1 = Math.max(...lats);
  const scale = Math.min((W - 2 * P) / ((x1 - x0) * k), (H - 2 * P) / (y1 - y0));
  const px = (lat, lon) => [W / 2 + (lon - (x0 + x1) / 2) * k * scale, H / 2 - (lat - (y0 + y1) / 2) * scale];
  const pts = (c) => c.map(([a, o]) => px(a, o).join(",")).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="mx-auto max-h-[34rem] w-full rounded bg-base" role="group" aria-label="Schematic map of simulated bus routes">
      <defs><pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="#14223a" /></pattern></defs>
      <rect width={W} height={H} fill="url(#grid)" />
      {segments.filter((s) => HALO[s.predicted_level]).map((s) => <polyline key={s.route_id + s.segment} points={pts(s.coordinates)} stroke={HALO[s.predicted_level]} strokeOpacity="0.32" strokeWidth="16" strokeLinecap="round" fill="none"><title>{`${s.name}: ${s.predicted_level} congestion (predicted)`}</title></polyline>)}
      {routes.map((r) => <polyline key={r.id} points={pts(r.coordinates)} stroke={r.color} strokeWidth="4" fill="none" strokeLinejoin="round" />)}
      {routes.flatMap((r) => r.signals.map((g) => { const [x, y] = px(g.lat, g.lon); return <rect key={g.id} x={x - 4} y={y - 4} width="8" height="8" transform={`rotate(45 ${x} ${y})`} fill="#8fa3c2"><title>{`Signal: ${g.name}`}</title></rect>; }))}
      {stops.map((s) => { const [x, y] = px(s.lat, s.lon); const end = x > W - 150; return <g key={s.id}><circle cx={x} cy={y} r="5" fill="#0a111f" stroke="#e6eefb" strokeWidth="1.5" /><text x={end ? x - 9 : x + 9} y={s.id === "VIT" ? y - 12 : y + 18} textAnchor={end ? "end" : "start"} fontSize="13" fill="#8fa3c2">{s.name}</text></g>; })}
      {buses.map((b) => {
        const [x, y] = px(b.lat, b.lon);
        const color = routes.find((r) => r.id === b.route_id)?.color;
        return (
          <g key={b.id} style={{ transform: `translate(${x}px, ${y}px)`, transition: "transform 1.4s linear", cursor: "pointer" }} onClick={() => onSelect(b.id)} onKeyDown={(e) => e.key === "Enter" && onSelect(b.id)} tabIndex="0" role="button" aria-label={`Select ${b.id}`} data-bus={b.id}>
            {b.id === selected && <circle r="19" fill="none" stroke="#22d3ee" strokeWidth="2" />}
            <circle r="11" fill={color} stroke={RING[b.status]} strokeWidth="3" />
            <text y="-17" textAnchor="middle" fontSize="13" fontWeight="600" fill="#e6eefb" stroke="#0a111f" strokeWidth="3" paintOrder="stroke">{b.id.replace("BUS-", "")}</text>
          </g>
        );
      })}
    </svg>
  );
}

export default function FleetMap(props) {
  const [lib, setLib] = useState(undefined);
  useEffect(() => { loadLeaflet().then((L) => setLib(() => L), () => setLib(null)); }, []);
  if (lib === undefined) return <div className="grid h-[30rem] place-items-center text-sm text-muted">Loading map…</div>;
  return (
    <div>
      {lib ? <LeafletMap L={lib} {...props} /> : <SchematicMap {...props} />}
      <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-xs text-muted">
        {props.routes.map((r) => <span key={r.id} className="flex items-center gap-1.5"><span className="h-1 w-4 rounded" style={{ background: r.color }} />{r.id} {r.name}</span>)}
        {[["moving", "Moving"], ["at_stop", "At stop"], ["at_signal", "At red"], ["layover", "Layover"]].map(([k, v]) => <span key={k} className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-full border-2" style={{ borderColor: RING[k] }} />{v}</span>)}
        <span className="flex items-center gap-1.5"><span className="h-2 w-4 rounded" style={{ background: "#fbbf2466" }} />Moderate</span>
        <span className="flex items-center gap-1.5"><span className="h-2 w-4 rounded" style={{ background: "#f8717166" }} />High congestion (predicted)</span>
        {!lib && <span>Offline schematic view (street map needs internet)</span>}
      </div>
    </div>
  );
}
