"""
Gallery — builds social.html (social & church media) and the teaser on work.html
from gallery/<collection>/<YYYY-MM>/<image>.

    gallery/church-media/2026-12/december-thanksgiving.jpg
    gallery/church-media/captions.txt   ->  2026-12/december-thanksgiving.jpg: December Thanksgiving

Drop images into a month folder (create it if needed) and they appear on the next
build, newest month first. Delete an image to take it off the site. Captions are
optional; without one the file name is used as the title. End a caption with * to
feature it on the Work page. The Work page only shows square church-media posts
(up to TEASER); everything else stays on social.html.
"""
import re
from pathlib import Path

from PIL import Image, ImageOps

import build as B

GALLERY = B.ROOT / "gallery"
OUT = B.ROOT / "assets" / "gallery"
FULL, THUMB = 1400, 560
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
# Known collections: (tab label, intro). Unknown folders still build, titled from the folder name.
COLLECTIONS = {
    "church-media": ("Church media", "Weekly flyers, series artwork, countdowns and event campaigns, most of them for RCCG Throne of Praise, Lafia."),
    "business": ("Business & campaigns", "Promotions, launches and campaign graphics for businesses, NGOs and creators."),
    "celebrations": ("Weddings & celebrations", "Wedding invitations, naming ceremonies, graduations and congratulation posts."),
}
TEASER = 12          # square church-media designs shown on the Work page
ORDER = list(COLLECTIONS)
MARK = "<!-- built by portfolio engine: edit the gallery/ folders, not this file -->"


def _render(src, out, maxside, quality):
    im = Image.open(src)
    im.draft("RGB", (maxside * 2, maxside * 2))
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    if max(im.size) > maxside:
        im.thumbnail((maxside, maxside), Image.LANCZOS)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "JPEG", quality=quality, optimize=True, progressive=True)
    return im.size


def _images(coll, errors):
    cdir = GALLERY / coll
    caps = {}
    cf = cdir / "captions.txt"
    if cf.exists():
        for n, line in enumerate(cf.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ":" not in line:
                errors.append(f"gallery/{coll}/captions.txt line {n}: expected '<month>/<file>: Title'")
                continue
            k, v = line.split(":", 1)
            v = v.strip()
            star = v.endswith("*")
            caps[k.strip()] = (v.rstrip("* ").strip(), star)
    items = []
    for mdir in sorted((d for d in cdir.iterdir() if d.is_dir()), reverse=True):
        m = re.fullmatch(r"(\d{4})-(\d{2})", mdir.name)
        if not m or not 1 <= int(m.group(2)) <= 12:
            errors.append(f"gallery/{coll}/{mdir.name}: month folders must be named YYYY-MM, e.g. 2026-12")
            continue
        for f in sorted(mdir.iterdir()):
            if f.suffix.lower() not in B.IMG_EXT:
                continue
            key = f"{mdir.name}/{f.name}"
            title, star = caps.get(key) or (re.sub(r"[-_]+", " ", f.stem).strip().capitalize(), False)
            with Image.open(f) as im:
                w, h = im.size
            items.append({"src": f, "ym": mdir.name, "square": w == h, "year": m.group(1), "month": int(m.group(2)),
                          "title": title, "star": star, "stem": B.slugify(f.stem) or "design"})
    return items


def _optimise(coll, it):
    cache = B._load_cache()
    digest = B._sha(it["src"])
    base = OUT / coll / it["ym"]
    full, thumb = base / f"{it['stem']}.jpg", base / f"{it['stem']}-t.jpg"
    key = f"gallery/{coll}/{it['ym']}/{it['stem']}"
    if not full.exists() or not thumb.exists() or cache.get(key) != digest:
        _render(it["src"], full, FULL, 82)
        _render(it["src"], thumb, THUMB, 74)
        cache[key] = digest
        print(f"  image  {full.relative_to(B.ROOT)}")
    with Image.open(thumb) as t:
        it["tw"], it["th"] = t.size
    it["full"] = full.relative_to(B.ROOT).as_posix()
    it["thumb"] = thumb.relative_to(B.ROOT).as_posix()
    return {full, thumb}


def _tile(it, eager=False):
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    return (f'          <a class="g-item" href="{it["full"]}" data-title="{B.attr(it["title"])}" '
            f'data-date="{MONTHS[it["month"] - 1]} {it["year"]}">'
            f'<img src="{it["thumb"]}" alt="{B.attr(it["title"])}" width="{it["tw"]}" height="{it["th"]}" {load} decoding="async"/></a>')


def _collection_html(coll, items):
    label, intro = COLLECTIONS.get(coll, (coll.replace("-", " ").title(), ""))
    years = sorted({it["year"] for it in items}, reverse=True)
    chips = "".join(f'<button type="button" class="filter-btn" data-yr="{y}">{y}</button>' for y in years)
    groups, cur = [], None
    for it in items:
        if it["ym"] != cur:
            cur = it["ym"]
            groups.append((it["ym"], it["year"], it["month"], []))
        groups[-1][3].append(it)
    first = coll == ORDER[0]
    blocks = []
    for gi, (ym, y, m, its) in enumerate(groups):
        tiles = "\n".join(_tile(it, eager=first and gi == 0 and k < 4) for k, it in enumerate(its))
        blocks.append(f'''      <section class="g-month" data-yr="{y}" aria-labelledby="g-{coll}-{ym}">
        <h3 class="g-month-head" id="g-{coll}-{ym}"><span>{MONTHS[m - 1]}</span> <span class="mono-tag">{y} · {len(its)}</span></h3>
        <div class="g-grid">
{tiles}
        </div>
      </section>''')
    return f'''    <div class="g-panel" id="{coll}" role="tabpanel" aria-label="{B.attr(label)}"{"" if first else " hidden"}>
      <p class="g-intro">{B.esc(intro)}</p>
      <div class="filter-bar g-years" role="group" aria-label="Filter by year"><button type="button" class="filter-btn active" data-yr="all">All years</button>{chips}</div>
{chr(10).join(blocks)}
    </div>'''


def build(head, tail):
    """Return {"social.html": html} plus the list of new image files; also fills the work.html teaser."""
    errors, data = [], {}
    if not GALLERY.exists():
        return {}
    for d in sorted(GALLERY.iterdir()):
        if d.is_dir():
            its = _images(d.name, errors)
            if its:
                data[d.name] = its
    if errors:
        raise B.ProjectError("; ".join(errors))
    colls = sorted(data, key=lambda c: (ORDER.index(c) if c in ORDER else 99, c))
    keep = set()
    for c in colls:
        for it in data[c]:
            keep |= _optimise(c, it)
    # drop optimised images whose source was removed
    if OUT.exists():
        for f in OUT.rglob("*.jpg"):
            if f not in keep:
                f.unlink()
                print(f"  removed {f.relative_to(B.ROOT)}")
    if not colls:
        return {}

    total = sum(len(data[c]) for c in colls)
    url = f"{B.SITE_URL}/social.html"
    title = "Social Media & Church Media Design"
    desc = (f"{total} social media and church media designs by Aluko Oluwole Isaiah (thewoleisaiah): "
            "service flyers, series artwork, event campaigns and business promotions, newest first.")
    og = f"{B.SITE_URL}/{data[colls[0]][0]['full']}"
    h = head
    h = re.sub(r"<title>.*?</title>", f"<title>{title} | thewoleisaiah</title>", h, flags=re.S)
    h = re.sub(r'<meta name="description" content="[^"]*"/>', f'<meta name="description" content="{B.attr(B.seo_desc(desc))}"/>', h)
    h = re.sub(r'<meta property="og:title" content="[^"]*"/>', f'<meta property="og:title" content="{title} | thewoleisaiah"/>', h)
    h = re.sub(r'<meta property="og:description" content="[^"]*"/>', f'<meta property="og:description" content="{B.attr(B.seo_desc(desc, 200))}"/>', h)
    h = re.sub(r'<meta property="og:url" content="[^"]*"/>', f'<meta property="og:url" content="{url}"/>', h)
    h = re.sub(r'<meta property="og:image" content="[^"]*"/>', f'<meta property="og:image" content="{og}"/>', h)
    h = re.sub(r'<link rel="canonical" href="[^"]*"\s*/?>', f'<link rel="canonical" href="{url}"/>', h)
    h = re.sub(r'\n<script type="application/ld\+json">.*?</script>', "", h, flags=re.S)
    gal = {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "description": B.seo_desc(desc),
           "url": url, "author": B.PERSON_REF, "inLanguage": "en", "numberOfItems": total}
    crumbs = B.breadcrumb([("Home", f"{B.SITE_URL}/"), ("Work", f"{B.SITE_URL}/work.html"), ("Social & church media", url)])
    h = h.replace("</head>", B.jsonld(gal, crumbs) + "\n</head>", 1)
    h = re.sub(r'<li><a href="work.html"[^>]*>', '<li><a href="work.html" class="active" aria-current="page">', h)

    tabs = "".join(
        f'<button type="button" role="tab" class="g-tab{" active" if i == 0 else ""}" aria-selected="{"true" if i == 0 else "false"}" '
        f'aria-controls="{c}" data-tab="{c}">{B.esc(COLLECTIONS.get(c, (c.title(), ""))[0])} <span>{len(data[c])}</span></button>'
        for i, c in enumerate(colls))
    panels = "\n".join(_collection_html(c, data[c]) for c in colls)
    out = f'''<main id="top">
  {MARK}

  <section class="wrap page-hero cs-hero">
    <a class="cs-back reveal" href="work.html"><i class="fa-solid fa-arrow-left"></i> All work</a>
    <p class="eyebrow eyebrow--blue reveal">Work / Social &amp; church media</p>
    <h1 class="reveal reveal-delay-1">Week after week, <em>on brand.</em></h1>
    <p class="cs-lede reveal reveal-delay-2">Brand work doesn't stop at the logo. This is the weekly side: service flyers, sermon series, countdowns and campaigns, kept consistent month after month. Newest first.</p>
  </section>

  <section class="section wrap gallery" style="padding-top:0;">
    <div class="g-tabs" role="tablist" aria-label="Gallery">{tabs}</div>
{panels}
  </section>

  <dialog class="lightbox" aria-label="Design viewer">
    <button type="button" class="lb-close" aria-label="Close"><i class="fa-solid fa-xmark"></i></button>
    <button type="button" class="lb-prev" aria-label="Previous design"><i class="fa-solid fa-arrow-left"></i></button>
    <figure><img alt=""/><figcaption><strong></strong><span class="mono-tag"></span></figcaption></figure>
    <button type="button" class="lb-next" aria-label="Next design"><i class="fa-solid fa-arrow-right"></i></button>
  </dialog>
'''
    teaser(data, colls)
    return {"social.html": h + out + tail}


def teaser(data, colls):
    work = B.ROOT / "work.html"
    w = work.read_text(encoding="utf-8")
    if "<!-- ENGINE:SOCIAL-TEASER:START -->" not in w:
        return
    # Work page: square (1080 x 1080 style) church-media posts only, starred first, then newest.
    # Portrait, landscape and other collections stay on social.html.
    sq = [it for it in data.get("church-media", data[colls[0]]) if it["square"]]
    latest = ([it for it in sq if it["star"]] + [it for it in sq if not it["star"]])[:TEASER]
    tiles = "\n".join(f'        <a class="g-item" href="social.html"><img src="{it["thumb"]}" alt="{B.attr(it["title"])}" width="{it["tw"]}" height="{it["th"]}" loading="lazy" decoding="async"/></a>' for it in latest)
    total = sum(len(data[c]) for c in colls)
    html_out = f'''      <div class="g-squares reveal">
{tiles}
      </div>
      <a class="btn btn--blue reveal" href="social.html">See all {total} designs <i class="fa-solid fa-arrow-right"></i></a>'''
    w = B.replace_between(w, "SOCIAL-TEASER", html_out, "work.html")
    w = re.sub(r'(href="#social-media">Social &amp; Church Media &middot; )\d+', rf"\g<1>{total}", w)
    work.write_text(w, encoding="utf-8")
