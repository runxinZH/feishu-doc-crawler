# Feishu / Lark Wiki Doc DOM Patterns

## Rendering Architecture

- **Virtual rendering**: Only viewport-near blocks are real DOM. Distant blocks are `bear-virtual-renderUnit-placeholder`
- **Fixed viewport**: `.bear-web-x-container` is fixed-height; `window.scrollTo` has no effect
- **Catalogue-driven**: `.catalogue__list-item` click triggers scroll-to-section + render
- **State-dependent**: clicking A then B may unload A's content
- **Non-deterministic**: same sequence may produce slightly different render states

## Key Selectors

| Element | Selector | Notes |
|---------|----------|-------|
| Scroll container | `.bear-web-x-container` | `scrollHeight` ~120kpx |
| Editor | `.editor-container` | Content area |
| Catalogue scroller | `.catalogue__scroller` | May need manual scroll for later items |
| Text | `[data-block-type="text"]` | Paragraphs |
| Heading | `[data-block-type="heading2"]` | Also heading3-9 |
| Bullet | `[data-block-type="bullet"]` | Unordered lists |
| Ordered | `[data-block-type="ordered"]` | Ordered lists |
| Callout | `[data-block-type="callout"]` | Info boxes |
| Table | `[data-block-type="table"]` | Contains `<table class="table">` |
| Ace line | `.ace-line` | Legacy text lines |
| Table wrapper | `.block.docx-table-block` | Full table structure |

## Extraction Pipeline

```
1. data-block-type elements (primary)
2. .block.docx-table-block (table structure)
3. .ace-line fallback (missed text)
4. editor.innerText (completeness tracking)
```

## Virtual Render Behavior

- Max ace-lines per state: ~211
- Max editor innerText per state: ~3,900 chars
- Total unique texts (all clicks): ~729 lines, ~18.7KB pure text
- Render is **state-dependent** and **non-deterministic**

## Robust Click Strategy

```python
for attempt in range(2):
    try:
        item.scroll_into_view_if_needed(timeout=4000)
        item.click(timeout=4000)
        sleep(1.3)
        success = True
    except Timeout:
        # Scroll catalogue container and retry
        catalogue_scroller.scrollTop += 300
        sleep(0.5)
```
