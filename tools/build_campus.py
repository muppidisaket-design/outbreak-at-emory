#!/usr/bin/env python3
"""Build outbreak-sim/campus.json from an OpenStreetMap Overpass export.

Usage: python -I tools/build_campus.py data/osm/campus_raw.json outbreak-sim/campus.json
Standard library only. Map data (c) OpenStreetMap contributors, ODbL.
"""
import json, math, sys, heapq
from collections import defaultdict

LAT_MIN, LAT_MAX = 33.7880, 33.7962
LON_MIN, LON_MAX = -84.3292, -84.3195
COS = math.cos(math.radians(33.792))
MARGIN = 60.0


def proj(lat, lon):
    x = (lon - LON_MIN) * COS * 111320.0
    y = (LAT_MAX - lat) * 110540.0
    return x, y


W = (LON_MAX - LON_MIN) * COS * 111320.0
H = (LAT_MAX - LAT_MIN) * 110540.0


def r5(v):
    v = round(v * 2) / 2
    return int(v) if v == int(v) else v


def pt(p):
    return [r5(p[0]), r5(p[1])]


def dp(points, tol):
    """Douglas-Peucker on an open polyline of (x,y)."""
    if len(points) < 3:
        return list(points)
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = points[a]
        bx, by = points[b]
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy)
        best, bi = -1.0, -1
        for i in range(a + 1, b):
            px, py = points[i]
            if L == 0:
                d = math.hypot(px - ax, py - ay)
            else:
                d = abs(dx * (ay - py) - (ax - px) * dy) / L
            if d > best:
                best, bi = d, i
        if best > tol:
            keep[bi] = True
            stack.append((a, bi))
            stack.append((bi, b))
    return [p for p, k in zip(points, keep) if k]


def simplify_ring(ring, tol=1.0):
    pts = ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else list(ring)
    if len(pts) < 4:
        return pts
    # split ring at the farthest point so DP works on two open chains
    far = max(range(len(pts)), key=lambda i: math.hypot(pts[i][0] - pts[0][0], pts[i][1] - pts[0][1]))
    a = dp(pts[: far + 1], tol)
    b = dp(pts[far:] + [pts[0]], tol)
    out = a[:-1] + b[:-1]
    return out if len(out) >= 3 else pts


def area(ring):
    s = 0.0
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2


def centroid(ring):
    s = a = 0.0
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        c = x1 * y2 - x2 * y1
        s += c
        a += c
    if abs(s) < 1e-9:
        return (sum(p[0] for p in ring) / n, sum(p[1] for p in ring) / n)
    cx = sum((ring[i][0] + ring[(i + 1) % n][0]) * (ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1]) for i in range(n))
    cy = sum((ring[i][1] + ring[(i + 1) % n][1]) * (ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1]) for i in range(n))
    return (cx / (3 * s), cy / (3 * s))


def bbox_hits_window(ring, m=0.0):
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return max(xs) >= -m and min(xs) <= W + m and max(ys) >= -m and min(ys) <= H + m


def join_segments(segs):
    """Join open/closed way geometries (lists of (lat,lon)) into closed rings."""
    segs = [list(s) for s in segs if len(s) > 1]
    rings = []
    while segs:
        cur = segs.pop(0)
        grew = True
        while grew and cur[0] != cur[-1]:
            grew = False
            for i, s in enumerate(segs):
                if s[0] == cur[-1]:
                    cur += s[1:]
                elif s[-1] == cur[-1]:
                    cur += s[::-1][1:]
                elif s[-1] == cur[0]:
                    cur = s + cur[1:]
                elif s[0] == cur[0]:
                    cur = s[::-1] + cur[1:]
                else:
                    continue
                segs.pop(i)
                grew = True
                break
        if cur[0] == cur[-1] and len(cur) >= 4:
            rings.append(cur)
    return rings


def geom_to_xy(g):
    return [proj(p['lat'], p['lon']) for p in g]


# ---------------------------------------------------------------- venue tables
DORMS = ["Alabama Hall", "Dobbs Hall", "Ignatius Few Hall", "Lettie Pate Whitehead Evans Hall", "Turman Hall",
         "Hamilton Holmes Hall", "Raoul Hall", "Eagle Hall", "Harris Hall", "Hopkins Hall", "Smith Hall", "Thomas Hall"]
CLASSES = ["Goodrich C. White Hall", "Callaway Memorial Center", "Tarbutton Hall", "Bowden Hall", "Modern Languages",
           "Michael C. Carlos Hall", "Convocation Hall", "Anthropology", "Emerson Hall", "Mathematics and Science Center",
           "Atwood Chemistry Center", "Psychology and Interdisciplinary Sciences", "Goizueta Business School Building",
           "Candler Library", "Rich Building"]
LIBS = ["Robert W. Woodruff Library", "Pitts Theology Library"]
DINING = ["Emory Student Center", "Cox Hall"]
GYM = ["Woodruff Physical Education Center"]
GREEK_EXTRA = ["Sorority Complex"]
HEALTH = ["Emory University Hospital", "Emory University School of Medicine"]
OUTDOOR_POLY = ["McDonough Field", "Quadrangle", "James Wagner Quadrangle"]
SHORT = {"Ignatius Few Hall": "Few", "Lettie Pate Whitehead Evans Hall": "Evans", "Woodruff Physical Education Center": "WoodPEC",
         "Robert W. Woodruff Library": "Woodruff Library", "Mathematics and Science Center": "Math & Science",
         "Goodrich C. White Hall": "White Hall", "Goizueta Business School Building": "Goizueta",
         "Psychology and Interdisciplinary Sciences": "Psych & Interdisciplinary", "Emory University Hospital": "Emory Hospital",
         "Emory University School of Medicine": "School of Medicine", "Michael C. Carlos Hall": "Carlos Hall",
         "Hamilton Holmes Hall": "Hamilton Holmes", "Quadrangle": "The Quad", "James Wagner Quadrangle": "Wagner Quad"}


def main():
    src, dst = sys.argv[1], sys.argv[2]
    raw = json.load(open(src, encoding='utf8'))
    els = raw['elements']
    missing = []

    # ---- buildings
    buildings = []
    by_name = defaultdict(list)
    for e in els:
        t = e.get('tags', {})
        if 'building' not in t:
            continue
        rings = []
        if e['type'] == 'way' and 'geometry' in e:
            g = geom_to_xy(e['geometry'])
            if len(g) >= 4 and e['geometry'][0] == e['geometry'][-1]:
                rings.append(g)
        elif e['type'] == 'relation':
            outer = [[(p['lat'], p['lon']) for p in m['geometry']] for m in e.get('members', []) if m.get('role') == 'outer' and 'geometry' in m]
            for r in join_segments(outer):
                rings.append([proj(a, b) for a, b in r])
        for ring in rings:
            if not bbox_hits_window(ring):
                continue
            ring = simplify_ring(ring, 1.0)
            if len(ring) < 3:
                continue
            a = area(ring)
            if a < 12:
                continue
            b = {'id': len(buildings), 'osm': e['id'], 'n': t.get('name'), 'k': 'other', 'ring': ring, 'a': a, 'tags': t}
            buildings.append(b)
            if t.get('name'):
                by_name[t['name']].append(b)

    def find_bld(name):
        c = by_name.get(name)
        if not c:
            return None
        return max(c, key=lambda b: b['a'])

    # ---- green
    green = []
    gk = {('landuse', 'grass'): 'grass', ('landuse', 'flowerbed'): 'garden', ('leisure', 'park'): 'park', ('leisure', 'garden'): 'garden',
          ('leisure', 'pitch'): 'pitch', ('leisure', 'track'): 'pitch', ('leisure', 'stadium'): 'pitch', ('leisure', 'golf_course'): 'park',
          ('natural', 'wood'): 'wood', ('landuse', 'forest'): 'wood', ('natural', 'water'): 'water'}
    outdoor_polys = {}
    for e in els:
        t = e.get('tags', {})
        if 'building' in t:
            continue
        kind = None
        for k, v in t.items():
            if (k, v) in gk:
                kind = gk[(k, v)]
                break
        if not kind:
            continue
        rings = []
        if e['type'] == 'way' and 'geometry' in e and e['geometry'][0] == e['geometry'][-1] and len(e['geometry']) >= 4:
            rings.append(geom_to_xy(e['geometry']))
        elif e['type'] == 'relation':
            outer = [[(p['lat'], p['lon']) for p in m['geometry']] for m in e.get('members', []) if m.get('role') == 'outer' and 'geometry' in m]
            for r in join_segments(outer):
                rings.append([proj(a, b) for a, b in r])
        for ring in rings:
            if not bbox_hits_window(ring):
                continue
            ring = simplify_ring(ring, 1.5)
            if len(ring) < 3:
                continue
            g = {'k': kind, 'n': t.get('name'), 'p': [pt(p) for p in ring]}
            green.append(g)
            if t.get('name') in OUTDOOR_POLY:
                outdoor_polys.setdefault(t['name'], []).append((area(ring), ring))

    # ---- roads (drawing only) and walking graph
    WALK = {'footway', 'pedestrian', 'path', 'steps', 'cycleway', 'living_street', 'service', 'residential', 'tertiary',
            'tertiary_link', 'secondary', 'secondary_link', 'unclassified'}
    CAR = {'living_street', 'service', 'residential', 'tertiary', 'tertiary_link', 'secondary', 'secondary_link', 'unclassified'}
    MAJOR = {'secondary', 'secondary_link', 'tertiary', 'tertiary_link', 'primary'}
    roads = []
    nodepos = {}
    adj = defaultdict(dict)  # id -> {id: car_flag}
    clifton = set()
    for e in els:
        t = e.get('tags', {})
        hw = t.get('highway')
        if e['type'] != 'way' or not hw or 'geometry' not in e:
            continue
        xy = geom_to_xy(e['geometry'])
        if hw in CAR and hw != 'service' and bbox_hits_window(xy, 20):
            roads.append({'k': 'major' if hw in MAJOR else 'minor', 'p': [pt(p) for p in dp(xy, 1.5)]})
        elif hw == 'service' and t.get('service') not in ('parking_aisle', 'driveway') and bbox_hits_window(xy, 20):
            roads.append({'k': 'minor', 'p': [pt(p) for p in dp(xy, 1.5)]})
        if hw not in WALK:
            continue
        if hw == 'service' and t.get('service') == 'parking_aisle':
            continue
        if t.get('indoor') or t.get('tunnel') in ('yes', 'building_passage') and False:
            continue
        car = 1 if hw in CAR else 0
        ids = e['nodes']
        for i in range(len(ids) - 1):
            a, b = ids[i], ids[i + 1]
            nodepos[a] = xy[i]
            nodepos[b] = xy[i + 1]
            if a != b:
                adj[a][b] = car
                adj[b][a] = car
            if t.get('name', '').startswith('Clifton Road'):
                clifton.add(a)
                clifton.add(b)

    def inside(p, m):
        return -m <= p[0] <= W + m and -m <= p[1] <= H + m

    # clip: drop nodes outside window + margin
    for a in list(adj):
        if not inside(nodepos[a], MARGIN):
            for b in adj[a]:
                adj[b].pop(a, None)
            del adj[a]
    for a in [a for a in adj if not adj[a]]:
        del adj[a]
    # largest component
    seen = set()
    best = []
    for s in adj:
        if s in seen:
            continue
        comp = [s]
        seen.add(s)
        i = 0
        while i < len(comp):
            for b in adj[comp[i]]:
                if b not in seen:
                    seen.add(b)
                    comp.append(b)
            i += 1
        if len(comp) > len(best):
            best = comp
    keepset = set(best)
    adj = {a: {b: f for b, f in adj[a].items() if b in keepset} for a in keepset}
    raw_nodes, raw_edges = len(adj), sum(len(v) for v in adj.values()) // 2

    # thin: chain simplification between junctions
    def is_key(n):
        d = adj[n]
        if len(d) != 2:
            return True
        f = list(d.values())
        return f[0] != f[1]

    keys = {n for n in adj if is_key(n)}
    out_edges = {}  # (a,b) sorted -> (len, car)
    visited = set()  # directed first steps
    covered = set(keys)

    def add_edge(a, b, car):
        k = (a, b) if a < b else (b, a)
        if k not in out_edges and a != b:
            L = math.hypot(nodepos[a][0] - nodepos[b][0], nodepos[a][1] - nodepos[b][1])
            out_edges[k] = (L, car)

    for k in keys:
        for nb in list(adj[k]):
            if (k, nb) in visited:
                continue
            chain = [k, nb]
            car = adj[k][nb]
            visited.add((k, nb))
            prev, cur = k, nb
            while cur not in keys:
                nxt = [x for x in adj[cur] if x != prev][0]
                visited.add((cur, nxt))
                covered.add(cur)
                chain.append(nxt)
                prev, cur = cur, nxt
            visited.add((chain[-1], chain[-2]))
            pts = [nodepos[c] for c in chain]
            simp = dp(pts, 2.0)
            idx = {}
            # map simplified points back to chain node ids
            j = 0
            kept = []
            for c, p in zip(chain, pts):
                if j < len(simp) and p == simp[j]:
                    kept.append(c)
                    j += 1
            for a, b in zip(kept, kept[1:]):
                add_edge(a, b, car)
    # chains that are pure cycles with no key node
    for n in adj:
        if n not in covered:
            # isolated ring: keep as is
            for b, c in adj[n].items():
                add_edge(n, b, c)
    # recompute connected set (simplification keeps connectivity) and reindex
    nid = {}
    nodes = []

    def idx_of(n):
        if n not in nid:
            nid[n] = len(nodes)
            nodes.append(n)
        return nid[n]

    edges = []
    for (a, b), (L, car) in out_edges.items():
        edges.append([idx_of(a), idx_of(b), round(L * 2) / 2 if L > 0 else 0.5, car])
    gx = [pt(nodepos[n]) for n in nodes]
    gnodes = [(p[0], p[1]) for p in gx]

    def nearest_node(x, y):
        bi, bd = -1, 1e18
        for i, (px, py) in enumerate(gnodes):
            d = (px - x) ** 2 + (py - y) ** 2
            if d < bd:
                bd, bi = d, i
        return bi, math.sqrt(bd)

    def ring_nearest_node(ring):
        pts = []
        n = len(ring)
        for i in range(n):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % n]
            L = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(L / 4))
            for s in range(steps):
                pts.append((x1 + (x2 - x1) * s / steps, y1 + (y2 - y1) * s / steps))
        best = (-1, 1e18)
        for (x, y) in pts:
            i, d = nearest_node(x, y)
            if d < best[1]:
                best = (i, d)
        return best[0]

    # ---- venues
    venues = []

    def add_venue(name, kind, b, cap, disp=None, ring=None, c=None, node=None):
        if b is not None:
            ring = b['ring']
        if c is None:
            cc = centroid(ring)
            c = cc
        if node is None:
            node = ring_nearest_node(ring) if ring else nearest_node(c[0], c[1])[0]
        v = {'id': len(venues), 'n': disp or SHORT.get(name, name), 'full': name, 'kind': kind, 'b': b['id'] if b else None,
             'node': node, 'c': pt(c), 'area': int(round(area(ring))) if ring else 0, 'cap': int(cap)}
        if b is None and ring:
            v['p'] = [pt(p) for p in ring]
        venues.append(v)
        if b is not None:
            b['k'] = kind
        return v

    def capk(b, f, lo, hi):
        return max(lo, min(hi, b['a'] * f))

    for nm in DORMS:
        b = find_bld(nm)
        if not b:
            missing.append(nm)
            continue
        add_venue(nm, 'dorm', b, capk(b, 0.15, 60, 400))
    for nm in CLASSES:
        b = find_bld(nm)
        if not b:
            missing.append(nm)
            continue
        add_venue(nm, 'class', b, capk(b, 0.15, 80, 600))
    for nm in LIBS:
        b = find_bld(nm)
        if not b:
            missing.append(nm)
            continue
        add_venue(nm, 'library', b, 600 if 'Woodruff' in nm else 120)
    for nm, cp in zip(DINING, (350, 250)):
        b = find_bld(nm)
        if not b:
            missing.append(nm)
            continue
        add_venue(nm, 'dining', b, cp)
    for nm in GYM:
        b = find_bld(nm)
        if not b:
            missing.append(nm)
            continue
        add_venue(nm, 'gym', b, 180)
    # Eagle Row houses: any building on Eagle Row with Greek-letter name or 'university' building with alt_name, plus sorority complex
    greek_found = []
    for b in buildings:
        t = b['tags']
        nm = t.get('name')
        if not nm:
            continue
        if b['k'] == 'other' and t.get('addr:street') == 'Eagle Row' and (any(880 <= ord(ch) <= 1023 for ch in nm) or t.get('alt_name')):
            greek_found.append(b)
    for b in greek_found:
        add_venue(b['n'], 'greek', b, 70, disp=b['n'])
    for nm in GREEK_EXTRA:
        b = find_bld(nm)
        if not b:
            missing.append(nm)
            continue
        add_venue(nm, 'greek', b, 120)
    exp_greek = {'ΣΧ', 'ΣAM', 'ΔΤΔ', 'ΑΤΩ', 'ΚA', 'ΧΦ', 'ΒΘΠ', 'ΑΕΠ', 'ΚΣ', 'ΣΑΕ'}
    got_greek = {b['n'] for b in greek_found}
    for g in sorted(exp_greek - got_greek):
        missing.append('greek:' + g)
    for nm in HEALTH:
        b = find_bld(nm)
        if not b:
            missing.append(nm)
            continue
        add_venue(nm, 'health', b, 0)
    for nm in OUTDOOR_POLY:
        if nm not in outdoor_polys:
            missing.append(nm)
            continue
        ar, ring = max(outdoor_polys[nm], key=lambda t: t[0])
        add_venue(nm, 'outdoor', None, max(80, min(1500, ar / 6)), ring=ring)
    # Asbury Circle: road vertex nearest the midpoint of Student Center and Dobbs Hall
    sc, db = find_bld('Emory Student Center'), find_bld('Dobbs Hall')
    if sc and db:
        mx = (centroid(sc['ring'])[0] + centroid(db['ring'])[0]) / 2
        my = (centroid(sc['ring'])[1] + centroid(db['ring'])[1]) / 2
        cand = []
        for e in els:
            if e['type'] == 'way' and e.get('tags', {}).get('name') == 'Asbury Circle' and 'geometry' in e:
                cand += geom_to_xy(e['geometry'])
        if cand:
            c = min(cand, key=lambda p: (p[0] - mx) ** 2 + (p[1] - my) ** 2)
            add_venue('Asbury Circle', 'outdoor', None, 600, ring=None, c=c)
        else:
            missing.append('Asbury Circle')
    else:
        missing.append('Asbury Circle (needs Student Center + Dobbs)')

    # building kinds for non-venue buildings
    for b in buildings:
        t = b['tags']
        if b['k'] == 'other':
            nm = (b['n'] or '').lower()
            if t.get('building') == 'parking' or t.get('amenity') == 'parking' or 'parking deck' in nm:
                b['k'] = 'parking'
            elif t.get('building') == 'hospital' or t.get('amenity') == 'hospital':
                b['k'] = 'health'

    # ---- edge markers
    def pick_edge(names, score, label, direction, anchor):
        i = min(range(len(gnodes)), key=lambda k: score(gnodes[k]))
        return {'n': label, 'node': i, 'c': list(gnodes[i]), 'dir': direction, 'anchor': anchor}

    cl_idx = [nid[n] for n in clifton if n in nid]
    north = min(cl_idx, key=lambda i: gnodes[i][1]) if cl_idx else min(range(len(gnodes)), key=lambda i: gnodes[i][1])
    edges_m = [
        {'id': 'cdc', 'n': 'CDC headquarters ↑', 'node': north, 'c': list(gnodes[north]), 'dir': [0, -1], 'anchor': [gnodes[north][0], 0]},
        {'id': 'clairmont', 'n': 'Clairmont Campus & isolation housing ↗', 'node': -1, 'c': None, 'dir': [0.7071, -0.7071], 'anchor': [W, 0]},
        {'id': 'village', 'n': 'Emory Village ↙', 'node': -1, 'c': None, 'dir': [-0.7071, 0.7071], 'anchor': [0, H]},
    ]
    ne = min(range(len(gnodes)), key=lambda i: (W - gnodes[i][0]) ** 2 + gnodes[i][1] ** 2)
    sw = min(range(len(gnodes)), key=lambda i: gnodes[i][0] ** 2 + (H - gnodes[i][1]) ** 2)
    edges_m[1].update(node=ne, c=list(gnodes[ne]))
    edges_m[2].update(node=sw, c=list(gnodes[sw]))
    for m in edges_m:
        m['anchor'] = [r5(m['anchor'][0]), r5(m['anchor'][1])]

    out = {
        'size': [r5(W), r5(H)],
        'buildings': [{'id': b['id'], 'n': b['n'], 'k': b['k'], 'p': [pt(p) for p in b['ring']], 'a': int(round(b['a']))} for b in buildings],
        'green': green,
        'roads': roads,
        'graph': {'nodes': [list(p) for p in gx], 'edges': edges},
        'venues': venues,
        'edges': edges_m,
        'credit': 'Map data © OpenStreetMap contributors, ODbL',
    }
    s = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
    with open(dst, 'w', encoding='utf8') as f:
        f.write(s)

    sys.stdout.reconfigure(encoding='utf8')
    from collections import Counter
    print('buildings:', len(buildings), dict(Counter(b['k'] for b in buildings)))
    print('green:', len(green), dict(Counter(g['k'] for g in green)))
    print('roads:', len(roads))
    print('graph: raw largest component %d nodes / %d edges -> thinned %d nodes / %d edges' % (raw_nodes, raw_edges, len(nodes), len(edges)))
    print('venues:', len(venues), dict(Counter(v['kind'] for v in venues)))
    for v in venues:
        print('  %-9s %-34s -> %s  area=%d cap=%d b=%s node=%d' % (v['kind'], v['full'], v['n'], v['area'], v['cap'], v['b'], v['node']))
    print('edge markers:', [(m['n'], m['c']) for m in edges_m])
    print('file size: %d bytes (%.1f KB)' % (len(s.encode('utf8')), len(s.encode('utf8')) / 1024))
    print('MISSING:', missing if missing else 'none')


if __name__ == '__main__':
    main()
