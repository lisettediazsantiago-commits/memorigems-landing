#!/usr/bin/env python3
"""Bilingual build for MyMemoriGems.com.

English HTML in public/ stays the source of truth. This script reads a catalog
(English text -> translation) and writes translated copies of each public page.

  python3 scripts/i18n.py es        # writes public/es/... from i18n/es-PR.json
  python3 scripts/i18n.py en-apply  # applies i18n/en-refinements.json to the English pages in place
  python3 scripts/i18n.py check     # fails if any English text on a translated page has no Spanish

Needs: pip install beautifulsoup4
"""
import json, re, sys, os
from bs4 import BeautifulSoup, NavigableString, Comment

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, "public")

# English page -> Spanish page. Pages not listed here are not translated yet
# (the privacy page waits for its English rewrite and legal review).
ROUTES = {
    "index.html": "es/index.html",
    "founding-families.html": "es/familias-fundadoras.html",
    "about.html": "es/quienes-somos.html",
    "littlegems.html": "es/littlegems.html",
    "littlegems/sheets.html": "es/littlegems/hojas.html",
    "littlegems/color.html": "es/littlegems/colorear.html",
    "littlegems/match.html": "es/littlegems/parejas.html",
    "littlegems/choices.html": "es/littlegems/bondad.html",
    "littlegems/calm.html": "es/littlegems/calma.html",
    "privacy.html": "es/privacidad.html",
}
# Clean URLs (vercel cleanUrls) for links between pages
URL = {"/": "/es", "/founding-families": "/es/familias-fundadoras", "/about": "/es/quienes-somos",
       "/littlegems": "/es/littlegems", "/littlegems/sheets": "/es/littlegems/hojas",
       "/littlegems/color": "/es/littlegems/colorear", "/littlegems/match": "/es/littlegems/parejas",
       "/littlegems/choices": "/es/littlegems/bondad", "/littlegems/calm": "/es/littlegems/calma",
       "/privacy": "/es/privacidad"}
UNTRANSLATED = set()
# Spanish versions of the LittleGems printables (made by scripts/littlegems-es/)
_P = "/es/littlegems/hojas-pdf/"
ASSETS = {}
for en, es, prev_en, prev_es in [
    ("SpecialPersonGem", "AlguienEspecial", "special-person", "alguien-especial"),
    ("FriendshipGem", "Amistad", "friendship", "amistad"),
    ("GrandparentGem", "Abuelos", "grandparent", "abuelos"),
    ("TodaysGem", "GemitaDeHoy", "todays", "gemita-de-hoy"),
    ("ForeverGem", "ParaSiempre", "forever", "para-siempre"),
    ("FeelingsGem", "Sentimientos", "feelings", "sentimientos")]:
    ASSETS["/littlegems/LittleGems_%s.pdf" % en] = _P + "LittleGems_%s.pdf" % es
    ASSETS["/littlegems/%s-preview.jpg" % prev_en] = _P + "%s-vista.jpg" % prev_es  # linked with "(en inglés)"

FLUSH = {"p", "h1", "h2", "h3", "h4", "li", "button", "figcaption", "summary", "label", "option",
         "title", "a", "dt", "dd", "blockquote", "td", "th", "div", "section", "header", "footer", "nav", "aside", "main"}
SKIP = {"script", "style", "svg", "noscript"}
ATTRS = ["alt", "aria-label", "placeholder", "title"]

def norm(s):
    return re.sub(r"\s+", " ", s).strip()

def segments(soup):
    """Yield lists of text nodes, split at the same boundaries the localization matrix used."""
    out, cur = [], []
    def walk(el):
        nonlocal cur
        for ch in list(el.children):
            if isinstance(ch, Comment):
                continue
            if isinstance(ch, NavigableString):
                cur.append(ch)
                continue
            if ch.name in SKIP:
                continue
            if ch.name in FLUSH:
                out.append(cur); cur = []
                walk(ch)
                out.append(cur); cur = []
            else:
                walk(ch)
    walk(soup)
    out.append(cur)
    return [s for s in out if re.search(r"[A-Za-z]", norm("".join(s)))]

def apply_segment(nodes, seg, nodemap, missing, html=None):
    text = norm("".join(nodes))
    alt = norm(" ".join(nodes))
    if alt != text and alt in seg or (html and alt in html):
        text = alt
    live = [n for n in nodes if norm(n)]
    if html and text in html:
        parent = live[0].find_parent(lambda t: t.name in FLUSH)
        frag = BeautifulSoup(html[text], "html.parser")
        parent.clear()
        for ch in list(frag.contents):
            parent.append(ch)
        return
    tr = seg.get(text)
    if tr is not None and len(live) == 1:
        live[0].replace_with(keep_space(live[0], tr)); return
    # several text nodes: translate node by node when every node is known
    if all(norm(n) in seg or norm(n) in nodemap for n in live):
        for n in live:
            t = nodemap.get(norm(n), seg.get(norm(n)))
            n.replace_with(keep_space(n, t))
        return
    if tr is not None:
        for sep in (" | ", " · "):
            parts = tr.split(sep)
            if len(parts) == len(live) and len(live) > 1:
                for n, p in zip(live, parts):
                    n.replace_with(keep_space(n, p))
                return
        if len(live) == 2:
            m = re.match(r"^(.+?[.!?])\s+(.+)$", tr)
            if m:
                live[0].replace_with(keep_space(live[0], m.group(1)))
                live[1].replace_with(keep_space(live[1], m.group(2)))
                return
        # fall back: whole translation in the first node
        live[0].replace_with(keep_space(live[0], tr.replace(" | ", " ")))
        for n in live[1:]:
            n.replace_with(keep_space(n, ""))
        missing.append(("merged", text))
        return
    # partial: translate the nodes we know
    known = [n for n in live if norm(n) in seg or norm(n) in nodemap]
    for n in known:
        n.replace_with(keep_space(n, nodemap.get(norm(n), seg.get(norm(n)))))
    missing.append(("missing", text))

def keep_space(node, new):
    s = str(node)
    lead = s[: len(s) - len(s.lstrip())]
    trail = s[len(s.rstrip()):]
    return NavigableString(lead + new + trail)

def translate_attrs(soup, seg, missing):
    for el in soup.find_all(True):
        for a in ATTRS:
            v = el.get(a)
            if v and re.search(r"[A-Za-z]", v) and el.name != "html":
                t = seg.get(norm(v))
                if t is not None: el[a] = t
                elif not v.startswith(("http", "/")): missing.append(("attr", v))
        if el.name == "meta" and el.get("content") and (el.get("name") in ("description", "twitter:title", "twitter:description") or (el.get("property") or "") in ("og:title", "og:description")):
            t = seg.get(norm(el["content"]))
            if t is not None: el["content"] = t
            else: missing.append(("meta", el["content"]))

def translate_scripts(soup, js, raw=None):
    for sc in soup.find_all("script"):
        if not sc.string: continue
        s = sc.string
        for k, v in (raw or {}).items():
            s = s.replace(k, v)
        for k, v in js.items():
            for q in ('"', "'"):
                s = s.replace(q + k + q, json.dumps(v, ensure_ascii=False) if q == '"' else q + v.replace("'", "\\'") + q)
        sc.string.replace_with(s)

def relink(soup, page_dir_depth):
    for el in soup.find_all(["a", "link", "img", "script", "source"]):
        for a in ("href", "src"):
            v = el.get(a)
            if not v or v.startswith(("http", "mailto:", "tel:", "#", "data:", "javascript:")):
                continue
            path, frag = (v.split("#", 1) + [""])[:2]
            frag = "#" + frag if frag else ""
            if not path.startswith("/"):
                path = "/" + path if page_dir_depth == 0 else "/littlegems/" + path
            clean = re.sub(r"\.html$", "", path).rstrip("/") or "/"
            if path in ASSETS:
                el[a] = ASSETS[path] + frag
            elif clean in URL:
                el[a] = URL[clean] + frag
            else:
                el[a] = path + frag
            if clean in UNTRANSLATED and el.name == "a" and el.string and "(en inglés)" not in el.string:
                el.string.replace_with(el.string + " (en inglés)")

def add_head(soup, en_path, es_path):
    html = soup.find("html")
    head = soup.find("head")
    for href, lang in (("https://www.mymemorigems.com" + en_path, "en"), ("https://www.mymemorigems.com" + es_path, "es-PR")):
        head.append(soup.new_tag("link", rel="alternate", hreflang=lang, href=href))
    return html, head

def switch_link(soup, href, label, lang):
    a = soup.new_tag("a", href=href, attrs={"class": "lang-switch", "lang": lang, "hreflang": lang})
    a.string = label
    st = soup.new_tag("style")
    st.string = (".lang-switch{font:inherit;font-size:15px;font-weight:600;color:inherit;text-decoration:underline;"
                 "text-underline-offset:3px;padding:8px 4px;white-space:nowrap}")
    soup.head.append(st)
    place_switch(soup, a)

def foot_switch(soup, href):
    """Footer copy of the language link: visible on phones without opening the menu."""
    sp = soup.select_one(".ftr-base .sp")
    if sp is not None:
        f = soup.new_tag("a", href=href, attrs={"class": "lang-switch lang-foot", "lang": "en", "hreflang": "en"})
        f.string = "English"
        sp.insert_after(f)

def place_switch(soup, a):
    """Desktop: the switch sits in the page's menu. Phones: in the menu that opens from the
    menu button (the logo leaves no room beside it). Pages with no menu button show a short label."""
    long_ = a.string
    css = ".ls-short{display:none}"
    toggle = soup.find(class_="nav-toggle")
    if toggle is not None and toggle.get("aria-controls") == "mobileMenu":   # LittleGems home
        soup.find(class_="nav-links").append(a)
        mob = soup.new_tag("a", href=a["href"], attrs={"class": "lang-switch", "lang": a["lang"], "hreflang": a["lang"]})
        mob.string = long_
        soup.find(id="mobileMenu").append(mob)
        # Spanish labels are longer: keep each on one line and tighten the gaps before the menu collapses
        css += (".nav-links a{white-space:nowrap}@media (max-width:1240px){.nav-links{gap:18px;letter-spacing:1px}}"
                "@media (max-width:1080px){.nav-links{display:none}.nav-toggle{display:inline-flex}.mobile-menu{display:block}}")
    elif toggle is not None:                                               # main pages: one menu for both
        soup.find(id=toggle["aria-controls"]).append(a)
        # Spanish labels are longer: one line each, and the menu collapses at 1240px instead of 1180px
        css += (".nav a{white-space:nowrap}@media (max-width:1240px){.nav{display:none}"
                ".nav.is-open{display:flex;position:absolute;left:0;right:0;top:100%;flex-direction:column;align-items:flex-start;gap:4px;"
                "background:var(--paper);padding:20px 24px 26px;box-shadow:var(--shadow-lift);border-radius:0 0 var(--r-md) var(--r-md)}"
                ".nav.is-open a:not(.btn){padding:12px 0;font-size:19px}.nav.is-open .btn{margin-top:10px}"
                ".nav-toggle{display:block}.hdr-in{position:relative}}")
    else:                                                                  # About and activity pages
        (soup.find("nav") or soup.find("header")).append(a)
        css += ("@media (max-width:1100px){.lg-nav{flex-wrap:wrap}.lg-jumps{flex-wrap:wrap}}"
                "@media (max-width:460px){.hdr-links{gap:4px}"
                ".hdr-links .back{padding-left:4px;padding-right:4px}.hdr-links .lang-switch{min-width:24px;padding:8px 0;text-align:center}}")
    st = soup.new_tag("style"); st.string = css; soup.head.append(st)

APP_TERMS = ["Co-Gem Creator", "Gem Creator", "Gem Keeper", "Contributor", "Connection Snapshot",
             "Caregiver Companion", "Comfort Companion", "Community Circle"]
def mark_english(soup):
    """WCAG 3.1.2: English app names inside Spanish text get lang="en" so screen readers say them right."""
    pat = re.compile(r"\b(" + "|".join(re.escape(t) for t in APP_TERMS) + r")\b")
    for node in list(soup.body.find_all(string=pat)):
        if isinstance(node, Comment) or node.parent.name in ("script", "style", "title") or node.find_parent(attrs={"lang": "en"}):
            continue   # never turn a code comment into visible text
        parts = pat.split(str(node)); new = []
        for k, part in enumerate(parts):
            if k % 2:
                sp = soup.new_tag("span", attrs={"lang": "en"}); sp.string = part; new.append(sp)
            elif part:
                new.append(NavigableString(part))
        for x in new: node.insert_before(x)
        node.extract()

def build_es():
    cat = json.load(open(os.path.join(ROOT, "i18n/es-PR.json")))
    seg, nodemap, js = cat["segments"], cat["nodes"], cat["script"]
    report = {}
    for en_file, es_file in ROUTES.items():
        soup = BeautifulSoup(open(os.path.join(PUB, en_file), encoding="utf-8").read(), "html.parser")
        # drop the English page's own switch, hreflang and switch styles; Spanish adds its own
        for el in soup.select(".lang-switch, link[hreflang]"):
            el.decompose()
        for st in soup.find_all("style"):
            if st.string and st.string.startswith(".lang-switch{"):
                st.decompose()
        missing = []
        for s in segments(soup.body if soup.body else soup):
            apply_segment(s, seg, nodemap, missing, cat.get('html', {}))
        t = soup.find("title")
        if t and t.string and norm(t.string) in seg: t.string.replace_with(seg[norm(t.string)])
        translate_attrs(soup, seg, missing)
        translate_scripts(soup, js, cat.get('script_raw'))
        if en_file == "index.html":   # Spanish LittleGems sheets in the homepage preview
            import base64
            k = 0
            for im in soup.select(".sheets img"):
                if (im.get("src") or "").startswith("data:image/webp;base64,"):
                    p = os.path.join(ROOT, "i18n/assets/es/fan%d.webp" % k)
                    im["src"] = "data:image/webp;base64," + base64.b64encode(open(p, "rb").read()).decode(); k += 1
        if en_file == "littlegems/color.html":   # Spanish coloring sheet images
            import base64
            for sc in soup.find_all("script"):
                if sc.string and "data:image/png;base64," in sc.string:
                    parts = re.split(r"(src:'data:image/png;base64,)[^']+'", sc.string)
                    k, out = 0, parts[0]
                    for j in range(1, len(parts), 2):
                        b = base64.b64encode(open(os.path.join(ROOT, "i18n/assets/es/tpl%d.png" % k), "rb").read()).decode()
                        out += parts[j] + b + "'" + parts[j + 1]; k += 1
                    sc.string.replace_with(out)
        relink(soup, 0 if "/" not in en_file else 1)
        soup.find("html")["lang"] = "es-PR"
        if en_file == "privacy.html":   # Spanish privacy: flagged for legal review
            d = soup.select_one(".pv-date")
            n = soup.new_tag("p", attrs={"class": "pv-flag", "role": "note"})
            n.string = cat.get("privacy_notice", "")
            d.insert_after(n)
        mark_english(soup)
        en_url = "/" + re.sub(r"(index)?\.html$", "", en_file).rstrip("/")
        es_url = URL.get(en_url if en_url != "/" else "/", "/es")
        add_head(soup, en_url or "/", es_url)
        switch_link(soup, en_url or "/", "English", "en")
        foot_switch(soup, en_url or "/")
        out = os.path.join(PUB, es_file)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "w", encoding="utf-8").write(str(soup))
        report[es_file] = missing
    return report

def apply_en():
    cat = json.load(open(os.path.join(ROOT, "i18n/en-refinements.json")))
    seg, nodemap = cat["segments"], cat["nodes"]
    changed = {}
    for f in ["index.html", "founding-families.html", "about.html", "privacy.html", "littlegems.html"]:
        p = os.path.join(PUB, f)
        raw = open(p, encoding="utf-8").read()
        soup = BeautifulSoup(raw, "html.parser")
        n = 0
        for s in segments(soup.body):
            text = norm("".join(s))
            live = [x for x in s if norm(x)]
            if text in seg:
                tr = seg[text]; parts = tr.split(" | ")
                if len(live) == 1: live[0].replace_with(keep_space(live[0], tr.replace(" | ", " "))); n += 1
                elif len(parts) == len(live):
                    for x, pt in zip(live, parts): x.replace_with(keep_space(x, pt))
                    n += 1
                else:
                    live[0].replace_with(keep_space(live[0], tr.replace(" | ", " ")))
                    for x in live[1:]: x.replace_with(keep_space(x, ""))
                    n += 1
            else:
                for x in live:
                    if norm(x) in nodemap: x.replace_with(keep_space(x, nodemap[norm(x)])); n += 1
                    elif norm(x) in seg: x.replace_with(keep_space(x, seg[norm(x)])); n += 1
        if n:
            open(p, "w", encoding="utf-8").write(str(soup)); changed[f] = n
    return changed

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "es"
    if cmd == "en-apply":
        print(apply_en())
    elif cmd == "en-switch":
        pass  # handled below
    else:
        rep = build_es()
        bad = 0
        for f, m in rep.items():
            miss = [x for x in m if x[0] != "merged"]
            print(f"{f}: {len(miss)} untranslated, {len([x for x in m if x[0]=='merged'])} merged")
            for k, t in m[:40]:
                print("   ", k, "|", t[:110])
            bad += len(miss)
        if cmd == "check" and bad:
            sys.exit(1)


# ---- English side: add the "Español" switch and hreflang by plain text insertion,
# so the English markup is otherwise left exactly as written.
EN_CSS = ('<style>.lang-switch{font:inherit;font-size:15px;font-weight:600;color:inherit;text-decoration:underline;'
          'text-underline-offset:3px;padding:8px 4px;white-space:nowrap}.ls-short{display:none}%s</style>')
def en_switch():
    done = []
    for en_file, es_file in ROUTES.items():
        p = os.path.join(PUB, en_file)
        s = open(p, encoding="utf-8").read()
        if 'class="lang-switch' in s:
            continue
        en_url = "/" + re.sub(r"(index)?\.html$", "", en_file).rstrip("/")
        en_url = en_url if en_url != "/" else "/"
        es_url = URL[en_url]
        link = '<a class="lang-switch" href="%s" lang="es-PR" hreflang="es-PR">Español</a>' % es_url
        head = ('<link rel="alternate" hreflang="en" href="https://www.mymemorigems.com%s">\n'
                '<link rel="alternate" hreflang="es-PR" href="https://www.mymemorigems.com%s">\n') % (en_url, es_url)
        extra = ""
        if '<nav class="nav" id="nav"' in s:                      # main pages
            i = s.index('<nav class="nav" id="nav"'); j = s.index("</nav>", i)
            s = s[:j] + "  " + link + "\n    " + s[j:]
        elif 'id="mobileMenu"' in s:                               # LittleGems home
            i = s.index('class="nav-links"'); j = s.index("</div>", i)
            s = s[:j] + link + s[j:]
            i = s.index('id="mobileMenu"'); j = s.index("</div>", i)
            s = s[:j] + link.replace("lang-switch", "lang-switch lang-mob") + s[j:]
        elif '<nav class="hdr-links"' in s:                        # About
            i = s.index('<nav class="hdr-links"'); j = s.index("</nav>", i)
            s = s[:j] + "  " + link + "\n    " + s[j:]
            extra = ("@media (max-width:460px){.ls-long{display:none}.ls-short{display:inline}.hdr-links{gap:4px}"
                     ".hdr-links .back{padding-left:4px;padding-right:4px}.hdr-links .lang-switch{min-width:24px;padding:8px 0;text-align:center}}")
        elif '<nav class="lg-nav"' in s:                           # activity pages
            i = s.index('<nav class="lg-nav"'); j = s.index("</nav>", i)
            s = s[:j] + "  " + link + "\n  " + s[j:]
            extra = "@media (max-width:1100px){.lg-nav{flex-wrap:wrap}}"
        else:
            raise SystemExit("no nav found in " + en_file)
        s = s.replace("</head>", head + (EN_CSS % extra) + "\n</head>", 1)
        open(p, "w", encoding="utf-8").write(s)
        done.append(en_file)
    return done

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "en-switch":
    print(en_switch())
