"""Autopilot guides on the blog. Run from the repo root: python3 tests/test_blog_posts.py
Uses a throwaway copy of blog/posts, so the real folder is never touched."""
import os, shutil, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import blog_posts
tmp = Path(tempfile.mkdtemp()); blog_posts.POSTS = tmp
from fastapi.testclient import TestClient
from main import app
c = TestClient(app)

GOOD = """---
title: Getting a tattoo before New Year's Eve
description: Practical advice on healing, outfits and walk-ins in Enfield.
date: 2026-12-10
slug: tattoo-before-new-years-eve
tags:
- planning
draft: false
---

Intro paragraph with [a link](https://www.tattlabstudios.co.uk/contact).

# A stray h1

## Plan around healing

- one
- two

<script>alert(1)</script><img src=x onerror=alert(1)>
"""
(tmp / "tattoo-before-new-years-eve.md").write_text(GOOD)
(tmp / "draft-one.md").write_text(GOOD.replace("draft: false", "draft: true"))
(tmp / "Bad Slug.md").write_text(GOOD)
(tmp / "broken.md").write_text("no front matter")
blog_posts.all_posts.cache_clear()

# the original guides are untouched and still served from their files
for slug in ("how-to-choose-your-tattoo-style", "tattoo-aftercare-guide", "how-much-does-a-tattoo-cost-in-london"):
    r = c.get(f"/blog/{slug}")
    assert r.status_code == 200 and r.text == (ROOT / "blog" / f"{slug}.html").read_text(), slug

# an autopilot guide renders in the same design, cleaned
r = c.get("/blog/tattoo-before-new-years-eve")
t = r.text
assert r.status_code == 200, r.status_code
assert "{{" not in t and "<script>alert" not in t and "onerror" not in t
assert "<h1>A stray" not in t and "<h2>A stray h1</h2>" in t
assert 'rel="canonical" href="https://www.tattlabstudios.co.uk/blog/tattoo-before-new-years-eve"' in t
assert "Getting a tattoo before New Year&#x27;s Eve" in t and '"@type": "Article"' in t
assert 'class="article-body"' in t and "Planning" in t and "1 min read" in t
assert "<!--FOOTER:START-->" in t and "/shared.css" in t

# drafts, bad names and broken files aren't served
assert c.get("/blog/draft-one").status_code == 404
assert c.get("/blog/broken").status_code == 404
assert len(blog_posts.all_posts()) == 1

# the list keeps the 3 originals first, then the new card; sitemap includes it
r = c.get("/blog").text
order = [r.find(f'href="/blog/{s}"') for s in ("how-to-choose-your-tattoo-style", "tattoo-aftercare-guide",
                                                "how-much-does-a-tattoo-cost-in-london", "tattoo-before-new-years-eve")]
assert all(i > 0 for i in order) and order == sorted(order), order
sm = c.get("/sitemap.xml")
assert sm.status_code == 200 and "/blog/tattoo-before-new-years-eve" in sm.text and sm.text.count("<url>") == 13

# with no autopilot guides the blog page is byte-for-byte the original apart from the marker
shutil.rmtree(tmp); tmp.mkdir(); blog_posts.all_posts.cache_clear()
assert c.get("/blog").text == (ROOT / "blog.html").read_text().replace("<!--AUTOPILOT-GUIDES-->", "")
for path in ("/", "/contact", "/where-are-we", "/finance", "/tattoo-studio-edmonton", "/robots.txt"):
    assert c.get(path).status_code == 200, path
print("TATTLAB BLOG OK")
