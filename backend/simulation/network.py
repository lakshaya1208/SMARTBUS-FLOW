"""Sample network around VIT Chennai. Coordinates are approximate and illustrative;
these are NOT official bus routes and route lines are straight segments, not road geometry."""
from backend.utils.geo import haversine_km

STOPS = {
    "VIT": ("VIT Chennai", 12.8406, 80.1534),
    "MKT": ("Melakottaiyur", 12.8452, 80.1385),
    "KAN": ("Kandigai", 12.8530, 80.1270),
    "NED": ("Nedungundram", 12.8745, 80.1105),
    "VAN": ("Vandalur", 12.8918, 80.0810),
    "TAM": ("Tambaram", 12.9249, 80.1000),
    "PUD": ("Pudupakkam", 12.8175, 80.1810),
    "KHK": ("Kolapakkam Junction", 12.8030, 80.1990),
    "KEL": ("Kelambakkam", 12.7870, 80.2200),
    "MAM": ("Mambakkam", 12.8385, 80.1720),
    "PON": ("Ponmar", 12.8560, 80.1900),
    "NAV": ("Navalur", 12.8460, 80.2260),
    "SHO": ("Sholinganallur", 12.9010, 80.2279),
}

# signals: (id, name, fraction of the one-way route length)
ROUTE_DEFS = [
    {"id": "R1", "name": "VIT Chennai - Tambaram", "color": "#0891b2", "code": 0,
     "stops": ["VIT", "MKT", "KAN", "NED", "VAN", "TAM"], "bias": [0.30, 0.34, 0.38, 0.55, 0.62],
     "signals": [("S1", "Melakottaiyur Cross", 0.12), ("S2", "Kandigai Junction", 0.30),
                 ("S3", "Nedungundram Cross", 0.55), ("S4", "Vandalur Junction", 0.76)]},
    {"id": "R2", "name": "VIT Chennai - Kelambakkam", "color": "#9061f9", "code": 1,
     "stops": ["VIT", "PUD", "KHK", "KEL"], "bias": [0.28, 0.36, 0.52],
     "signals": [("S5", "Pudupakkam Cross", 0.28), ("S6", "Kolapakkam Signal", 0.62),
                 ("S7", "Kelambakkam Approach", 0.88)]},
    {"id": "R3", "name": "VIT Chennai - Sholinganallur", "color": "#db2777", "code": 2,
     "stops": ["VIT", "MAM", "PON", "NAV", "SHO"], "bias": [0.26, 0.30, 0.46, 0.64],
     "signals": [("S8", "Mambakkam Cross", 0.14), ("S9", "Ponmar Junction", 0.37),
                 ("S10", "Navalur Signal", 0.60), ("S11", "OMR Junction", 0.84)]},
]

# (bus id, route, position as a fraction of the round trip, passengers, initial delay minutes)
BUS_DEFS = [
    ("BUS-101", "R1", 0.02, 42, 4.0), ("BUS-102", "R1", 0.36, 18, 0.0), ("BUS-103", "R1", 0.43, 33, 2.5),
    ("BUS-201", "R2", 0.10, 51, 5.0), ("BUS-202", "R2", 0.62, 12, 0.5),
    ("BUS-301", "R3", 0.05, 27, 1.0), ("BUS-302", "R3", 0.52, 46, 6.0),
]


class Route:
    def __init__(self, d):
        self.id, self.name, self.color, self.code = d["id"], d["name"], d["color"], d["code"]
        self.stop_ids = d["stops"]
        self.bias = d["bias"]
        self.coords = [(STOPS[s][1], STOPS[s][2]) for s in self.stop_ids]
        self.cum = [0.0]
        for a, b in zip(self.coords, self.coords[1:]):
            self.cum.append(self.cum[-1] + haversine_km(a, b))
        self.length = self.cum[-1]
        self.cycle = 2 * self.length
        self.signals = [{"id": i, "name": n, "d": f * self.length, "route_id": self.id} for i, n, f in d["signals"]]
        # Events on the out-and-back cycle coordinate s in [0, 2L)
        ev = []
        for i, sid in enumerate(self.stop_ids):
            d_ = self.cum[i]
            ev.append((d_, "stop", sid))
            if 0 < i < len(self.stop_ids) - 1:
                ev.append((self.cycle - d_, "stop", sid))
        for sg in self.signals:
            ev.append((sg["d"], "signal", sg["id"]))
            ev.append((self.cycle - sg["d"], "signal", sg["id"]))
        self.events = sorted(ev)

    def distance_along(self, s):
        s %= self.cycle
        return s if s <= self.length else self.cycle - s

    def direction(self, s):
        return 0 if s % self.cycle < self.length else 1

    def segment_index(self, d):
        for i in range(len(self.cum) - 1):
            if d <= self.cum[i + 1]:
                return i
        return len(self.cum) - 2

    def position(self, s):
        d = self.distance_along(s)
        i = self.segment_index(d)
        span = self.cum[i + 1] - self.cum[i]
        f = (d - self.cum[i]) / span if span else 0
        a, b = self.coords[i], self.coords[i + 1]
        return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)

    def next_event(self, s):
        s %= self.cycle
        for pos, kind, ref in self.events:
            if pos > s + 1e-9:
                return pos - s, kind, ref, pos
        pos, kind, ref = self.events[0]
        return self.cycle - s + pos, kind, ref, pos

    def terminus_distance(self, s):
        s %= self.cycle
        return (self.length - s) if s < self.length else (self.cycle - s)

    def destination(self, s):
        return STOPS[self.stop_ids[-1 if self.direction(s) == 0 else 0]][0]

    def stops_remaining(self, s):
        end = (s % self.cycle) + self.terminus_distance(s)
        return sum(1 for p, k, _ in self.events if k == "stop" and s % self.cycle < p <= end + 1e-9) + (
            1 if end >= self.cycle - 1e-9 else 0)


ROUTES = {d["id"]: Route(d) for d in ROUTE_DEFS}
SIGNALS = {sg["id"]: sg for r in ROUTES.values() for sg in r.signals}
