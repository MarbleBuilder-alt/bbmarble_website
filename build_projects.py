"""Build projects.html from the photos in assets/projects.

Run after adding photos:
    python3 generate_gallery.py     (refreshes gallery-data.json)
    python3 build_projects.py       (makes preview images and rewrites projects.html)

Needs Pillow:  pip3 install Pillow

Photos are grouped into one project per city and year. To add a short description
to a project (material, scope, designer), fill in its "en" (and optionally "zh")
text in project-notes.json. New projects are added to that file automatically.
Optional per project: "heading_en"/"heading_zh" replace the automatic heading, and
"types" (e.g. ["commercial"]) sets which filter buttons show it.
"""
import html
import json
import os
import re
from collections import OrderedDict
from urllib.parse import quote

try:
    from PIL import Image, ImageOps
except ImportError:
    raise SystemExit("Pillow is missing. Install it with: pip3 install Pillow")

ROOT = os.path.dirname(os.path.abspath(__file__))
THUMB_DIR = "assets/projects-web"
THUMB_WIDTH = 720
NOTES_FILE = "project-notes.json"

ROOM = {
    "kitchen": ("Kitchen", "厨房"),
    "bathroom": ("Bathroom", "浴室"),
    "fireplace": ("Fireplace", "壁炉"),
    "laundry": ("Laundry room", "洗衣房"),
    "outdoor": ("Outdoor", "户外"),
    "other": ("Other stonework", "其他石材"),
}
FILTERS = [
    ("all", "All", "全部"),
    ("kitchen", "Kitchens", "厨房"),
    ("bathroom", "Bathrooms", "浴室"),
    ("fireplace", "Fireplaces", "壁炉"),
    ("commercial", "Showroom & commercial", "展厅与商业"),
    ("outdoor", "Outdoor & other", "户外及其他"),
]
CITY_ZH = {
    "Atherton": "阿瑟顿", "Cupertino": "库比蒂诺", "Fremont": "弗里蒙特", "Hillsborough": "希尔斯伯勒",
    "Long Beach": "长滩", "Los Altos": "洛斯阿尔托斯", "Los Gatos": "洛斯加托斯", "Menlo Park": "门洛帕克",
    "Millbrae": "米尔布雷", "Mountain View": "山景城", "Palo Alto": "帕洛阿尔托", "Pleasanton": "普莱森顿",
    "Portola Valley": "波托拉谷", "Redwood City": "红木城", "San Carlos": "圣卡洛斯", "San Francisco": "旧金山", "San Jose": "圣何塞",
    "Santa Clara": "圣克拉拉", "Saratoga": "萨拉托加", "Sunnyvale": "桑尼维尔", "Walnut Creek": "核桃溪", "Walnut Creek Showroom": "核桃溪展厅", "Bay Area": "湾区",
}


def classify(item):
    """Return (city, is_commercial) for a gallery entry."""
    loc = (item.get("location") or "").strip()
    if "showroom" in loc.lower() or "showroom" in item["src"].lower():
        name = loc.replace("Showroom", "").strip()
        return (name + " Showroom") if name else "Showroom", True
    if loc in ("", "Project", "Outdoor", "Bay Area"):
        return "Bay Area", False
    return loc, False


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def make_thumb(src):
    rel = os.path.splitext(src.replace("assets/projects/", ""))[0]
    out = f"{THUMB_DIR}/{slugify(os.path.dirname(rel))}/{slugify(os.path.basename(rel))}.webp"
    out_abs = os.path.join(ROOT, out)
    src_abs = os.path.join(ROOT, src)
    if not os.path.exists(out_abs) or os.path.getmtime(out_abs) < os.path.getmtime(src_abs):
        os.makedirs(os.path.dirname(out_abs), exist_ok=True)
        im = Image.open(src_abs)
        im.draft("RGB", (THUMB_WIDTH * 2, THUMB_WIDTH * 2))
        im = ImageOps.exif_transpose(im).convert("RGB")
        if im.width > THUMB_WIDTH:
            im = im.resize((THUMB_WIDTH, round(im.height * THUMB_WIDTH / im.width)), Image.LANCZOS)
        im.save(out_abs, "WEBP", quality=72, method=4)
    w, h = Image.open(out_abs).size
    return out, w, h


def esc(s):
    return html.escape(s, quote=True)


def build():
    os.chdir(ROOT)
    data = json.load(open("gallery-data.json"))
    data = [d for d in data if os.path.exists(d["src"])]

    groups = OrderedDict()
    for item in data:
        city, commercial = classify(item)
        job = int(item.get("job", 1))
        # A second (third…) job in the same city and year gets its own project: key "san-jose-2026-2"
        key = slugify(f"{city}-{item['year']}") + (f"-{job}" if job > 1 else "")
        g = groups.setdefault(key, {"city": city, "year": item["year"], "job": job, "commercial": commercial, "photos": []})
        g["photos"].append(item)

    # Within each project show rooms in a fixed order: kitchen first, then bathroom,
    # fireplace, laundry, outdoor, other. Photos keep their existing order within a room.
    room_order = list(ROOM)
    for g in groups.values():
        g["photos"].sort(key=lambda p: room_order.index(p["filter_tag"]) if p["filter_tag"] in room_order else len(room_order))

    notes = {}
    if os.path.exists(NOTES_FILE):
        notes = json.load(open(NOTES_FILE))
    for key, g in groups.items():
        notes.setdefault(key, {"title": f"{g['city']} {g['year'] if g['year'].isdigit() else 'before ' + min(y for y in [x['year'] for x in groups.values()] if y.isdigit())}", "en": "", "zh": ""})
    json.dump(notes, open(NOTES_FILE, "w"), indent=2, ensure_ascii=False)

    # Photos with no known year (Archive folder) are labelled "Before <first year>" and listed last.
    years = [g["year"] for g in groups.values() if g["year"].isdigit()]
    first_year = min(years) if years else ""
    def year_labels(year):
        if year.isdigit():
            return year, year, year, year
        return f"before {first_year}", f"Before {first_year}", f"{first_year}年以前", f"{first_year}年以前"

    sections, cities = [], OrderedDict()
    total = 0
    for key, g in sorted(groups.items(), key=lambda kv: (kv[1]["year"] if kv[1]["year"].isdigit() else "0000", kv[1]["city"] != "Bay Area"), reverse=True):
        rooms = []
        for p in g["photos"]:
            if p["filter_tag"] not in rooms:
                rooms.append(p["filter_tag"])
        order = list(ROOM)
        rooms.sort(key=order.index)
        types = set(rooms)
        if g["commercial"]:
            types = {"commercial"}
        if types & {"outdoor", "other", "laundry"}:
            types.add("outdoor")
        city, year = g["city"], g["year"]
        city_zh = CITY_ZH.get(city, city)
        y_in, y_label, y_zh, y_zh_meta = year_labels(year)

        if g["commercial"]:
            title_en, title_zh = f"{city}: kitchen display and stonework", f"{CITY_ZH.get(city, city)}：展厅厨房及石材工程"
            title_zh = title_zh.replace("Showroom", "展厅")
        else:
            names_en = [ROOM[r][0] for r in rooms]
            names_en = [names_en[0]] + [n.lower() for n in names_en[1:]]
            joined = names_en[0] if len(names_en) == 1 else ", ".join(names_en[:-1]) + " and " + names_en[-1]
            title_en = f"{joined} in {city}" if city != "Bay Area" else f"{joined} projects around the Bay Area"
            names_zh = "、".join(ROOM[r][1] for r in rooms)
            title_zh = f"{city_zh}{names_zh}项目" if city != "Bay Area" else f"湾区{names_zh}项目"

        note = notes.get(key, {})
        if note.get("heading_en"):
            title_en = note["heading_en"]
            title_zh = note.get("heading_zh") or title_en
        if note.get("types"):
            types = set(note["types"])
        note_html = ""
        if note.get("en"):
            note_html += f'<p class="project-note en-block">{esc(note["en"])}</p>'
            note_html += f'<p class="project-note zh-block">{esc(note.get("zh") or note["en"])}</p>'

        photos_html = []
        for i, p in enumerate(g["photos"], 1):
            thumb, w, h = make_thumb(p["src"])
            room_en = ROOM.get(p["filter_tag"], ROOM["other"])[0]
            place = "the Bay Area" if city == "Bay Area" else city
            alt = f"{room_en} stone countertop project in {place}, {y_in}, photo {i}"
            if g["commercial"]:
                alt = f"Stone countertop installation at {city}, {y_in}, photo {i}"
            photos_html.append(
                f'<a href="{quote(p["src"])}" data-cap="{esc(title_en)} · {y_label}">'
                f'<img src="{thumb}" width="{w}" height="{h}" alt="{esc(alt)}" loading="lazy" decoding="async"></a>')
            total += 1

        n = len(g["photos"])
        sections.append(f'''<article class="project" id="{key}" data-types="{' '.join(sorted(types))}">
<div class="project-head">
<h2><span class="en">{esc(title_en)}</span><span class="zh-text">{esc(title_zh)}</span></h2>
<div class="project-meta"><span class="en">{y_label} · {n} photo{'s' if n != 1 else ''}</span><span class="zh-text">{y_zh_meta} · {n} 张照片</span></div>
</div>
{note_html}
<div class="project-photos">
{chr(10).join(photos_html)}
</div>
</article>''')
        if city != "Bay Area" and "commercial" not in types:
            cities.setdefault(city, key)

    city_links = " · ".join(f'<a href="#{k}">{esc(c)}</a>' for c, k in sorted(cities.items()))
    filters = "".join(
        f'<button class="filter-btn{" active" if f == "all" else ""}" data-filter="{f}"><span class="en">{en}</span><span class="zh-text">{zh}</span></button>'
        for f, en, zh in FILTERS)

    page = TEMPLATE.replace("{{FILTERS}}", filters).replace("{{CITIES}}", city_links) \
        .replace("{{PROJECTS}}", "\n".join(sections)).replace("{{COUNT}}", str(len(groups))) \
        .replace("{{PHOTOS}}", str(total))
    open("projects.html", "w").write(page)
    print(f"projects.html: {len(groups)} projects, {total} photos")


TEMPLATE = '''<!DOCTYPE html>
<html lang="en">
<head>
<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-QX83C6P0LD"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  gtag('config', 'G-QX83C6P0LD');
</script>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<!-- Generated by build_projects.py. Edit that script or project-notes.json, not this file. -->
<title>Countertop Projects in the Bay Area | B&amp;B Marble</title>
<meta name="description" content="Natural stone, porcelain and Dekton kitchens, bathrooms, fireplaces and showrooms by B&amp;B Marble in Cupertino, Palo Alto, Menlo Park, Saratoga, San Jose and across the Bay Area."/>
<link rel="canonical" href="https://www.bbmarble.com/projects.html"/>
<meta property="og:type" content="website"/>
<meta property="og:site_name" content="B&amp;B Marble"/>
<meta property="og:title" content="Countertop Projects in the Bay Area | B&amp;B Marble"/>
<meta property="og:description" content="Kitchen, bathroom, fireplace and showroom stonework by B&amp;B Marble across the San Francisco Bay Area."/>
<meta property="og:url" content="https://www.bbmarble.com/projects.html"/>
<meta property="og:image" content="https://www.bbmarble.com/assets/img/calacatta-marble-island-walnut-kitchen-menlo-park.webp"/>
<meta name="twitter:card" content="summary_large_image"/>
<link href="https://fonts.googleapis.com" rel="preconnect"/>
<link crossorigin="" href="https://fonts.gstatic.com" rel="preconnect"/>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,300;0,400;0,500;1,300;1,400&amp;family=Jost:wght@300;400;500&amp;family=Noto+Serif+SC:wght@300;400&amp;display=swap" rel="stylesheet"/>
<link rel="stylesheet" href="assets/site.css"/>
</head>
<body>
<header class="site-header">
<a class="brand" href="index.html"><img src="assets/img/bb-marble-logo.png" width="400" height="400" alt="B&amp;B Marble logo"/></a>
<ul class="site-nav">
<li><a href="index.html"><span class="en">Home</span><span class="zh-text">首页</span></a></li>
<li><a href="projects.html" aria-current="page"><span class="en">Projects</span><span class="zh-text">项目案例</span></a></li>
<li><a href="kitchen-countertops.html"><span class="en">Kitchens</span><span class="zh-text">厨房台面</span></a></li>
<li><a href="bathroom-shower-stone.html"><span class="en">Bathrooms</span><span class="zh-text">浴室</span></a></li>
<li><a href="showroom-commercial-stone.html"><span class="en">Commercial</span><span class="zh-text">商业空间</span></a></li>
<li><a href="blog.html"><span class="en">Blog</span><span class="zh-text">博客</span></a></li>
</ul>
<a class="nav-cta" href="index.html#contact"><span class="en">Get a Quote</span><span class="zh-text">获取报价</span></a>
<div class="lang-toggle"><button class="lang-btn active" id="btn-en" onclick="setLang('en')">EN</button><div class="lang-divider"></div><button class="lang-btn" id="btn-zh" onclick="setLang('zh')">中文</button></div>
</header>

<div class="page-head">
<div class="eyebrow"><span class="en">Portfolio</span><span class="zh-text">作品集</span></div>
<h1 class="page-title hero-title"><span class="en-block">Stone countertop <em>projects</em> across the Bay Area.</span><span class="zh-block">湾区石材台面<br/><em>项目</em>案例</span></h1>
<p class="lede"><span class="en-block">A selection of kitchens, bathrooms, fireplaces and showrooms we have fabricated and installed, in natural stone and man-made surfaces alike. Since 1999 we have completed more than 2,000 projects; these are some we have photographed. Click any photo to see it full size.</span><span class="zh-block">精选我们以天然石材及人造石材加工安装的厨房、浴室、壁炉与展厅项目。自1999年以来，我们已完成逾2,000个项目，以下为部分有照片记录的案例。点击任意照片查看大图。</span></p>
<div class="filters">{{FILTERS}}</div>
<p class="city-index"><span class="en">Cities: </span><span class="zh-text">城市：</span>{{CITIES}}</p>
</div>

<main class="wrap">
{{PROJECTS}}
</main>

<div class="cta-band"><div class="inner">
<div><h2><span class="en">Planning a similar project?</span><span class="zh-text">正在规划类似项目？</span></h2>
<p><span class="en">Free consultation and material estimate. Mon–Fri, 8 AM–5 PM.</span><span class="zh-text">免费咨询与材料估价。周一至周五 上午8时至下午5时。</span></p></div>
<div><a class="btn btn-light" href="index.html#contact"><span class="en">Request a quote</span><span class="zh-text">获取报价</span></a> <a class="btn" href="tel:6503945032">650.394.5032</a></div>
</div></div>

<footer class="site-footer"><div class="inner">
<div>B&amp;B Marble · 50 S Linden Ave, STE 6, South San Francisco, CA 94080 · <a href="tel:6503945032">650.394.5032</a></div>
<div>Lic. #1147938 · B &amp; C-54</div>
</div></footer>

<div class="lightbox" id="lightbox" role="dialog" aria-modal="true" aria-label="Photo viewer">
<button class="lb-btn lb-close" aria-label="Close">×</button>
<button class="lb-btn lb-prev" aria-label="Previous photo">‹</button>
<img alt=""/>
<button class="lb-btn lb-next" aria-label="Next photo">›</button>
<div class="lb-cap"></div>
</div>

<script>
function setLang(lang) {
  document.body.classList.toggle('zh', lang === 'zh');
  document.documentElement.setAttribute('lang', lang === 'zh' ? 'zh' : 'en');
  document.getElementById('btn-en').classList.toggle('active', lang !== 'zh');
  document.getElementById('btn-zh').classList.toggle('active', lang === 'zh');
  try { localStorage.setItem('bbmarble-lang', lang); } catch (e) {}
}
try { if (localStorage.getItem('bbmarble-lang') === 'zh') setLang('zh'); } catch (e) {}
function trackEvent(name, params) { if (typeof gtag === 'function') gtag('event', name, params || {}); }

document.querySelectorAll('.filter-btn').forEach(function (btn) {
  btn.addEventListener('click', function () {
    var f = btn.dataset.filter;
    document.querySelectorAll('.filter-btn').forEach(function (b) { b.classList.toggle('active', b === btn); });
    document.querySelectorAll('.project').forEach(function (p) {
      p.hidden = f !== 'all' && p.dataset.types.split(' ').indexOf(f) === -1;
    });
    trackEvent('gallery_filter', { filter: f });
  });
});

var lb = document.getElementById('lightbox'), lbImg = lb.querySelector('img'), lbCap = lb.querySelector('.lb-cap'), items = [], idx = 0;
function show(i) { idx = (i + items.length) % items.length; var a = items[idx]; lbImg.src = a.getAttribute('href'); lbImg.alt = a.querySelector('img').alt; lbCap.textContent = a.dataset.cap; }
document.querySelectorAll('.project-photos a').forEach(function (a) {
  a.addEventListener('click', function (e) {
    e.preventDefault();
    items = Array.prototype.slice.call(a.parentNode.querySelectorAll('a'));
    show(items.indexOf(a)); lb.classList.add('open');
    trackEvent('gallery_image_click', { image_name: a.querySelector('img').alt });
  });
});
lb.querySelector('.lb-close').onclick = function () { lb.classList.remove('open'); };
lb.querySelector('.lb-prev').onclick = function () { show(idx - 1); };
lb.querySelector('.lb-next').onclick = function () { show(idx + 1); };
lb.addEventListener('click', function (e) { if (e.target === lb) lb.classList.remove('open'); });
document.addEventListener('keydown', function (e) {
  if (!lb.classList.contains('open')) return;
  if (e.key === 'Escape') lb.classList.remove('open');
  if (e.key === 'ArrowLeft') show(idx - 1);
  if (e.key === 'ArrowRight') show(idx + 1);
});
document.querySelectorAll('a[href^="tel:"]').forEach(function (a) { a.addEventListener('click', function () { trackEvent('phone_click', { number: '6503945032' }); }); });
</script>
</body>
</html>
'''

if __name__ == "__main__":
    build()
