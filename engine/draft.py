#!/usr/bin/env python3
"""
Drafts projects/<slug>/project.md with Claude for any project folder that has
documents and/or images but no project.md yet.

    ANTHROPIC_API_KEY=... python engine/draft.py            # all folders without project.md
    ANTHROPIC_API_KEY=... python engine/draft.py my-slug    # one folder (overwrites its project.md)

Reads: .pdf .docx .pptx .txt .md documents (text), plus the images in the folder.
If a folder has PDFs but few images, PDF pages are rendered as images so Claude can
pick slides from a brand-guidelines or presentation deck. Unused renders are deleted.
"""
import base64, io, json, os, re, sys, urllib.request
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import build  # noqa: E402

ROOT = build.ROOT
PROJECTS = build.PROJECTS
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
DOC_EXT = {".pdf", ".docx", ".pptx", ".txt", ".md"}
MAX_TEXT = 60000
MAX_IMAGES = 40
RENDER_PREFIX = "page-"


def doc_text(path):
    ext = path.suffix.lower()
    try:
        if ext == ".pdf":
            from pypdf import PdfReader
            return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
        if ext == ".docx":
            import docx
            d = docx.Document(str(path))
            parts = [p.text for p in d.paragraphs if p.text.strip()]
            for t in d.tables:
                for r in t.rows:
                    parts.append(" | ".join(c.text.strip() for c in r.cells))
            return "\n".join(parts)
        if ext == ".pptx":
            from pptx import Presentation
            out = []
            for i, s in enumerate(Presentation(str(path)).slides, 1):
                out.append(f"--- slide {i} ---")
                out += [sh.text_frame.text for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
            return "\n".join(out)
        if path.name.lower() != "project.md":
            return path.read_text(encoding="utf-8", errors="replace")
    except Exception as e:  # a broken document should not stop the others
        return f"[could not read {path.name}: {e}]"
    return ""


def render_pdf_pages(pdf, pdir, limit=30):
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(str(pdf))
    stem = build.slugify(pdf.stem)[:24]
    made = []
    for i in range(min(len(doc), limit)):
        page = doc[i]
        im = page.render(scale=1800 / page.get_width()).to_pil().convert("RGB")
        out = pdir / f"{RENDER_PREFIX}{stem}-{i + 1:02d}.jpg"
        im.save(out, "JPEG", quality=88)
        made.append(out)
    return made


def thumb_b64(path, size=640):
    im = Image.open(path)
    im.draft("RGB", (size * 2, size * 2))
    im = im.convert("RGB")
    im.thumbnail((size, size))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=78)
    return base64.b64encode(buf.getvalue()).decode()


def ask_claude(content, system):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("ANTHROPIC_API_KEY is not set: add it under GitHub → Settings → Secrets and variables → Actions.")
    body = json.dumps({"model": MODEL, "max_tokens": 8000, "system": system,
                       "messages": [{"role": "user", "content": content}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        data = json.loads(r.read())
    return "".join(b.get("text", "") for b in data["content"] if b["type"] == "text")


SYSTEM = """You write portfolio case studies for Aluko Oluwole Isaiah (thewoleisaiah), a brand identity designer based in Nigeria with 10 years of practice.

Absolute rules:
- Use ONLY facts found in the supplied documents and visible in the supplied images. Never invent clients, results, dates, quotes, numbers, locations or rationale. If something is unknown, leave that field or sentence out.
- Where the designer should confirm or add something, write an HTML comment on its own line in the body: <!-- CHECK: what to confirm -->
- Ignore template leftovers that contradict the rest of the material (for example an industry label that does not match the brand) and flag them with a CHECK comment.
- Never publish private details: personal emails, phone numbers, prices, invoices, proposal or contract terms.
- Write in plain, confident British English. Short sentences. No hype words (stunning, cutting-edge, elevate, seamless). Use "we" for the design team.
- Reference images ONLY by the exact file names listed (without folder), and only images that show finished design work. Skip AI-generated inspiration boards and photos that are not the work.
- Return ONLY the complete project.md file, starting with the --- line. No code fences, no commentary."""


def draft(pdir, force=False):
    md = pdir / "project.md"
    if md.exists() and not force:
        return False
    docs = [p for p in sorted(pdir.rglob("*")) if p.is_file() and p.suffix.lower() in DOC_EXT and p.name != "project.md"]
    images = [p for p in sorted(pdir.rglob("*")) if p.is_file() and p.suffix.lower() in build.IMG_EXT and not p.name.startswith(RENDER_PREFIX)]
    rendered = []
    if len(images) < 6:
        for pdf in [d for d in docs if d.suffix.lower() == ".pdf"]:
            rendered += render_pdf_pages(pdf, pdir)
    pool = (images + rendered)[:MAX_IMAGES]
    if not docs and not pool:
        return False
    print(f"drafting projects/{pdir.name}/project.md from {len(docs)} document(s) and {len(pool)} image(s)")

    text = ""
    for d in docs:
        text += f"\n\n===== {d.relative_to(pdir)} =====\n{doc_text(d)}"
    text = re.sub(r"\n{3,}", "\n\n", text)[:MAX_TEXT]
    template = (PROJECTS / "_TEMPLATE" / "project.md").read_text(encoding="utf-8")
    example = (PROJECTS / "black-edge-legal" / "project.md").read_text(encoding="utf-8")
    existing = sorted(p.name for p in PROJECTS.iterdir() if (p / "project.md").exists())

    content = [{"type": "text", "text": f"""Project folder: projects/{pdir.name}/
Other projects already on the site: {', '.join(existing)}

FORMAT REFERENCE (follow exactly):
{template}

A FINISHED EXAMPLE FOR TONE AND STRUCTURE:
{example}

Decide `type`: "case" for a full brand identity (strategy, logo, colours, type, applications), "logo" for logo-only work (a mark with a few colourways or mockups).
Pick a strong applied image for `hero` and a clean logo-on-colour image for `card_image`.
Set `order` to 999 so it goes at the end of its section.

DOCUMENTS:
{text or '(no documents: write only from what the images show, and keep it short)'}

IMAGES (file name, then the image):"""}]
    for p in pool:
        content.append({"type": "text", "text": f"\n{p.name}"})
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": thumb_b64(p)}})
    content.append({"type": "text", "text": "\nNow write the complete project.md."})

    error = None
    for attempt in range(2):
        msg = content if not error else content + [{"type": "text", "text": f"\nYour previous file failed validation with: {error}\nFix it and return the full file again."}]
        out = ask_claude(msg, SYSTEM).strip()
        out = re.sub(r"^```\w*\n|\n```$", "", out).strip() + "\n"
        md.write_text(out, encoding="utf-8")
        try:
            p = build.load(pdir)
            if p:
                build.chapters(build.Project(pdir), p["_body"])
                prj = build.Project(pdir)
                for k in ("hero", "card_image"):
                    prj.img(p[k])
            error = None
            break
        except build.ProjectError as e:
            error = str(e)
            print("  validation failed, retrying:", error)
    if error:
        print("  draft still invalid; left in place for manual fixing:", error)

    used = md.read_text(encoding="utf-8")
    for r in rendered:  # keep only the PDF pages the draft actually uses
        if r.stem not in used and r.name not in used:
            r.unlink()
    return True


def main():
    build.normalise_folders()
    targets = sys.argv[1:]
    if not os.environ.get("ANTHROPIC_API_KEY"):
        waiting = [d.name for d in sorted(PROJECTS.iterdir()) if d.is_dir() and not d.name.startswith(("_", "."))
                   and not (d / "project.md").exists()]
        msg = ("No ANTHROPIC_API_KEY set, so automatic drafting is off. "
               + (f"Waiting for a project.md: {', '.join(waiting)}. " if waiting else "")
               + "Add a project.md to each folder (copy projects/_TEMPLATE/project.md) and it will build.")
        print(msg)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a") as f:
                f.write(msg + "\n")
        return
    dirs = [PROJECTS / t for t in targets] if targets else [
        d for d in sorted(PROJECTS.iterdir()) if d.is_dir() and not d.name.startswith(("_", "."))]
    n = sum(draft(d, force=bool(targets)) for d in dirs)
    print(f"{n} draft(s) written." if n else "Nothing to draft.")


if __name__ == "__main__":
    main()
