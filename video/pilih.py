"""python3 video/pilih.py <date> <Pagi|Malam>  -> picks the stories and prepares the photos for one edition.

Pagi covers the news since the evening before, Malam the news since that morning. Stories already shown in an
earlier edition are left out; quiet periods are filled with unused stories from the 19 hours before
(for Pagi: since midnight the day before), newest and biggest first.
Memory of earlier editions: video/ingatan.json (kept between runs by the workflow)."""
import datetime, json, os, re, sys
from PIL import Image, ImageOps
V = os.path.dirname(os.path.abspath(__file__)) + '/'; R = V + '../'; A = V + 'foto/'
sys.path.insert(0, R + 'alat'); import kumpul as k
day, ed = sys.argv[1:3]; d = datetime.date.fromisoformat(day); assert ed in ('Pagi', 'Malam')
NAMA = day + '_' + ed; MAX, MIN = 7, 3
# people: file, width on the 1080 canvas, chin height as a share of the picture, side, shift
P = {
    'anwar': [('anwary', 1180, 0.56, 'C', 0), ('anwarx', 1180, 0.47, 'C', 0), ('anwarz', 1100, 0.66, 'C', 0)],
    'hadi': [('hadi', 1090, 0.8, 'C', 110)],
    'hamzah': [('hamzah', 630, 0.73, 'L', 0)],
    'khaled': [('khaled', 1100, 0.68, 'C', 0)],
    'loke': [('loke', 1240, 0.48, 'C', 0)],
    'mahathir': [('mahathir2', 940, 0.65, 'L', 0)],
    'muhyiddin': [('muhyiddin', 700, 0.8, 'L', 10)],
    'rafizi': [('rafizi', 1180, 0.46, 'C', 0)],
    'samsuri': [('samsuri', 1240, 0.5, 'C', 0)],
    'takiyuddin': [('takiyuddin', 900, 0.725, 'C', 0)],
    'zahid': [('zahid2', 1100, 0.72, 'C', 60)],
}
# places and themes; every photo is credited on insepsi.my/kredit
T = {
    'parlimen': ['parl2', 'pl4', 'parl1', 'pl1'],
    'putra': ['putra2', 'putra3'],
    'masjid': ['masjid2', 'msj'],
    'bendera': ['bendera'],
    'mahkamah': ['adil1', 'adil3'],
    'istana': ['ist1', 'ist5', 'ist3'],
    'ekonomi': ['pet1', 'pet3'],
    'umum': ['pet2', 'kl1'],
}
# narrow topics always get a chance, even with one outlet
# names worth showing as the big word when no hashtag name is in the headline
LAIN = ['Perdana Menteri', 'Kerajaan MADANI', 'TPM', 'PM', 'KDN', 'Palestin', 'Israel', 'Al-Quds', 'Gaza', 'pilihan raya']
TOPIK = [('HamzahZainudin', 'Hamzah'), ('WawasanNegara', 'Wawasan Negara'), ('Islam', 'Islam'), ('Melayu', 'Melayu')]
HARI = ['Isnin', 'Selasa', 'Rabu', 'Khamis', 'Jumaat', 'Sabtu', 'Ahad']; BULAN = 'Jan Feb Mac Apr Mei Jun Jul Ogo Sep Okt Nov Dis'.split()

ing = json.load(open(V + 'ingatan.json')) if os.path.exists(V + 'ingatan.json') else {}
lalu = {n: v for n, v in ing.items() if n < NAMA or n[:10] < day or (n[:10] == day and n.endswith('Pagi') and ed == 'Malam')}
lalu.pop(NAMA, None)
if ed == 'Pagi': lalu.pop(day + '_Malam', None)
tamat = datetime.datetime.combine(d, datetime.time(9 if ed == 'Pagi' else 21)); mula = tamat - datetime.timedelta(hours=14)
W = lambda t: t.strftime('%Y-%m-%dT%H:%M')
rows = []
for m in sorted({W(tamat)[:7], W(mula - datetime.timedelta(hours=24))[:7]}):
    f = R + f'data/{m}.json'
    if os.path.exists(f): rows += json.load(open(f))
lib = k.library(); tags = json.load(open(R + 'alat/tagar.json'))
ring = {r['t']: r['d'] for r in rows}
guna = [k.words(t, ring.get(t, '')) for n in sorted(lalu)[-4:] for t in lalu[n]['tajuk']]

def kumpulan(a, b):
    gs = []
    for r in rows:
        if not W(a) <= r['w'][:16] < W(b): continue
        w = k.words(r['t'], r['d']); g = next((g for g in gs if k.serupa.ahli(w, g['w'])), None)
        if g: g['w'].append(w); g['r'].append(r)
        else: gs.append({'w': [w], 'r': [r]})
    for g in gs:
        g['o'] = {r['s'] for r in g['r']}; g['best'] = min(g['r'], key=lambda r: (len(r['t']), r['w']))
        g['score'] = 3 * len(g['o']) + len(g['r']) + 5 * any(t in r.get('g', []) and n in r['t'] for r in g['r'] for t, n in TOPIK) - (tamat - datetime.datetime.fromisoformat(max(r['w'] for r in g['r'])[:16])).total_seconds() / 3600 / 4
    return sorted((g for g in gs if not any(k.same_event(w, x) for w in g['w'] for x in guna)), key=lambda g: -g['score'])
def split(t):
    m = re.match(r"^(.*\S)\s+[-–—]\s+([^-–—]{2,40})$", t); return (m[1], m[2]) if m else (t, '')
def ada(w, t): return re.search(r'(?<!\w)' + re.escape(w) + r'(?!\w)', t, re.I if ' ' in w else 0)
def keyword(t, person, lemah):
    if person: return min((w for w in person['kata'] if ada(w, t) and len(w) > 3), key=len)
    m = re.search(r'RM[\d.,]*\d ?(?:juta|bilion|ribu)?', t)
    if m: return m[0].strip()
    f = [w for v in tags.values() for w in v if ada(w, t)] or [n for _, n in TOPIK if ada(n, t)] or [w for w in LAIN if ada(w, t)]
    return max(f, key=lambda w: (len(w) <= 12, len(w))) if f else '' if not lemah else max(re.findall(r'(?<=\w )[A-Z]\w{3,}', t) or re.findall(r'\w+', t), key=len)

# political: names a figure, party, office or topic from the hashtag list, or several outlets carry it
def utama(g): return len(g['o']) > 1 or any(ada(w, g['best']['t']) for w in LAIN) or any(ada(w, g['best']['t']) for v in tags.values() for w in v) or any(ada(n, g['best']['t']) for _, n in TOPIK) or any(s.get('orang') and ada(w, g['best']['t']) for s in lib for w in s['kata'] if len(w) > 3)
nombor = d.toordinal() * 2 + (ed == 'Malam')
out, used, keys, tajuk, ambil = [], {}, set(), [], []
def tambah(groups, lemah=False): # lemah: also stories without a known name or topic to show as the big word
    for g in groups:
        if len(out) == MAX: return
        if any(k.same_event(w, x) for w in g['w'] for x in ambil): continue
        r = g['best']; head, who = split(r['t']); subs = [f for tier in k.subjects(r, lib) for f in tier]
        person = next((s for s in subs if s.get('orang') and s['id'] in P and not used.get(s['id']) and any(ada(w, r['t']) for w in s['kata'] if len(w) > 3)), None)
        key = keyword(r['t'], person, lemah)
        if not key: continue
        place = next((s for s in lib if s['id'] in T and key.lower() in [w.lower() for w in s['kata']]), None) or next((s for s in subs if not s.get('orang') and s['id'] in T), None)
        sid = (person or place or {'id': 'umum'})['id']
        if not person and used.get(sid, 0) >= len(T[sid]): sid = next((q for q in ('umum', 'parlimen', 'bendera', 'putra') if used.get(q, 0) < len(T[q])), None)
        if sid is None or key.lower() in keys: continue
        n = used.get(sid, 0); used[sid] = n + 1; keys.add(key.lower()); ambil.extend(g['w']); tajuk.extend(x['t'] for x in g['r'])
        x = {'t': head, 'who': who, 'key': key, 'src': sorted(g['o'], key=lambda o: o != r['s']), 'n': len(g['o'])}
        if person:
            f, w, c, sisi, dy = P[sid][nombor % len(P[sid])]; h = Image.open(A + f + '.webp').height
            x.update(img=f + '.webp', orang=1, left={'L': -6, 'R': 1086 - w, 'C': (1080 - w) // 2}[sisi], dy=dy, w=w, h=h, chin=round(c * h))
        else: x.update(img=T[sid][(nombor + n) % len(T[sid])] + '.jpg')
        out.append(x)
kini, semalam = kumpulan(mula, tamat), kumpulan(mula - datetime.timedelta(hours=19), mula)
tambah([g for g in kini if utama(g)]); baru = len(out); tambah([g for g in semalam if utama(g)])
if len(out) < 5: tambah(kini, True)
if len(out) < 5: tambah(semalam, True)
if len(out) < MIN: sys.exit(f'Only {len(out)} unused stories for {NAMA}; no video')

biru = lambda im, size: ImageOps.colorize(ImageOps.autocontrast(ImageOps.fit(im, size, Image.LANCZOS), 1), '#000c12', '#d9f6ff', '#00a6d6', midpoint=135)
os.makedirs(V + 'a', exist_ok=True)
for x in out:
    im = Image.open(A + x['img'])
    if x.get('orang'): im.save(V + 'a/' + x['img'], lossless=True)
    else: biru(im.convert('L'), (1180, 1180)).save(V + 'a/' + x['img'], quality=90)
# first frame: the photo that has gone longest without being a cover; the bigger story wins a tie
akhir = {v['muka']: n for n, v in sorted(lalu.items())}
muka = min(out, key=lambda x: akhir.get(x['img'], ''))
if not muka.get('orang'):
    muka['muka'] = 'kulit-' + muka['img']; biru(Image.open(A + muka['img']).convert('L'), (1080, 1920)).save(V + 'a/' + muka['muka'], quality=92)
logo = ''.join(f'<path class="k{c}" d="{p}"/>' for c, p in re.findall(r'class="cls-(\d)" d="([^"]+)"', open(V + 'logo.svg').read()))
hb = f'{d.day} {BULAN[d.month - 1]}'
D = dict(hari=HARI[d.weekday()] + ' ' + ed.lower(), tarikh=f'{hb} {d.year}', hb=hb, berita=out, muka=muka, logo=logo)
open(V + 'data.js', 'w').write('var D=' + json.dumps(D, ensure_ascii=False).replace('</', '<\\/'))
ing[NAMA] = {'muka': muka['img'], 'tajuk': tajuk}
json.dump({n: ing[n] for n in sorted(ing)[-60:]}, open(V + 'ingatan-baru.json', 'w'), ensure_ascii=False)
print(NAMA, len(out), 'stories,', baru, 'from this period, cover', muka['img'])
for x in out: print(x['n'], x['key'], '|', x['t'], '|', x['who'], '|', x['img'], x['src'])
