"""Guides added by the SEO Autopilot.

The autopilot commits each new guide as blog/posts/<slug>.md (front matter + Markdown) to this repo, which
deploys the site. They're shown with the same card and article design as the hand-written guides:
  /blog            the three original guides stay first, autopilot guides follow, newest first
  /blog/<slug>     blog/_post_template.html (made from the aftercare guide) filled in
  /sitemap.xml     the static sitemap plus each autopilot guide
The hand-written guide pages are never changed. Markdown is converted to HTML and cleaned so a guide can
only contain text markup.
"""
import html as H
import json
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

import markdown
import nh3
import yaml

ROOT = Path(__file__).parent
POSTS = ROOT / "blog" / "posts"
TEMPLATE = ROOT / "blog" / "_post_template.html"
SITE = "https://www.tattlabstudios.co.uk"
TAGS = {"h2", "h3", "h4", "p", "ul", "ol", "li", "strong", "em", "a", "blockquote", "br", "table", "thead", "tbody",
        "tr", "th", "td"}
SLUG_OK = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _clean(html: str) -> str:
    html = re.sub(r"<(/?)h1\b", r"<\1h2", html, flags=re.I)   # the page already has its h1
    return nh3.clean(html, tags=TAGS, attributes={"a": {"href", "title"}}, url_schemes={"https", "mailto", "tel"},
                     link_rel="noopener")


def _read(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        return None
    try:
        fm = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        return None
    slug = path.stem
    if not isinstance(fm, dict) or fm.get("draft") or not fm.get("title") or not SLUG_OK.match(slug):
        return None
    body = m.group(2)
    words = len(body.split())
    d = fm.get("date")
    d = d if isinstance(d, date) else date.fromisoformat(str(d)) if d else date.today()
    tags = fm.get("tags") or []
    return {"slug": slug, "title": str(fm["title"]), "description": str(fm.get("description") or ""),
            "date": d, "tag": str(tags[0]).title() if tags else "Guide", "minutes": max(1, -(-words // 220)),
            "html": _clean(markdown.markdown(body, extensions=["tables"]))}


@lru_cache(maxsize=1)
def all_posts() -> tuple:
    """Newest first. Cached: the files only change with a deploy."""
    posts = [p for p in (_read(f) for f in sorted(POSTS.glob("*.md"))) if p] if POSTS.is_dir() else []
    return tuple(sorted(posts, key=lambda p: p["date"], reverse=True))


def get(slug: str) -> dict | None:
    return next((p for p in all_posts() if p["slug"] == slug), None)


def render_post(p: dict) -> str:
    e = H.escape
    seo_title = p["title"] if len(p["title"]) > 44 else f"{p['title']} | TattLabStudios"
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": p["title"],
          "description": p["description"], "datePublished": p["date"].isoformat(),
          "author": {"@type": "Organization", "name": "TattLabStudios"},
          "publisher": {"@type": "Organization", "name": "TattLabStudios",
                        "logo": {"@type": "ImageObject", "url": f"{SITE}/assets/logo.png"}},
          "url": f"{SITE}/blog/{p['slug']}"}
    out = TEMPLATE.read_text(encoding="utf-8")
    for k, v in (("SEO_TITLE", e(seo_title)), ("TITLE", e(p["title"])), ("DESC", e(p["description"])),
                 ("SLUG", p["slug"]), ("TAG", e(p["tag"])), ("MINUTES", str(p["minutes"])),
                 ("LD", json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"))):
        out = out.replace("{{" + k + "}}", v)
    return out.replace("{{BODY}}", p["html"])   # last, so nothing inside a guide is treated as a placeholder


def cards() -> str:
    e = H.escape
    return "".join(f"""
        <div class="guide-item" data-reveal>
          <a href="/blog/{p['slug']}" class="guide-card glass-card">
            <span class="guide-tag">{e(p['tag'])}</span>
            <h2>{e(p['title'])}</h2>
            <p>{e(p['description'])}</p>
            <span class="guide-foot">
              <span class="guide-read">Read guide <span class="btn-arrow" aria-hidden="true">→</span></span>
              <span class="guide-time">{p['minutes']} min read</span>
            </span>
          </a>
        </div>""" for p in all_posts())


def blog_index() -> str:
    page = (ROOT / "blog.html").read_text(encoding="utf-8")
    return page.replace("<!--AUTOPILOT-GUIDES-->", cards(), 1)


def sitemap() -> str:
    xml = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    extra = "".join(f"  <url><loc>{SITE}/blog/{p['slug']}</loc><lastmod>{p['date'].isoformat()}</lastmod>"
                    f"<changefreq>monthly</changefreq><priority>0.6</priority></url>\n" for p in all_posts())
    return xml.replace("</urlset>", extra + "</urlset>", 1)
