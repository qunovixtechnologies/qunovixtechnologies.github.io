"""Static blog builder for qunovixtech.com.

Source posts live in _blog/posts/*.md (underscore folders are not published by
GitHub Pages). Each file can hold several posts separated by a line containing
only `===POST===`. A post starts with a front-matter block:

    ---
    app: habitmotive                 # app slug from APPS below
    slug: how-long-does-it-take-to-form-a-habit
    title: How Long Does It Take to Form a Habit? What the Research Says
    seo_title: How Long to Form a Habit? (optional, <=60 chars for <title>)
    description: 150-160 character meta description.
    keyword: how long does it take to form a habit
    tags: Habits, Psychology
    shot: 3                          # screenshot number used for the hero/share image
    learn: point one | point two | point three
    ---
    Markdown body…

Body conventions:
  * `## How to …` followed by an ordered list whose items start with
    `**Step name.**` becomes HowTo structured data.
  * `## Key takeaways` renders as a highlighted box.
  * `## Frequently asked questions` followed by `### Question` + answer
    paragraphs becomes an accordion and FAQPage structured data.
  * `![alt](shot:N "caption")` embeds the app's Nth screenshot.
  * `[[app]]` inserts the app promo card at that spot (otherwise it is
    inserted automatically after the third section).

Run:  python _tools/build_blog.py
Outputs blog/…, assets/blog/*.webp and refreshes the blog part of sitemap.xml.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import math
import re
import sys
from pathlib import Path

import markdown
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://qunovixtech.com"
SRC = ROOT / "_blog" / "posts"
OUT = ROOT / "blog"
IMG_OUT = ROOT / "assets" / "blog"
PUBLISHED = "2026-11-23"

APPS = {
    "my-diary": dict(name="My Diary", full="My Diary: Daily Journal & Lock", icon="diary-icon.webp", bg="#EBD9F7", deep="#9B5DE5", pkg="com.qunovixtechnologies.mydiary", cat="Journaling", blurb="A private journal with fingerprint lock, mood tracking and optional Google Drive backup.", topic="Journaling tips, writing prompts and privacy guides from the team behind My Diary."),
    "to-do-list": dict(name="To Do List", full="To Do List: Tasks & Reminders", icon="todo-icon.webp", bg="#FFE0C7", deep="#E8641B", pkg="com.qunovixtechnologies.todolist", cat="Productivity", blurb="Tasks, lists, reminders and birthdays in one place, with a 15-day Recycle Bin.", topic="Planning methods, reminder tips and list ideas from the team behind To Do List."),
    "weighttrack": dict(name="WeightTrack", full="WeightTrack: Weight Tracker", icon="weight-icon.webp", bg="#D6EDC8", deep="#3E9B45", pkg="com.qunovixtechnologies.weighttrack", cat="Weight tracking", blurb="Log weigh-ins, see trends and weekly averages, and keep progress photos.", topic="Evidence-informed guides on weighing yourself, reading trends and staying consistent, from the team behind WeightTrack."),
    "bmi-calculator": dict(name="BMI Calculator", full="BMI Calculator", icon="bmi-icon.webp", bg="#C9EEE2", deep="#149C78", pkg="com.qunovixtechnologies.bmicalculator", cat="BMI & health", blurb="Instant BMI on a colour-coded gauge with your healthy weight range, using WHO or DGE standards.", topic="Clear explanations of BMI, healthy weight ranges and their limits, from the team behind BMI Calculator."),
    "financial-calculator-india": dict(name="FinCalc India", full="Finance Calculator: EMI & SIP", icon="fincalc-icon.webp", bg="#D3E2F5", deep="#1F5FC4", pkg="com.qunovixtechnologies.fincalcindia", cat="Personal finance", blurb="40+ Indian finance calculators: EMI, SIP, FD, RD, PPF, income tax, retirement and more.", topic="Plain-English guides to EMIs, SIPs, savings schemes and tax in India, from the team behind FinCalc India."),
    "block-trails": dict(name="Block Trails", full="Block Trails: Block Puzzle", icon="blocktrails-icon.webp", bg="#E2DDF8", deep="#5B3FD1", pkg="com.qunovixtechnologies.blocktrails", cat="Block puzzle", blurb="A relaxing 8×8 block puzzle with Classic, a 1,000-level Journey and a Daily Challenge.", topic="Block puzzle strategy, scoring tips and guides from the team behind Block Trails."),
    "amaze-blast": dict(name="Amaze Blast", full="Amaze Blast: Arrow Puzzle", icon="amazeblast-icon.webp", bg="#FFDAD3", deep="#E0362C", pkg="com.qunovixtechnologies.arrownest", cat="Arrow puzzle", blurb="Tap arrows off the board in the right order to clear thousands of handcrafted mazes.", topic="Arrow puzzle strategy and logic-game guides from the team behind Amaze Blast."),
    "english-to-hindi-translator": dict(name="English To Hindi", full="English To Hindi Translator", icon="translator-icon.webp", bg="#FBEAC0", deep="#C98500", pkg="com.qunovixtechnologies.englishtoHinditranslator", cat="Hindi & translation", blurb="Translate text, voice, conversations and photos between English and Hindi.", topic="Hindi phrases, translation tips and language guides from the team behind English To Hindi Translator."),
    "kids-english": dict(name="KidsEnglish", full="Kids English", icon="kidsenglish-icon.webp", bg="#FCDDEA", deep="#D4407F", pkg="com.qunovixtechnologies.kidsenglish", cat="Kids learning", blurb="First English words for little ones, with pictures, sounds, games and colouring.", topic="Practical ideas for teaching young children English, from the team behind KidsEnglish."),
    "habitmotive": dict(name="HabitMotive", full="HabitMotive: Habit Tracker", icon="habitmotive-icon.webp", bg="#E7E0F7", deep="#7C5CC4", pkg="com.qunovixtechnologies.habit_loop", cat="Habits", blurb="Habits, tasks, mood, money, focus and a journal in one calm, ad-free app.", topic="Habit science, routines, focus and mood-tracking guides from the team behind HabitMotive."),
    "lensdesk": dict(name="LensDesk", full="LensDesk-Photographer Calendar", icon="lensdesk-icon.webp", bg="#DCDDFB", deep="#4F46E5", pkg="com.qunovixtechnologies.lensdesk", cat="Photography business", blurb="A booking calendar for photographers: shoots, clients, payments and reminders.", topic="Booking, client and payment guides for working photographers, from the team behind LensDesk."),
    "color-flow": dict(name="Color Flow", full="Color Flow - Water Sort Puzzle", icon="colorflow-icon.webp", bg="#CDEFF7", deep="#0A8FB8", pkg="com.qunovixtechnologies.colorflow", cat="Water sort puzzle", blurb="Pour and sort coloured water until every bottle holds one shade.", topic="Water sort strategy, tips and puzzle guides from the team behind Color Flow."),
    "arcnotch": dict(name="ArcNotch", full="Arc Notch: Touch The Notch", icon="arcnotch-icon.webp", bg="#FBE3D6", deep="#E8541E", pkg="com.qunovixtechnologies.arcnotch", cat="Notch & shortcuts", blurb="Tap, double-tap, long-press or swipe your camera cutout to run 56 quick actions.", topic="Guides to notch gestures, Android shortcuts, permissions and battery settings, from the team behind ArcNotch."),
    "tile-marveller": dict(name="Tile Marveller", full="Tile Marveller: Match Puzzle", icon="tilemarveller-icon.webp", bg="#FFF0C2", deep="#D98A00", pkg="com.qunovixtechnologies.tilemarveller", cat="Tile matching", blurb="Match three tiles, clear layered boards and collect world landmarks, offline.", topic="Triple tile match strategy, booster tips and puzzle guides from the team behind Tile Marveller."),
}
APP_ORDER = list(APPS)

# privacy policy and terms page for each app (used for site footers)
POLICIES = {
    "my-diary": ("privacy_policy_mydiary.html", "terms_and_conditions_mydiary.html"),
    "to-do-list": ("privacy_policy_todolist.html", "terms_and_conditions_todolist.html"),
    "weighttrack": ("privacy_policy_weightrack.html", "terms_and_conditions_weightrack.html"),
    "bmi-calculator": ("privacy_policy_bmi_calculator.html", "terms_and_conditions_bmi_calculator.html"),
    "financial-calculator-india": ("privacy_policy.html", "terms_and_conditions.html"),
    "block-trails": ("privacy_policy_blocktrails.html", "terms_and_conditions_blocktrails.html"),
    "amaze-blast": ("privacy_policy_arrownest.html", "terms_and_conditions_arrownest.html"),
    "english-to-hindi-translator": ("privacy_policy_EnglishToHindiTranslator.html", "terms_and_conditions_EnglishToHindiTranslator.html"),
    "kids-english": ("privacy_policy_kidsenglish.html", "terms_and_conditions_kidsenglish.html"),
    "habitmotive": ("privacy_policy_habitloop.html", "terms_and_conditions_habitloop.html"),
    "lensdesk": ("privacy_policy_lensedesk.html", "terms_and_conditions_lensedesk.html"),
    "color-flow": ("privacy_policy_colorflow.html", "terms_and_conditions_colorflow.html"),
    "arcnotch": ("privacy_policy_arcnotch.html", "terms_and_conditions_arcnotch.html"),
    "tile-marveller": ("privacy_policy_tilemarveller.html", "terms_and_conditions_tilemarveller.html"),
}
# short names used in site footers
SHORT = {"financial-calculator-india": "FinCalc India", "english-to-hindi-translator": "English To Hindi"}

BRAND = '<svg class="brand-mark" viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="15" fill="#17140F"/><circle cx="15" cy="15" r="7.2" fill="none" stroke="#F3EEE4" stroke-width="2.6"/><path d="M18.6 18.6 24 24" stroke="#FF4F1F" stroke-width="3" stroke-linecap="round"/></svg>'
PLAY_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3.6 2.2 13.4 12l-9.8 9.8c-.4-.2-.6-.6-.6-1.1V3.3c0-.5.2-.9.6-1.1Z" fill="#00D7FE"/><path d="m16.8 8.6-3.4 3.4-9.8-9.8c.3-.2.8-.2 1.2 0l12 6.4Z" fill="#00F076"/><path d="m16.8 15.4-12 6.4c-.4.2-.9.2-1.2 0l9.8-9.8 3.4 3.4Z" fill="#FF3A44"/><path d="m20.4 13.3-3.6 2.1-3.4-3.4 3.4-3.4 3.6 2.1c.9.6.9 2 0 2.6Z" fill="#FFD500"/></svg>'
ARROW = '<svg viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M3 8h10M9 4l4 4-4 4" stroke="currentColor" stroke-width="1.6"/></svg>'
EXT = '<svg viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M4 12 12 4M5.5 4H12v6.5" stroke="currentColor" stroke-width="1.6"/></svg>'
FONTS = '<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,300..800;1,9..144,300..800&family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@400;500&display=swap" rel="stylesheet">'
ORG = {"@type": "Organization", "name": "Qunovix Technologies", "url": SITE + "/",
       "logo": {"@type": "ImageObject", "url": SITE + "/favicon.png"}}


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def play_url(app):
    return f"https://play.google.com/store/apps/details?id={APPS[app]['pkg']}"


def shots(app):
    d = ROOT / "assets" / "apps" / app
    return sorted(int(p.stem.split("-")[1]) for p in d.glob("shot-*.webp"))


# ───────────────────────── parsing ─────────────────────────
def parse_file(path: Path):
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    for chunk in re.split(r"^===POST===\s*$", text, flags=re.M):
        chunk = chunk.strip()
        if not chunk:
            continue
        m = re.match(r"---\n(.*?)\n---\n(.*)", chunk, flags=re.S)
        if not m:
            sys.exit(f"{path}: post without front matter")
        meta = {}
        for line in m.group(1).splitlines():
            if line.strip():
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        meta["body"] = m.group(2).strip()
        meta["src"] = path.name
        yield meta


def validate(p):
    for k in ("app", "slug", "title", "description", "keyword", "learn"):
        if not p.get(k):
            sys.exit(f"{p.get('slug') or p['src']}: missing {k}")
    if p["app"] not in APPS:
        sys.exit(f"{p['slug']}: unknown app {p['app']}")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", p["slug"]):
        sys.exit(f"bad slug {p['slug']}")
    n = len(p["description"])
    if not 110 <= n <= 160:
        print(f"  ! {p['slug']}: description is {n} chars")


# ───────────────────────── markdown → html ─────────────────────────
def split_sections(body: str):
    """Return (main_md, takeaways_md, faq list[(q, a_md)])."""
    takeaways, faq = "", []
    m = re.search(r"^## Frequently asked questions\s*$", body, flags=re.M)
    if m:
        faq_md = body[m.end():]
        body = body[:m.start()]
        parts = re.split(r"^### (.+)$", faq_md, flags=re.M)
        for i in range(1, len(parts), 2):
            faq.append((parts[i].strip(), parts[i + 1].strip()))
    m = re.search(r"^## Key takeaways\s*$(.*?)(?=^## |\Z)", body, flags=re.M | re.S)
    if m:
        takeaways = m.group(1).strip()
        body = body[:m.start()] + body[m.end():]
    return body.strip(), takeaways, faq


def find_howto(body: str):
    m = re.search(r"^## (How to [^\n]+)\n+((?:\d+\. .+\n?)+)", body, flags=re.M)
    if not m:
        return None
    steps = []
    for line in m.group(2).strip().splitlines():
        s = re.match(r"\d+\. \*\*(.+?)\*\*\s*(.*)", line)
        if s:
            steps.append((s.group(1).rstrip(".:"), strip_md(s.group(2))))
    return (m.group(1), steps) if len(steps) >= 3 else None


def strip_md(s: str) -> str:
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[*_`]", "", s)
    return re.sub(r"\s+", " ", s).strip()


MD = markdown.Markdown(extensions=["tables", "toc", "sane_lists", "attr_list"],
                       extension_configs={"toc": {"permalink": False}})


def md(s: str) -> str:
    MD.reset()
    return MD.convert(s)


def render_body(p) -> str:
    app = p["app"]
    body = p["main_md"]

    def shot(m):
        alt, n, cap = m.group(1), int(m.group(2)), m.group(3)
        if n not in shots(app):
            sys.exit(f"{p['slug']}: screenshot {n} missing for {app}")
        cap_html = f"<figcaption>{esc(cap)}</figcaption>" if cap else ""
        with Image.open(ROOT / "assets" / "apps" / app / f"shot-{n}.webp") as im:
            w, h = im.size
        cls = "b-shot wide" if w > h else "b-shot"
        return (f'\n<figure class="{cls}"><img src="/assets/apps/{app}/shot-{n}.webp" alt="{esc(alt)}" '
                f'loading="lazy" width="{w}" height="{h}">{cap_html}</figure>\n')

    body = re.sub(r'!\[([^\]]*)\]\(shot:(\d+)(?: "([^"]*)")?\)', shot, body)
    if "[[app]]" not in body:
        heads = [m.start() for m in re.finditer(r"^## ", body, flags=re.M)]
        if len(heads) >= 4:
            body = body[:heads[3]] + "[[app]]\n\n" + body[heads[3]:]
        else:
            body += "\n\n[[app]]"
    out = md(body)
    out = out.replace("<p>[[app]]</p>", app_card(app))
    out = re.sub(r"<table>", '<div class="b-table"><table>', out)
    out = out.replace("</table>", "</table></div>")
    # external links open in new tab
    out = re.sub(r'<a href="(https?://(?!qunovixtech\.com)[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', out)
    return out


def app_card(app):
    a = APPS[app]
    return (f'<aside class="b-app" style="--app:{a["bg"]};--app-deep:{a["deep"]}">'
            f'<img src="/assets/apps/{a["icon"]}" alt="{esc(a["name"])} app icon" width="72" height="72" loading="lazy">'
            f'<div><span class="mono">From the makers of this guide</span><b>{esc(a["full"])}</b><p>{esc(a["blurb"])}</p>'
            f'<div class="b-app-cta"><a class="play-btn" href="{play_url(app)}" target="_blank" rel="noopener">{PLAY_SVG}<span><small>Get it on</small><b>Google Play</b></span></a>'
            f'<a class="text-link" href="/apps/{app}/">About {esc(a["name"])}</a></div></div></aside>')


# ───────────────────────── share images ─────────────────────────
FONT_DIR = Path("C:/Windows/Fonts")


def font(name, size):
    for n in name:
        f = FONT_DIR / n
        if f.exists():
            return ImageFont.truetype(str(f), size)
    return ImageFont.load_default()


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def wrap(draw, text, fnt, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def make_image(p):
    app, a = p["app"], APPS[p["app"]]
    out = IMG_OUT / f"{p['slug']}.webp"
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), hexrgb(a["bg"]))
    d = ImageDraw.Draw(im)
    deep = hexrgb(a["deep"])
    # soft accent circle
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse((760, -160, 1360, 440), fill=90)
    im.paste(Image.new("RGB", (W, H), deep), (0, 0), glow.filter(ImageFilter.GaussianBlur(60)))
    # screenshot
    n = int(p.get("shot") or shots(app)[0])
    sh = Image.open(ROOT / "assets/apps" / app / f"shot-{n}.webp").convert("RGB")
    if sh.width > sh.height:  # landscape screenshot: fit by width, centre vertically
        sh = sh.resize((560, round(sh.height * 560 / sh.width)))
    else:
        sh = sh.resize((round(sh.width * 560 / sh.height), 560))
    sh_h = sh.height
    top = (H - sh_h) // 2
    mask = Image.new("L", sh.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, sh.width, sh.height), radius=28, fill=255)
    x = W - sh.width - 70
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).rounded_rectangle((x + 6, top + 13, x + sh.width + 6, top + sh_h + 23), radius=30, fill=120)
    im.paste((23, 20, 15), (0, 0), shadow.filter(ImageFilter.GaussianBlur(18)))
    im.paste(sh, (x, top), mask)
    # icon + label
    ic = Image.open(ROOT / "assets/apps" / a["icon"]).convert("RGBA").resize((64, 64))
    im.paste(ic, (64, 60), ic)
    lab = font(["arialbd.ttf"], 22)
    d.text((146, 70), a["name"].upper() + "  ·  GUIDE", font=lab, fill=deep)
    # title
    maxw = x - 64 - 50
    for size in (60, 54, 48, 44, 40, 36):
        tf = font(["georgiab.ttf", "georgia.ttf"], size)
        lines = wrap(d, p["title"], tf, maxw)
        if len(lines) <= 5:
            break
    y = 170
    for ln in lines:
        d.text((64, y), ln, font=tf, fill=(23, 20, 15))
        y += int(size * 1.18)
    d.text((64, H - 70), "qunovixtech.com/blog", font=font(["arial.ttf"], 22), fill=(74, 68, 58))
    im.save(out, "WEBP", quality=80, method=6)


# ───────────────────────── page chrome ─────────────────────────
def head(title, desc, canonical, og_type="website", image=None, extra=""):
    img = image or f"{SITE}/preview.png"
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<meta name="theme-color" content="#F3EEE4">
<link rel="canonical" href="{canonical}">
<link rel="icon" type="image/png" href="/assets/favicon.png">
<link rel="alternate" type="application/rss+xml" title="Qunovix Blog" href="{SITE}/blog/feed.xml">
<meta property="og:site_name" content="Qunovix Technologies">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{img}">
{extra}{FONTS}
<link rel="stylesheet" href="/assets/css/site.css">
<link rel="stylesheet" href="/assets/css/blog.css">
</head>'''


NAV = f'''<a class="skip" href="#main">Skip to content</a>
<header class="nav" id="nav">
  <div class="wrap">
    <a class="brand" href="/" aria-label="Qunovix Technologies home">{BRAND}Qunovix</a>
    <ul class="nav-links" id="navLinks">
      <li><a href="/#apps">Apps</a></li>
      <li><a href="/blog/">Blog</a></li>
      <li><a href="/blog/#topics">Topics</a></li>
      <li><a href="/#contact">Contact</a></li>
    </ul>
    <a class="btn btn-ink btn-sm nav-cta" href="https://play.google.com/store/apps/dev?id=5468107790361250261" target="_blank" rel="noopener">All apps on Google Play {EXT}</a>
    <button class="menu-btn" id="menuBtn" aria-label="Open menu" aria-expanded="false" aria-controls="navLinks"><span></span><span></span><span></span></button>
  </div>
</header>'''


def footer():
    apps = "".join(f'<li><a href="/apps/{s}/">{esc(APPS[s]["name"])}</a></li>' for s in APP_ORDER)
    topics = "".join(f'<li><a href="/blog/topic/{s}/">{esc(APPS[s]["cat"])}</a></li>' for s in APP_ORDER)
    return f'''<footer>
  <div class="wrap">
    <div class="foot-grid">
      <div>
        <a class="brand" href="/">{BRAND}Qunovix Technologies</a>
        <p class="foot-about">An independent studio in Pune, India, making useful Android apps for everyday life.</p>
      </div>
      <div><h5>Apps</h5><ul>{apps}</ul></div>
      <div><h5>Blog topics</h5><ul>{topics}</ul></div>
      <div><h5>Company</h5><ul><li><a href="/blog/">Blog</a></li><li><a href="/blog/feed.xml">RSS feed</a></li><li><a href="/#promise">Our promise</a></li><li><a href="mailto:qunovixtechnologies@gmail.com">Contact</a></li></ul></div>
    </div>
    <div class="wordmark" aria-hidden="true">Qunovix</div>
    <div class="foot-bottom">
      <span>© <span id="yr">2026</span> Qunovix Technologies. Made in Pune, India.</span>
      <span>Android and Google Play are trademarks of Google LLC.</span>
    </div>
  </div>
</footer>
<script src="/assets/js/site.js" defer></script>
</body>
</html>
'''


def fmt_date(iso):
    return dt.date.fromisoformat(iso).strftime("%b %d, %Y").replace(" 0", " ")


def card(p, lazy=True, cls=""):
    a = APPS[p["app"]]
    return (f'<a class="b-card{cls}" href="/blog/{p["slug"]}/" style="--app:{a["bg"]};--app-deep:{a["deep"]}">'
            f'<img src="/assets/blog/{p["slug"]}.webp" alt="" width="1200" height="630"{" loading=\"lazy\"" if lazy else ""}>'
            f'<div class="b-card-body"><span class="b-chip"><i></i>{esc(a["cat"])}</span>'
            f'<h3>{esc(p["title"])}</h3><p>{esc(p["description"])}</p>'
            f'<span class="b-meta mono">{fmt_date(p["date"])} · {p["mins"]} min read</span></div></a>')


def ld(obj):
    return f'<script type="application/ld+json">\n{json.dumps(obj, ensure_ascii=False, indent=1)}\n</script>\n'


# ───────────────────────── post page ─────────────────────────
def post_page(p, posts):
    app, a = p["app"], APPS[p["app"]]
    url = f"{SITE}/blog/{p['slug']}/"
    img = f"{SITE}/assets/blog/{p['slug']}.webp"
    title_tag = p.get("seo_title") or p["title"]
    if len(title_tag) <= 48:
        title_tag += " | Qunovix"
    tags = [t.strip() for t in p.get("tags", "").split(",") if t.strip()]
    article = {
        "@context": "https://schema.org", "@type": "BlogPosting",
        "headline": p["title"][:110], "description": p["description"],
        "image": {"@type": "ImageObject", "url": img, "width": 1200, "height": 630},
        "datePublished": p["date"] + "T09:00:00+05:30", "dateModified": p["date"] + "T09:00:00+05:30",
        "author": {"@type": "Organization", "name": "Qunovix Technologies", "url": SITE + "/"},
        "publisher": ORG, "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "keywords": ", ".join([p["keyword"]] + tags), "articleSection": a["cat"],
        "wordCount": p["words"], "inLanguage": "en",
        "about": {"@type": "SoftwareApplication", "name": a["full"], "operatingSystem": "Android",
                  "url": f"{SITE}/apps/{app}/", "sameAs": play_url(app)},
    }
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": "Blog", "item": SITE + "/blog/"},
        {"@type": "ListItem", "position": 3, "name": a["cat"], "item": f"{SITE}/blog/topic/{app}/"},
        {"@type": "ListItem", "position": 4, "name": p["title"], "item": url}]}
    lds = ld(article) + ld(crumbs)
    if p["faq"]:
        lds += ld({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip_md(ans)}} for q, ans in p["faq"]]})
    if p["howto"]:
        name, steps = p["howto"]
        lds += ld({"@context": "https://schema.org", "@type": "HowTo", "name": name, "image": img,
                   "step": [{"@type": "HowToStep", "position": i + 1, "name": s, "text": t} for i, (s, t) in enumerate(steps)]})
    extra = (f'<meta property="article:published_time" content="{p["date"]}T09:00:00+05:30">\n'
             f'<meta property="article:modified_time" content="{p["date"]}T09:00:00+05:30">\n'
             f'<meta property="article:section" content="{esc(a["cat"])}">\n'
             + "".join(f'<meta property="article:tag" content="{esc(t)}">\n' for t in tags) + lds)

    toc = "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t in p["toc"])
    learn = "".join(f"<li>{esc(x.strip())}</li>" for x in p["learn"].split("|"))
    take = f'<section class="b-take" aria-labelledby="key-takeaways"><h2 id="key-takeaways">Key takeaways</h2>{md(p["take_md"])}</section>' if p["take_md"] else ""
    faq = ""
    if p["faq"]:
        items = "".join(f'<details><summary>{esc(q)}</summary><div>{md(ans)}</div></details>' for q, ans in p["faq"])
        faq = f'<section class="b-faq" aria-labelledby="faq"><h2 id="faq">Frequently asked questions</h2><div class="faq">{items}</div></section>'
    same = [q for q in posts if q["app"] == app and q["slug"] != p["slug"]]
    idx = [q["slug"] for q in posts if q["app"] == app].index(p["slug"])
    related = (same[idx:] + same[:idx])[:3]
    others = [q for q in posts if q["app"] != app]
    if others:
        related.append(others[(sum(map(ord, p["slug"])) % len(others))])

    return f'''{head(title_tag, p["description"], url, "article", img, extra)}
<body class="blog" style="--app:{a["bg"]};--app-deep:{a["deep"]}">
{NAV}
<main id="main">
<article class="b-post">
  <header class="b-head wrap">
    <nav class="crumbs mono" aria-label="Breadcrumb"><a href="/">Home</a><span>/</span><a href="/blog/">Blog</a><span>/</span><a href="/blog/topic/{app}/">{esc(a["cat"])}</a></nav>
    <a class="b-chip" href="/blog/topic/{app}/"><i></i>{esc(a["cat"])}</a>
    <h1>{esc(p["title"])}</h1>
    <p class="b-dek">{esc(p["description"])}</p>
    <div class="b-byline mono"><span>By Qunovix Team</span><span>Published <time datetime="{p["date"]}">{fmt_date(p["date"])}</time></span><span>{p["mins"]} min read</span></div>
    <figure class="b-hero"><img src="/assets/blog/{p["slug"]}.webp" alt="{esc(p["title"])}" width="1200" height="630" fetchpriority="high"></figure>
  </header>
  <div class="b-layout wrap">
    <aside class="b-side">
      <nav class="b-toc" aria-label="On this page"><span class="mono">On this page</span><ol>{toc}{"<li><a href=\"#key-takeaways\">Key takeaways</a></li>" if take else ""}{"<li><a href=\"#faq\">FAQ</a></li>" if faq else ""}</ol></nav>
      <a class="b-side-app" href="/apps/{app}/"><img src="/assets/apps/{a["icon"]}" alt="" width="48" height="48" loading="lazy"><span><b>{esc(a["name"])}</b><small>Free on Google Play</small></span></a>
    </aside>
    <div class="b-body">
      <div class="b-learn"><span class="mono">What you'll learn</span><ul>{learn}</ul></div>
      <div class="prose">{p["html"]}</div>
      {take}
      {faq}
      <div class="b-author"><img src="/favicon.png" alt="" width="56" height="56" loading="lazy"><div><b>Written by the Qunovix team</b><p>We're an independent app studio in Pune, India. We build {esc(a["full"])} and write these guides from what we learn making it and from the questions our users send us. Spotted an error? Email <a href="mailto:qunovixtechnologies@gmail.com?subject={esc(p["title"])}">qunovixtechnologies@gmail.com</a>.</p></div></div>
    </div>
  </div>
</article>
<section class="sec b-related">
  <div class="wrap">
    <div class="sec-head"><div class="sec-num">Keep reading</div><h2>Related <em>guides.</em></h2></div>
    <div class="b-grid">{"".join(card(q) for q in related)}</div>
  </div>
</section>
</main>
{footer()}'''


# ───────────────────────── listing pages ─────────────────────────
def chips(active=None):
    out = [f'<a class="b-filter{" on" if active is None else ""}" href="/blog/">All guides</a>']
    for s in APP_ORDER:
        a = APPS[s]
        out.append(f'<a class="b-filter{" on" if active == s else ""}" href="/blog/topic/{s}/" style="--app-deep:{a["deep"]}"><i></i>{esc(a["cat"])}</a>')
    return '<nav class="b-filters" id="topics" aria-label="Blog topics">' + "".join(out) + "</nav>"


def index_page(posts):
    url = SITE + "/blog/"
    title = "Qunovix Blog: Guides for Everyday Apps and Puzzle Games"
    desc = "Practical guides on journaling, habits, to-do lists, weight and BMI, Indian personal finance, Hindi, kids' learning, photography bookings and puzzle game strategy."
    feat = [posts[i] for i in range(0, len(posts), max(1, len(posts) // 2))][:2]
    lds = ld({"@context": "https://schema.org", "@type": "Blog", "name": "Qunovix Blog", "url": url, "description": desc,
              "publisher": ORG, "blogPost": [{"@type": "BlogPosting", "headline": p["title"], "url": f"{SITE}/blog/{p['slug']}/",
                                              "datePublished": p["date"]} for p in posts]})
    lds += ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": "Blog", "item": url}]})
    sections = []
    for s in APP_ORDER:
        ps = [p for p in posts if p["app"] == s]
        a = APPS[s]
        sections.append(f'''<section class="b-topic" id="{s}" style="--app:{a["bg"]};--app-deep:{a["deep"]}">
      <div class="b-topic-head"><img src="/assets/apps/{a["icon"]}" alt="" width="56" height="56" loading="lazy"><div><h2>{esc(a["cat"])}</h2><p>{esc(a["topic"])}</p></div><a class="text-link" href="/blog/topic/{s}/">All {len(ps)} guides</a></div>
      <div class="b-grid">{"".join(card(p) for p in ps[:3])}</div>
    </section>''')
    return f'''{head(title, desc, url, extra=lds)}
<body class="blog">
{NAV}
<main id="main">
<section class="b-index-head">
  <div class="wrap">
    <nav class="crumbs mono" aria-label="Breadcrumb"><a href="/">Home</a><span>/</span><span aria-current="page">Blog</span></nav>
    <h1>The Qunovix <em>Blog.</em></h1>
    <p class="b-dek">Practical, plain-English guides from the team behind {len(APPS)} Android apps and games: journaling, habits, planning, health, money, language, learning, photography and puzzles.</p>
    {chips()}
  </div>
</section>
<section class="b-featured wrap" aria-label="Featured guides">{"".join(card(p, lazy=False, cls=" feat") for p in feat)}</section>
<div class="wrap b-topics">
    {"".join(sections)}
</div>
</main>
{footer()}'''


def topic_page(app, posts):
    a = APPS[app]
    ps = [p for p in posts if p["app"] == app]
    url = f"{SITE}/blog/topic/{app}/"
    title = f"{a['cat']} Guides & Tips | Qunovix Blog"
    desc = a["topic"] + f" {len(ps)} in-depth articles."
    lds = ld({"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{a['cat']} guides", "url": url,
              "description": desc, "publisher": ORG,
              "mainEntity": {"@type": "ItemList", "itemListElement": [
                  {"@type": "ListItem", "position": i + 1, "url": f"{SITE}/blog/{p['slug']}/", "name": p["title"]} for i, p in enumerate(ps)]}})
    lds += ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": "Blog", "item": SITE + "/blog/"},
        {"@type": "ListItem", "position": 3, "name": a["cat"], "item": url}]})
    return f'''{head(title, desc, url, image=f"{SITE}/assets/blog/{ps[0]['slug']}.webp", extra=lds)}
<body class="blog" style="--app:{a["bg"]};--app-deep:{a["deep"]}">
{NAV}
<main id="main">
<section class="b-index-head">
  <div class="wrap">
    <nav class="crumbs mono" aria-label="Breadcrumb"><a href="/">Home</a><span>/</span><a href="/blog/">Blog</a><span>/</span><span aria-current="page">{esc(a["cat"])}</span></nav>
    <h1>{esc(a["cat"])} <em>guides.</em></h1>
    <p class="b-dek">{esc(a["topic"])}</p>
    {chips(app)}
  </div>
</section>
<div class="wrap">
  <div class="b-grid b-grid-all">{"".join(card(p, lazy=i > 2) for i, p in enumerate(ps))}</div>
  {app_card(app)}
</div>
</main>
{footer()}'''


def feed(posts):
    items = "".join(f'''  <item>
    <title>{esc(p["title"])}</title>
    <link>{SITE}/blog/{p["slug"]}/</link>
    <guid isPermaLink="true">{SITE}/blog/{p["slug"]}/</guid>
    <pubDate>{dt.datetime.fromisoformat(p["date"] + "T09:00:00+05:30").strftime("%a, %d %b %Y %H:%M:%S +0530")}</pubDate>
    <category>{esc(APPS[p["app"]]["cat"])}</category>
    <description>{esc(p["description"])}</description>
  </item>
''' for p in posts)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>Qunovix Blog</title>
  <link>{SITE}/blog/</link>
  <atom:link href="{SITE}/blog/feed.xml" rel="self" type="application/rss+xml"/>
  <description>Guides from Qunovix Technologies, makers of everyday Android apps and puzzle games.</description>
  <language>en</language>
{items}</channel>
</rss>
'''


def update_sitemap(posts):
    f = ROOT / "sitemap.xml"
    s = f.read_text(encoding="utf-8")
    s = re.sub(r"\n  <!-- blog:start -->.*?<!-- blog:end -->", "", s, flags=re.S)

    def u(loc, prio, imgs=()):
        im = "".join(f"    <image:image><image:loc>{i}</image:loc></image:image>\n" for i in imgs)
        return f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{PUBLISHED}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>{prio}</priority>\n{im}  </url>\n"

    block = u(SITE + "/blog/", "0.8")
    block += "".join(u(f"{SITE}/blog/topic/{s}/", "0.6") for s in APP_ORDER)
    block += "".join(u(f"{SITE}/blog/{p['slug']}/", "0.7", [f"{SITE}/assets/blog/{p['slug']}.webp"]) for p in posts)
    s = s.replace("</urlset>", "  <!-- blog:start -->\n" + block + "  <!-- blog:end -->\n</urlset>")
    f.write_text(s, encoding="utf-8", newline="\n")


def _replace_block(s, name, html_block, anchor, before=True):
    """Insert or refresh a marked block. Returns new text."""
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    block = f"{start}\n{html_block}\n{end}\n"
    if start in s:
        return re.sub(re.escape(start) + r".*?" + re.escape(end) + r"\n?", lambda m: block, s, flags=re.S)
    if anchor not in s:
        sys.exit(f"anchor not found for {name}: {anchor[:40]}")
    return s.replace(anchor, block + anchor if before else anchor + block, 1)


def inject_site(posts):
    """Link the blog from the homepage and every app page."""
    css = '<link rel="stylesheet" href="/assets/css/blog.css">'
    # homepage
    f = ROOT / "index.html"
    s = f.read_text(encoding="utf-8")
    if css not in s:
        s = s.replace('<link rel="stylesheet" href="assets/css/site.css">', '<link rel="stylesheet" href="assets/css/site.css">\n' + css, 1)
    if '<li><a href="blog/">Blog</a></li>' not in s:
        s = s.replace('<li><a href="#next">Workbench</a></li>', '<li><a href="#next">Workbench</a></li>\n      <li><a href="blog/">Blog</a></li>', 1)
    picks = [next(p for p in posts if p["app"] == a) for a in APP_ORDER][:6]
    strip = f'''<section class="sec blog-strip" id="journal">
  <div class="wrap">
    <div class="sec-head">
      <div class="sec-num rv">(04) — From the blog</div>
      <h2 class="rv d1">Guides from <em>the workbench.</em></h2>
      <p class="rv d2">{len(posts)} practical guides on journaling, habits, planning, health, money, Hindi, kids' learning, photography and puzzles.</p>
    </div>
    <div class="b-grid">{"".join(card(p) for p in picks)}</div>
    <a class="btn btn-ink more-link" href="blog/">Read all guides {ARROW}</a>
  </div>
</section>'''
    s = _replace_block(s, "blog-strip", strip, "<!-- ───── Contact ───── -->")
    s = s.replace('<div class="mono rv">(04) — Say hello</div>', '<div class="mono rv">(05) — Say hello</div>')
    f.write_text(s, encoding="utf-8", newline="\n")
    # app pages
    for app in APP_ORDER:
        f = ROOT / "apps" / app / "index.html"
        s = f.read_text(encoding="utf-8")
        if css not in s:
            s = s.replace('<link rel="stylesheet" href="../../assets/css/site.css">', '<link rel="stylesheet" href="../../assets/css/site.css">\n' + css, 1)
        if 'href="#guides"' not in s:
            s = s.replace('<li><a href="#faq">FAQ</a></li>', '<li><a href="#faq">FAQ</a></li>\n      <li><a href="#guides">Guides</a></li>', 1)
        ps = [p for p in posts if p["app"] == app]
        a = APPS[app]
        sec = f'''<section class="sec blog-strip" id="guides">
  <div class="wrap">
    <div class="sec-head">
      <div class="sec-num rv">Guides &amp; tips</div>
      <h2 class="rv d1">From the <em>blog.</em></h2>
      <p class="rv d2">{esc(a["topic"])}</p>
    </div>
    <div class="b-grid">{"".join(card(p) for p in ps[:3])}</div>
    <a class="btn btn-ink more-link" href="/blog/topic/{app}/">All {len(ps)} {esc(a["cat"].lower())} guides {ARROW}</a>
  </div>
</section>'''
        s = _replace_block(s, "blog-guides", sec, '<section class="sec" id="more">')
        f.write_text(s, encoding="utf-8", newline="\n")
    # footer link to the blog, and app / policy / terms lists, on homepage and app pages
    tm = "<span>Android and Google Play are trademarks of Google LLC.</span>"
    nm = lambda a: SHORT.get(a, APPS[a]["name"])
    cols = {
        "Apps": "".join(f'<li><a href="/apps/{a}/">{esc(nm(a))}</a></li>' for a in APP_ORDER),
        "Privacy policies": "".join(f'<li><a href="/{POLICIES[a][0]}">{esc(nm(a))}</a></li>' for a in APP_ORDER),
        "Terms": "".join(f'<li><a href="/{POLICIES[a][1]}">{esc(nm(a))}</a></li>' for a in APP_ORDER),
    }
    for f in [ROOT / "index.html"] + [ROOT / "apps" / a / "index.html" for a in APP_ORDER]:
        s = f.read_text(encoding="utf-8")
        for h, items in cols.items():
            s = re.sub(rf"(<h5>{h}</h5>\s*<ul>).*?(\s*</ul>)", lambda m: m.group(1) + items + m.group(2), s, count=1, flags=re.S)
        f.write_text(s, encoding="utf-8", newline="\n")
        if 'class="foot-blog"' not in s:
            s = s.replace(tm, '<span class="foot-blog"><a href="/blog/">Blog</a> · <a href="/blog/feed.xml">RSS</a></span>\n      ' + tm, 1)
            f.write_text(s, encoding="utf-8", newline="\n")


def check_links(posts):
    """Fail on internal links that point nowhere."""
    slugs = {p["slug"] for p in posts}
    bad = []
    for p in posts:
        for href in re.findall(r'href="(/[^"#]*)', p["html"]):
            if href.startswith("/blog/"):
                parts = href.strip("/").split("/")
                ok = (len(parts) == 1) or (parts[1] in slugs) or (parts[1] == "topic" and len(parts) > 2 and parts[2] in APPS)
            else:
                ok = (ROOT / href.lstrip("/")).exists()
            if not ok:
                bad.append(f"{p['slug']}: {href}")
    if bad:
        sys.exit("Broken internal links:\n  " + "\n  ".join(bad))


def main(images=True):
    posts = []
    for f in sorted(SRC.glob("*.md")):
        posts.extend(parse_file(f))
    seen = set()
    for p in posts:
        validate(p)
        if p["slug"] in seen:
            sys.exit(f"duplicate slug {p['slug']}")
        seen.add(p["slug"])
        p["date"] = p.get("date") or PUBLISHED
        p["main_md"], p["take_md"], p["faq"] = split_sections(p["body"])
        p["howto"] = find_howto(p["main_md"])
        p["html"] = render_body(p)
        p["toc"] = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', p["html"])
        p["words"] = len(strip_md(p["body"]).split())
        p["mins"] = max(3, math.ceil(p["words"] / 220))
    posts.sort(key=lambda p: (APP_ORDER.index(p["app"])))
    check_links(posts)
    IMG_OUT.mkdir(parents=True, exist_ok=True)
    for p in posts:
        if images or not (IMG_OUT / f"{p['slug']}.webp").exists():
            make_image(p)
        d = OUT / p["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(post_page(p, posts), encoding="utf-8", newline="\n")
    (OUT / "index.html").write_text(index_page(posts), encoding="utf-8", newline="\n")
    for s in APP_ORDER:
        if any(p["app"] == s for p in posts):
            d = OUT / "topic" / s
            d.mkdir(parents=True, exist_ok=True)
            (d / "index.html").write_text(topic_page(s, posts), encoding="utf-8", newline="\n")
    (OUT / "feed.xml").write_text(feed(posts), encoding="utf-8", newline="\n")
    update_sitemap(posts)
    inject_site(posts)
    by_app = {s: sum(p["app"] == s for p in posts) for s in APP_ORDER}
    print(f"built {len(posts)} posts", by_app)
    print("words: min", min(p["words"] for p in posts), "avg", sum(p["words"] for p in posts) // len(posts))
    return posts


if __name__ == "__main__":
    main(images="--no-images" not in sys.argv)
