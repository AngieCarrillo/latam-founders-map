"""Copy the public map into the Miss Angel Investor site at /map/.

Run from this folder after any map change:  python3 -I sync_mai.py
Then commit + push the MAI repo (~/Downloads/projects/MissAngelInvestor/site/v3); Vercel deploys it.
Founder pages are rebuilt with canonical URLs on missangelinvestor.com/map/.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
MAI = Path.home() / "Downloads/projects/MissAngelInvestor/site/v3"
DST = MAI / "map"
BASE = "https://missangelinvestor.com/map/"

if DST.exists():
    shutil.rmtree(DST)
DST.mkdir(parents=True)
for f in ["index.html", "base.css", "site.css", "tokens.css", "founders.css", "founders.js",
          "founders-data.js", "invglobe.js", "founders-linkedin.json", "founders-websites.json",
          "fund-linkedin.json", "fund-websites.json", "people-linkedin.json", "investors-slugs.js", "investor-profiles.json"]:
    if (SRC / f).exists():
        shutil.copy2(SRC / f, DST / f)
# researched investor facts: the Spanish map build (map_es.py) reads their Spanish lines from i18n/, which is not deployed
if (SRC / "investor-profiles.json").exists():
    shutil.copy2(SRC / "investor-profiles.json", MAI / "i18n" / "map-investor-profiles.json")
shutil.copytree(SRC / "fonts", DST / "fonts")

# rebuild founder pages, sitemap and slugs inside the copy, with the MAI base URL
code = (SRC / "build_pages.py").read_text()
code = re.sub(r'^BASE = .*$', f'BASE = "{BASE}"', code, count=1, flags=re.M)
code = code.replace("ROOT = Path(__file__).resolve().parent", f"ROOT = Path({str(DST)!r})")
code = code.replace("Female Founders Map</a>\n  <nav class=\"nav-links\" aria-label=\"Main\">",
                    "Female Founders Map</a>\n  <nav class=\"nav-links\" aria-label=\"Main\"><a href=\"../../../index.html\">Miss Angel Investor</a>")
exec(compile(code, "build_pages.py", "exec"), {"__name__": "__main__"})
code = (SRC / "build_investors.py").read_text()
code = re.sub(r'^BASE = .*$', f'BASE = "{BASE}"', code, count=1, flags=re.M)
code = code.replace("ROOT = Path(__file__).resolve().parent", f"ROOT = Path({str(DST)!r})")
code = code.replace('HOME_LINK = ""', 'HOME_LINK = "yes"')
code = code.replace('NOINDEX_THIN = ""', 'NOINDEX_THIN = "yes"')  # thin profiles: noindex on missangelinvestor.com (GEO audit, 2026-12-12)
exec(compile(code, "build_investors.py", "exec"), {"__name__": "__main__"})

# map header: link back to the MAI home
p = DST / "index.html"
s = p.read_text()
s = s.replace('<a class="wordmark" href="./">Angelica Carrillo</a>',
              '<a class="wordmark" href="../index.html">Angie Carrillo</a>', 1)
s = s.replace('<nav class="nav-links" aria-label="Main">',
              '<nav class="nav-links" aria-label="Main">\n   <a href="../index.html">Miss Angel Investor</a>', 1)
if "<link rel=\"canonical\"" not in s:
    s = s.replace("</title>", f"</title>\n<link rel=\"canonical\" href=\"{BASE}\">", 1)
p.write_text(s)

for f in ["founders-linkedin.json", "founders-websites.json", "fund-linkedin.json", "fund-websites.json", "people-linkedin.json", "investor-profiles.json", "robots.txt"]:
    (DST / f).unlink(missing_ok=True)

# Miss Angel Investor branding: load mai-theme.css last on every page
shutil.copy2(SRC / "mai-theme.css", DST / "mai-theme.css")
for h in DST.rglob("*.html"):
    rel = "../" * (len(h.relative_to(DST).parts) - 1)
    t = h.read_text()
    # top left reads "Miss Angel Investor" and goes to the MAI home; drop the now-duplicate nav link
    t = re.sub(r'<a class="wordmark" href="[^"]*">[^<]*</a>', f'<a class="wordmark" href="{rel}../index.html">Miss Angel Investor</a>', t, count=1)
    t = re.sub(r'\s*<a href="(\.\./)+index\.html">Miss Angel Investor</a>', "", t)
    if "mai-theme.css" not in t:
        h.write_text(t.replace("</head>", f'<link rel="stylesheet" href="{rel}mai-theme.css">\n</head>', 1))

# The same menu as the rest of missangelinvestor.com (Angie, 2026-11-21): quiz bar, Home, About, Work with me, Guides,
# Resources (Pitch decks, Founders Map), Newsletter, Subscribe. Own class names, so the map's styles are not touched.
MAI_NAV_CSS = """
.mai-announce{display:block;background:#0d3a1b;color:#fff;text-align:center;text-decoration:none;font-family:Jost,"Plus Jakarta Sans",system-ui,sans-serif;font-size:12px;letter-spacing:.14em;text-transform:uppercase;padding:10px 16px;line-height:1.4}
.mai-announce:hover{background:#1a6b30}
.mai-nav{position:sticky;top:0;z-index:60;background:rgba(255,255,255,.92);backdrop-filter:blur(12px);border-bottom:1px solid #e7e9e6;font-family:"Plus Jakarta Sans",system-ui,-apple-system,"Segoe UI",sans-serif}
.mai-nav-in{max-width:1180px;margin:0 auto;padding:12px clamp(20px,4vw,48px);display:flex;align-items:center;justify-content:space-between;gap:16px;position:relative}
.mai-brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:15px;text-decoration:none;white-space:nowrap;color:#111312}
.mai-brand img{width:30px;height:30px;border-radius:50%;object-fit:cover;object-position:50% 18%}
.mai-links{display:flex;align-items:center;gap:4px}
.mai-links a.l,.mai-drop summary{font-size:13.5px;color:#5d625f;text-decoration:none;padding:6px 12px;border-radius:999px}
.mai-links a.l:hover,.mai-drop summary:hover,.mai-drop[open] summary,.mai-drop.here summary{color:#111312;background:#f6f7f5}
.mai-drop{position:relative}.mai-drop summary{list-style:none;cursor:pointer;user-select:none}.mai-drop summary::-webkit-details-marker{display:none}
.mai-drop summary::after{content:"\\25BE";margin-left:6px;font-size:11px}
.mai-drop-panel{position:absolute;top:calc(100% + 8px);left:0;min-width:190px;background:#fff;border:1px solid #e7e9e6;border-radius:14px;padding:6px;display:grid;gap:2px;box-shadow:0 12px 30px rgba(0,0,0,.08);z-index:70}
.mai-drop-panel a{display:block;font-size:13.5px;color:#5d625f;text-decoration:none;border-radius:10px;padding:8px 12px;white-space:nowrap}
.mai-drop-panel a:hover,.mai-drop-panel a[aria-current]{color:#111312;background:#f6f7f5}
.mai-sub{margin-left:8px;display:inline-flex;align-items:center;background:#1a6b30;color:#fff!important;font-size:13px;font-weight:600;padding:8px 16px;border-radius:999px;text-decoration:none}
.mai-sub:hover{background:#0d3a1b}
.mai-menu-btn{display:none;background:none;border:1px solid #e7e9e6;border-radius:999px;font:inherit;font-size:13px;padding:7px 14px;cursor:pointer;color:#111312}
@media (max-width:860px){.mai-menu-btn{display:inline-block}.mai-links{display:none;position:absolute;top:100%;left:0;right:0;flex-direction:column;align-items:stretch;background:#fff;border-bottom:1px solid #e7e9e6;padding:10px clamp(20px,4vw,48px) 16px}.mai-links.open{display:flex}.mai-sub{margin:8px 0 0;justify-content:center}.mai-drop-panel{position:static;border:0;box-shadow:none;padding:0 0 0 12px;min-width:0}}
"""
MAI_NAV_HTML = """<a class="mai-announce" href="/quiz.html">Are you investor-ready? Take the free quiz · 15 questions →</a>
<header class="mai-nav">
 <div class="mai-nav-in">
  <a class="mai-brand" href="/"><img src="/images/angie-portrait.jpg" alt="">Angie Carrillo</a>
  <button class="mai-menu-btn" type="button" aria-expanded="false" aria-controls="mai-links">Menu</button>
  <nav class="mai-links" id="mai-links" aria-label="Main">
   <a class="l" href="/">Home</a> <a class="l" href="/about.html">About</a> <a class="l" href="/work-with-me.html">Work with me</a> <a class="l" href="/guides.html">Guides</a>
   <details class="mai-drop here"><summary>Resources</summary><div class="mai-drop-panel"><a href="/pitch-decks.html">Pitch decks</a><a href="/map/" aria-current="page">Founders Map</a></div></details>
   <a class="l" href="https://missangelinvestor.substack.com">Newsletter</a>
   <a class="mai-sub" href="/#subscribe">Subscribe →</a>
  </nav>
 </div>
</header>
<script>(function(){var b=document.querySelector(".mai-menu-btn"),n=document.getElementById("mai-links");if(b&&n)b.addEventListener("click",function(){var o=n.classList.toggle("open");b.setAttribute("aria-expanded",o);});document.addEventListener("click",function(e){document.querySelectorAll("details.mai-drop[open]").forEach(function(d){if(!d.contains(e.target))d.removeAttribute("open");});});})();</script>"""
(DST / "mai-nav.css").write_text(MAI_NAV_CSS)
_n = 0
for h in DST.rglob("*.html"):
    rel = "../" * (len(h.relative_to(DST).parts) - 1)
    t = h.read_text()
    t2, k = re.subn(r'<header class="nav">[\s\S]*?</header>', lambda m: MAI_NAV_HTML, t, count=1)
    if k:
        if "mai-nav.css" not in t2: t2 = t2.replace("</head>", f'<link rel="stylesheet" href="{rel}mai-nav.css">\n</head>', 1)
        h.write_text(t2); _n += 1
print("site menu added to", _n, "map pages")

# Disclaimer on every map page (Angie, 2026-12-07): the same line as the rest of missangelinvestor.com.
MAI_FINE = '<small class="mai-fine" style="display:block;margin-top:8px">Educational information only. This is not financial advice, legal advice or tax advice.</small>'
_f = 0
for h in DST.rglob("*.html"):
    t = h.read_text()
    if "mai-fine" in t: continue
    t2, k = re.subn(r'(<p class="closing">[^<]*</p>(?:<small>[\s\S]*?</small>)?)', lambda m: m.group(1) + MAI_FINE, t, count=1)
    if k: h.write_text(t2); _f += 1
print("disclaimer added to", _f, "map pages")

# The site's own build (build_site.py) writes the root robots.txt and the sitemap index that includes map/sitemap.xml.
# This script used to overwrite robots.txt with the map sitemap only; it no longer touches it. Run build_site.py after this.
print("synced to", DST)
