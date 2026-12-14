# Yorossi 个人站点

这是 Yorossi 的个人产出站点，用来定期发布关于 AI 的产出：技术博客（工程实践、研究发现）、Demo 和代码仓库。网站不展示个人生活内容。

- GitHub：<https://github.com/Yorossi>
- 目前唯一的真实条目：代码仓库 [fin-rel-retrieval](https://github.com/Yorossi/fin-rel-retrieval)
- 带 **示例** 标记的条目只用于展示版式，不是真实产出，正式发布前请删除（见下文）。

网站是纯静态站点：用一个很小的 Python 脚本把 Markdown 内容生成 HTML，生成结果在 `_site/` 目录，可以放到任何静态托管服务上。

---

## 目录结构

```
yorossi-site/
├── build.py              # 生成脚本：content/ + templates/ + static/ → _site/
├── requirements.txt      # 生成站点所需的 Python 依赖
├── content/              # ★ 所有内容都在这里
│   ├── site.yaml         # 站点名称、简介、GitHub 链接等
│   ├── posts/            # 技术博客，一篇文章一个 .md 文件
│   ├── demos/            # Demo，一个 Demo 一个 .md 文件
│   └── repos/            # 代码仓库，一个仓库一个 .md 文件
├── templates/            # 页面模板（base.html 为全站框架，home.html 为首页）
├── static/               # 样式、脚本、图标
│   ├── css/style.css
│   ├── js/site.js
│   └── img/favicon.svg
└── _site/                # 生成结果（每次生成都会重建，不要手动修改）
```

文件名就是网址：`content/posts/my-post.md` → `/blog/my-post/`，`content/demos/my-demo.md` → `/demos/my-demo/`，`content/repos/my-repo.md` → `/repos/my-repo/`。建议文件名只用小写英文、数字和连字符。

---

## 本地预览

需要 Python 3.9 以上。

```bash
cd yorossi-site
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # 首次需要
.venv/bin/python build.py --serve    # 生成并启动预览
# 如果已经在其他环境安装了依赖，也可以直接运行：python3 build.py --serve
```

然后在浏览器打开 <http://127.0.0.1:8000/>。修改内容后，按 Ctrl+C 停止，再重新运行上面的命令即可看到新内容。（端口被占用时可用 `--port 8080`。）

只生成、不启动预览：

```bash
.venv/bin/python build.py
```

---

## 如何添加内容

每个内容文件开头都有一段 YAML 信息（夹在两行 `---` 之间），下面是 Markdown 正文。

### 1. 添加一篇技术博客

在 `content/posts/` 下新建一个文件，例如 `content/posts/my-new-post.md`：

```markdown
---
title: 文章标题
date: 2026-12-20
category: 工程实践        # 常用：工程实践 / 研究发现
tags: [RAG, 评测]
summary: 一两句话的摘要，显示在列表页。
# draft: true             # 设为 true 时不会生成，可用于草稿
---

正文从这里开始，支持标准 Markdown：

## 二级标题

- 列表
- **加粗**、`行内代码`、[链接](https://example.com)

```python
print("代码块会自动高亮，并显示语言标签和复制按钮")
```

| 表头 | 表头 |
|---|---|
| 单元格 | 单元格 |

> 引用
```

文章页会自动生成：日期、分类、预计阅读时间、标签、目录（根据二、三级标题）、上一篇 / 下一篇导航。文章会按日期出现在首页“最新产出”和技术博客列表中。

### 2. 添加一个 Demo

在 `content/demos/` 下新建一个文件，例如 `content/demos/my-demo.md`：

```markdown
---
title: Demo 名称
date: 2026-12-20
summary: 一两句话介绍这个 Demo。
tags: [Agent]
demo_url: https://example.com/demo     # 在线体验地址，没有可留空或删掉这一行
repo_url: https://github.com/Yorossi/xxx  # 代码地址，没有可留空
cover: static/img/my-demo.png          # 可选：封面截图；图片放到 static/img/ 下
---

Demo 的详细说明（Markdown）。
```

### 3. 添加一个代码仓库

在 `content/repos/` 下新建一个文件，例如 `content/repos/my-repo.md`：

```markdown
---
name: my-repo
url: https://github.com/Yorossi/my-repo
description: 仓库简介，显示在仓库卡片上。
language: Python
license: MIT
platforms: []             # 可选：支持的平台，会显示为小标签
date: 2026-12-20          # 可选：用于“最新产出”排序
tags: [工具]
---

仓库的详细介绍（Markdown），会显示在仓库详情页。
```

### 修改站点信息

编辑 `content/site.yaml`：站点名称、简介、GitHub 链接、首页“最新产出”显示条数。正式发布并确定域名后，可以填写 `url`，RSS 会使用完整地址。

---

## 关于示例条目

以下文件是示例，只用于展示版式，**正式发布前请删除**：

- `content/posts/example-article-layout.md`
- `content/posts/example-research-note.md`
- `content/demos/example-demo.md`
- `content/repos/example-repo.md`

规则：文件名以 `example-` 开头，或在开头信息中写了 `example: true` 的条目，会自动显示 **示例** 标记。删除这些文件后重新生成即可。

某个栏目没有任何内容时，会显示简洁的空状态提示；Demo 只有奇数个时，会补一张“更多 Demo”的占位卡片。

---

## 发布（尚未进行）

`_site/` 目录就是可以直接托管的静态文件。可以放到 GitHub Pages、Cloudflare Pages、Netlify 等静态托管服务。**在 Yorossi 确认之前，网站不会发布到任何地方。**

如果发布在子路径下（例如 `https://yorossi.github.io/site/`），目前的链接是相对路径，页面之间可以正常跳转；404 页面中的“返回首页”链接使用的是 `/`，届时需要调整。
