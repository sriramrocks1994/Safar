"""Read train/metro route relations from a city .osm.pbf and write data/<city>-transit.json.
Each line: {"n": name, "m": mode, "c": colour, "s": [[stop name, lat, lng], ...]} in route order.
Map data (c) OpenStreetMap contributors, ODbL."""
import json, sys, osmium
MODES = {'train', 'subway', 'light_rail', 'monorail'}
def build(pbf, out):
    rels = []
    class R(osmium.SimpleHandler):
        def relation(self, r):
            t = r.tags
            if t.get('type') == 'route' and t.get('route') in MODES:
                mem = [(m.type, m.ref, m.role) for m in r.members]
                rels.append({'n': t.get('name:en') or t.get('name') or t.get('ref') or '', 'm': t.get('route'),
                             'c': t.get('colour', ''), 'net': t.get('network', ''), 'op': t.get('operator', ''), 'mem': mem})
    R().apply_file(pbf)
    want = {ref for r in rels for (ty, ref, ro) in r['mem'] if ty == 'n'}
    nodes = {}
    class N(osmium.SimpleHandler):
        def node(self, n):
            if n.id in want and n.location.valid():
                nodes[n.id] = (n.tags.get('name:en') or n.tags.get('name') or '', round(n.location.lat, 5), round(n.location.lon, 5))
    N().apply_file(pbf)
    lines = []
    for r in rels:
        stops = [nodes[ref] for (ty, ref, ro) in r['mem'] if ty == 'n' and ro.startswith('stop') and ref in nodes]
        if len(stops) < 2:
            stops = [nodes[ref] for (ty, ref, ro) in r['mem'] if ty == 'n' and ro.startswith('platform') and ref in nodes]
        stops = [list(s) for s in stops if s[0]]
        clean = []
        for s in stops:
            if not clean or clean[-1][0] != s[0]: clean.append(s)
        if len(clean) >= 2:
            lines.append({'n': r['n'], 'm': r['m'], 'c': r['c'], 'net': r['net'], 'op': r['op'], 's': clean})
    with open(out, 'w', encoding='utf-8') as f: json.dump(lines, f, ensure_ascii=False, separators=(',', ':'))
    print(out, len(lines), 'lines', sum(len(l['s']) for l in lines), 'stops')
    for l in lines: print('  ', l['m'], '|', l['n'], '|', len(l['s']), l['s'][0][0], '->', l['s'][-1][0])
for a in sys.argv[1:]:
    city, pbf = a.split('=', 1); build(pbf, 'data/%s-transit.json' % city)
