"""Build one SEO page per investor, an investors index, and add them to sitemap.xml.

Run after build_pages.py, from this folder:  python3 -I build_investors.py
Reads index.html (D, CAT, STAGE, STG, TERMS, PEOPLE, LEADS, WOMEN), founders-slugs.js,
fund-linkedin.json and fund-websites.json (verified only), people-linkedin.json (verified only).
Anything not verified gets a LinkedIn search link, never a guessed URL.
"""
import html
import json
import re
import unicodedata
import urllib.parse
from datetime import date
from pathlib import Path

BASE = "https://angiecarrillo.github.io/latam-founders-map/"
ROOT = Path(__file__).resolve().parent
TODAY = date.today().isoformat()
HOME_LINK = ""  # set by sync_mai.py to add a link back to the Miss Angel Investor home
NOINDEX_THIN = ""  # set by sync_mai.py: pages with under 3 verified facts and no backed founders stay on the site but out of search (GEO audit, 2026-12-12)

INDEX = (ROOT / "index.html").read_text()
D = [l.split("|") for l in re.search(r"const D=`\n(.*?)`", INDEX, re.S).group(1).strip().split("\n")]
grab = lambda name: json.loads(re.search(rf"const {name}=(\{{.*?\}});\n", INDEX).group(1))
STAGE, TERMS, PEOPLE, LEADS = grab("STAGE"), grab("TERMS"), grab("PEOPLE"), grab("LEADS")
CAT = dict(re.findall(r'(\w+):"([^"]+)"', re.search(r"const CAT=\{(.*?)\};", INDEX).group(1)))
STG = dict(re.findall(r'(\w):"([^"]+)"', re.search(r"const STG=\{(.*?)\};", INDEX).group(1)))
WOMEN = set(json.loads(re.search(r"const WOMEN=new Set\((\[.*?\])\)", INDEX).group(1)))
FSLUG = json.loads(re.search(r"window\.FSLUG=(\{.*?\});", (ROOT / "founders-slugs.js").read_text()).group(1))
load = lambda f: json.loads((ROOT / f).read_text()) if (ROOT / f).exists() else {}
FLI, FWEB, PLI = load("fund-linkedin.json"), load("fund-websites.json"), load("people-linkedin.json")
# Researched profile facts (2026-12-13, Angie: what they invest in, proof with dates, how to reach them).
# investor name -> {website, stages, sectors, check, region, proof[], reach, looks_for}; every fact has en, es and its source URL.
PROF = {p["name"]: p for p in (load("investor-profiles.json") or [])}
REACH = {"cold": "Cold pitches welcome", "warm": "Warm intro preferred", "both": "Warm intro or cold pitch"}
e = lambda s: html.escape(str(s), quote=True)

GENERAL = [
    ("Aurora’s 100-VC list", "https://www.auroratechaward.com/vc-list"),
    ("LAVCA’s Top & Emerging Women Investors in Latin America", "https://www.lavca.org/"),
    ("descubre.vc’s directory of Latin American funds", "https://www.descubre.vc/fondos?origen=latam"),
    ("public funding announcements", None),
]


def slugify(name):
    s = unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


inv, used = [], set()
for row in D:
    n, t, ks = row[0], row[1], row[2].split(";")  # several countries when a fund has several hubs (Angie, 2026-12-15); the first is the main one
    slug = slugify(n) or "investor"
    while slug in used:
        slug += "-2"
    used.add(slug)
    inv.append({"n": n, "t": t, "k": ks[0], "ks": ks, "slug": slug})
ISLUG = {i["n"]: i["slug"] for i in inv}

PART = {"de", "da", "do", "dos", "das", "del", "la", "los", "las", "van", "von", "der", "y", "e", "di", "le"}
SKIP = re.compile(r"^(Backed:|LAVCA|Harlem|Open|No |No-|Idea|Pre|Seed|Series|\$|Check|Leads|Up to|Equity|Grant|Prize|Programs?|Applications?|Up )")
low = lambda t: " ".join(w if w.isupper() else w.lower() for w in t.split())  # "VC fund" stays "VC fund", "Corporate VC" -> "corporate VC"
norm = lambda s: re.sub(r"[^a-z]", "", unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower())


# job-title words: "Ana Pérez, Managing Partner" is one person with a title, not two people (2026-12-16)
TITLE_W = {"partner", "partners", "director", "manager", "associate", "analyst", "principal", "officer", "ceo", "cfo", "coo", "cio", "cto", "founder", "co-founder", "cofounder",
           "president", "head", "investor", "member", "lead", "vice", "chief", "managing", "general", "venture", "investment", "investments", "portfolio", "executive", "board",
           "chair", "chairman", "specialist", "consultant", "professional", "advisor", "fellow", "senior", "deal", "operating", "operational", "founding", "committee", "program",
           "programme", "scout", "scouting", "coordinator", "secretary", "treasurer", "relations", "strategy", "operations", "fund", "equity", "private", "credit", "vp", "md", "gp"}


def is_name(n):
    w = n.split()
    return (2 <= len(w) <= 7 and not re.search(r"[\d$&/():;]", n) and all(x[0].isupper() or x in PART for x in w)
            and not any(x.lower().strip(".,") in TITLE_W for x in w))


def split_people(fund):
    """Contact line -> (people [(name, title)], founders [(name, company)], notes [str])."""
    people, backed, notes = [], [], []
    for seg in (PEOPLE.get(fund) or "").split(" · "):
        t = seg.strip()
        if not t:
            continue
        if t.startswith("Backed:"):
            for item in re.findall(r"([^,(]+?)\s*\(([^)]+)\)", t[7:]):
                backed.append((item[0].strip(), item[1].strip()))
            continue
        n = t.split(",")[0].strip()
        parts = [x.strip() for x in t.split(",")]
        if not SKIP.match(t) and len(parts) > 1 and all(is_name(x) for x in parts):
            people.extend((" ".join(x.split()), "") for x in parts)
        elif not SKIP.match(t) and is_name(n):
            people.append((" ".join(n.split()), t[len(n):].lstrip(", ").strip()))
        else:
            notes.append(t)
    return people, backed, notes


def person_li(fund, name):
    for x in LEADS.get(fund, []):
        if x["n"] == name and x["li"]:
            return x["li"]
    a = norm(name)
    for x in PLI.get(fund, []):
        b = norm(x["n"])
        if len(b) >= 8 and (a.startswith(b) or b.startswith(a)):
            return x["li"]
    return None


def li_search(q, kind="people"):
    return f"https://www.linkedin.com/search/results/{kind}/?keywords=" + urllib.parse.quote(q)


def the(k):
    return "the " + k if k in ("United States", "Cayman Islands") else k


def where(ks, art=True):
    """'Mexico', or 'Mexico and the United States', or 'Argentina, Brazil, Mexico and Chile'."""
    w = [the(k) if art else k for k in ks]
    return w[0] if len(w) == 1 else ", ".join(w[:-1]) + " and " + w[-1]


def stages(n):
    return [STG[s] for s in STAGE.get(n, "") if s in STG]


def lede(i):
    typ = CAT.get(i["t"], "Investor")
    where_ = "investing across Latin America from several regions" if i["k"] == "Global" else f"in {where(i['ks'])}"
    st = [] if (PROF.get(i["n"]) or {}).get("stages") else stages(i["n"])  # a sourced stage shows below; don't repeat the map's older tag
    s = f"{typ} {where_}"
    if st:
        low = [x[0].lower() + x[1:] for x in st]
        s += ", backing " + (", ".join(low[:-1]) + " and " + low[-1] if len(low) > 1 else low[0]) + " rounds"
    return s + "."


css = '<link rel="stylesheet" href="../../site.css">\n<link rel="stylesheet" href="../../founders.css">\n<style>.section.tight{padding-top:40px;padding-bottom:40px}</style>'
home = lambda depth: f'<a href="{"../" * depth}../index.html">Miss Angel Investor</a>' if HOME_LINK else ""
FOOT = lambda up: f"""<footer class="footer"><div class="container"><div><p class="closing">Made by Angelica Carrillo.</p><small>Part of the Female Founders Map: where female founders started, where they build today, and the investors, programs and prizes that back them.</small></div><nav aria-label="Footer"><a href="{up}">The map</a><a href="{up}investors/">All investors</a><a href="{up}founders/">All founders</a><a href="https://www.linkedin.com/in/iangie" rel="noopener">LinkedIn</a></nav></div></footer>"""


def page(i):
    n, k, ks = i["n"], i["k"], i["ks"]
    typ = CAT.get(i["t"], "Investor")
    people, backed, notes = split_people(n)
    leads = LEADS.get(n, [])
    pr = PROF.get(n, {})
    web = pr.get("website") or FWEB.get(n)  # research confirmed it against the name and country; some older links were parked or moved
    li = FLI.get(n)
    li_url = li or li_search(n, "companies")
    url = f"{BASE}investors/{i['slug']}/"
    st = stages(n)
    terms = TERMS.get(n, {}).get("t")
    women = n in WOMEN or i["t"] == "GL"
    fl = [f for f in backed]
    for x in leads:
        m = re.match(r"(.+?) \((.+)\)", x["f"])
        if m and m.group(1) not in [f[0] for f in fl]:
            fl.append((m.group(1), m.group(2)))
    # numbered sources: one number per URL, in order of first use on the page
    srcs = {}

    def fn(u):
        if not u:
            return ""
        k = srcs.setdefault(u, len(srcs) + 1)
        return f'<a class="fn" href="#src-{k}" aria-label="Source {k}">{k}</a>'

    def fact(key):
        x = pr.get(key)
        return (x["en"], x.get("src")) if isinstance(x, dict) and x.get("en") else (None, None)

    invest = []
    v, u = fact("stages")
    if v:
        invest.append(("Stage", v, u))
    elif st:
        invest.append(("Stage", ", ".join(st), None))
    v, u = fact("sectors")
    if v:
        invest.append(("Sectors", v, u))
    v, u = fact("check")
    if v:
        invest.append(("Check size", v, u))
    elif terms:
        invest.append(("Check size", terms.replace("Check ", "", 1) + " (self-reported)", None))
    v, u = fact("region")
    if v:
        invest.append(("Region", v, u))
    proof = [x for x in (pr.get("proof") or []) if x.get("company") and x.get("year") and x.get("en") and x.get("src")]
    tr = pr.get("track") if isinstance(pr.get("track"), dict) and pr["track"].get("en") and pr["track"].get("src") else None  # descubre.vc counts and two portfolio names (2026-12-15)
    reach = []
    rc = pr.get("reach")
    if isinstance(rc, dict) and rc.get("mode") in REACH and rc.get("en"):
        reach.append(("Pitch", REACH[rc["mode"]], rc["en"], rc.get("src")))
    v, u = fact("looks_for")
    if v:
        reach.append(("What they look for", None, v, u))
    invest_html = "".join(f'<li><b>{e(a)}</b><span>{e(b)}{fn(c)}</span></li>' for a, b, c in invest)
    proof_html = (f'<li><b>Track record</b><span>{e(tr["en"])}{fn(tr["src"])}</span></li>' if tr else "") + "".join(
        f'<li><b>{e(x["company"])}</b><span class="when">{e(x["year"])}</span><span>{e(x["en"])}{fn(x["src"])}</span></li>' for x in proof)
    reach_html = "".join(f'<li><b>{e(a)}</b>{f"<span>{e(m)}</span>" if m else ""}<span>{e(b)}{fn(c)}</span></li>' for a, m, b, c in reach)
    src_html = "".join(f'<li id="src-{k}"><a href="{e(u)}" rel="noopener" target="_blank">{e(re.sub(r"^https?://(www\.)?", "", u).rstrip("/")[:90])}</a></li>' for u, k in srcs.items())

    real = sum(map(bool, [web, FLI.get(n), people, leads, fl, notes, st, terms])) + sum(1 for x in invest if x[2]) + len(proof) + bool(tr) + len(reach)  # researched facts only; map stage and terms are counted above
    thin = bool(NOINDEX_THIN) and real < 3 and not fl
    if thin:
        THIN.add(i["slug"])
    title = f"{n}: {typ}{'' if k == 'Global' else ' in ' + where(ks)} | Female Founders Map"
    bits = ["what it invests in"] if any(x[2] for x in invest) or proof or tr else []  # researched facts first (investor-profiles.json)
    if people:
        bits.append("who works there")
    if fl:
        bits.append(f"the female founders it backed")
    meta = f"{n} is a {low(typ)}{' investing in Latin America' if k == 'Global' else ' in ' + where(ks)}. See {', '.join(bits + ['its website and LinkedIn']) if bits else 'its website and LinkedIn'}, on the Female Founders Map."
    ld = {"@context": "https://schema.org", "@type": "Organization", "name": n, "description": lede(i), "url": web or url,
          "mainEntityOfPage": url}
    if tr and tr.get("founded"):
        ld["foundingDate"] = tr["founded"]
    if li:
        ld["sameAs"] = [li]
    if k not in ("Global",):
        ld["location"] = {"@type": "Place", "name": k} if len(ks) == 1 else [{"@type": "Place", "name": x} for x in ks]
    if people:
        ld["member"] = [{"@type": "Person", "name": p, **({"jobTitle": r} if r else {}), **({"sameAs": [person_li(n, p)]} if person_li(n, p) else {})} for p, r in people]
    wf = women and "women" not in typ.lower()  # a type like "Women-focused VC" already says it once
    facts = [("Type", typ + (" · women-focused" if wf and i["t"] != "GL" else "")), ("Based in", "Several regions, invests in Latin America" if k == "Global" else ", ".join(ks))]
    glance = (f"Backed {len(fl)} female founder{'s' if len(fl) != 1 else ''} on the map." if fl else
              f"{'Women-focused ' + low(typ) if wf else typ}, {'investing across the region' if k == 'Global' else 'based in ' + where(ks)}.")
    ppl = "".join(
        f'<li><a href="{e(person_li(n, p) or li_search(p + " " + n))}" rel="noopener" target="_blank">{e(p)}</a><span>{" · ".join(x for x in [e(r), "LinkedIn profile" if person_li(n, p) else "find on LinkedIn"] if x)}</span></li>'
        for p, r in people)
    led = "".join(
        f'<li><a href="{e(x["li"] or li_search(x["n"] + " " + n))}" rel="noopener" target="_blank">{e(x["n"])}</a><span>Backed {e(x["f"])}. {e(x["r"])}. <a href="{e(x["s"])}" rel="noopener" target="_blank">Source</a></span></li>'
        for x in leads)
    fnd = "".join(
        f'<li>{f"<a href=\"../../founders/{FSLUG[f]}/\">{e(f)}</a>" if f in FSLUG else e(f)}<span>{e(c)}</span></li>' for f, c in fl)
    peers = [j for j in inv if k in j["ks"] and j is not i][:10]  # "More investors in" the main country
    body = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(meta)}">
<link rel="canonical" href="{e(url)}">
{'<meta name="robots" content="noindex, follow">' + chr(10) if thin else ''}<meta property="og:title" content="{e(n)}: {e(typ)}{'' if k == 'Global' else ' in ' + e(where(ks, art=False))}">
<meta property="og:description" content="{e(meta)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{e(url)}">
{css}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<header class="nav">
 <div class="container">
  <a class="wordmark" href="../../">Female Founders Map</a>
  <nav class="nav-links" aria-label="Main">{home(2)}<a href="../">All investors</a><a class="btn" href="../../">Open the map</a></nav>
 </div>
</header>
<main>
<section class="page-hero fp-hero">
 <div class="container">
  <div>
   <p class="eyebrow-task">{e(typ)} · {e('Global' if k == 'Global' else ', '.join(ks))}</p>
   <h1>{e(n)}</h1>
   <p class="lead">{e(lede(i))}</p>
   <div class="actions">{f'<a class="btn" href="{e(web)}" rel="noopener" target="_blank">Visit the website</a>' if web else ''}<a class="btn{' btn-alt' if web else ''}" href="{e(li_url)}" rel="noopener" target="_blank">{'LinkedIn page' if li else 'Find on LinkedIn'}</a><a class="textlink" href="../../">See it on the map</a></div>
  </div>
  <div class="fp-brief">
   <div class="fp-short"><span>At a glance</span><p>{e(glance)}</p></div>
   <ol class="fp-notes">{"".join(f"<li>{e(a)}: {e(b)}</li>" for a, b in facts)}</ol>
  </div>
 </div>
</section>
{f'<section class="section tight"><div class="container"><h2 class="fp-h2">What they invest in</h2><ul class="fp-facts">{invest_html}</ul></div></section>' if invest_html else ''}
{f'<section class="section tight"><div class="container"><h2 class="fp-h2">Proof: companies it invested in</h2><ul class="fp-facts">{proof_html}</ul></div></section>' if proof_html else ''}
{f'<section class="section tight"><div class="container"><h2 class="fp-h2">How to reach them</h2><ul class="fp-facts">{reach_html}</ul></div></section>' if reach_html else ''}
{f'<section class="section tight"><div class="container"><h2 class="fp-h2">People at {e(n)}</h2><ul class="fp-peers">{ppl}</ul></div></section>' if ppl else ''}
{f'<section class="section tight"><div class="container"><h2 class="fp-h2">Partners who backed female founders</h2><ul class="fp-peers">{led}</ul></div></section>' if led else ''}
{f'<section class="section tight"><div class="container"><h2 class="fp-h2">Female founders it backed</h2><ul class="fp-peers">{fnd}</ul></div></section>' if fnd else ''}
{f'<section class="section tight"><div class="container"><h2 class="fp-h2">Notes</h2><ul class="fp-list">{"".join(f"<li>{e(x)}</li>" for x in notes)}</ul></div></section>' if notes else ''}
<section class="section tight">
 <div class="container">
  <h2 class="fp-h2">More investors {'investing across the region' if k == 'Global' else 'in ' + e(k)}</h2>
  <ul class="fp-peers">{"".join(f'<li><a href="../{j["slug"]}/">{e(j["n"])}</a><span>{e(CAT.get(j["t"], ""))}</span></li>' for j in peers)}</ul>
  {f'<h2 class="fp-h2">Sources</h2><ol class="fp-sources">{src_html}</ol>' if src_html else ''}
  <p class="src-note">Listed from {", ".join(f'<a href="{e(u)}" rel="noopener">{e(s)}</a>' if u else e(s) for s, u in GENERAL)} and Angelica Carrillo’s research. Website and LinkedIn links are added only once verified. Work here, or see a correction? Message Angelica Carrillo on <a href="https://www.linkedin.com/in/iangie" rel="noopener">LinkedIn</a>.</p>
 </div>
</section>
</main>
{FOOT("../../")}
</body>
</html>
"""
    out = ROOT / "investors" / i["slug"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(body)


THIN = set()
for i in inv:
    page(i)

groups = {}
for i in inv:
    for c in i["ks"]:  # listed under each country it is based in
        groups.setdefault(c, []).append(i)
order = sorted(groups, key=lambda c: (c == "Global", -len(groups[c]), c))
idx = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{len(inv)} investors backing founders in Latin America | Female Founders Map</title>
<meta name="description" content="Directory of {len(inv)} VC funds, angels, accelerators, corporate VCs and prizes that invest in Latin American founders, by country, with their people, websites and the female founders they backed.">
<link rel="canonical" href="{BASE}investors/">
<link rel="stylesheet" href="../site.css">
<link rel="stylesheet" href="../founders.css">
<style>.inv-search{{width:100%;max-width:460px;font:inherit;padding:12px 14px;border:1px solid var(--color-line,#ccc);border-radius:10px;margin:8px 0 4px;background:transparent;color:inherit}}</style>
</head>
<body>
<header class="nav"><div class="container"><a class="wordmark" href="../">Female Founders Map</a><nav class="nav-links" aria-label="Main">{home(1)}<a href="../founders/">All founders</a><a class="btn" href="../">Open the map</a></nav></div></header>
<main><section class="section"><div class="container">
<h1 class="fp-h1">{len(inv)} investors backing founders in Latin America</h1>
<p class="lead">VC funds, angels, accelerators, corporate VCs and prizes, grouped by where they are based. Each name opens its page, with the people there, its website and the female founders it backed.</p>
<label class="sr" for="q" style="position:absolute;left:-9999px">Search investors</label>
<input id="q" class="inv-search" type="search" placeholder="Search a fund, angel group or prize" autocomplete="off">
{"".join(f'<div class="ig" id="{slugify(c)}"><h2 class="fp-h2">{e("Global players investing in LATAM" if c == "Global" else c)} · {len(groups[c])}</h2><ul class="fp-peers">' + "".join(f'<li data-n="{e(j["n"].lower())}"><a href="{j["slug"]}/">{e(j["n"])}</a><span>{e(CAT.get(j["t"], ""))}</span></li>' for j in sorted(groups[c], key=lambda j: j["n"].lower())) + "</ul></div>" for c in order)}
</div></section></main>
{FOOT("../")}
<script>document.getElementById("q").addEventListener("input",function(){{var q=this.value.trim().toLowerCase();document.querySelectorAll(".ig").forEach(function(g){{var any=0;g.querySelectorAll("li").forEach(function(li){{var ok=!q||li.dataset.n.indexOf(q)>-1;li.style.display=ok?"":"none";any+=ok}});g.style.display=any?"":"none"}})}});</script>
</body></html>
"""
(ROOT / "investors" / "index.html").write_text(idx)

sm = ROOT / "sitemap.xml"
s = sm.read_text() if sm.exists() else '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n</urlset>\n'
s = re.sub(r"  <url><loc>[^<]*/investors/[^<]*</loc>.*?</url>\n", "", s)
add = [f"{BASE}investors/"] + [f"{BASE}investors/{i['slug']}/" for i in inv if i["slug"] not in THIN]
s = s.replace("</urlset>", "".join(f"  <url><loc>{u}</loc><lastmod>{TODAY}</lastmod></url>\n" for u in add) + "</urlset>")
sm.write_text(s)
(ROOT / "investors-slugs.js").write_text("// generated by build_investors.py: investor name -> page slug\nwindow.ISLUG=" + json.dumps(ISLUG, ensure_ascii=False) + ";\n")
print(len(THIN), "thin investor pages kept out of search;", len(inv), "investor pages,", sum(1 for i in inv if FWEB.get(i["n"])), "with website,", sum(1 for i in inv if FLI.get(i["n"])), "with verified LinkedIn")
