# 飞书 / Lark 文档抓取工具

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![English](https://img.shields.io/badge/Docs-English-green.svg)](README.md)

> **基于浏览器的动态网页文档抓取工具。** 无需任何 API 密钥。
> 专门解决 JavaScript 虚拟渲染、懒加载表格、多页面导航等难题，对飞书（Lark）Wiki 文档有专门优化。

**[English README →](README.md)**

---

## 📋 目录

- [项目背景](#项目背景)
- [核心特性](#核心特性)
- [适用场景](#适用场景)
- [安装](#安装)
- [快速开始](#快速开始)
- [工作原理](#工作原理)
- [已知限制](#已知限制)
- [贡献指南](#贡献指南)
- [开源协议](#开源协议)

---

## 项目背景

飞书（以及国际版 Lark）的 Wiki 文档采用了一种非常激进的**虚拟渲染**架构：

- 只有视口附近的内容才会被渲染成真实的 DOM 节点。
- 远离视口的区块会被空占位符替换（`bear-virtual-renderUnit-placeholder`）。
- 内部滚动容器是固定高度的，常规的 `window.scrollTo` 完全无效。
- 内容具有**状态依赖性**——点击了目录 A 再点击 B，可能会静默卸载 A 的内容。

这导致传统的抓取工具（wget、curl、简单的 `requests+BeautifulSoup`）完全失效：你得到的会是空表格、缺失的章节、以及破碎的结构。

**本工具通过专门为飞书渲染行为设计的多阶段浏览器自动化策略解决了这个问题**——同时它对普通的文档站点也同样适用。

---

## 核心特性

| 特性 | 说明 |
|------|------|
| **无需 API 密钥** | 仅适用于公开可访问的 URL。不需要飞书 / Lark 开发者账号。 |
| **突破虚拟渲染** | 通过多阶段点击、滚动、采样策略，强制将懒加载内容渲染到 DOM 中。 |
| **表格完整提取** | 对占位符单元格执行稀疏点击以触发单元格级懒加载，然后通过 JavaScript 直接提取表格——绕过 markdownify 产生的空单元格伪影。 |
| **智能去重** | 对跨渲染状态的内容进行规范化与去重，输出干净的文档。 |
| **代码块自动识别** | 在兜底提取阶段自动识别连续代码行，并为其添加 ` ```语言 ` 围栏。 |
| **通用站点支持** | `crawl_site.py` 支持多页面文档站（Docusaurus、Nextra、MiniMax 等）的 polite 限速爬取。 |
| **默认无头模式** | 后台静默运行。调试时可加上 `--no-headless` 显示浏览器窗口。 |

---

## 适用场景

- **归档飞书 Wiki 文档** —— 在分享链接过期或权限变更之前，将文档备份到本地。
- **离线阅读 API 文档** —— 将在线文档转换为单个 Markdown 文件，方便离线阅读或作为大语言模型的上下文输入。
- **备份团队知识库** —— 无需管理员权限或 API Token 即可备份内容。
- **内容迁移** —— 从飞书/Lark 迁移到 Notion、Obsidian、GitBook 或其他 Markdown 系统。
- **抓取第三方文档站** —— 将 MiniMax、Docusaurus、Nextra 等站点合并为单一 Markdown。

---

## 安装

### 1. 克隆仓库

```bash
git clone https://github.com/runxinZH/feishu-doc-crawler.git
cd feishu-doc-crawler
```

### 2. 创建虚拟环境（推荐）

```bash
python -m venv .venv
source .venv/bin/activate   # Windows 用户使用: .venv\Scripts\activate
```

### 3. 安装 Python 依赖

```bash
pip install -r requirements.txt
```

### 4. 安装 Playwright 浏览器

```bash
playwright install chromium
```

---

## 快速开始

### 单篇飞书 / Lark 文档

```bash
python scripts/crawl_single.py "https://xxx.feishu.cn/wiki/xxxx" -o ~/docs/output.md
```

### 普通单页文档

```bash
python scripts/crawl_single.py "https://example.com/article" -o ~/docs/article.md
```

### 多页面文档站点

```bash
python scripts/crawl_site.py "https://docs.example.com/" \
  -o ~/docs/merged.md \
  --pattern "/docs/api-reference/" \
  --max-pages 50 \
  --delay 1.5
```

### 调试模式：显示浏览器窗口

在上述任意命令后添加 `--no-headless` 即可。

---

## 工作原理

### 单篇飞书 / Lark 文档（`crawl_single.py`）

1. **加载** —— 启动无头 Chromium，导航到目标 URL，等待 JS 渲染完成。
2. **阶段 A —— 正向目录点击** —— 从上到下依次点击目录项，提取渲染后的 DOM 区块。
3. **阶段 B —— 反向目录点击** —— 从下到上再次点击，捕获正向阶段遗漏的章节。
4. **阶段 C —— 采样 + 滚动** —— 每隔 3 个目录项点击一次，配合正向/反向滚动触发增量渲染。
5. **表格虚拟渲染触发** —— 对表格中的占位符单元格执行稀疏点击，强制触发飞书的单元格级懒加载。
6. **双路提取** —— 同时提取 `data-block-type` 元素 + `.ace-line` 兜底 + `editor.innerText` 完整性追踪。
7. **表格 JS 直接提取** —— 绕过 `markdownify`（它在飞书表格上会产生空单元格伪影），直接遍历 `<table>`→`<tr>`→`<td>` 结构。
8. **去重与导出** —— 文本规范化、合并、转换为 Markdown。

**典型耗时**：一篇 46 章节的飞书 Wiki 文档约 4 分钟。  
**典型输出**：中等规模文档约 200–280 KB Markdown。

### 多页面站点（`crawl_site.py`）

1. 打开起始 URL，发现并匹配正则过滤的内部链接。
2. 按顺序爬取每个页面，带可配置的请求限速。
3. 通过通用选择器（`article`、`main`、`.content` 等）提取主体内容。
4. 转换为 Markdown，合并为带目录的单一文件。

---

## 已知限制

| 限制 | 说明 |
|------|------|
| **仅公开文档** | 无法访问需要登录或有权限限制的文档。 |
| **表格内的代码块** | 表格单元格内的代码块会被展平为纯文本。 |
| **Blob 图片** | 临时图片 URL 每次运行都会变化，不会被持久化。 |
| **运行时间** | 每篇飞书文档约 4 分钟（浏览器自动化开销）。 |
| **超长文档** | 超过 200 个目录项的文档建议加 `--no-headless` 监控。 |
| **表格位置** | 表格会被集中到独立的 `## Tables` 章节，而非保持原文位置。 |

---

## 贡献指南

欢迎提交 Issue 和 PR！详情请参阅 [CONTRIBUTING.md](CONTRIBUTING.md)。

你可以通过以下方式快速参与：
- 提交 Bug：附上 URL 以及预期输出 vs 实际输出。
- 建议支持新的文档平台。
- 改进代码块语言检测的启发式规则。

---

## 开源协议

[MIT](LICENSE) —— 个人与商业用途均可免费使用。

---

> **声明**：本工具仅用于备份和归档你有权访问的文档。请遵守网站的 robots.txt、服务条款以及版权法规。
