"""
Journal — builds journal-<slug>.html article pages and the cards on blog.html
from journal/<slug>/post.md. Called by build.py.
"""
import datetime as dt
import re
import sys

import build as B

JOURNAL = B.ROOT / "journal"
ASSETS = B.ROOT / "assets" / "journal"
CATEGORIES = {
    "brand": "Brand Thinking",
    "digital": "Digital Design",
    "practice": "Creative Practice",
    "faith": "Faith & Purpose",
}
MARK = "<!-- built by portfolio engine: edit journal/{slug}/post.md, not this file -->"


def _date(v, slug):
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v).strip())
    except ValueError:
        raise B.ProjectError(f"journal/{slug}/post.md: date must look like 2026-12-11")


def load_posts(errors):
    posts = []
    if not JOURNAL.exists():
        return posts
    for d in sorted(JOURNAL.iterdir()):
        if d.is_dir() and not d.name.startswith(("_", ".")) and B.slugify(d.name) != d.name and not (JOURNAL / B.slugify(d.name)).exists():
            d.rename(JOURNAL / B.slugify(d.name))
    for d in sorted(JOURNAL.iterdir()):
        if not d.is_dir() or d.name.startswith(("_", ".")) or not (d / "post.md").exists():
            continue
        try:
            text = (d / "post.md").read_text(encoding="utf-8")
            m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
            if not m:
                raise B.ProjectError(f"journal/{d.name}/post.md must start with a --- settings block")
            meta = B.front_matter(m[1], d.name)
            for k in ("title", "date", "category", "summary"):
                if not meta.get(k):
                    raise B.ProjectError(f"journal/{d.name}/post.md is missing '{k}:'")
            if meta["category"] not in CATEGORIES:
                raise B.ProjectError(f"journal/{d.name}/post.md: category must be one of {', '.join(CATEGORIES)}")
            if meta.get("draft"):
                continue
            meta["date"] = _date(meta["date"], d.name)
            meta["slug"] = d.name
            meta["_body"] = m[2]
            meta["href"] = f"journal-{d.name}.html"
            words = len(re.findall(r"\w+", m[2]))
            meta["minutes"] = max(1, round(words / 200))
            posts.append(meta)
        except B.ProjectError as e:
            errors.append(str(e))
    posts.sort(key=lambda p: (p["date"], float(p.get("week") or 0), p["slug"]), reverse=True)
    return posts


def nice_date(d):
    return f"{d.day} {d.strftime('%b %Y')}"


def render_body(prj, body):
    """Markdown-ish article body: ## / ### headings, paragraphs, lists, quotes, images, ::: blocks."""
    lines = body.splitlines()
    out, para, i = [], [], 0
    where = f"journal/{prj.slug}/post.md"

    def flush():
        if para:
            out.append(f"      <p>{B.inline(' '.join(s.strip() for s in para))}</p>")
            para.clear()

    while i < len(lines):
        s = lines[i].strip()
        if s.startswith(":::"):
            flush()
            spec = s[3:].strip().split(None, 1)
            j = i + 1
            while j < len(lines) and lines[j].strip() != ":::":
                j += 1
            if not spec or j >= len(lines):
                raise B.ProjectError(f'{where}: a "::: {spec[0] if spec else ""}" block is never closed with :::')
            out.append(B.block(prj, spec[0], spec[1] if len(spec) > 1 else "", lines[i + 1:j], where))
            i = j + 1
            continue
        if not s:
            flush()
        elif s.startswith("<!--"):
            flush()
            while "-->" not in lines[i]:
                i += 1
        elif s.startswith("### "):
            flush()
            out.append(f"      <h3>{B.inline(s[4:])}</h3>")
        elif s.startswith("## "):
            flush()
            out.append(f'      <h2 id="{B.slugify(s[3:])}">{B.inline(s[3:])}</h2>')
        elif s.startswith("![") :
            flush()
            out.append(B._img_line(prj, s, where))
        elif s.startswith("> "):
            flush()
            q = [s[2:]]
            while i + 1 < len(lines) and lines[i + 1].strip().startswith("> "):
                i += 1
                q.append(lines[i].strip()[2:])
            out.append(f'      <blockquote>{B.inline(" ".join(q))}</blockquote>')
        elif re.match(r"^([-*]|\d+\.)\s", s):
            flush()
            ordered = bool(re.match(r"^\d+\.", s))
            items = []
            while i < len(lines) and re.match(r"^([-*]|\d+\.)\s", lines[i].strip()):
                items.append(re.sub(r"^([-*]|\d+\.)\s+", "", lines[i].strip()))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"      <{tag}>\n" + "\n".join(f"        <li>{B.inline(x)}</li>" for x in items) + f"\n      </{tag}>")
            continue
        else:
            para.append(s)
        i += 1
    flush()
    return "\n".join(out)


def card(p, n, delay=""):
    cat = CATEGORIES[p["category"]].upper()
    kind = (p.get("type") or "Essay").upper()
    return f'''      <article class="service-card journal-card reveal{delay}" data-category="{p["category"]}">
        <div class="service-top">
          <span class="mono-tag" style="color:var(--blue-ink);">{B.esc(kind if p.get("type") else cat)}</span>
          <span class="mono-tag">{n:02d}</span>
        </div>
        <h3><a href="{p["href"]}">{B.inline(p["title"])}</a></h3>
        <p>{B.inline(p["summary"])}</p>
        <div class="journal-card-foot">
          <span class="mono-tag">{nice_date(p["date"])} · {p["minutes"]} min read</span>
          <a class="case-link" href="{p["href"]}">Read <i class="fa-solid fa-arrow-right"></i></a>
        </div>
      </article>'''


def page(p, posts, head, tail):
    prj = B.Project(JOURNAL / p["slug"], ASSETS)
    title, summary = p["title"], p["summary"]
    url = f"{B.SITE_URL}/{p['href']}"
    cover = ""
    og = f"{B.SITE_URL}/assets/wole-smile.jpg"
    if p.get("cover"):
        cover = B.figure(prj, p["cover"], p.get("cover_alt") or title, eager=True)
        src = prj.img(p["cover"])[0]
        og = src if src.startswith("http") else f"{B.SITE_URL}/{src}"
    h = head
    h = re.sub(r'<meta property="og:title" content="[^"]*"/>', f'<meta property="og:title" content="{B.attr(B.plain(title))}"/>', h)
    h = re.sub(r'<meta property="og:description" content="[^"]*"/>', f'<meta property="og:description" content="{B.attr(summary)}"/>', h)
    h = re.sub(r'<meta property="og:url" content="[^"]*"/>', f'<meta property="og:url" content="{url}"/>', h)
    h = re.sub(r'<meta property="og:image" content="[^"]*"/>', f'<meta property="og:image" content="{og}"/>', h)
    h = re.sub(r'<meta property="og:type" content="[^"]*"/>', '<meta property="og:type" content="article"/>', h)
    h = re.sub(r'<link rel="canonical" href="[^"]*"\s*/?>', f'<link rel="canonical" href="{url}"/>', h)
    h = re.sub(r"<title>.*?</title>", f"<title>{B.esc(B.plain(title))} | thewoleisaiah</title>", h, flags=re.S)
    h = re.sub(r'<meta name="description" content="[^"]*"/>', f'<meta name="description" content="{B.attr(B.seo_desc(summary))}"/>', h)
    h = re.sub(r'\n<script type="application/ld\+json">.*?</script>', "", h, flags=re.S)
    iso = p["date"].isoformat()
    post = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": B.plain(title)[:110],
            "description": B.seo_desc(summary), "datePublished": iso, "dateModified": iso,
            "author": B.PERSON_REF, "publisher": B.PERSON_REF, "image": og, "url": url,
            "mainEntityOfPage": url, "articleSection": CATEGORIES[p["category"]], "inLanguage": "en",
            "wordCount": len(re.findall(r"\w+", p["_body"]))}
    if p.get("type"):
        post["isPartOf"] = {"@type": "CreativeWorkSeries", "name": "IN THE BEGINNING"} if "In the Beginning" in p["type"] else None
        if not post["isPartOf"]:
            del post["isPartOf"]
    crumbs = B.breadcrumb([("Home", f"{B.SITE_URL}/"), ("Writing", f"{B.SITE_URL}/blog.html"), (B.plain(title), url)])
    meta = (f'\n<meta property="article:published_time" content="{iso}"/>'
            f'\n<meta property="article:author" content="Aluko Oluwole Isaiah"/>'
            f'\n<meta property="article:section" content="{B.attr(CATEGORIES[p["category"]])}"/>')
    h = h.replace("</head>", meta + B.jsonld(post, crumbs) + "\n</head>", 1)
    h = re.sub(r'<li><a href="work.html"[^>]*>', '<li><a href="work.html">', h)
    h = re.sub(r'<li><a href="blog.html"[^>]*>', '<li><a href="blog.html" class="active" aria-current="page">', h)
    body = render_body(prj, p["_body"])
    others = [q for q in posts if q["slug"] != p["slug"]][:3]
    more = ""
    if others:
        cards = "\n".join(card(q, posts.index(q) + 1, B.DELAYS[k]) for k, q in enumerate(others))
        more = f'''
  <section class="section wrap" style="border-top:1px solid var(--line);">
    <div class="section-head">
      <div>
        <p class="eyebrow eyebrow--blue reveal">Keep reading</p>
        <h2 class="reveal reveal-delay-1">More from the <em>journal.</em></h2>
      </div>
      <a class="text-link reveal" href="blog.html">All essays <i class="fa-solid fa-arrow-right"></i></a>
    </div>
    <div class="service-grid journal-grid">
{cards}
    </div>
  </section>
'''
    share = f"https://www.linkedin.com/sharing/share-offsite/?url={url}"
    out = f'''<main id="top" class="article">
  {MARK.format(slug=p["slug"])}

  <section class="wrap page-hero cs-hero article-hero">
    <a class="cs-back reveal" href="blog.html"><i class="fa-solid fa-arrow-left"></i> All writing</a>
    <p class="eyebrow eyebrow--blue reveal">{B.esc(CATEGORIES[p["category"]])} · {B.esc(p.get("type") or "Essay")}</p>
    <h1 class="reveal reveal-delay-1">{B.inline(title)}</h1>
    <p class="cs-lede reveal reveal-delay-2">{B.inline(summary)}</p>
    <div class="article-byline reveal reveal-delay-3">
      <img src="assets/wole-avatar.jpg" alt="" width="44" height="44" decoding="async"/>
      <div>
        <strong>Aluko Oluwole Isaiah</strong>
        <span class="mono-tag">{nice_date(p["date"])} · {p["minutes"]} min read</span>
      </div>
    </div>
  </section>
{f'  <section class="wrap article-cover reveal">{chr(10)}{cover}{chr(10)}  </section>' if cover else ""}
  <section class="section wrap article-body">
    <div class="prose">
{body}
      <div class="article-end">
        <a class="btn btn--blue" href="{share}" target="_blank" rel="noopener">Share on LinkedIn <i class="fa-brands fa-linkedin-in"></i></a>
        <a class="text-link" href="blog.html">Back to the journal <i class="fa-solid fa-arrow-right"></i></a>
      </div>
    </div>
  </section>
{more}
'''
    return h + out + tail


def build(head, tail):
    errors = []
    posts = load_posts(errors)
    pages = {}
    for p in posts:
        try:
            pages[p["href"]] = page(p, posts, head, tail)
        except B.ProjectError as e:
            errors.append(str(e))
    if errors:
        print("\nJournal build failed:\n  - " + "\n  - ".join(errors), file=sys.stderr)
        sys.exit(1)

    for name, html_text in pages.items():
        f = B.ROOT / name
        if not f.exists() or f.read_text(encoding="utf-8") != html_text:
            f.write_text(html_text, encoding="utf-8")
            print(f"  page   {name}")
    for f in B.ROOT.glob("journal-*.html"):
        if f.name not in pages and "built by portfolio engine" in f.read_text(encoding="utf-8")[:20000]:
            f.unlink()
            print(f"  removed {f.name}")

    blog = B.ROOT / "blog.html"
    t = blog.read_text(encoding="utf-8")
    if posts:
        cards = "\n".join(card(p, i + 1, B.DELAYS[i % 3]) for i, p in enumerate(posts))
    else:
        cards = '''      <div class="journal-empty reveal">
        <p class="mono-tag">First essays in progress</p>
        <h3>The first essays are being written.</h3>
        <p>Subscribe below and they'll come straight to your inbox.</p>
      </div>'''
    t = B.replace_between(t, "JOURNAL-CARDS", cards, "blog.html")
    used = [c for c in CATEGORIES if any(p["category"] == c for p in posts)]
    filters = ""
    if len(used) > 1:
        filters = '      <button class="filter-btn active" data-filter="all">All</button>\n' + "\n".join(
            f'      <button class="filter-btn" data-filter="{c}">{B.esc(CATEGORIES[c])}</button>' for c in used)
    t = B.replace_between(t, "JOURNAL-FILTERS", filters, "blog.html")
    listing = {"@context": "https://schema.org", "@type": "Blog", "name": "Writing by thewoleisaiah",
               "url": f"{B.SITE_URL}/blog.html", "author": B.PERSON_REF, "inLanguage": "en",
               "blogPost": [{"@type": "BlogPosting", "headline": B.plain(p["title"])[:110], "url": f"{B.SITE_URL}/{p['href']}",
                             "datePublished": p["date"].isoformat(), "author": B.PERSON_REF} for p in posts]}
    t = re.sub(r'\n<script type="application/ld\+json">.*?</script>', "", t, flags=re.S)
    t = re.sub(r"\s*</head>", "\n</head>", t, count=1)
    t = t.replace("</head>", B.jsonld(listing).lstrip("\n") + "\n</head>", 1)
    blog.write_text(t, encoding="utf-8")
    print(f"{len(posts)} journal post(s)")
    return list(pages), {p["href"]: p["date"].isoformat() for p in posts}
