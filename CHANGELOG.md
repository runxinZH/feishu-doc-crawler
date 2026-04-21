# Changelog

All notable changes to this project will be documented in this file.

## [2.0.0] - 2026-04-21

### Added
- Table virtual-render trigger: sparse-clicks placeholder cells via pure JS to force Feishu cell-level lazy-loading.
- Table direct JS extraction: bypasses `markdownify` for `<table>` elements, eliminating empty-cell artifacts from virtual-render placeholders.
- Code-block fencing: detects consecutive code lines in `innerText` fallback and wraps with ` ```language ` fences.
- Empty-content filtering: strips all-empty table rows and blank code fences.

### Changed
- Optimized Playwright locator usage to reduce EPIPE crashes at high frequency.
- Improved deduplication logic for cross-render-state content.

## [1.7.0] - 2026-04-15

### Added
- Multi-phase crawling: forward click, reverse click, sampling, and bidirectional scroll.
- `innerText` fallback for completeness tracking.
- Support for generic single-page and multi-page site crawling.

## [1.0.0] - 2026-04-02

### Added
- Initial release with basic Feishu wiki crawling via Playwright.
- Catalogue-driven navigation for virtual-rendered documents.
