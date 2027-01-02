#!/usr/bin/env python3
"""Collect Malaysian headlines, rebuild the site and add to the searchable archive.

    python3 alat/kumpul.py            -> index.html, foto/, cari/ and data/
    python3 alat/kumpul.py --gather   -> only remember current headlines (simpanan.json)
The topic list is read from the TOPICS environment variable (JSON list of word lists;
the last list is general politics). Without it, headlines are only remembered.
"""
import concurrent.futures as cf, hashlib, html, json, os, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serupa  # noqa: E402
import sumber  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("OUT_DIR", os.path.dirname(HERE))
STORE = os.environ.get("STORE", os.path.join(OUT, "simpanan.json"))
MYT = timezone(timedelta(hours=8))
UPDATED_MARK = "@@MASA@@"
DAYS = ["ISNIN", "SELASA", "RABU", "KHAMIS", "JUMAAT", "SABTU", "AHAD"]
ARROW = '<svg viewBox="0 0 59.5 76" aria-hidden="true"><path d="M0 0h41l18.5 38L41 76H0l18.5-38z"/></svg>'
UA = "Mozilla/5.0 (compatible; HeadlineCollector/1.0)"
MONTHS = ["Jan", "Feb", "Mac", "Apr", "Mei", "Jun", "Jul", "Ogo", "Sep", "Okt", "Nov", "Dis"]


def ampm(d):
    return f"{d.hour % 12 or 12}.{d:%M} {'AM' if d.hour < 12 else 'PM'}"


def get(url, limit=4_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read(limit), r.headers.get_content_type()


def clean(s):
    s = re.sub(r"<(script|style)\b.*?</\1>", " ", s or "", flags=re.S | re.I)
    s = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s)))
    s = re.sub(r"(?<=[a-z)\d][.?!])(?=[A-Z][a-z])", " ", s)  # feeds drop the space between paragraphs
    return re.sub(r"\s+", " ", s).strip()


def shorten(s, n=230):
    if len(s) <= n:
        return s
    cut = s[:n]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return cut[:end + 1] if end > 90 else cut.rsplit(" ", 1)[0].rstrip(",;:-") + "…"


def web(url):
    return url if urllib.parse.urlsplit(url or "").scheme in ("http", "https") else ""


def when(s):
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except (ValueError, TypeError):
        try:
            d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=MYT)


def parse_feed(data, name):
    out = []
    for it in ET.fromstring(data.strip()).iter():
        if it.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        f, image = {}, ""
        for c in it:
            tag = c.tag.rsplit("}", 1)[-1]
            if tag == "link":
                f.setdefault("link", (c.text or "").strip() or c.get("href", ""))
            elif tag in ("content", "thumbnail", "enclosure") and c.get("url"):
                if "video" not in c.get("type", "") and "audio" not in c.get("type", ""):
                    image = image or c.get("url")
            else:
                f.setdefault(tag, "".join(c.itertext()))
        body = f.get("description") or f.get("summary") or f.get("encoded") or ""
        m = re.search(r'<img[^>]+src=["\']([^"\']+)', html.unescape(body))
        image = image or (m.group(1) if m else "")
        title = clean(f.get("title"))
        url = web(f.get("link", ""))
        date = when(f.get("pubDate") or f.get("published") or f.get("updated") or f.get("date"))
        if title and url and date:
            out.append(dict(title=title, url=url, date=date, source=name,
                            desc=clean(body), image=web(image)))
    return out


def fix_clock(stories, now):
    """Some outlets label Malaysian time as UTC, which puts their news in the future."""
    if any(s["date"] > now + timedelta(minutes=30) for s in stories):
        for s in stories:
            s["date"] -= timedelta(hours=8)
    return stories


class Meta(HTMLParser):
    def __init__(self):
        super().__init__()
        self.m = {}

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            a = dict(attrs)
            k = a.get("property") or a.get("name")
            if k and a.get("content"):
                self.m.setdefault(k.lower(), a["content"])


def article_photo(url):
    p = Meta()
    p.feed(get(url, 1_500_000)[0].decode("utf-8", "replace"))
    return web(urllib.parse.urljoin(url, p.m.get("og:image", "")))


def matcher(words):
    # "=PAS" and short capitals such as "PAS" are case-sensitive: "pas" is also an ordinary Malay word.
    parts = [re.escape(w.lstrip("=")) if w[0] == "=" or len(w) <= 3 and w.isupper() else f"(?i:{re.escape(w)})" for w in words]
    return re.compile(r"\b(?:" + "|".join(parts) + r")\b")


words, same_event = serupa.Cap, serupa.sama


def merge(stories):
    """Join reports of the same event; keep the one with most detail."""
    groups = []
    for s in sorted(stories, key=lambda s: (not s["desc"], -s["date"].timestamp())):
        w = words(s["title"], s["desc"])
        for g in groups:
            if g["url"] == s["url"] or serupa.ahli(w, g["words"]):
                g["outlets"].add(outlet(s))
                g["words"].append(w)
                break
        else:
            groups.append({**s, "words": [w], "outlets": {outlet(s)}})
    return groups


def relevant(stories, cfg, now):
    """Stories that match a topic, each marked with the topics it hits."""
    tests = [matcher(w) for w in cfg["interests"]]
    pool = []
    for s in stories:
        if any(p in s["url"].lower() for p in cfg["skip_url_parts"]):
            continue
        s["hits"] = [i for i, t in enumerate(tests) if t.search(s["title"] + " . " + s["desc"][:400])]
        # A topic with a long word list is a broad one, such as politics: a passing mention of a minister is not enough.
        for i in [i for i in s["hits"] if len(cfg["interests"][i]) > 12]:
            if not (tests[i].search(s["title"]) or "/politik/" in s["url"]
                    or len({m.lower() for m in tests[i].findall(s["desc"][:400])}) > 1):
                s["hits"].remove(i)
        # Entertainment news that only brushes a topic, such as an actor whose own name contains a topic word.
        if re.search(r"\b(pelakon|penyanyi|pengacara|selebriti)\b", s["title"] + " " + s["desc"][:400], re.I) and not any(t.search(s["title"]) for t in tests):
            s["hits"] = []
        if s["hits"] and s["date"] <= now + timedelta(minutes=30):
            pool.append(s)
    return pool, tests


def choose(stories, cfg, now):
    pool, tests = relevant(stories, cfg, now)
    age = lambda s: (now - s["date"]).total_seconds() / 3600
    fresh = merge([s for s in pool if age(s) <= cfg["window_hours"]])
    if len(fresh) < cfg["min_stories"]:
        fresh = merge([s for s in pool if age(s) <= cfg["fallback_hours"]])
    for s in fresh:
        in_title = any(tests[i].search(s["title"]) for i in s["hits"])
        s["score"] = 2 * len(s["outlets"]) + len(s["hits"]) + 2 * in_title + 3 * bool(s["desc"]) - age(s) / 8 + cfg.get("weight", {}).get(s["source"], 0)
    # Take turns between interests so a busy topic cannot crowd out a quiet one. The first topics in the list
    # are the main ones and get two turns to every one of the others.
    ranked, picked = sorted(fresh, key=lambda s: -s["score"]), []
    while len(picked) < cfg["max_stories"]:
        before = len(picked)
        for i in [*range(len(tests)), *range(min(cfg["main_topics"], len(tests)))]:
            s = next((s for s in ranked if i in s["hits"] and s not in picked), None)
            if s and len(picked) < cfg["max_stories"]:
                picked.append(s)
        if len(picked) == before:
            break
    return sorted(picked, key=lambda s: -s["score"])


def outlet(s):
    """An outlet's feed, channel and videos count as one outlet."""
    return re.sub(r"\W*(telegram|youtube)\W*$", "", s["source"], flags=re.I).lower()


def photo(s):
    """The outlet's own photo for a main story: (file name, bytes), or None."""
    try:
        data, kind = get(s["image"] or article_photo(s["url"]), 5_000_001)
        if kind in ("image/jpeg", "image/png", "image/webp") and 15_000 < len(data) <= 5_000_000:
            return hashlib.sha256(data).hexdigest()[:16] + "." + kind.split("/")[1].replace("jpeg", "jpg"), data
    except Exception as e:
        print(f"  no photo: {s['url']} ({e})", file=sys.stderr)


def main_stories(picked, cfg, now):
    """The slider. Every slide_hours the best new story goes in front and the oldest slide leaves;
    a story that has been a slide does not come back.
    A story that several outlets report within a few hours goes in straight away. Kept in data/utama.json."""
    path, folder = os.path.join(OUT, "data", "utama.json"), os.path.join(OUT, "foto")
    saved = json.loads(read(path) or "{}")
    slides = [{**s, "date": datetime.fromisoformat(s["date"])} for s in saved.get("slaid", [])
              if os.path.exists(os.path.join(folder, s["foto"])) and s["source"] in cfg.get("onsite", [s["source"]])]
    tests = [matcher(w) for w in cfg["interests"]]  # a topic that was removed takes its slides along
    slides = relevant(slides, cfg, now)[0]
    once = []  # the same event told by two outlets takes one slide
    for s in slides:
        if not any(same_event(words(s["title"], s["desc"]), words(o["title"], o["desc"])) for o in once):
            once.append(s)
    slides = once
    past, last = saved.get("lepas", []), saved.get("masuk")
    # The page is built about every 30 minutes, so 10 minutes early counts as on time.
    due = not last or now - datetime.fromisoformat(last) >= timedelta(hours=cfg["slide_hours"], minutes=-10)
    big = [s for s in picked if len(s["outlets"]) >= cfg["breaking_outlets"] and now - s["date"] <= timedelta(hours=cfg["breaking_hours"])]
    room = max(cfg["slides"] - len(slides), int(due or bool(big)))
    if room:
        # Newer stories count for much more here than in the list below the slider.
        rank = lambda s: s["score"] - (now - s["date"]).total_seconds() / 3600 / 2
        fresh = []
        for s in sorted(picked if due or len(slides) < cfg["slides"] else big, key=lambda s: (s in big, rank(s)), reverse=True):
            if len(fresh) == room:
                break
            alike = any(len(a.kata & b.kata) >= 3 or same_event(a, b) for a in [words(s["title"], s["desc"])] for b in [words(o["title"], o["desc"]) for o in slides + fresh])
            if s["url"] in past or alike or any(s["url"] == o["url"] for o in slides):
                continue
            got = photo(s)
            if not got:
                continue
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, got[0]), "wb") as f:
                f.write(got[1])
            fresh.append({**{k: s[k] for k in ("title", "desc", "source", "url", "date")}, "foto": got[0]})
        if len(fresh) > 1:
            fresh.sort(key=lambda s: s["date"], reverse=True)
        if fresh:
            slides, last = (fresh + slides)[:cfg["slides"]], now.isoformat(timespec="minutes")
            past = ([s["url"] for s in fresh] + past)[:60]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    write(path, json.dumps(dict(masuk=last, slaid=[{**s, "date": s["date"].isoformat()} for s in slides], lepas=past),
                           ensure_ascii=False, indent=1) + "\n")
    return slides


def fill(cfg, now, main, root, updated, bar, home=False):
    page = read(os.path.join(HERE, "templat.html"))
    for k, v in dict(TITLE=html.escape(cfg["title"]), DATE=f"{now.day} {MONTHS[now.month - 1].upper()} {now.year}",
                     DAY=DAYS[now.weekday()], BUKA=read(os.path.join(HERE, "buka.html")) if home else "",
                     KELAS="grid" if home else "", IKLAN=advert(cfg) if home else "", BAR=bar, TAGAR=suggestions(root), ROOT=root, UPDATED=updated, MAIN=main).items():
        page = page.replace("{{" + k + "}}", v)
    return page


def story_id(url):
    return hashlib.sha256(url.encode()).hexdigest()[:10]


def tags(s, cfg):
    """Hashtags are the names of the topics a story matches."""
    return ["".join(w[0].upper() + w[1:] for w in re.findall(r"\w+", cfg["names"][i])) for i in s["hits"]]


def more_tags(r):
    """Hashtags for the people, parties and places in tagar.json that a saved story names."""
    text = r["t"] + " " + r["d"]
    return [n for n, words in json.loads(read(os.path.join(HERE, "tagar.json")) or "{}").items()
            if re.search(r"(?<!\w)(" + "|".join(map(re.escape, words)) + r")(?!\w)", text)]


def suggestions(root):
    """One strip of hashtags that lead to saved stories; the page shows a random few of them on each visit."""
    folder, count = os.path.join(OUT, "data"), {}
    names = sorted(n for n in os.listdir(folder) if re.fullmatch(r"\d{4}-\d\d\.json", n)) if os.path.isdir(folder) else []
    for n in names[-2:]:
        for r in json.loads(read(os.path.join(folder, n)) or "[]"):
            for g in r.get("g", []):
                count[g] = count.get(g, 0) + 1
    found = sorted((g for g in count ), key=str.lower)
    return "".join(f'<a href="{root}cari/?q=%23{html.escape(g)}">#{html.escape(g)}</a>' for g in found)


def opinion(cfg, now):
    """The newest article of our own opinion site, always labelled Pendapat. Nothing is shown when it is
    older than opinion_days or the site cannot be reached."""
    feed = cfg.get("opinion_feed")
    if not feed:
        return ""
    try:
        a = json.loads(get(feed)[0])[0]
        day, base = datetime.fromisoformat(a["tarikh"]).replace(tzinfo=MYT), feed.rsplit("/", 1)[0] + "/"
        if not timedelta(0) <= now - day < timedelta(days=cfg["opinion_days"]):
            return ""
        if not all(a[k].startswith(base) for k in ("pautan", "kecil")):
            raise ValueError("a link leads outside the opinion site")
        e = lambda k: html.escape(a[k], quote=True)
        print("Opinion:", a["tajuk"])
        return (f'<article class="pendapat"><a class="gambar" href="{e("pautan")}" tabindex="-1" aria-hidden="true"><img src="{e("kecil")}" alt="" width="560" height="294" loading="lazy" decoding="async"></a>'
                f'<span class="label">Pendapat</span><h2><a href="{e("pautan")}">{e("tajuk")}</a></h2><p>{html.escape(shorten(a["ringkasan"]))}</p>'
                f'<div class="meta"><small>{e("penulis")}, Azam Malaysia</small><button class="kongsi" type="button" data-u="{e("pautan")}" aria-label="Kongsi: {e("tajuk")}">KONGSI{ARROW}</button></div></article>')
    except Exception as x:
        print(f"FAIL opinion ({x}); the page goes out without it", file=sys.stderr)
        return ""


def render(cfg, stories, slides, now):
    e = lambda t: html.escape(t, quote=True)

    def stamp(s):
        d = s["date"].astimezone(MYT)
        day = "" if d.date() == now.date() else f"{d.day} {MONTHS[d.month - 1]}, "
        return f'{e(s["source"])} <time datetime="{d.isoformat()}">{day}{ampm(d)}</time>'

    groups = {g["id"]: {**f, **g} for f in library() for g in f.get("gambar", [])}

    def picture(s):
        f = groups.get(s.get("p"))
        # phones show a square: some pictures have their own square version
        small = f'<source media="(max-width:660px)" srcset="kecil/{s["p"]}-t.webp">' if f and f.get("telefon") else ""
        return (f'<a class="gambar{" orang" if f.get("orang") or f.get("kanan") else ""}" href="{e(s["url"])}" rel="noopener" tabindex="-1" aria-hidden="true">'
                f'<picture>{small}<img src="kecil/{s["p"]}.webp" alt="" width="560" height="294" loading="lazy" decoding="async"></picture></a>') if f else ""

    def item(s, tag="h2"):
        desc = f"<p>{e(shorten(s['desc']))}</p>" if s["desc"] else ""
        return (f'<{tag}><a href="{e(s["url"])}" rel="noopener">{e(s["title"])}</a></{tag}>{desc}<div class="meta"><small>{stamp(s)}</small>'
                f'<button class="kongsi" type="button" data-i="{story_id(s["url"])}" aria-label="Kongsi: {e(s["title"])}">KONGSI{ARROW}</button></div>')

    hero = ""
    if slides:
        frames = "".join(
            f'<div class="slaid" role="group" aria-label="{n} daripada {len(slides)}"><figure><img {"data-" if n > 1 else ""}src="foto/{s["foto"]}" alt="{e(s["title"])}">'
            f'<figcaption>Foto: {e(s["source"])}</figcaption></figure><div class="isi">{item(s)}</div></div>' for n, s in enumerate(slides, 1))
        hero = (f'<section class="lead" aria-label="Berita utama"><div class="slaidan">{frames}</div>'
                + (read(os.path.join(HERE, "slaid.html")).replace("{{ARROW}}", ARROW) if len(slides) > 1 else "") + "</section>")
    feed = [f"<article>{picture(s)}{item(s)}</article>" for s in stories]
    piece = opinion(cfg, now)
    if piece:
        feed.insert(3, piece)
    if cfg.get("script_url"):  # the sign-up form shows only once there is somewhere to store the answers
        feed.insert(5, read(os.path.join(HERE, "langganan.html")).replace("{{URL}}", e(cfg["script_url"])))
    bar = read(os.path.join(HERE, "carian.html"))
    return fill(cfg, now, f'{hero}<div class="feed">{"".join(feed)}</div>', "", UPDATED_MARK, bar, True)


def newest_ad(folder):
    """(file name, bytes) of the picture added or changed last in a public Drive folder, or None if it is empty."""
    page = get(f"https://drive.google.com/drive/folders/{folder}")[0].decode("utf-8", "replace")
    found = re.search(r"window\['_DRIVE_ivd'\] = '(.*?)';", page, re.S)
    if not found:
        raise ValueError("the Drive folder could not be read")
    text = re.sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m[1], 16)), found[1])
    rows = json.loads(re.sub(r"\\(['\\/])", r"\1", text))[0] or []
    pictures = [r for r in rows if folder in (r[1] or []) and r[3] in ("image/png", "image/jpeg", "image/webp", "image/gif")]
    if not pictures:
        return None
    best = max(pictures, key=lambda r: max(r[9] or 0, r[10] or 0))
    data, kind = get(f"https://drive.usercontent.google.com/download?id={best[0]}&export=download", 5_000_001)
    if kind != best[3] or len(data) > 5_000_000:
        raise ValueError(f"{best[2]} is not a picture under 5 MB")
    return hashlib.sha256(data).hexdigest()[:16] + "." + kind.split("/")[1].replace("jpeg", "jpg"), data


def advert(cfg):
    """HTML of the advert popup. If Drive cannot be reached, the previous advert stays."""
    folder = os.path.join(OUT, "iklan")
    old = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
    try:
        ad = newest_ad(cfg["ad_folder"])
    except Exception as e:
        print(f"FAIL advert ({e}); keeping the previous one", file=sys.stderr)
        name = old[0] if old else None
    else:
        name = ad and ad[0]
        if ad and name not in old:
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, name), "wb") as f:
                f.write(ad[1])
        for f in old:
            if f != name:
                os.remove(os.path.join(folder, f))
        print("Advert:", name)
    return read(os.path.join(HERE, "iklan.html")).replace("{{FAIL}}", name) if name else ""


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# Stories about arrests, courts or deaths never get a person's face, only a place or object.
SENSITIVE = re.compile(r"\b(waran|di?tangkap|tangkap(an)?|tahan(an)?|ditahan|reman|didakwa|dakwaan|pendakwaan|mahkamah|rasuah|SPRM|"
                       r"siasat(an)?|disiasat|saman|disaman|hukuman|penjara|dipenjara|tuduhan|dituduh|bersalah|jenayah|polis|bunuh|dibunuh|"
                       r"maut|mati|meninggal|kematian|rogol|cabul|seksual|tunggakan|skandal|penipuan|fitnah|hasutan|bicara|perbicaraan)\b", re.I)


def library():
    return json.loads(read(os.path.join(HERE, "foto.json")) or "[]")


def photo_info(name, groups):
    """The library entry of one photo: its own credit plus the description of its group, or None."""
    return next(({**f, **g} for f in groups for g in f.get("gambar", []) if g["id"] == name), None)


def speaker(title, library):
    """The group of the one who is quoted, for headlines that end with "- Name"."""
    m = re.search(r"\s[-–—]\s*([^-–—]{2,45})$", title)
    name = re.sub(r"^((Datuk|Dato'?|Seri|Sri|Tan|Dr|Ir|Ustaz|Haji|YB)\.? )+", "", m[1].strip(" .'’\"”")).lower() if m else ""
    return next((f for f in library if (f.get("orang") or f.get("badan")) and name and name in [w.lower() for w in f["kata"] + f.get("gelaran", [])]), None)


def subjects(r, library):
    """The library groups that fit a story, in tiers, best first: the one quoted, people named in the
    headline, parties and bodies in the headline, other things in it, then what the description names.
    Longer names win over shorter ones inside them."""
    def found(text):
        hits, words = [], sorted(((w, f) for f in library for w in f["kata"]), key=lambda x: -len(x[0]))
        for w, f in words:
            for m in re.finditer(r"(?<!\w)" + re.escape(w) + r"(?!\w)", text, 0 if w.isupper() or f.get("badan") else re.I):  # Amanah the party, not amanah the word
                hits.append((m.start(), f))
                text = text[:m.start()] + "\0" * len(m[0]) + text[m.end():]
        return [f for _, f in sorted(hits, key=lambda x: x[0]) if f["id"]]
    def sure(f):  # a first name alone may be someone else: the full name (or a place or party that tells) must be in the story too
        return not f.get("penuh") or re.search(r"(?<!\w)(" + "|".join(map(re.escape, f["penuh"] + f.get("isyarat", []))) + r")(?!\w)", r["t"] + " " + r["d"], re.I) or \
            any(n.replace(" ", "") in r.get("g", []) for n in f["penuh"])
    title, desc = [f for f in found(r["t"]) if sure(f)], found(r["d"])
    # "PM" in a headline is Anwar Ibrahim only when the story names him and it is not "bekas PM" or "PM Thailand"
    if "Anwar Ibrahim" in r["d"] and re.search(r"(?<!bekas )(?<!Bekas )\bPM\b(?! [A-Z])", r["t"]):
        title += [f for f in library if f["id"] == "anwar"]
    said = speaker(r["t"], library)
    if said and said.get("orang") and not (sure(said) or r["t"].lower().endswith(tuple(w.lower() for w in said.get("gelaran", [])))):
        said = None
    calm = not SENSITIVE.search(r["t"] + " " + r["d"])
    body = lambda fs: [f for f in fs if f.get("badan") and (calm or not f.get("muka"))]  # muka: its picture is a face
    thing = lambda fs, wide: [f for f in fs if not f.get("orang") and not f.get("badan") and (f["id"] in WIDE) == wide]
    tiers = [[said] if said else [], [f for f in title if f.get("orang") and calm], body(title), thing(title, False), body(desc)[:1], thing(desc, False)[:1], thing(title, True), thing(desc, True)]
    return [list({f["id"]: f for f in t}.values()) for t in tiers if t]


WIDE = ("putra", "bendera", "umum")  # fit almost any story, so anything more exact goes first


def assign(rows, groups, apart=True):
    """Give every story on the page (r["p"]) a photo of its own subject. A story keeps the one it has while
    that fits. Among the photos of a subject the least used goes first; a subject with few photos may
    repeat, because a photo that fits matters more than one that is new. With apart, stories seen together
    on the page give up a photo that another one already has."""
    general = [f for f in groups if f["id"] in ("umum", "merdeka", "putra", "parlimen", "bendera")]
    used = {}
    for r in rows:
        best = next((ids for t in subjects(r, groups) if (ids := [g["id"] for f in t for g in f.get("gambar", [])])), None)
        r["_"] = best or [g["id"] for f in general for g in f["gambar"]]
        if r.get("p") in r["_"] and not (apart and r["p"] in used):
            used[r["p"]] = used.get(r["p"], 0) + 1
        else:
            r["p"] = None
    for r in rows:
        if not r["p"] and r["_"]:
            r["p"] = min(r["_"], key=lambda n: used.get(n, 0))
            used[r["p"]] = used.get(r["p"], 0) + 1
        del r["_"]


def story_page(r):
    e = lambda t: html.escape(t, quote=True)
    d = datetime.fromisoformat(r["w"])
    page = read(os.path.join(HERE, "berita.html"))
    f = photo_info(r.get("p"), library())
    image, alt = (f"pratonton/{f['id']}.jpg", f"{f['alt']}") if f else ("pratonton.jpg?v=2", "Logo Insepsi")
    credit = (f'<p class="kredit">Kredit foto pautan: <a href="{e(f["pautan"])}" rel="noopener">{e(f["kredit"])}</a>, '
              f'{e(f["lesen"])}, diubah suai.</p>') if f and f.get("pautan") else '<p class="kredit">Grafik: Insepsi</p>' if f else ""
    for k, v in dict(IMEJ=image, ALT=e(alt), KREDIT=credit, I=r["i"], T=e(r["t"]), RINGKAS=e(shorten(r["d"], 120) or f"Berita daripada {r['s']}."), D=f"<p>{e(r['d'])}</p>" if r["d"] else "",
                     S=e(r["s"]), W=f"{d.day} {MONTHS[d.month - 1]} {d.year}, {ampm(d)}", U=e(r["u"])).items():
        page = page.replace("{{" + k + "}}", v)
    write(os.path.join(OUT, "b", r["i"], "index.html"), page)


def archive(stories, cfg):
    """Add stories to data/<year>-<month>.json, newest first, each with its own page for sharing.
    Nothing already saved is dropped."""
    folder, added = os.path.join(OUT, "data"), 0
    months = {}
    for s in stories:
        months.setdefault(f"{s['date'].astimezone(MYT):%Y-%m}", []).append(s)
    for month, group in months.items():
        path = os.path.join(folder, month + ".json")
        before = read(path)
        rows = {r["u"]: r for r in json.loads(before or "[]")}
        added -= len(rows)
        for s in group:
            r = rows.setdefault(s["url"], dict(t=s["title"], d=shorten(s["desc"]), s=s["source"], u=s["url"],
                                               w=s["date"].astimezone(MYT).isoformat(timespec="minutes")))
            r.setdefault("g", tags(s, cfg))
            if s.get("p"):
                r["p"] = s["p"]
        added += len(rows)
        for r in rows.values():
            r.setdefault("i", story_id(r["u"]))
            r.setdefault("g", [])
            r["g"] += [g for g in more_tags(r) if g not in r["g"]]
        assign(list(rows.values()), library(), apart=False)
        for r in rows.values():
            page = read(os.path.join(OUT, "b", r["i"], "index.html"))
            if not page or f"pratonton/{r['p']}.jpg" not in page:
                story_page(r)
        lines = [json.dumps(r, ensure_ascii=False) for r in sorted(rows.values(), key=lambda r: r["w"], reverse=True)]
        text = "[\n" + ",\n".join(lines) + "\n]\n"
        if text != before:
            write(path, text)
    names = sorted((n[:-5] for n in os.listdir(folder) if re.fullmatch(r"\d{4}-\d\d\.json", n)), reverse=True)
    write(os.path.join(folder, "senarai.json"), json.dumps(names) + "\n")
    return added


def saved_photos():
    """{story address: photo} for everything in the archive."""
    folder = os.path.join(OUT, "data")
    names = [n for n in os.listdir(folder) if re.fullmatch(r"\d{4}-\d\d\.json", n)] if os.path.isdir(folder) else []
    return {r["u"]: r["p"] for n in sorted(names)[-2:] for r in json.loads(read(os.path.join(folder, n)) or "[]") if r.get("p")}


def give_photos(picked, pool, cfg):
    groups, old = library(), saved_photos()
    rows = {s["url"]: dict(t=s["title"], d=shorten(s["desc"]), g=tags(s, cfg), p=old.get(s["url"])) for s in picked + pool}
    shown = [rows[s["url"]] for s in picked]
    assign(shown, groups)
    assign([r for u, r in rows.items() if u not in {s["url"] for s in picked}], groups, apart=False)
    for s in picked + pool:
        s["p"] = rows[s["url"]]["p"]


def credits():
    e = lambda t: html.escape(t, quote=True)
    rows = "".join((f'<li>{e(f["alt"])}: <a href="{e(g["pautan"])}" rel="noopener">{e(g["kredit"])}</a>, {e(g["lesen"])}</li>' if g.get("pautan") else f'<li>{e(f["alt"])}: grafik {e(g["kredit"])}</li>')
                   for f in library() for g in f.get("gambar", []))
    return f'<div class="cari"><h1>Kredit foto</h1><p>Foto kecil di laman ini diubah suai daripada karya berikut di Wikimedia Commons.</p><ul>{rows}</ul></div>'


def main():
    cfg = json.loads(read(os.path.join(HERE, "tetapan.json")))
    cfg["interests"] = json.loads(os.environ.get("TOPICS") or "[]")
    if cfg["interests"]:
        cfg["names"], cfg["interests"] = sumber.topic_list(cfg, get, cfg["interests"])
    now = datetime.now(MYT)
    kept = {s["url"]: {**s, "date": datetime.fromisoformat(s["date"])} for s in json.loads(read(STORE) or "[]")}
    sources, seen_path = sumber.source_list(cfg, get), os.path.join(OUT, "data", "sumber.json")
    known = {r["url"]: r.get("suapan", "") for r in json.loads(read(seen_path) or "[]")}
    titles = sumber.known_titles(os.path.join(OUT, "data", "liputan"))
    clock, status, seen = now.isoformat(timespec="minutes"), [], [] if os.path.isdir(os.path.join(OUT, "data", "liputan")) else list(kept.values())

    def load(src):
        row = dict(nama=src["name"], url=src["url"], jenis=sumber.kind(src["url"]), masa=clock)
        try:
            got, feed = sumber.read_source(src, get, parse_feed, clean, known.get(src["url"], ""), titles)
            print(f"{len(got):4} {src['name']}")
            return src, fix_clock(got, now), {**row, "ok": True, "bil": len(got), "suapan": feed}
        except Exception as e:
            print(f"FAIL {src['name']}  {src['url']}  ({e})", file=sys.stderr)
            return src, [], {**row, "ok": False, "ralat": sumber.reason(e), "suapan": known.get(src["url"], "")}

    with cf.ThreadPoolExecutor(6) as ex:
        for src, got, row in ex.map(load, sources):
            status.append(row)
            got = [s for s in got if not re.search(r" Archives?$", s["title"])]  # lists of old stories, not stories
            seen += got
            if src["use"] == "laman" and row["suapan"] != sumber.GOOGLE:
                kept.update((s["url"], s) for s in got if not s.get("offsite") and kept.get(s["url"], s)["source"] == s["source"])
    sumber.record(seen, os.path.join(OUT, "data", "liputan"), now, MYT)
    write(seen_path, "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in status) + "\n]\n")
    onsite = {s["name"] for s in sources if s["use"] == "laman"}
    cfg["onsite"] = onsite
    cfg["weight"] = {s["name"]: {"Tinggi": 1.5, "Rendah": -1.5}.get(s["rank"], 0) for s in sources}
    if not any(r["ok"] for r in status if r["nama"] in onsite):
        sys.exit("No outlet could be reached; the site was left as it is.")
    kept = {u: s for u, s in kept.items() if s["source"] in onsite}
    stories = [s for s in kept.values() if now - s["date"] < timedelta(days=cfg["keep_days"])]
    write(STORE, json.dumps([{**s, "date": s["date"].isoformat()} for s in stories], ensure_ascii=False))
    print(f"{len(stories)} headlines remembered")
    if "--gather" in sys.argv or not cfg["interests"]:
        return

    pool, _ = relevant(stories, cfg, now)
    picked = choose(stories, cfg, now)
    slides = main_stories(picked, cfg, now)
    # The list leaves out what the slider shows, also when another outlet tells it. Slides show the
    # outlet's own photo, so they take nothing from the photo library.
    rest = [s for s in picked if not any(s["url"] == o["url"] or same_event(words(s["title"], s["desc"]), words(o["title"], o["desc"])) for o in slides)]
    give_photos(rest, pool + picked, cfg)
    print(f"{archive(pool, cfg)} added to the archive")
    if not picked:
        sys.exit("No matching stories; the page was left as it is.")
    page = render(cfg, rest, slides, now)
    url = cfg.get("script_url")  # visits are counted only once there is somewhere to store them
    write(os.path.join(OUT, "jejak.js"), read(os.path.join(HERE, "jejak.js")).replace("{{URL}}", url) if url else "")
    index = os.path.join(OUT, "index.html")
    if re.sub(r'(id="masa"[^>]*>)[^<]*', r"\1" + UPDATED_MARK, read(index)) == page:
        print("Nothing new on the page")
        return
    folder = os.path.join(OUT, "foto")
    for old in set(os.listdir(folder) if os.path.isdir(folder) else []) - {s["foto"] for s in slides}:
        os.remove(os.path.join(folder, old))
    clock = ampm(now)
    write(index, page.replace(UPDATED_MARK, clock))
    write(os.path.join(OUT, "cari", "index.html"),
          fill(cfg, now, read(os.path.join(HERE, "cari.html")), "../", clock,
               read(os.path.join(HERE, "cari_bar.html"))))
    write(os.path.join(OUT, "kredit", "index.html"), fill(cfg, now, credits(), "../", clock, ""))
    print(f"{len(slides)} + {len(rest)} stories on the page")


if __name__ == "__main__":
    main()
