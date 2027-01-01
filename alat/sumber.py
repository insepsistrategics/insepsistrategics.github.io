"""Where the news comes from: the owner's source list, how each kind of source is read, and the daily
record of everything seen (data/liputan), which the owner's dashboard uses for its analysis."""
import hashlib
import html
import json
import os
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

SOCIAL = r"//([\w-]+\.)*(t\.me|telegram\.me|bit\.ly|tiktok\.com|instagram\.com|facebook\.com|fb\.watch|youtube\.com|youtu\.be|x\.com|twitter\.com)/"
GUESSES = ("feed/", "rss", "rss.xml", "feed.xml", "feeds/rss/headlines", "index.xml")
KEEP_DAYS = 100
GOOGLE = "https://news.google.com/rss/search"


def kind(url):
    host = (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
    return "telegram" if host in ("t.me", "telegram.me") else "youtube" if host in ("youtube.com", "m.youtube.com") else "berita"


def source_list(cfg, get):
    """The list the owner keeps in the dashboard. The one in tetapan.json is used when it cannot be read."""
    try:
        rows = json.loads(get(cfg["script_url"] + "?senarai=sumber")[0])["sumber"]
        good = [dict(name=str(r["nama"])[:60], url=r["url"], use=r["guna"], rank=r["utama"]) for r in rows[:60]
                if urllib.parse.urlsplit(r["url"]).scheme == "https" and str(r["nama"]).strip()]
        if any(r["use"] == "laman" for r in good):
            return good
        print("The source list has nothing for the site; using the built-in one", file=sys.stderr)
    except Exception as e:
        print(f"The source list could not be read; using the built-in one ({type(e).__name__})", file=sys.stderr)
    return [dict(name=f["name"], url=f["url"], use="laman", rank="Biasa") for f in cfg["feeds"]]


def topic_list(cfg, get, built_in):
    """The topics the owner keeps in the dashboard: names and word lists. They are only given out with a code
    made from the TOPICS secret; its lists are used when the dashboard's cannot be read."""
    code = hashlib.sha256(("topik:" + json.dumps(built_in, ensure_ascii=False)).encode()).hexdigest()
    print("Topic code check", hashlib.sha256(code.encode()).hexdigest()[:10])
    try:
        rows = json.loads(get(cfg["script_url"] + "?senarai=topik&kod=" + code)[0])["topik"]
        good = [(str(r["nama"])[:60], [w for w in map(str, r["kata"]) if w.strip("= ")][:80]) for r in rows[:30] if r["guna"] == "laman"]
        good = [g for g in good if g[0] and g[1]]
        if good:
            print(f"{len(good)} topics from the dashboard")
            return [g[0] for g in good], [g[1] for g in good]
    except Exception as e:
        print(f"The topic list could not be read; using the built-in one ({type(e).__name__})", file=sys.stderr)
    return [w[0].lstrip("=") for w in built_in], built_in


def number(t):
    m = re.fullmatch(r"([\d.]+)([KM]?)", t.strip())
    return int(float(m[1]) * {"": 1, "K": 1e3, "M": 1e6}[m[2]]) if m else 0


def headline(url, get, clean):
    """The article's own headline, for channels that post a paragraph and a link."""
    try:
        page = get(url)[0].decode("utf-8", "replace")
    except (OSError, ValueError):
        return ""
    tag = next((t for t in re.findall(r"<meta\b[^>]*>", page, re.I) if re.search(r'property=["\']og:title["\']', t)), "")
    m = re.search(r'content="([^"]+)"', tag) or re.search(r"content='([^']+)'", tag)
    t = re.sub(r"\s+[|–-]\s+[^|–-]{2,30}$", "", clean(m[1])) if m else ""
    return t if len(t) > 14 else ""


def from_address(url, text):
    """A headline from the words in the article's address, with capitals as the post writes them."""
    words = [w for w in urllib.parse.urlsplit(url).path.rstrip("/").split("/")[-1].split("-") if w]
    if words and re.fullmatch(r"\d{4,}", words[-1]):
        words.pop()
    if len(words) < 4:
        return ""
    seen = {}
    for m in re.finditer(r"(?<![.!?] )(?<!^)\b\w+", text):
        seen.setdefault(m[0].lower(), m[0])
    t = " ".join(seen.get(w, w.upper() if w in ("pm", "umno", "pkr", "dap", "pas", "sprm") else w) for w in words)
    return t[0].upper() + t[1:]


def telegram(src, get, clean, titles):
    name = urllib.parse.urlsplit(src["url"]).path.strip("/").removeprefix("s/").split("/")[0]
    page, out, asked = get(f"https://t.me/s/{name}")[0].decode("utf-8", "replace"), [], 0
    for m in page.split("tgme_widget_message_wrap")[1:]:
        post = re.search(r'data-post="([\w/]+)"', m)
        text = re.search(r'tgme_widget_message_text js-message_text"[^>]*>(.*?)</div>', m, re.S)
        date = re.search(r'<time datetime="([^"]+)" class="time"', m)
        if not (post and text and date):
            continue
        links = [re.sub(r"\?.*utm_.*", "", html.unescape(u)) for u in re.findall(r'<a href="(https?://[^"]+)"', text[1])]
        full = next((u for u in links if len(urllib.parse.urlsplit(u).path) > 11 and not re.search(SOCIAL, u)), "")
        lines = [clean(x) for x in re.split(r"<br\s*/?>", text[1])]
        lines = [x for x in lines if x and not re.match(r"(https?://|berita penuh|baca (lanjut|selanjutnya)|read more|full story)", x, re.I)]
        if not lines:
            continue
        title = lines[0] if len(lines[0]) <= 140 else lines[0][:139].rsplit(" ", 1)[0] + "…"
        url, body = full or "https://t.me/" + post[1], " ".join(lines[1:]) or (lines[0] if title != lines[0] else "")
        if full and len(lines[0]) > 110:  # a paragraph, not a headline
            if url not in titles and asked < 12:
                asked, titles[url] = asked + 1, headline(url, get, clean) or from_address(url, " ".join(lines))
            if titles.get(url):
                title, body = titles[url], " ".join(lines)
        photo = re.search(r"tgme_widget_message_photo_wrap[^>]*background-image:url\('([^']+)'", m)
        views = re.search(r'message_views">([^<]+)<', m)
        out.append(dict(title=title, desc=body, url=url, article=bool(full),
                        date=datetime.fromisoformat(date[1]), source=src["name"], image=photo[1] if photo else "",
                        views=number(views[1]) if views else 0))
    if not out:
        raise ValueError("saluran Telegram tidak dijumpai, peribadi atau tiada siaran awam")
    if any(s["article"] for s in out):  # then its other posts are promotions and are not for the site
        for s in out:
            s["offsite"] = not s["article"]
    return out, ""


def youtube(src, get, clean, known):
    feed = known if "channel_id=" in known else ""
    if not feed:
        found = re.search(r"/channel/(UC[\w-]{22})", src["url"]) or \
            re.search(r'"externalId":"(UC[\w-]{22})"', get(src["url"])[0].decode("utf-8", "replace"))
        if not found:
            raise ValueError("saluran tidak dijumpai")
        feed = "https://www.youtube.com/feeds/videos.xml?channel_id=" + found[1]
    n, out = {"a": "http://www.w3.org/2005/Atom", "m": "http://search.yahoo.com/mrss/"}, []
    for v in ET.fromstring(get(feed)[0]).findall("a:entry", n):
        seen = v.find(".//m:statistics", n)
        thumb = v.find(".//m:thumbnail", n)
        out.append(dict(title=clean(v.findtext("a:title", "", n)), desc=clean(v.findtext(".//m:description", "", n))[:600],
                        url=v.find("a:link", n).get("href"), date=datetime.fromisoformat(v.findtext("a:published", "", n)),
                        source=src["name"], image=thumb.get("url") if thumb is not None else "",
                        views=int(seen.get("views", 0)) if seen is not None else 0))
    return out, feed


def website(src, get, parse, known):
    """The address may be a feed or an ordinary page; then the feed is looked for."""
    def attempt(url):
        try:
            return parse(get(url)[0], src["name"])
        except ET.ParseError:
            return []

    if known and known != GOOGLE:
        try:
            got = attempt(known)
            if got:
                return got, known
        except OSError:
            pass
    try:
        data = get(src["url"])[0]
    except OSError:  # the site refuses us; its feed or Google News may still work
        data = b""
    try:
        got = parse(data, src["name"])
        if got:
            return got, src["url"]
    except ET.ParseError:
        pass
    links = []
    for tag in re.findall(r"<link\b[^>]*>", data.decode("utf-8", "replace"), re.I):
        href = re.search(r'href=["\']([^"\']+)', tag)
        if href and re.search(r"application/(rss|atom)\+xml", tag, re.I) and "comment" not in tag.lower():
            links.append(urllib.parse.urljoin(src["url"], html.unescape(href[1])))
    root = "{0.scheme}://{0.netloc}/".format(urllib.parse.urlsplit(src["url"]))
    for url in list(dict.fromkeys(links + [root + g for g in GUESSES]))[:9]:
        try:
            got = attempt(url)
        except OSError:
            continue
        if got:
            return got, url
    # No feed: Google News lists the site's headlines. Its links do not open the story directly, so these are only recorded.
    host = urllib.parse.urlsplit(src["url"]).hostname.removeprefix("www.")
    try:
        got = parse(get(f"{GOOGLE}?q=site:{host}+when:1d&hl=ms&gl=MY&ceid=MY:ms")[0], src["name"])
    except (OSError, ET.ParseError):
        got = []
    if not got:
        raise ValueError("tiada suapan RSS dijumpai")
    for s in got:
        s["title"], s["desc"], s["image"] = re.sub(r" - [^-]{2,60}$", "", s["title"]), "", ""
    return got, GOOGLE


def read_source(src, get, parse, clean, known, titles):
    k = kind(src["url"])
    return telegram(src, get, clean, titles) if k == "telegram" else youtube(src, get, clean, known) if k == "youtube" \
        else website(src, get, parse, known)


def reason(e):
    code = getattr(e, "code", None)
    return str(e) if type(e) is ValueError else f"laman menolak permintaan ({code})" if code else "laman tidak dapat dihubungi"


def known_titles(folder):
    """Headlines already looked up, by address, from the last three days recorded."""
    out = {}
    names = sorted(n for n in os.listdir(folder) if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", n))[-3:] if os.path.isdir(folder) else []
    for n in names:
        with open(os.path.join(folder, n), encoding="utf-8") as f:
            out.update((r["u"], r["t"]) for r in json.load(f) if r["j"] == "telegram" and "t.me/" not in r["u"] and len(r["t"]) < 138)
    return out


def record(items, folder, now, tz):
    """Add everything seen to data/liputan/<day>.json; views are refreshed, nothing is counted twice."""
    os.makedirs(folder, exist_ok=True)
    days = {}
    for s in items:
        if now - s["date"] < timedelta(days=30):
            days.setdefault(f"{s['date'].astimezone(tz):%Y-%m-%d}", []).append(s)
    for day, group in days.items():
        path = os.path.join(folder, day + ".json")
        try:
            with open(path, encoding="utf-8") as f:
                before = f.read()
        except FileNotFoundError:
            before = ""
        rows = {r["u"]: r for r in json.loads(before or "[]")}
        for s in group:
            r = dict(t=s["title"][:200], d=s["desc"][:240], s=s["source"], u=s["url"],
                     w=s["date"].astimezone(tz).isoformat(timespec="minutes"), j="telegram" if "article" in s else kind(s["url"]))
            if s.get("views"):
                r["v"] = s["views"]
            if s.get("offsite"):
                r["q"] = 1
            before_it = rows.get(s["url"])
            if before_it and before_it["s"] != r["s"]:  # the outlet's feed and its channel carry the same story
                before_it["v"] = max(before_it.get("v", 0), r.get("v", 0))
            else:
                rows[s["url"]] = r
        text = "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in sorted(rows.values(), key=lambda r: (r["w"], r["u"]))) + "\n]\n"
        if text != before:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
    oldest = f"{now - timedelta(days=KEEP_DAYS):%Y-%m-%d}"
    for name in os.listdir(folder):
        if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", name) and name[:10] < oldest:
            os.remove(os.path.join(folder, name))
    write_list = sorted(n[:10] for n in os.listdir(folder) if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", n))
    with open(os.path.join(folder, "senarai.json"), "w", encoding="utf-8") as f:
        json.dump(write_list, f)
