"""Shares 20 stories a day in the Telegram channel, one link at a time, between 7.30 am and 10.30 pm.

python3 alat/telegram_berita.py pilih <list.json>   chooses what is due now and notes it in data/telegram.json; exit 1 if nothing is due
python3 alat/telegram_berita.py hantar <list.json>  posts it
The note is published before posting, so a story can never be posted twice."""
import datetime, html, json, os, re, sys, urllib.request
A = os.path.dirname(os.path.abspath(__file__)) + '/'; R = A + '../'; NOTA = R + 'data/telegram.json'
SEHARI, MULA, TAMAT, SEKALI = 20, 7 * 60 + 30, 22 * 60 + 30, 2
TOPIK = [('HamzahZainudin', 'Hamzah'), ('WawasanNegara', 'Wawasan Negara'), ('Islam', 'Islam'), ('Melayu', 'Melayu')]


def sasaran(minit):  # how many should be out by now
    return 0 if minit < MULA or minit >= 24 * 60 - 15 else min(SEHARI, int((minit - MULA) * SEHARI / (TAMAT - MULA)) + 1)


def hidup(i):
    try: return urllib.request.urlopen(f'https://insepsi.my/b/{i}/', timeout=15).status == 200
    except OSError: return False


def pilih(kini, semak=hidup):
    import kumpul as k
    nota = json.load(open(NOTA)) if os.path.exists(NOTA) else {}
    hari = kini.strftime('%Y-%m-%d'); perlu = sasaran(kini.hour * 60 + kini.minute)
    # the very first day starts from now instead of catching up on the whole day
    h = nota.setdefault(hari, {'langkau': max(0, perlu - SEKALI) if not nota else 0, 'id': []})
    n = min(SEKALI, perlu - h['langkau'] - len(h['id']))
    if n <= 0: return [], nota
    W = lambda t: t.strftime('%Y-%m-%dT%H:%M'); rows = {}
    for m in sorted({W(kini - datetime.timedelta(days=x))[:7] for x in (0, 4)}):
        if os.path.exists(R + f'data/{m}.json'): rows.update((r['i'], r) for r in json.load(open(R + f'data/{m}.json')))
    # today and yesterday: after that, a new development may be shared again
    sudah = [k.words(rows[i]['t'], rows[i]['d']) for d in sorted(nota)[-2:] for i in nota[d]['id'] if i in rows]; ids = {i for d in nota.values() for i in d['id']}
    lib = k.library(); tags = json.load(open(A + 'tagar.json'))
    kata = [w for v in tags.values() for w in v] + [x for _, x in TOPIK] + [w for s in lib if s.get('orang') for w in s['kata'] if len(w) > 3]
    groups = []
    for r in sorted(rows.values(), key=lambda r: r['w']):
        if not W(kini - datetime.timedelta(hours=14)) <= r['w'][:16] <= W(kini): continue
        w = k.words(r['t'], r['d']); g = next((g for g in groups if k.serupa.ahli(w, g['w'])), None)
        if g: g['w'].append(w); g['r'].append(r)
        else: groups.append({'w': [w], 'r': [r]})
    for g in groups:
        g['best'] = min(g['r'], key=lambda r: (len(r['t']), r['w'])); t = g['best']['t']; umur = (kini.replace(tzinfo=None) - datetime.datetime.fromisoformat(g['r'][-1]['w'][:16])).total_seconds() / 3600
        g['skor'] = (3 * len({r['s'] for r in g['r']}) + len(g['r']) + 5 * any(x in r.get('g', []) and n_ in r['t'] for r in g['r'] for x, n_ in TOPIK)
                     + 8 * any(re.search(r'(?<!\w)' + re.escape(w) + r'(?!\w)', t) for w in kata) - umur / 2)
    out = []
    for g in sorted(groups, key=lambda g: -g['skor']):
        if len(out) == n: break
        if any(r['i'] in ids for r in g['r']) or any(k.same_event(w, x) for w in g['w'] for x in sudah): continue
        if not semak(g['best']['i']): continue  # its page is not online yet; a later turn takes it
        out.append({x: g['best'][x] for x in ('i', 't', 's')}); sudah += g['w']
    h['id'] += [x['i'] for x in out]
    return out, {d: nota[d] for d in sorted(nota)[-5:]}


if __name__ == '__main__':
    sys.path.insert(0, A); mod, fail = sys.argv[1:3]
    if mod == 'pilih':
        out, nota = pilih(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))))
        if not out: sys.exit(1)
        json.dump(nota, open(NOTA, 'w'), indent=1); json.dump(out, open(fail, 'w'), ensure_ascii=False)
    else:
        import tg
        e = lambda t: html.escape(t, quote=False)
        for x in json.load(open(fail)):
            u = f"https://insepsi.my/b/{x['i']}/"
            tg.hantar('sendMessage', dict(text=f"<b>{e(x['t'])}</b>\n{e(x['s'])}\n\n{u}", parse_mode='HTML', disable_notification='true', link_preview_options=json.dumps({'url': u, 'prefer_large_media': True})))
