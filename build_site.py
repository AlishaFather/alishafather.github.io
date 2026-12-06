"""Publish the site's existing page content as nested GitHub Pages directories."""

import argparse
import html
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


# Source view ID, public path, and the display name for the section index.
SECTION_PAGES = {
    "about-page": ("/achievements/", "Achievements"),
    "arcade-page": ("/games/", "My Game Portfolio"),
    "art-page": ("/art/", "My Art Portfolio"),
    "contact-page": ("/contact/", "Contact & Updates"),
}
CHILDREN = {
    "about-page": {
        "english": "english-certification",
        "math": "math-awards",
        "drawing-awards": "drawing-awards",
        "coding-awards": "coding-game-design-awards",
    },
    "arcade-page": {
        "slime-slayer": "slime-slayer",
        "recover-earth": "recover-earth",
        "ride-together": "ride-together",
        "summer-world": "summer-world",
    },
    "art-page": {
        "abstract-art": "abstract-art",
        "landscape-art": "landscape-art",
        "cartoon-art": "cartoon-art",
        "game-asset": "game-asset",
    },
    "contact-page": {
        "contact-email": "email",
        "devlog": "devlog",
        "recruitment": "team-recruitment",
        "announcement": "announcement",
    },
}

BREADCRUMB_CSS = """
main.view > .breadcrumbs { grid-column: 1 / -1; }
.breadcrumbs { display: flex; flex-wrap: wrap; align-items: baseline; gap: .35rem .6rem; margin-bottom: 1.5rem; font-size: .95rem; }
.breadcrumbs [aria-current="page"] { color: #e4d9ee; }
"""


class PageLinks(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.ids = set()
        self.links = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            fragment = attrs["id"]
            if fragment in self.ids:
                raise ValueError(f"Duplicate HTML ID: {fragment}")
            self.ids.add(fragment)
        if tag in {"a", "link"} and "href" in attrs:
            self.links.append(attrs["href"])


def breadcrumbs(title, parent):
    parts = ['<a href="/">Home</a>']
    if parent:
        path, name = SECTION_PAGES[parent]
        parts.append(f'<a href="{path}">{html.escape(name)}</a>')
    parts.append(f'<span aria-current="page">{html.escape(title)}</span>')
    separator = '<span aria-hidden="true">›</span>'
    return '<nav class="breadcrumbs" aria-label="Breadcrumb">' + separator.join(parts) + "</nav>"


def build(source):
    styles = re.search(r"<style>(.*?)</style>", source, re.S).group(1).strip()
    pages = {}
    for match in re.finditer(r'<main\b([^>]*)>(.*?)</main>', source, re.S):
        name = re.search(r'\bid="([^"]+)"', match[1]).group(1)
        if name in pages:
            raise ValueError(f"Duplicate source view: {name}")
        pages[name] = match[0]
    paths = {"home": "/", **{name: info[0] for name, info in SECTION_PAGES.items()}}
    parents = {}
    for section, children in CHILDREN.items():
        for name, slug in children.items():
            paths[name] = paths[section] + slug + "/"
            parents[name] = section
    if set(pages) != set(paths) or len(set(paths.values())) != len(paths):
        raise ValueError("Public routes must correspond one-to-one with source views")

    targets = {}
    for name, markup in pages.items():
        for fragment in PageLinks(markup).ids:
            if fragment in targets:
                raise ValueError(f"Duplicate source fragment: {fragment}")
            targets[fragment] = paths[name] if name == fragment else f"{paths[name]}#{fragment}"

    output = {"assets/site.css": styles + "\n" + BREADCRUMB_CSS, ".nojekyll": ""}
    for name, markup in pages.items():
        title_match = re.search(r"<h1\b[^>]*>(.*?)</h1>", markup, re.S)
        original_title = html.unescape(re.sub(r"<[^>]+>", "", title_match[1])).strip()
        title = SECTION_PAGES.get(name, ("", original_title))[1]
        if name in SECTION_PAGES:
            markup = markup.replace(title_match[1], html.escape(title), 1)
        markup = re.sub(r'(<main\b[^>]*?) hidden(?=>)', r'\1', markup, count=1)
        if name != "home":
            markup, count = re.subn(
                r'<a class="back" href="#[^"]+">[^<]*</a>',
                breadcrumbs(title, parents.get(name)),
                markup,
                count=1,
            )
            if count != 1:
                raise ValueError(f"Missing parent navigation: {name}")
        markup = re.sub(r'href="#([^"]+)"', lambda match: f'href="{targets[match[1]]}"', markup)
        document_title = title if name == "home" else f"{title} | Alisha’s Home"
        output[paths[name].lstrip("/") + "index.html"] = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(document_title)}</title>
<link rel="stylesheet" href="/assets/site.css">
</head>
<body>
{markup}
</body>
</html>
"""

    validate(output)
    return output


def validate(files):
    documents = {
        "/" + name.removesuffix("index.html"): PageLinks(source)
        for name, source in files.items()
        if name.endswith("index.html")
    }
    for current, document in documents.items():
        for href in document.links:
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            path = url.path or current
            if path in documents:
                if url.fragment and url.fragment not in documents[path].ids:
                    raise ValueError(f"Missing fragment: {current} → {href}")
            elif path.lstrip("/") not in files:
                raise ValueError(f"Missing file: {current} → {href}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("index.html"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    files = build(args.source.read_text(encoding="utf-8"))
    for name, content in files.items():
        path = args.output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    print(f"Built and validated {len(files) - 2} HTML pages")


if __name__ == "__main__":
    main()
