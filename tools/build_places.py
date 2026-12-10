"""Download named places from OpenStreetMap (Overpass) and write compact data/<city>.json.
Row format: [name, lat, lng, typeCode]. Map data (c) OpenStreetMap contributors, ODbL."""
import json, sys, time, urllib.request, urllib.parse
CITIES = {"mumbai": (18.85, 72.75, 19.50, 73.35), "bengaluru": (12.75, 77.35, 13.25, 77.85)}
SERVERS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
SEL = [('amenity', 'cafe|restaurant|fast_food|bar|pub|ice_cream|food_court|cinema|theatre|arts_centre|hospital|clinic|college|university|school|bank|police|bus_station|marketplace|place_of_worship|community_centre|library|townhall|courthouse|post_office|fuel|events_venue|nightclub'),
       ('tourism', 'hotel|guest_house|hostel|motel|attraction|museum|gallery|viewpoint|zoo|theme_park|aquarium'),
       ('shop', 'mall|department_store|supermarket'),
       ('leisure', 'park|stadium|sports_centre|garden|golf_course|water_park|beach_resort'),
       ('aeroway', 'terminal|aerodrome'), ('railway', 'station'), ('natural', 'beach'),
       ('place', 'neighbourhood|suburb|quarter|locality'), ('historic', '.'), ('office', '.'), ('building', '.')]
CODE = {'cafe':'cafe','restaurant':'rest','fast_food':'fast','bar':'bar','pub':'bar','nightclub':'bar','ice_cream':'cafe','food_court':'fast',
        'cinema':'cine','theatre':'thea','arts_centre':'thea','events_venue':'venue','hospital':'hosp','clinic':'hosp','college':'edu','university':'edu','school':'school',
        'bank':'bank','police':'gov','townhall':'gov','courthouse':'gov','post_office':'gov','bus_station':'bus','marketplace':'mkt','place_of_worship':'wor',
        'community_centre':'venue','library':'edu','fuel':'fuel','hotel':'hotel','guest_house':'hotel','hostel':'hotel','motel':'hotel','attraction':'sight',
        'museum':'sight','gallery':'sight','viewpoint':'sight','zoo':'sight','theme_park':'sight','aquarium':'sight','mall':'mall','department_store':'mall',
        'supermarket':'shop','park':'park','garden':'park','stadium':'sport','sports_centre':'sport','golf_course':'sport','water_park':'sight','beach_resort':'hotel',
        'terminal':'air','aerodrome':'air','station':'train','beach':'beach','neighbourhood':'area','suburb':'area','quarter':'area','locality':'area'}
GROUPS = [SEL[:8], SEL[8:10], SEL[10:]]   # smaller queries are kinder to the free servers
def query(bb, sel):
    b = '(%s,%s,%s,%s)' % bb
    parts = ''.join('nwr["name"]["%s"~"^(%s)$"]%s;' % (k, v, b) if v != '.' else 'nwr["name"]["%s"]%s;' % (k, b) for k, v in sel)
    return '[out:json][timeout:600][maxsize:1073741824];(' + parts + ');out center tags;'
def fetch(q):
    data = urllib.parse.urlencode({'data': q}).encode()
    for attempt in range(4):
        for s in SERVERS:
            try:
                req = urllib.request.Request(s, data=data, headers={'User-Agent': 'Safar-fare-app/1.0 (github.com/sriramrocks1994/Safar)'})
                with urllib.request.urlopen(req, timeout=900) as r:
                    j = json.load(r)
                    if 'elements' in j and 'remark' not in j: print('ok from', s, len(j['elements'])); return j['elements']
            except Exception as e: print('fail', s, e)
        time.sleep(45 * (attempt + 1))
    return None
def kind(t):
    for k, _ in SEL:
        v = t.get(k)
        if v:
            if k == 'building': return 'bldg'
            if k == 'office': return 'office'
            if k == 'historic': return 'sight'
            c = CODE.get(v)
            if c: return c
    return 'place'
RANK = ['train','air','area','sight','mall','hotel','thea','cine','hosp','edu','rest','cafe','fast','bar','park','sport','beach','venue','mkt','bus','office','bank','gov','wor','school','shop','fuel','bldg','place']
def from_seq(path):
    out = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip().lstrip('\x1e')
            if not line: continue
            ft = json.loads(line); g = ft.get('geometry') or {}; c = g.get('coordinates')
            pts = []
            def walk(x):
                if isinstance(x[0], (int, float)): pts.append(x)
                else:
                    for y in x: walk(y)
            if c: walk(c)
            if not pts: continue
            out.append({'tags': ft.get('properties', {}), 'lat': sum(p[1] for p in pts) / len(pts), 'lon': sum(p[0] for p in pts) / len(pts)})
    return out
SEQ = dict(a.split('=', 1) for a in sys.argv[1:])   # e.g. mumbai=/tmp/mumbai.geojsonseq
done = 0
for city, bb in CITIES.items():
    rows, seen, elems = [], set(), []
    if SEQ:
        if city not in SEQ: continue
        elems = from_seq(SEQ[city]); print(city, 'from extract', len(elems))
    for g in ([] if SEQ else GROUPS):
        part = fetch(query(bb, g))
        if part is None: elems = None; break
        elems += part; time.sleep(15)
    if elems is None: print(city, 'skipped - servers busy, keeping the old file'); continue
    for e in elems:
        t = e.get('tags', {}); n = (t.get('name:en') or t.get('name') or '').strip()
        lat = e.get('lat') or e.get('center', {}).get('lat'); lng = e.get('lon') or e.get('center', {}).get('lon')
        if not n or lat is None or len(n) > 70: continue
        k = kind(t); key = (n.lower(), round(lat, 3), round(lng, 3))
        if key in seen: continue
        seen.add(key); rows.append([n, round(lat, 5), round(lng, 5), k])
    rows.sort(key=lambda r: (RANK.index(r[3]) if r[3] in RANK else 99, r[0].lower()))
    with open('data/%s.json' % city, 'w', encoding='utf-8') as f: json.dump(rows, f, ensure_ascii=False, separators=(',', ':'))
    print(city, len(rows)); done += 1
    time.sleep(20)
if not done: sys.exit('all servers failed')
