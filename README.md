# Feishu / Lark Wiki Crawler

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![中文文档](https://img.shields.io/badge/文档-中文-red.svg)](README.zh-CN.md)

> **Browser-based crawler for dynamic web documents.** Zero API keys required.
> Handles JavaScript virtual rendering, lazy-loaded tables, and multi-page navigation — with special optimization for Feishu (Lark) wiki docs.

**[中文文档 →](README.zh-CN.md)**

---

## 📋 Table of Contents

- [Why This Exists](#why-this-exists)
- [Features](#features)
- [Use Cases](#use-cases)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [How It Works](#how-it-works)
- [Known Limitations](#known-limitations)
- [Contributing](#contributing)
- [License](#license)

---

## Why This Exists

Feishu ( Lark ) wiki documents use an aggressive **virtual rendering** architecture:

- Only content near the viewport is rendered to real DOM nodes.
- Distant blocks are replaced by empty placeholders (`bear-virtual-renderUnit-placeholder`).
- The internal scroll container is fixed-height; standard `window.scrollTo` does nothing.
- Content is **state-dependent** — clicking section A then B may silently unload A's content.

This makes conventional crawlers (wget, curl, simple `requests+BeautifulSoup`) completely ineffective. You get empty tables, missing sections, and broken structure.

**This tool solves that** with a multi-phase browser automation strategy designed specifically for Feishu's rendering behavior — while also working great for generic documentation sites.

---

## Features

| Feature | Description |
|---------|-------------|
| **No API Key Required** | Works on publicly accessible URLs only. No Feishu / Lark developer account needed. |
| **Virtual Render Bypass** | Multi-phase clicking, scrolling, and sampling to force lazy content into the DOM. |
| **Table Extraction** | Sparse-clicks placeholder cells to trigger cell-level lazy loading, then extracts tables directly via JavaScript — bypassing markdownify empty-cell artifacts. |
| **Smart Deduplication** | Normalizes and deduplicates content across render states to produce clean output. |
| **Code Block Detection** | Automatically detects consecutive code lines in fallback extraction and wraps them with ` ```language ` fences. |
| **Generic Site Support** | `crawl_site.py` crawls multi-page docs (Docusaurus, Nextra, MiniMax, etc.) with polite rate limiting. |
| **Headless by Default** | Runs in background. Use `--no-headless` for debugging. |

---

## Use Cases

- **Archive a Feishu wiki doc** before the share link expires or permissions change.
- **Convert online API documentation** to a single local Markdown file for offline reading or LLM context injection.
- **Back up your team's knowledge base** without needing admin access or API tokens.
- **Migrate content** from Feishu/Lark to Notion, Obsidian, GitBook, or any Markdown-based system.
- **Crawl third-party doc sites** (MiniMax, Docusaurus, Nextra) into merged Markdown.

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/runxinZH/feishu-doc-crawler.git
cd feishu-doc-crawler
```

### 2. Create a virtual environment (recommended)

```bash
python -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Playwright browsers

```bash
playwright install chromium
```

---

## Quick Start

### Single Feishu / Lark Document

```bash
python scripts/crawl_single.py "https://xxx.feishu.cn/wiki/xxxx" -o ~/docs/output.md
```

### Generic Single Page

```bash
python scripts/crawl_single.py "https://example.com/article" -o ~/docs/article.md
```

### Multi-Page Documentation Site

```bash
python scripts/crawl_site.py "https://docs.example.com/" \
  -o ~/docs/merged.md \
  --pattern "/docs/api-reference/" \
  --max-pages 50 \
  --delay 1.5
```

### Show browser window for debugging

Add `--no-headless` to any command above.

---

## How It Works

### For Feishu / Lark Single Docs (`crawl_single.py`)

1. **Load** — Launches headless Chromium, navigates to URL, waits for JS render.
2. **Phase A — Forward catalogue click** — Clicks each catalogue item top-to-bottom, extracts rendered DOM blocks.
3. **Phase B — Reverse catalogue click** — Clicks bottom-to-top, catches sections missed by forward pass.
4. **Phase C — Sampling + scroll** — Every 3rd item + forward/reverse scroll for incremental render.
5. **Table virtual-render trigger** — Sparse-clicks placeholder table cells to force Feishu cell-level lazy-loading.
6. **Dual extraction** — `data-block-type` elements + `.ace-line` fallback + `editor.innerText` completeness tracking.
7. **Table JS extraction** — Bypasses `markdownify` (which produces empty-cell artifacts on Feishu tables) by directly traversing `<table>`→`<tr>`→`<td>`.
8. **Deduplicate & export** — Normalizes text, merges, and converts to Markdown.

**Typical runtime**: ~4 minutes for a 46-item Feishu wiki doc.  
**Typical output**: 200–280 KB Markdown for a medium-sized doc.

### For Multi-Page Sites (`crawl_site.py`)

1. Opens start URL, discovers internal links matching the regex pattern.
2. Crawls each page sequentially with configurable rate limiting.
3. Extracts main content via common selectors (`article`, `main`, `.content`, etc.).
4. Converts to Markdown and merges into a single file with a table of contents.

---

## Known Limitations

| Limitation | Detail |
|------------|--------|
| **Public docs only** | Cannot access docs behind login walls or requiring permissions. |
| **Code blocks in tables** | Code blocks inside table cells are flattened to inline text. |
| **Blob images** | Temporary image URLs differ per run and are not persisted. |
| **Runtime** | ~4 min per Feishu doc due to browser automation overhead. |
| **Very long docs** | Docs with >200 catalogue items may need `--no-headless` monitoring. |
| **Table position** | Tables appear in a dedicated `## Tables` section rather than inline. |

---

## Contributing

Issues and PRs are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

Quick ways to help:
- Report a bug with the URL and expected vs actual output.
- Suggest support for new documentation platforms.
- Improve code-block language detection heuristics.

---

## License

[MIT](LICENSE) — free for personal and commercial use.

---

> **Disclaimer**: This tool is intended for backing up and archiving documents you have legitimate access to. Please respect robots.txt, terms of service, and copyright laws.

