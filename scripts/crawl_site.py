#!/usr/bin/env python3
"""
Multi-page site crawler for documentation websites.
Discovers internal links, crawls each page, and merges into a single Markdown.
"""

import argparse
import asyncio
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

from playwright.async_api import async_playwright


def normalize_url(url: str) -> str:
    """Remove trailing slash and fragment for deduplication."""
    parsed = urlparse(url)
    path = parsed.path.rstrip("/")
    return f"{parsed.scheme}://{parsed.netloc}{path}"


async def extract_content(page) -> str:
    """Extract main content HTML from a page using common selectors."""
    selectors = [
        "#content",
        ".mdx-content",
        "article",
        "main",
        ".doc-content",
        ".markdown-body",
        "[role='main']",
        ".content",
    ]
    for sel in selectors:
        if await page.locator(sel).count() > 0:
            html = await page.locator(sel).first.inner_html()
            return html
    # Fallback: body minus nav/header/footer
    return await page.evaluate("""
        () => {
            const clone = document.body.cloneNode(true);
            const removeSelectors = ['nav', 'header', 'footer', 'aside', '.sidebar', '.navigation', '.menu'];
            removeSelectors.forEach(s => {
                clone.querySelectorAll(s).forEach(el => el.remove());
            });
            return clone.innerHTML;
        }
    """)


async def discover_links(page, base_url: str, pattern: str = None) -> list:
    """Discover internal links matching an optional pattern."""
    parsed_base = urlparse(base_url)
    base_domain = f"{parsed_base.scheme}://{parsed_base.netloc}"

    hrefs = await page.evaluate("""
        () => Array.from(document.querySelectorAll('a[href]')).map(a => a.getAttribute('href'))
    """)

    links = set()
    for href in hrefs:
        if not href:
            continue
        full = urljoin(base_url, href)
        parsed = urlparse(full)
        if parsed.netloc != parsed_base.netloc:
            continue
        full = normalize_url(full)
        if pattern and not re.search(pattern, full):
            continue
        links.add(full)

    return sorted(links)


async def crawl_site(start_url: str, output_path: str, link_pattern: str = None,
                     max_pages: int = 100, delay: float = 1.5, headless: bool = True):
    """Crawl a documentation site starting from start_url."""
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    visited = set()
    to_visit = [normalize_url(start_url)]
    pages_data = []  # [(url, title, markdown)]

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1440, "height": 900},
        )

        while to_visit and len(visited) < max_pages:
            url = to_visit.pop(0)
            if url in visited:
                continue
            visited.add(url)

            page = await context.new_page()
            try:
                print(f"[{len(visited)}/{max_pages}] Crawling {url} ...")
                resp = await page.goto(url, wait_until="networkidle", timeout=60000)
                await asyncio.sleep(1.5)

                if resp and resp.status >= 400:
                    print(f"  -> HTTP {resp.status}, skipping")
                    continue

                title = await page.title()
                html = await extract_content(page)

                # Convert to markdown
                try:
                    import markdownify
                    md = markdownify.markdownify(html, heading_style="ATX")
                except Exception as e:
                    print(f"  -> markdownify error: {e}, using plain text fallback")
                    md = html

                pages_data.append((url, title, md))
                print(f"  -> Title: {title[:60]} | Markdown: {len(md)} chars")

                # Discover new links from this page
                new_links = await discover_links(page, url, link_pattern)
                for link in new_links:
                    if link not in visited and link not in to_visit:
                        to_visit.append(link)

            except Exception as e:
                print(f"  -> Error: {e}")
            finally:
                await page.close()

            if to_visit:
                await asyncio.sleep(delay)

        await browser.close()

    # Build merged markdown
    md_parts = [f"# Site Documentation\n\n> Source: {start_url}\n> Total pages: {len(pages_data)}\n"]

    # Table of contents
    md_parts.append("\n## Table of Contents\n")
    for i, (url, title, _) in enumerate(pages_data, 1):
        md_parts.append(f"{i}. [{title}]({url})")

    # Content per page
    for i, (url, title, md) in enumerate(pages_data, 1):
        md_parts.append(f"\n---\n\n## {i}. {title}\n")
        md_parts.append(f"> URL: {url}\n")
        md_parts.append(md)

    full_md = "\n".join(md_parts)
    output_file.write_text(full_md, encoding="utf-8")
    print(f"\n✅ Merged {len(pages_data)} pages ({len(full_md)} chars) into {output_file}")
    return output_file


def main():
    parser = argparse.ArgumentParser(description="Crawl a doc site to merged Markdown")
    parser.add_argument("url", help="Starting URL")
    parser.add_argument("-o", "--output", required=True, help="Output markdown file path")
    parser.add_argument("--pattern", help="Regex pattern to filter discovered links")
    parser.add_argument("--max-pages", type=int, default=50, help="Max pages to crawl")
    parser.add_argument("--delay", type=float, default=1.5, help="Delay between pages (seconds)")
    parser.add_argument("--headless", action="store_true", default=True)
    parser.add_argument("--no-headless", dest="headless", action="store_false")
    args = parser.parse_args()

    asyncio.run(crawl_site(
        args.url, args.output,
        link_pattern=args.pattern,
        max_pages=args.max_pages,
        delay=args.delay,
        headless=args.headless
    ))


if __name__ == "__main__":
    main()
