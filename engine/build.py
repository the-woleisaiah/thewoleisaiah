#!/usr/bin/env python3
"""
Portfolio engine — builds every project page, the Work grids, the homepage
featured grid and the sitemap from the folders in projects/.

    python engine/build.py            # build everything
    python engine/build.py --check    # validate projects only, write nothing

Each project lives in projects/<slug>/ with a project.md (front matter +
chapters) and its images. See PORTFOLIO-ENGINE.md for the format.
"""
import hashlib, html, json, os, re, sys
from pathlib import Path

import yaml
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None
ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ROOT / "projects"
ASSETS = ROOT / "assets" / "work"
TEMPLATE = ROOT / "engine" / "page-template.html"
CACHE = ROOT / "engine" / ".image-cache.json"
SITE_URL = "https://thewoleisaiah.vercel.app"  # change when a custom domain is live
MAXW = 1600
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".tif", ".tiff", ".bmp"}
MARK = "<!-- built by portfolio engine: edit projects/{slug}/project.md, not this file -->"
THEMES = {"dark", "blue", "mint", "sand", "stone", "violet"}
KINDS = {"case": ("Case Study", "Brand Identity", "case"), "logo": ("Logo Design", "Logo Design", "logo")}


class ProjectError(Exception):
    pass


# ───────────────────────── text helpers ─────────────────────────
def esc(s):
    return html.escape(str(s), quote=False)

def attr(s):
    return html.escape(re.sub(r"<[^>]+>", "", str(s)), quote=True)

def inline(s):
    """Escape text, then apply **bold**, *italic* and [link](url)."""
    s = esc(s).replace("&#x27;", "'")
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*(?![\s*])(.+?)(?<![\s*])\*(?!\*)", r"<em>\1</em>", s)
    return s

def plain(s):
    return re.sub(r"[*_`]", "", str(s)).strip()

def seo_desc(s, limit=158):
    """Plain text for meta descriptions, cut on a word boundary to fit Google's snippet."""
    s = re.sub(r"\s+", " ", plain(s)).strip()
    if len(s) <= limit:
        return s
    cut = s[:limit - 1].rsplit(" ", 1)[0].rstrip(",;:.")
    return cut + "…"


PERSON_REF = {"@type": "Person", "name": "Aluko Oluwole Isaiah", "alternateName": "thewoleisaiah",
              "url": "https://thewoleisaiah.vercel.app/about.html"}


def jsonld(*objs):
    return "".join('\n<script type="application/ld+json">' + json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "</script>" for o in objs)


def breadcrumb(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}


def slugify(s):
    s = plain(s).lower()
    s = re.sub(r"&", " and ", s)
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-") or "x"

def _lum(hexv):
    h = hexv.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

def text_on(hexv):
    """Label colour for a swatch: navy or cream if either passes 4.5:1, else black or white."""
    bg = _lum(hexv)
    def ratio(c):
        l = _lum(c)
        return (max(bg, l) + 0.05) / (min(bg, l) + 0.05)
    for pair in (("#112136", "#f7f5f0"), ("#000000", "#ffffff")):
        best = max(pair, key=ratio)
        if ratio(best) >= 4.5:
            return best
    return max(("#000000", "#ffffff"), key=ratio)


# ───────────────────────── images ─────────────────────────
_cache = None
_dims = {}

def _load_cache():
    global _cache
    if _cache is None:
        _cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    return _cache

def _sha(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def _source_images(pdir):
    out = {}
    for p in sorted(pdir.rglob("*")):
        if p.is_file() and p.suffix.lower() in IMG_EXT:
            rel = p.relative_to(pdir).as_posix()
            out.setdefault(rel.lower(), p)
            out.setdefault(p.name.lower(), p)
            out.setdefault(p.stem.lower(), p)
    return out

def optimise(src, slug, name, base=None):
    """Source image → assets/work/<slug>/<name>.jpg (≤1600px wide, progressive JPEG)."""
    base = base or ASSETS
    out = base / slug / f"{name}.jpg"
    key = f"{base.name}/{slug}/{name}" if base != ASSETS else f"{slug}/{name}"
    cache = _load_cache()
    digest = _sha(src)
    if not out.exists() or cache.get(key) != digest:
        out.parent.mkdir(parents=True, exist_ok=True)
        im = Image.open(src)
        im.draft("RGB", (MAXW * 2, MAXW * 2))
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, "white")
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        if im.width > MAXW:
            im = im.resize((MAXW, round(im.height * MAXW / im.width)), Image.LANCZOS)
        im.save(out, "JPEG", quality=80, optimize=True, progressive=True)
        cache[key] = digest
        print(f"  image  {out.relative_to(ROOT)}")
    return out


class Project:
    def __init__(self, pdir, base=None):
        self.dir = pdir
        self.base = base or ASSETS
        self.slug = pdir.name
        self.sources = _source_images(pdir)
        self.used = set()

    def img(self, ref):
        """Resolve an image reference to (site_path, width, height)."""
        ref = str(ref).strip()
        if ref.startswith(("http://", "https://")):
            return ref, 1400, 788
        key = ref.lower()
        stem = Path(ref).stem
        src = self.sources.get(key) or self.sources.get(Path(ref).name.lower()) or self.sources.get(stem.lower())
        name = slugify(stem)
        if src:
            out = optimise(src, self.slug, name, self.base)
        else:
            out = self.base / self.slug / f"{name}.jpg"
            if not out.exists():
                raise ProjectError(f'image "{ref}" not found in {self.dir.parent.name}/{self.slug}/ or {out.parent.relative_to(ROOT)}/')
        rel = out.relative_to(ROOT).as_posix()
        if rel not in _dims:
            with Image.open(out) as im:
                _dims[rel] = im.size
        self.used.add(rel)
        return (rel, *_dims[rel])


# ───────────────────────── components ─────────────────────────
def figure(prj, ref, alt, cap=None, brand=False, eager=False, vt=None):
    src, w, h = prj.img(ref)
    cls = "cs-frame cs-frame--brand" if brand else "cs-frame"
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    ref_pol = ' referrerpolicy="no-referrer"' if src.startswith("http") else ""
    c = f"\n          <figcaption>{inline(cap)}</figcaption>" if cap else ""
    vts = f' style="view-transition-name:{vt}"' if vt else ""
    return f'''        <figure class="{cls}">
          <img src="{src}" alt="{attr(alt)}" width="{w}" height="{h}" {load} decoding="async"{ref_pol}{vts}/>{c}
        </figure>'''

IMG_RE = re.compile(r'^!\[(?P<alt>[^\]]*)\]\((?P<ref>[^)"]+?)(?:\s+"(?P<cap>[^"]*)")?\)\s*(?P<brand>\{brand\})?\s*$')

def _img_line(prj, line, where):
    m = IMG_RE.match(line.strip())
    if not m:
        raise ProjectError(f"{where}: expected an image line like ![Alt text](image-name \"Caption\") — got: {line.strip()}")
    return figure(prj, m["ref"], m["alt"], m["cap"], brand=bool(m["brand"]))

def _items(lines):
    return [l.strip()[2:].strip() for l in lines if l.strip().startswith(("- ", "* "))]

def _bold_pair(item, where):
    m = re.match(r"\*\*(.+?)\*\*\s*(?:[—–:-]\s*)?(.*)$", item)
    if not m:
        raise ProjectError(f"{where}: list items need the form **Title** — text. Got: {item}")
    return m[1], m[2]

def block(prj, kind, arg, lines, where):
    if kind == "grid":
        cols = 3 if arg.strip() == "3" else 2
        figs = [_img_line(prj, l, where) for l in lines if l.strip()]
        return f'        <div class="cs-grid-{cols}">\n' + "\n".join(figs) + "\n        </div>"
    if kind == "values":
        rows = [_bold_pair(i, where) for i in _items(lines)]
        return '        <ul class="cs-values">\n' + "\n".join(
            f"          <li><span>{inline(a)}</span>{inline(b)}</li>" for a, b in rows) + "\n        </ul>"
    if kind == "points":
        rows = [_bold_pair(i, where) for i in _items(lines)]
        return '        <div class="cs-points">\n' + "\n".join(
            f"          <div>\n            <h3>{inline(a)}</h3>\n            <p>{inline(b)}</p>\n          </div>" for a, b in rows) + "\n        </div>"
    if kind == "palette":
        cols = []
        for i, item in enumerate(_items(lines)):
            parts = [p.strip() for p in item.split("|")]
            if len(parts) < 2 or not re.match(r"^#[0-9a-fA-F]{3,6}$", parts[1]):
                raise ProjectError(f"{where}: palette lines are - Name | #HEX | Role (| width). Got: {item}")
            name, hexv = parts[0], parts[1].upper()
            role = parts[2] if len(parts) > 2 else ""
            fr = parts[3] if len(parts) > 3 else ("2fr" if i == 0 else "1.2fr" if i == 1 else "1fr")
            cols.append((name, hexv, role, fr))
        out = ['        <div class="cs-palette" style="--pal:' + " ".join(c[3] for c in cols) + '">']
        for name, hexv, role, fr in cols:
            out.append(f'          <div class="cs-color" style="--c:{hexv};--t:{text_on(hexv)}"><strong>{inline(name)}</strong>'
                       f'<span>{hexv}</span><span>{inline(role)}</span></div>')
        out.append("        </div>")
        return "\n".join(out)
    if kind == "type":
        out = []
        for item in _items(lines):
            parts = [p.strip() for p in item.split("|")]
            if len(parts) < 3:
                raise ProjectError(f"{where}: type lines are - Typeface | Role | Description. Got: {item}")
            name, role, desc = parts[:3]
            opts = dict(p.split(":", 1) for p in parts[3:] if ":" in p)
            opts = {k.strip(): v.strip() for k, v in opts.items()}
            font = opts.get("font", f"'{name}', var(--display)")
            out.append(f'''        <div class="cs-type">
          <span class="cs-type-sample" style="font-family:{attr(font)};font-weight:{attr(opts.get('weight', '700'))}">{esc(opts.get('sample', 'Aa'))}</span>
          <div>
            <p class="mono-tag">{inline(role)}</p>
            <h3>{inline(name)}</h3>
            <p>{inline(desc)}</p>
          </div>
        </div>''')
        return "\n".join(out)
    raise ProjectError(f'{where}: unknown block "::: {kind}". Use grid, values, points, palette or type.')


def chapters(prj, body):
    """Split markdown body into chapters on '## ' headings and render each."""
    out, cur = [], None
    for raw in body.splitlines():
        if raw.startswith("## "):
            head = raw[3:].strip()
            m = re.search(r"\s*\{([^}]+)\}\s*$", head)
            label = m[1].strip() if m else None
            head = head[:m.start()] if m else head
            if not label:
                label = plain(head).rstrip(".").strip()
                label = label[:1].upper() + label[1:]
            cur = {"title": head, "label": label, "lines": []}
            out.append(cur)
        elif cur is not None:
            cur["lines"].append(raw)
        elif raw.strip() and not raw.strip().startswith("<!--"):
            raise ProjectError("text found before the first '## ' chapter heading — every section must start with ## Heading")
    used, result = set(), []
    for n, ch in enumerate(out, 1):
        cid = slugify(ch["label"])
        while cid in used:
            cid += "-2"
        used.add(cid)
        where = f'projects/{prj.slug}/project.md, chapter "{ch["label"]}"'
        parts, lines, i = [], ch["lines"], 0
        para = []

        def flush():
            if para:
                parts.append(f"        <p>{inline(' '.join(s.strip() for s in para))}</p>")
                para.clear()
        while i < len(lines):
            line = lines[i]
            s = line.strip()
            if s.startswith(":::"):
                flush()
                spec = s[3:].strip().split(None, 1)
                if not spec:
                    raise ProjectError(f"{where}: a ':::' closing line has no opening ::: block")
                j = i + 1
                while j < len(lines) and lines[j].strip() != ":::":
                    j += 1
                if j >= len(lines):
                    raise ProjectError(f'{where}: "::: {spec[0]}" is never closed with a ::: line')
                parts.append(block(prj, spec[0], spec[1] if len(spec) > 1 else "", lines[i + 1:j], where))
                i = j + 1
                continue
            if not s:
                flush()
            elif s.startswith("<!--"):
                flush()
                while "-->" not in lines[i]:
                    i += 1
            elif s.startswith("!["):
                flush()
                parts.append(_img_line(prj, s, where))
            elif s.startswith("> "):
                flush()
                q = s[2:]
                m = re.match(r"(.*?)\s+[—–]\s+([^—–]+)$", q)
                text, cite = (m[1], m[2]) if m else (q, "")
                c = f" <cite>{inline(cite)}</cite>" if cite else ""
                parts.append(f'        <blockquote class="cs-quote">{inline(text)}{c}</blockquote>')
            elif s.startswith("<"):
                flush()
                parts.append("        " + s)
            else:
                para.append(s)
            i += 1
        flush()
        result.append((cid, ch["label"], inline(ch["title"]), "\n".join(parts)))
    if not result:
        raise ProjectError(f"projects/{prj.slug}/project.md has no chapters (## headings)")
    return result


# ───────────────────────── loading ─────────────────────────
def front_matter(text, slug):
    """YAML, forgiving: plain sentences containing ': ' or ' #' are quoted automatically."""
    try:
        return yaml.safe_load(text) or {}
    except yaml.YAMLError:
        pass
    fixed = []
    for line in text.splitlines():
        m = re.match(r"^(\s*(?:- )?[^\s:#'\"\-\[{][^:]*?):\s+(.+?)\s*$", line)
        if m and (": " in m[2] or " #" in m[2]) and not m[2].startswith(("'", '"', "[", "{", "|", ">")):
            line = f"{m[1]}: {json.dumps(m[2], ensure_ascii=False)}"
        fixed.append(line)
    try:
        return yaml.safe_load("\n".join(fixed)) or {}
    except yaml.YAMLError as e:
        raise ProjectError(f"projects/{slug}/project.md: the --- settings block at the top could not be read ({e.problem}, line {e.problem_mark.line + 1 if e.problem_mark else '?'})")

def load(pdir):
    md = pdir / "project.md"
    text = md.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if not m:
        raise ProjectError(f"projects/{pdir.name}/project.md must start with a --- front matter block")
    meta = front_matter(m[1], pdir.name)
    for k in ("title", "type", "summary", "intro", "colors", "hero", "card_image"):
        if not meta.get(k):
            raise ProjectError(f"projects/{pdir.name}/project.md is missing '{k}:'")
    if meta["type"] not in KINDS:
        raise ProjectError(f"projects/{pdir.name}/project.md: type must be 'case' or 'logo'")
    if meta.get("draft"):
        return None
    meta["_body"] = m[2]
    meta["slug"] = pdir.name
    meta.setdefault("order", 999)
    return meta

def normalise_folders():
    """'Wiigital Studios' → 'wiigital-studios', so every page gets a clean URL."""
    for d in sorted(PROJECTS.iterdir()):
        if d.is_dir() and not d.name.startswith(("_", ".")):
            good = slugify(d.name)
            if good != d.name and not (PROJECTS / good).exists():
                d.rename(PROJECTS / good)
                print(f"  renamed projects/{d.name} → projects/{good}")


def all_projects(errors):
    items = []
    for d in sorted(PROJECTS.iterdir()):
        if d.is_dir() and not d.name.startswith(("_", ".")) and (d / "project.md").exists():
            try:
                p = load(d)
            except ProjectError as e:
                errors.append(str(e))
                continue
            if p:
                items.append(p)
    items.sort(key=lambda p: (p["type"] != "case", p["order"], p["slug"]))
    for i, p in enumerate(items, 1):
        p["n"] = f"{i:02d}"
        p["kind"] = p["type"]
        p["href"] = f"{KINDS[p['kind']][2]}-{p['slug']}.html"
    return items


# ───────────────────────── rendering ─────────────────────────
def card(p, prj, delay="", compact=False, with_desc=False):
    kind_label = "CASE STUDY" if p["kind"] == "case" else "LOGO DESIGN"
    thumb, _, _ = prj.img(p["card_image"])
    theme = p.get("card_theme", "dark" if p["kind"] == "case" else "stone")
    if theme not in THEMES:
        theme = "stone"
    sym = esc(p.get("symbol") or "".join(w[0] for w in plain(p["title"]).split()[:3]).upper())
    discipline = p.get("discipline") or p.get("label") or KINDS[p["kind"]][1]
    desc = f'''
        <p style="font-size:0.88rem;color:var(--muted);line-height:1.65;margin-bottom:0.8rem;">
          {inline(p["summary"])}
        </p>
        <a class="case-link" href="{p["href"]}">
          {"Read the Case Study" if p["kind"] == "case" else "View the Project"} <i class="fa-solid fa-arrow-right"></i>
        </a>''' if with_desc else ""
    meta = f'''
        <div class="project-meta">
          <span>{inline(discipline)}</span>
          <span>{inline(p.get("industry", ""))}</span>
        </div>''' if not compact else ""
    rp = ' referrerpolicy="no-referrer"' if thumb.startswith("http") else ""
    return f'''      <article class="project-card reveal{delay}" data-category="{"brand" if p["kind"] == "case" else "logo"}">
        <a class="project-visual {theme} has-image" href="{p["href"]}">
          <img class="visual-img" src="{thumb}" alt="{attr(p["title"])} logo" loading="lazy" decoding="async"{rp} style="view-transition-name:p-{p["slug"]}" onerror="this.remove()"/>
          <span class="visual-index">{p["n"]} / {kind_label}</span>
          <span class="visual-symbol">{sym}</span>
          <span class="visual-name">{esc(p["title"])}</span>
          <span class="visual-arrow"><i class="fa-solid fa-arrow-right"></i></span>
        </a>{meta}
        <h3>
          <a href="{p["href"]}">
            {esc(p["title"])} <i class="fa-solid fa-arrow-right" style="font-size:0.7em;"></i>
          </a>
        </h3>{desc}
      </article>'''

DELAYS = ["", " reveal-delay-1", " reveal-delay-2", " reveal-delay-3"]

def more_section(p, items, prjs):
    pool = [r for r in items if r["kind"] == p["kind"]]
    if len(pool) < 2:
        pool = items
    i = [r["slug"] for r in pool].index(p["slug"])
    seq = [pool[(i + k) % len(pool)] for k in range(1, len(pool))][:3]
    title = "More <em>case studies.</em>" if p["kind"] == "case" else "More <em>logo work.</em>"
    cards = [card(r, prjs[r["slug"]], DELAYS[d], compact=True) for d, r in enumerate(seq)]
    return f'''  <!-- MORE PROJECTS -->
  <section class="section wrap cs-more" style="border-top:1px solid var(--line);">
    <div class="section-head">
      <div>
        <p class="eyebrow eyebrow--blue reveal">Keep exploring</p>
        <h2 class="reveal reveal-delay-1">{title}</h2>
      </div>
      <a class="text-link reveal" href="work.html">View all work <i class="fa-solid fa-arrow-right"></i></a>
    </div>

    <div class="project-grid cs-more-grid">
''' + "\n".join(cards) + '''
    </div>
  </section>
'''

def page(p, prj, items, prjs, head, tail):
    kindword, default_label, _ = KINDS[p["kind"]]
    label = p.get("label") or default_label
    title = p["title"]
    headline = p.get("headline")
    if not headline:
        w = title.split()
        headline = (" ".join(w[:-1]) + " " if len(w) > 1 else "") + f"*{w[-1]}.*"
    colors = [str(c).upper() for c in p["colors"]]
    brand, accent = colors[0], (colors[1] if len(colors) > 1 else colors[0])
    hero_src, _, _ = prj.img(p["hero"])
    og_img = hero_src if hero_src.startswith("http") else f"{SITE_URL}/{hero_src}"
    seo = seo_desc(p.get("seo_description") or p["summary"])
    if len(plain(p.get("seo_description") or "")) > 158 and len(plain(p["summary"])) <= 158:
        seo = seo_desc(p["summary"])
    t = attr(title)
    page_title = f"{title} {label} Case Study" if p["kind"] == "case" else f"{title} {label}"
    h = head
    h = re.sub(r"<title>.*?</title>", f"<title>{esc(page_title)} | thewoleisaiah</title>", h, flags=re.S)
    h = re.sub(r'<meta name="description" content="[^"]*"/>', f'<meta name="description" content="{attr(seo)}"/>', h)
    h = re.sub(r'<meta property="og:title" content="[^"]*"/>', f'<meta property="og:title" content="{attr(page_title)}"/>', h)
    h = re.sub(r'<meta property="og:description" content="[^"]*"/>', f'<meta property="og:description" content="{attr(seo_desc(p["summary"], 200))}"/>', h)
    h = re.sub(r'\n<script type="application/ld\+json">.*?</script>', "", h, flags=re.S)
    year = str((p.get("details") or {}).get("Year", "")).strip()
    work = {"@context": "https://schema.org", "@type": "CreativeWork", "name": f"{plain(title)} {label}",
            "headline": page_title, "description": seo, "url": f"{SITE_URL}/{p['href']}", "image": og_img,
            "genre": label, "creator": PERSON_REF, "author": PERSON_REF, "inLanguage": "en"}
    if year.isdigit():
        work["dateCreated"] = year
    client = (p.get("details") or {}).get("Client")
    if client:
        work["about"] = {"@type": "Organization", "name": plain(client)}
    crumbs = breadcrumb([("Home", f"{SITE_URL}/"), ("Work", f"{SITE_URL}/work.html"), (plain(title), f"{SITE_URL}/{p['href']}")])
    h = h.replace("</head>", jsonld(work, crumbs) + "\n</head>", 1)
    h = re.sub(r'<meta property="og:url" content="[^"]*"/>', f'<meta property="og:url" content="{SITE_URL}/{p["href"]}"/>', h)
    h = re.sub(r'<meta property="og:image" content="[^"]*"/>', f'<meta property="og:image" content="{og_img}"/>', h)
    h = re.sub(r'<link rel="canonical" href="[^"]*"\s*/?>', f'<link rel="canonical" href="{SITE_URL}/{p["href"]}"/>', h)

    chaps = chapters(prj, p["_body"])
    toc = "\n".join(f'          <li><a href="#{cid}">{i + 1:02d} {esc(lbl)}</a></li>' for i, (cid, lbl, _, _) in enumerate(chaps))
    sw = "".join(f'<span style="background:{c}"></span>' for c in colors)
    details = p.get("details") or {}
    if isinstance(details, list):
        details = {k: v for d in details for k, v in d.items()}
    meta = "\n".join(f"      <div><dt>{esc(k)}</dt><dd>{inline(v)}</dd></div>" for k, v in details.items())
    body = "".join(f'''      <article class="cs-chapter reveal" id="{cid}">
        <p class="cs-num">{i + 1:02d}</p>
        <h2>{th}</h2>
{b}
      </article>
''' for i, (cid, _, th, b) in enumerate(chaps))
    behance = f'''
        <a class="case-link" href="{attr(p["behance"])}" target="_blank" rel="noopener">
          Full presentation on Behance <i class="fa-solid fa-arrow-up-right-from-square"></i>
        </a>''' if p.get("behance") else ""
    eyebrow = f"{kindword} {p['n']}" + (f" · {esc(label)}" if label != kindword else "")
    out = f'''<main id="top" class="case-study{' logo-study' if p['kind'] == 'logo' else ''}" style="--cs-brand:{brand};--cs-accent:{accent};">
  {MARK.format(slug=p["slug"])}

  <!-- HERO -->
  <section class="wrap page-hero cs-hero">
    <a class="cs-back reveal" href="work.html{'#logo-design' if p['kind'] == 'logo' else ''}"><i class="fa-solid fa-arrow-left"></i> All work</a>

    <p class="eyebrow eyebrow--blue reveal">{eyebrow}</p>
    <h1 class="reveal reveal-delay-1">{inline(headline)}</h1>
    <p class="cs-lede reveal reveal-delay-2">
      {inline(p["intro"])}
    </p>

    <dl class="cs-meta reveal reveal-delay-3">
{meta}
    </dl>
  </section>

  <!-- HERO IMAGE -->
  <section class="cs-hero-media reveal">
    <div class="wrap">
{figure(prj, p["hero"], p.get("hero_alt") or f"{title} — {label}", brand=True, eager=True, vt="p-" + p["slug"])}
    </div>
  </section>

  <!-- BODY: sticky facts + chapters -->
  <section class="section wrap cs-layout">

    <aside class="cs-aside">
      <div class="cs-aside-inner">
        <p class="mono-tag cs-aside-label">On this page</p>
        <ol class="cs-toc">
{toc}
        </ol>

        <div class="cs-swatch-strip" aria-hidden="true">{sw}</div>
{behance}
      </div>
    </aside>

    <div class="cs-content">

{body}
    </div>
  </section>

{more_section(p, items, prjs)}
'''
    return h + out + tail


def replace_between(text, name, content, path):
    a, b = f"<!-- ENGINE:{name}:START -->", f"<!-- ENGINE:{name}:END -->"
    if a not in text or b not in text:
        raise ProjectError(f"{path} is missing the {a} … {b} markers")
    i, j = text.index(a) + len(a), text.index(b)
    return text[:i] + "\n" + content + "\n      " + text[j:]


# ───────────────────────── main ─────────────────────────
def main(check=False):
    errors, prjs, pages = [], {}, {}
    if not check:
        normalise_folders()
    items = all_projects(errors)
    for p in items:
        prjs[p["slug"]] = Project(PROJECTS / p["slug"])
    tpl = TEMPLATE.read_text(encoding="utf-8")
    head, tail = tpl[:tpl.index('<main id="top"')], tpl[tpl.index("  <!-- CONTACT BAND -->"):]
    for p in items:
        try:
            pages[p["href"]] = page(p, prjs[p["slug"]], items, prjs, head, tail)
        except ProjectError as e:
            errors.append(str(e))
    if errors:
        print("\nPortfolio build failed:\n  - " + "\n  - ".join(errors), file=sys.stderr)
        sys.exit(1)
    print(f"{len(items)} projects OK: " + ", ".join(p["slug"] for p in items))
    if check:
        return

    for name, html_text in list(pages.items()):
        f = ROOT / name
        if not f.exists() or f.read_text(encoding="utf-8") != html_text:
            f.write_text(html_text, encoding="utf-8")
            print(f"  page   {name}")
    # remove pages of deleted projects (only ones the engine built)
    for f in list(ROOT.glob("case-*.html")) + list(ROOT.glob("logo-*.html")):
        if f.name not in pages and "built by portfolio engine" in f.read_text(encoding="utf-8")[:20000]:
            f.unlink()
            print(f"  removed {f.name}")

    cases = [p for p in items if p["kind"] == "case"]
    logos = [p for p in items if p["kind"] == "logo"]
    work = ROOT / "work.html"
    w = work.read_text(encoding="utf-8")
    w = replace_between(w, "CASE-CARDS", "\n".join(card(p, prjs[p["slug"]], DELAYS[i % 2], with_desc=True) for i, p in enumerate(cases)), "work.html")
    w = replace_between(w, "LOGO-CARDS", "\n".join(card(p, prjs[p["slug"]], DELAYS[i % 3], with_desc=True) for i, p in enumerate(logos)), "work.html")
    w = re.sub(r'(href="#brand-identity">Brand Identity &middot; )\d+', rf"\g<1>{len(cases)}", w)
    w = re.sub(r'(href="#logo-design">Logo Design &middot; )\d+', rf"\g<1>{len(logos)}", w)
    work.write_text(w, encoding="utf-8")

    featured = [p for p in items if p.get("featured")][:4] or cases[:4]
    idx = ROOT / "index.html"
    x = idx.read_text(encoding="utf-8")
    x = replace_between(x, "FEATURED", "\n".join(card(p, prjs[p["slug"]], DELAYS[i % 2]) for i, p in enumerate(featured)), "index.html")
    x = re.sub(r"View Complete Portfolio \(\d+\+? Projects\)", f"View Complete Portfolio ({len(items)} Projects)", x)
    idx.write_text(x, encoding="utf-8")

    import journal
    jpages, jdates = journal.build(head, tail)
    pages.update({k: None for k in jpages})

    import gallery
    gpages = gallery.build(head, tail)
    for name, html_text in gpages.items():
        f = ROOT / name
        if not f.exists() or f.read_text(encoding="utf-8") != html_text:
            f.write_text(html_text, encoding="utf-8")
            print(f"  page   {name}")
    pages.update({k: None for k in gpages})

    build_testimonials(items)

    static = ["", "work.html", "about.html", "services.html", "framework.html", "blog.html", "contact.html"]
    urls = [u for u in static if u == "" or (ROOT / u).exists()] + list(pages)
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        pr = "1.0" if u == "" else "0.8" if u in static else "0.7"
        lm = f"<lastmod>{jdates[u]}</lastmod>" if u in jdates else ""
        sm.append(f"  <url><loc>{SITE_URL}/{u}</loc>{lm}<priority>{pr}</priority></url>")
    sm.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(sm) + "\n", encoding="utf-8")

    version_assets()

    if _cache is not None:
        CACHE.write_text(json.dumps(_cache, indent=1, sort_keys=True))
    print("Build complete.")


def build_testimonials(items):
    """Homepage 'What clients say' section from testimonials/testimonials.md (hidden when empty)."""
    src = ROOT / "testimonials" / "testimonials.md"
    entries = []
    if src.exists():
        try:
            entries = yaml.safe_load(src.read_text(encoding="utf-8")) or []
        except yaml.YAMLError as e:
            raise ProjectError(f"testimonials/testimonials.md could not be read: {e}")
        if not isinstance(entries, list):
            raise ProjectError("testimonials/testimonials.md must be a list of '- quote:' blocks")
    hrefs = {p["slug"]: p for p in items}
    cards = []
    for k, e in enumerate(entries):
        if not isinstance(e, dict) or not e.get("quote") or not e.get("name"):
            raise ProjectError(f"testimonials/testimonials.md entry {k + 1} needs at least quote: and name:")
        who = ", ".join(str(x) for x in (e.get("role"), e.get("company")) if x)
        photo = ""
        if e.get("photo"):
            f = ROOT / "testimonials" / str(e["photo"])
            if not f.exists():
                raise ProjectError(f"testimonials/testimonials.md: photo {e['photo']} is not in the testimonials folder")
            out = optimise(f, "testimonials", slugify(f.stem))
            photo = f'<img src="{out.relative_to(ROOT).as_posix()}" alt="" width="56" height="56" loading="lazy"/>'
        else:
            initials = "".join(w[0] for w in str(e["name"]).split()[:2]).upper()
            photo = f'<span class="quote-initials" aria-hidden="true">{esc(initials)}</span>'
        link = ""
        if e.get("project") and e["project"] in hrefs:
            pr = hrefs[e["project"]]
            link = f'\n          <a class="case-link" href="{pr["href"]}">See the {esc(pr["title"])} project <i class="fa-solid fa-arrow-right"></i></a>'
        cards.append(f'''      <figure class="quote-card reveal{DELAYS[k % 3]}">
        <blockquote>{inline(e["quote"])}</blockquote>
        <figcaption>
          {photo}
          <div><strong>{esc(e["name"])}</strong>{f"<span>{esc(who)}</span>" if who else ""}</div>
        </figcaption>{link}
      </figure>''')
    html_out = ""
    if cards:
        html_out = '''  <section class="section wrap testimonials" id="testimonials" style="border-top:1px solid var(--line);">
    <div class="section-head">
      <div>
        <p class="eyebrow eyebrow--blue reveal">Testimonials</p>
        <h2 class="reveal reveal-delay-1">What clients <em>say.</em></h2>
      </div>
    </div>
    <div class="quote-grid">
''' + "\n".join(cards) + '''
    </div>
  </section>'''
    idx = ROOT / "index.html"
    x = idx.read_text(encoding="utf-8")
    a, b = "<!-- ENGINE:TESTIMONIALS:START -->", "<!-- ENGINE:TESTIMONIALS:END -->"
    if a in x:
        i, j = x.index(a) + len(a), x.index(b)
        x = x[:i] + ("\n" + html_out + "\n  " if html_out else "\n  ") + x[j:]
        idx.write_text(x, encoding="utf-8")


def version_assets():
    """Add ?v=<content hash> to styles and scripts in every page, so browsers fetch the new file after each change."""
    assets = ["css/styles.css", "css/icons.css", "js/main.js"]
    ver = {a: hashlib.sha1((ROOT / a).read_bytes()).hexdigest()[:8] for a in assets if (ROOT / a).exists()}
    pages = [f for f in ROOT.glob("*.html") if not f.name.startswith("google")] + [TEMPLATE]
    for f in pages:
        text = f.read_text(encoding="utf-8")
        new = text
        for a, v in ver.items():
            new = re.sub(r'((?:href|src)="/?' + re.escape(a) + r')(\?v=[0-9a-f]+)?"', r'\1?v=' + v + '"', new)
        if new != text:
            f.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    main(check="--check" in sys.argv)
