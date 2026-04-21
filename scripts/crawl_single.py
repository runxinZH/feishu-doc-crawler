#!/usr/bin/env python3
"""
Production-grade Feishu/Lark wiki document crawler.
No API key required. Handles virtual rendering via multi-phase browser automation.

v2.0 Changelog:
- Table virtual-rendering trigger: sparse-clicks placeholder cells (pure JS,
  no Playwright locator overhead) to force Feishu cell-level lazy-loading.
- Table direct JS extraction: bypasses markdownify for <table> elements,
  eliminating empty-cell artifacts from virtual-render placeholders.
- Code-block fencing: detects consecutive code lines in innerText fallback
  and wraps with ```language fences.
- Empty-content filtering: strips all-empty table rows and blank code fences.
"""

import argparse
import asyncio
import hashlib
import re
import sys
from pathlib import Path
from playwright.async_api import async_playwright, TimeoutError as PWTimeout


def normalize(text: str) -> str:
    return re.sub(r"[\u200b\u200c\u200d\ufeff\x00-\x1f]", "", text).strip()


def clean_md(md: str) -> str:
    md = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", md)
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip()


def is_code_line(line: str) -> bool:
    s = line.strip()
    if not s or len(s) < 3:
        return False
    patterns = [
        r"^\s*(def |class |import |from |return |if |for |while |try:|except|else:|elif |print\()",
        r"^\s*(const |let |var |function |=> |console\.|await |async |export |import )",
        r"^\s*(public |private |static |void |String |int |boolean |extends |new )",
        r"^\s*// |^\s*/\* |^\s*\*/|^\s*\* ",
        r"^\s*#\s*(include|define|pragma)",
        r"^\s*[\{\}\(\)\[\];=]+$",
        r"[;=\{\}\(\)\[\]][\s\w]*[;=\{\}\(\)\[\]]",
    ]
    return any(re.search(p, s) for p in patterns)


def infer_lang(code_sample: str) -> str:
    sample = code_sample.lower()
    if re.search(
        r"\b(def |import |class |print\(|async def |await |yield |lambda |__init__|self\.|except |raise |with open)",
        sample,
    ):
        return "python"
    if re.search(
        r"\b(const |let |var |function |=> |console\.|document\.|window\.|async function|await |export default|require\()",
        sample,
    ):
        return "javascript"
    if re.search(
        r"\b(public |private |static |class .*\{|\bString\b|\bint\b|\bboolean\b|\bvoid\b|System\.out|import java)",
        sample,
    ):
        return "java"
    if re.search(r"#include|int main\(|printf\(|std::|namespace |cout <<", sample):
        return "cpp"
    if re.search(r"<!DOCTYPE|<html|<div|<span|<script|<style", sample):
        return "html"
    if re.search(r'\{\s*"[\w-]+"\s*:', sample) and sample.count('"') > 4:
        return "json"
    return ""


async def trigger_table_cells_js(page, max_clicks: int = 10, stride: int = 4) -> int:
    """Pure-JS sparse click on table placeholder cells. Avoids Playwright locator
    overhead which caused EPIPE crashes at high frequency."""
    triggered = await page.evaluate(
        f"""
        () => {{
            if (!document.querySelector('table td .bear-virtual-renderUnit-placeholder'))
                return 0;
            const cells = document.querySelectorAll('table td');
            let n = 0;
            for (let i = 0; i < cells.length; i += {stride}) {{
                if (n >= {max_clicks}) break;
                const c = cells[i];
                if (c.querySelector('.bear-virtual-renderUnit-placeholder')) {{
                    c.scrollIntoView({{behavior: 'instant', block: 'nearest'}});
                    c.click();
                    n++;
                }}
            }}
            return n;
        }}
        """
    )
    if triggered > 0:
        await asyncio.sleep(0.5)
    return triggered


async def get_table_signature(page) -> str:
    sigs = await page.evaluate(
        """
        () => Array.from(document.querySelectorAll("table")).map(t => {
            const first = t.querySelector("tr");
            if (!first) return "";
            return first.textContent.trim().replace(/[\u200b\u200c\u200d\ufeff]/g, '').slice(0, 50);
        }).join("|")
        """
    )
    return hashlib.md5((sigs or "").encode()).hexdigest()[:16]


async def extract_tables_js(page) -> list:
    return await page.evaluate(
        """
        () => {
            const results = [];
            document.querySelectorAll('table').forEach(table => {
                const rows = table.querySelectorAll('tr');
                if (rows.length === 0) return;
                const mdRows = [];
                let maxCols = 0;
                for (const row of rows) {
                    const cells = Array.from(row.querySelectorAll('td, th'));
                    const cellTexts = cells.map(c => {
                        let text = c.textContent.replace(/[\u200b\u200c\u200d\ufeff]/g, '').trim();
                        text = text.replace(/\\|/g, '\\\\|');
                        return text;
                    });
                    if (cellTexts.length > maxCols) maxCols = cellTexts.length;
                    if (cellTexts.some(t => t.length > 0)) {
                        mdRows.push('| ' + cellTexts.join(' | ') + ' |');
                    }
                }
                if (mdRows.length >= 2) {
                    const padded = mdRows.map(r => {
                        const cols = r.split('|').slice(1, -1).map(s => s.trim());
                        while (cols.length < maxCols) cols.push('');
                        return '| ' + cols.join(' | ') + ' |';
                    });
                    const sep = '| ' + padded[0].split('|').slice(1, -1).map(() => '---').join(' | ') + ' |';
                    padded.splice(1, 0, sep);
                    const rect = table.getBoundingClientRect();
                    results.push({md: padded.join('\\n'), y: rect.top, rows: padded.length});
                }
            });
            return results;
        }
        """
    )


async def extract_blocks(page) -> list:
    return await page.evaluate(
        """
        () => {
            const results = [];
            function clean(t) { return t.replace(/[\u200b\u200c\u200d\ufeff\x00-\x1f]/g, '').trim(); }

            document.querySelectorAll('[data-block-type]').forEach(el => {
                const type = el.getAttribute('data-block-type');
                if (type === 'page' || type === 'table_cell' || type === 'table_row' || type === 'table') return;
                const text = el.textContent || '';
                if (!text.trim()) return;
                const r = el.getBoundingClientRect();
                results.push({ type, html: el.outerHTML, text, y: r.top });
            });

            document.querySelectorAll('.ace-line').forEach(el => {
                const text = el.textContent || '';
                if (!text.trim()) return;
                const r = el.getBoundingClientRect();
                const c = clean(text);
                const dup = results.some(x => Math.abs(x.y - r.top) < 3 && clean(x.text) === c);
                if (!dup) results.push({ type: 'line', html: el.outerHTML, text, y: r.top });
            });

            results.sort((a, b) => a.y - b.y);
            return results;
        }
        """
    )


async def get_inner_text(page) -> str:
    return await page.evaluate(
        """
        () => {
            const ed = document.querySelector('.editor-container') ||
                       document.querySelector('.page-main') ||
                       document.querySelector('.bear-web-x-container > div:first-child');
            return ed ? ed.innerText : '';
        }
        """
    )


async def click_robust(page, idx: int, wait_ms: int = 1100) -> bool:
    for attempt in range(2):
        try:
            fresh = await page.locator(".catalogue__list-item").all()
            if idx >= len(fresh):
                return False
            item = fresh[idx]
            await item.scroll_into_view_if_needed(timeout=4000)
            await item.click(timeout=4000)
            await asyncio.sleep(wait_ms / 1000)
            return True
        except PWTimeout:
            if attempt == 0:
                await page.evaluate(
                    "() => { const s = document.querySelector('.catalogue__scroller');"
                    "        if (s) s.scrollTop += 300; }"
                )
                await asyncio.sleep(0.5)
            else:
                return False
        except Exception:
            return False
    return False


async def crawl_feishu(url: str, out_path: str, headless: bool = True):
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    seen_texts = set()
    seen_tables = set()
    seen_table_sigs = set()
    text_chunks = []
    table_chunks = []  # list of (y, markdown_string)
    inner_lines = {}

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            viewport={"width": 1440, "height": 900},
        )

        print(f"[1/5] Loading {url} ...", file=sys.stderr)
        await page.goto(url, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(2.5)
        title = await page.title()
        print(f"      Title: {title}", file=sys.stderr)

        items = await page.locator(".catalogue__list-item").all()
        n = len(items)
        print(f"[2/5] Catalogue: {n} items", file=sys.stderr)

        async def maybe_trigger_and_extract_tables() -> tuple:
            """Trigger table rendering only when new tables with placeholders appear.
            Uses lightweight JS checks to avoid excessive Playwright calls."""
            # Quick check 1: any tables at all?
            has_tables = await page.evaluate(
                "() => document.querySelector('table') !== null"
            )
            if not has_tables:
                return 0, 0

            # Quick check 2: any placeholders in current tables?
            has_placeholders = await page.evaluate(
                "() => document.querySelector('table td .bear-virtual-renderUnit-placeholder') !== null"
            )

            triggered = 0
            if has_placeholders:
                tbl_sig = await get_table_signature(page)
                if tbl_sig not in seen_table_sigs:
                    seen_table_sigs.add(tbl_sig)
                    triggered = await trigger_table_cells_js(page)

            # Always extract tables (they may have been triggered by a previous click)
            tables = await extract_tables_js(page)
            new_cnt = 0
            for t in tables:
                sig = hashlib.md5(t["md"].encode()).hexdigest()[:16]
                if sig not in seen_tables:
                    seen_tables.add(sig)
                    table_chunks.append((t["y"], t["md"]))
                    new_cnt += 1
            return new_cnt, triggered

        async def snap() -> int:
            new_cnt = 0

            tbl_new, triggered = await maybe_trigger_and_extract_tables()
            new_cnt += tbl_new

            blocks = await extract_blocks(page)
            for b in blocks:
                sig = normalize(b["text"])
                if sig and sig not in seen_texts:
                    seen_texts.add(sig)
                    text_chunks.append(b["html"])
                    new_cnt += 1

            it = await get_inner_text(page)
            for line in it.split("\n"):
                nl = normalize(line)
                if nl and len(nl) > 2:
                    inner_lines[nl] = line

            return new_cnt, triggered

        # Forward
        print(f"[3/5] Forward click", file=sys.stderr)
        fwd = 0
        tbl_fwd = 0
        for i in range(n):
            if await click_robust(page, i, 1100):
                new, triggered = await snap()
                fwd += new
                tbl_fwd += triggered
                if new > 0 or i % 6 == 0:
                    try:
                        t = await items[i].inner_text()
                    except Exception:
                        t = f"item-{i}"
                    print(
                        f"      [{i+1:2}/{n}] {t[:32]:<32} +{new:3} | {len(text_chunks)}t {len(table_chunks)}b",
                        file=sys.stderr,
                    )
        print(f"      +{fwd} (tables triggered: {tbl_fwd})", file=sys.stderr)

        # Reverse
        print(f"[4/5] Reverse click", file=sys.stderr)
        rev = 0
        tbl_rev = 0
        for i in range(n - 1, -1, -1):
            if await click_robust(page, i, 1100):
                new, triggered = await snap()
                rev += new
                tbl_rev += triggered
                if new > 0:
                    try:
                        fresh = await page.locator(".catalogue__list-item").all()
                        t = await fresh[i].inner_text()
                    except Exception:
                        t = f"item-{i}"
                    print(
                        f"      [{i+1:2}] {t[:32]:<32} +{new:3} | {len(text_chunks)}t {len(table_chunks)}b",
                        file=sys.stderr,
                    )
        print(f"      +{rev} (tables triggered: {tbl_rev})", file=sys.stderr)

        # Sampling
        print(f"[5/5] Sampling + scroll", file=sys.stderr)
        samp = 0
        tbl_samp = 0
        for i in range(0, n, 3):
            if await click_robust(page, i, 1100):
                new, triggered = await snap()
                samp += new
                tbl_samp += triggered
        print(f"      Sample +{samp} (tables triggered: {tbl_samp})", file=sys.stderr)

        # Scroll
        scroll = 0
        tbl_scroll = 0
        for s in range(20):
            await page.evaluate(
                "() => { const c = document.querySelector('.bear-web-x-container');"
                "        if (c) c.scrollTop += 600; }"
            )
            await page.mouse.wheel(0, 600)
            await asyncio.sleep(0.6)
            new, triggered = await snap()
            if new > 0:
                scroll += new
                tbl_scroll += triggered
                print(
                    f"      F{s+1:2}: +{new:3} | {len(text_chunks)}t {len(table_chunks)}b",
                    file=sys.stderr,
                )
            if new == 0 and s > 5:
                break

        await page.evaluate(
            "() => { const c = document.querySelector('.bear-web-x-container');"
            "        if (c) c.scrollTop = 0; }"
        )
        await asyncio.sleep(0.8)
        for s in range(12):
            await page.evaluate(
                "() => { const c = document.querySelector('.bear-web-x-container');"
                "        if (c) c.scrollTop += 800; }"
            )
            await page.mouse.wheel(0, 800)
            await asyncio.sleep(0.6)
            new, triggered = await snap()
            if new > 0:
                scroll += new
                tbl_scroll += triggered
                print(
                    f"      R{s+1:2}: +{new:3} | {len(text_chunks)}t {len(table_chunks)}b",
                    file=sys.stderr,
                )
            if new == 0 and s > 3:
                break
        print(f"      Scroll +{scroll} (tables triggered: {tbl_scroll})", file=sys.stderr)

        await browser.close()

    # Fallback: find lines in innerText not captured by DOM extraction
    captured = set()
    for chunk in text_chunks:
        text = re.sub(r"<[^>]+>", "", chunk)
        for line in text.split("\n"):
            captured.add(normalize(line))
    for y, md in table_chunks:
        for line in md.split("\n"):
            captured.add(normalize(line))

    missing = [
        orig for sig, orig in inner_lines.items() if sig not in captured and len(sig) > 4
    ]

    print(
        f"\n[Done] texts={len(text_chunks)} tables={len(table_chunks)} "
        f"inner={len(inner_lines)} missing={len(missing)}",
        file=sys.stderr,
    )

    # Convert text HTML chunks to Markdown
    html_parts = ["<article>"]
    html_parts.extend(text_chunks)
    html_parts.append("</article>")

    import markdownify

    md = markdownify.markdownify("\n".join(html_parts), heading_style="ATX")
    md = clean_md(md)

    # Remove empty table artifacts produced by markdownify on virtual-render placeholders
    md = re.sub(r"\n\|(?:\s*\|)+\s*\n\|(?:\s*---\s*\|)+\s*\n(?:\|\s*\|\s*\n)+", "\n", md)
    md = re.sub(r"\n{3,}", "\n\n", md)

    parts = [f"# {title}", f"> Source: {url}", md]

    # Insert extracted tables
    if table_chunks:
        parts.append("\n\n---\n\n## Tables\n")
        table_chunks.sort(key=lambda x: x[0])
        for y, tbl_md in table_chunks:
            parts.append(tbl_md)
            parts.append("")

    # innerText fallback with code fences
    if missing:
        parts.append("\n\n---\n\n## Additional Content\n")
        in_code = False
        buf = []
        lang = ""
        for line in missing[:400]:
            if is_code_line(line):
                if not in_code:
                    in_code = True
                    buf = [line]
                    lang = infer_lang(line)
                else:
                    buf.append(line)
                    if not lang:
                        lang = infer_lang(line)
            else:
                if in_code:
                    parts.append(f"\n```{lang}\n{'\n'.join(buf)}\n```\n")
                    in_code = False
                    buf = []
                    lang = ""
                nl = normalize(line)
                if nl and len(nl) > 4:
                    parts.append(line)
        if in_code:
            parts.append(f"\n```{lang}\n{'\n'.join(buf)}\n```\n")

    full = "\n\n".join(parts)
    full = re.sub(r"\n{3,}", "\n\n", full)

    out.write_text(full, encoding="utf-8")
    size = out.stat().st_size
    print(
        f"✅ {len(full):,} chars ({size:,} bytes = {size/1024:.0f} KB) -> {out}",
        file=sys.stderr,
    )
    return out


async def crawl_generic(url: str, out_path: str, headless: bool = True):
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            viewport={"width": 1440, "height": 900},
        )
        await page.goto(url, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(3)
        title = await page.title()

        last = 0
        for i in range(20):
            await page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
            await asyncio.sleep(1.5)
            h = await page.evaluate("document.documentElement.scrollHeight")
            if h == last and i > 3:
                break
            last = h

        for sel in [
            "article",
            "main",
            ".content",
            ".doc-content",
            ".markdown-body",
            "#content",
            ".mdx-content",
            "[role='main']",
        ]:
            if await page.locator(sel).count() > 0:
                html = await page.locator(sel).first.inner_html()
                break
        else:
            html = await page.content()

        await browser.close()

    import markdownify

    md = markdownify.markdownify(f"<div>{html}</div>", heading_style="ATX")
    md = clean_md(md)
    out.write_text(f"# {title}\n\n> Source: {url}\n\n{md}", encoding="utf-8")
    print(f"✅ Saved to {out}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description="Crawl web doc to Markdown")
    parser.add_argument("url", help="Document URL")
    parser.add_argument("-o", "--output", required=True, help="Output markdown file path")
    parser.add_argument("--headless", action="store_true", default=True)
    parser.add_argument("--no-headless", dest="headless", action="store_false")
    args = parser.parse_args()

    if "feishu.cn" in args.url or "larksuite.com" in args.url:
        asyncio.run(crawl_feishu(args.url, args.output, args.headless))
    else:
        asyncio.run(crawl_generic(args.url, args.output, args.headless))


if __name__ == "__main__":
    main()
