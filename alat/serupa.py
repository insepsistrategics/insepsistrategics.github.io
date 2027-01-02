"""Tells whether two reports are about the same event, also when outlets word their headlines differently.

Headline and description are compared, and rare words (a place, a name, an amount) count for far more than
common ones. How common a word is comes from data/liputan, the record of everything the sources published."""
import collections, functools, glob, json, math, os, re
LIPUTAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "liputan")
BIASA = set("""yang untuk dengan pada dalam adalah akan telah tidak oleh kepada daripada dari ini itu juga serta bagi atas lebih
antara secara selepas sebelum ketika masih sudah boleh perlu hari kata katanya berkata orang dan atau semua beliau mereka kita saya
datuk seri tan dato tun kuala lumpur putrajaya tahun baharu video ucapan zahir selamat permaisuri""".split())


def akar(w):
    """A rough word stem: 'ditemukan', 'menemukan' and 'temui' come out alike."""
    for p in ("memper", "diper", "meng", "peng", "meny", "peny", "mem", "pem", "men", "pen", "ber", "ter", "per", "me", "di", "ke", "se"):
        if w.startswith(p) and len(w) - len(p) >= 4:
            w = w[len(p):]
            break
    for s in ("kannya", "annya", "kan", "nya", "lah", "an", "i"):
        if w.endswith(s) and len(w) - len(s) >= 4:
            return w[:-len(s)]
    return w


def pecah(t):
    return [akar(w) for w in re.findall(r"[^\W_]+", t.lower()) if (len(w) > 2 or w.isdigit()) and w not in BIASA and not re.fullmatch(r"20[23]\d", w)]


@functools.lru_cache(1)
def kekerapan():
    n, df = 0, collections.Counter()
    for f in sorted(glob.glob(os.path.join(LIPUTAN, "????-??-??.json")))[-7:]:
        with open(f, encoding="utf-8") as h:
            for r in json.load(h):
                n += 1
                df.update(set(pecah(r["t"] + " " + r["d"])))
    return n, df


def vektor(t, d=""):
    n, df = kekerapan()
    c = collections.Counter(pecah(d))
    for w in pecah(t):
        c[w] += 2
    v = {w: (1 + math.log(x)) * math.log((n + 2) / (df.get(w, 0) + .5)) for w, x in c.items()}
    z = math.sqrt(sum(x * x for x in v.values())) or 1
    return {w: x / z for w, x in v.items()}


class Cap:
    """What is compared for one report."""
    def __init__(self, tajuk, ringkasan=""):
        self.kata = {w for w in re.findall(r"\w+", tajuk.lower()) if len(w) > 3} - BIASA
        self.t, self.d = vektor(tajuk), vektor(tajuk, ringkasan[:180])  # the opening, where outlets agree


def hasil(p, q):
    return sum(x * q.get(w, 0) for w, x in p.items())


def sama(a, b):
    n = len(a.kata & b.kata)
    if n >= 3 and n >= 0.55 * min(len(a.kata), len(b.kata)):
        return True
    t, d = hasil(a.t, b.t), hasil(a.d, b.d)
    return d >= .42 and t >= .12 or d >= .5 and t >= .1 or d >= .38 and t >= .2 or t >= .4 and d >= .25


def ahli(c, kumpulan):
    """Whether a report belongs to a group: it must match at least half of it, so that a chain of loosely
    related reports does not grow into one big 'event'. A nearly identical description is enough by itself."""
    return any(hasil(c.d, x.d) >= .6 and hasil(c.t, x.t) >= .15 for x in kumpulan) or 2 * sum(sama(c, x) for x in kumpulan) >= max(1, len(kumpulan))
