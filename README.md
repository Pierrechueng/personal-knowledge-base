# 个人知识库

一个公开脱敏、可搜索、可追溯的静态知识库。当前收录 21 条真实记录，分为投资研究、儿童教育、视频创作、视觉与设计、旅行生活、技术工具六类。

- 公开站点：<https://pierrechueng.github.io/personal-knowledge-base/>
- GitHub 仓库：<https://github.com/Pierrechueng/personal-knowledge-base>
- 构建与部署只需要 Python 标准库，不需要 npm、数据库或后端；可选封面重建脚本需要 Pillow。
- 同一数据源也会生成 Obsidian 笔记，使用原生双链、全文搜索、属性、模板和关系图，不依赖社区插件。

## 用 Obsidian 打开

1. 在 Obsidian 中选择 **Open folder as vault / 打开本地仓库**，选择本仓库根目录，而不是只选择 `notes/`；根目录包含 `.obsidian/` 配置和笔记引用的封面。
2. 打开 `notes/00-开始这里.md`，从这里进入全部条目、主题导航、公开成果和最近更新。
3. 使用 `Cmd/Ctrl + O` 快速切换，`Cmd/Ctrl + Shift + F` 全文搜索；关系图仅显示 `notes/`。
4. 新建笔记和粘贴附件默认进入被 Git 忽略的 `notes/inbox/`。这是私有草稿区，不会自动公开。
5. 本机严格构建会在被忽略的 `notes/local/` 生成原件索引；这些文件只在保存原始资料的电脑上有意义。

`data/knowledge.json` 仍是唯一内容源。`notes/entries/`、`notes/categories/` 和 5 个导航页由构建脚本生成，不直接手改；手工长文放在 `notes/` 的其他位置，再从公开条目的 `file` 来源引用。`notes/templates/` 提供“公开长文”和“复盘记录”两个原生模板。

## 公开与本机内容如何分离

`data/knowledge.json` 是公开知识内容的唯一 canonical 来源，保存站点信息、分类和公开条目。`index.html` 是生成结果，不能直接写入新知识。

- 公开条目的 `sources` 只能使用知识库内部的 `file` 或 HTTP(S) `url`。
- 没有公开来源时，`sources` 可以是空数组，但必须填写 `sourceNote`，说明来源未公开的原因。
- 本机原始文件或目录的绝对 `path` 只放在被忽略的 `data/knowledge.local.json` 的 `entrySources` 中，按条目 id 合并。
- `local.html`、`data/knowledge.local.json`、`data/covers.local.json`、`notes/inbox/` 和 `notes/local/` 都是本机内容，不得提交或公开。
- 需要跨设备阅读的公开长文放入 `notes/` 的非生成目录，再把对应公开来源设为 `file`。

本机覆盖层的最小结构如下；路径示例不是公开来源：

```json
{
  "version": 1,
  "entrySources": {
    "ENTRY-ID": [
      { "label": "打开本机原件", "path": "/absolute/path/to/original" }
    ]
  }
}
```

## 打开网页

公开访问请使用上方站点地址。也可以直接用浏览器打开本机 `index.html`：保留完整静态阅读和基础搜索；不需要安装依赖。直接以本地文件方式打开时，浏览器可能限制模块和动态资源，完整动态效果以 HTTP 服务或 GitHub Pages 为准。

本机 HTTP 预览可运行：

```bash
python3 -m http.server 8000
```

然后打开 `http://localhost:8000/`。页面支持标题、摘要、事实和标签搜索，以及主题筛选、排序、分页与关联记录跳转；关闭 JavaScript 后仍可阅读完整静态目录。

## 公开成果入口

有公开成果的记录会在卡片上直接显示“打开网站”和“查看源码”，不需要先展开详情；精选区优先展示可访问项目。当前已核验的公开项目：

- Ace 学习乐园公开离线版：<https://pierrechueng.github.io/ace-offline/>
- Ace 公开源码：<https://github.com/Pierrechueng/ace-offline>
- 黄色迷宫寻门：<https://pierrechueng.github.io/maze-hunt/>
- 迷宫公开源码：<https://github.com/Pierrechueng/maze-hunt>

Ace 公开入口对应无需账号的离线版，覆盖一、二年级数学、语文和英语练习，不等同于完整项目的在线账号与排行榜服务。迷宫为无需外部依赖的公开单文件小游戏。

2026-12-07 盘点到 5 个公开仓库：本知识库、Ace、迷宫、机票看板和一个空测试仓库。机票看板虽可公开访问，但含家庭人数与具体私人行程，不在本库扩散其地址；空测试仓库不是成果。其余没有已核验公开成果的记录继续使用 `sourceNote`，不虚构入口。

新增公开成果时，在对应条目的 `sources` 中使用 `url`，确认地址返回 HTTP 200，再运行构建和浏览器测试。没有公开成果的条目继续使用 `sourceNote`。

## 构建与本机严格校验

普通构建校验公开数据，同时生成公开 `index.html` 和 Obsidian 公开笔记：

```bash
python3 scripts/build.py
```

在保存原始资料的电脑上运行严格模式：

```bash
python3 scripts/build.py --check-local
```

严格模式除生成公开网页和公开笔记外，还读取本机覆盖层、检查每个本机绝对路径是否存在，并另外生成被忽略的 `local.html` 与 `notes/local/00-本机来源.md`。缺少覆盖层、引用未知条目或本机路径不存在都会使严格校验失败。公开构建不依赖这些本机文件，也不会把本机路径写入公开页面或公开笔记。

生成后可运行 `python3 scripts/test_obsidian.py` 检查条目数量、双链、封面、公开来源、全部公开 Markdown 的隐私边界、Git 忽略规则和构建确定性。写入型安全测试只在临时 vault 中运行，不改写真实笔记。

## 添加知识或长文

所有模型和贡献者先读 [AGENTS.md](AGENTS.md)，再通过 Pull Request 贡献：

1. 核对真实材料及其公开范围，不凭标题猜内容。
2. 编辑 `data/knowledge.json`，追加字段完整的条目；长文放入 `notes/`。
3. 公开来源使用 `file` 或 `url`；空 `sources` 必须补充 `sourceNote`。
4. 私有绝对路径只写入本机 `entrySources`，不得写入公开 JSON、笔记、页面、截图或说明文档。
5. 运行 `python3 scripts/build.py` 和 `python3 scripts/test_obsidian.py`；在原始资料所在电脑上另外运行 `--check-local`。
6. 检查新条目在网页和 Obsidian 中都可搜索、双链与公开来源可用，再提交 Pull Request。

禁止提交私有路径、凭据、登录会话、私人行程、工资收入、账户余额、资产净值、具体持仓金额或成本等敏感内容。公开投资资料只保留带日期的通用方法、证据规则和不涉及个人财务状况的市场信息，不构成实时建议。

## GitHub Pages 部署

`.github/workflows/pages.yml` 在推送到 `main` 或手动触发时运行：执行公开网页与 Obsidian 构建、`scripts/test_obsidian.py` 和 `scripts/prepare_deploy.py`，把公开网页产物整理到 `_site`，再发布到 GitHub Pages。Obsidian 源笔记保存在公开仓库，不额外部署成网页。

本地如需检查同一部署产物，可运行：

```bash
python3 scripts/build.py
python3 scripts/test_obsidian.py
python3 scripts/prepare_deploy.py
```

部署脚本只收集明确的公开文件和 `assets/`，要求 `share.jpg` 存在，排除本机完整版及所有本机覆盖配置，并检查部署文本不含本机绝对路径或本地文件链接。`_site/` 被忽略，不是内容来源。

## 文件结构

```text
个人知识库/
├── index.html                  # 公开生成页面
├── data/knowledge.json         # 公开 canonical 内容源
├── data/knowledge.local.json   # 本机来源覆盖层，忽略且不公开
├── data/covers.local.json      # 本机封面原图映射，忽略且不公开
├── .obsidian/                  # 原生 Obsidian 配置，无私有工作区状态
├── notes/
│   ├── 00-开始这里.md           # Obsidian 首页，生成
│   ├── entries/                # 每条知识一篇笔记，生成
│   ├── categories/             # 六个主题索引，生成
│   ├── templates/              # 原生笔记模板
│   ├── inbox/                  # 私有草稿与附件，忽略
│   └── local/                  # 本机来源索引，忽略
├── assets/
│   ├── covers/                 # 已确认可公开的项目封面
│   └── projects/               # 已脱敏的项目截图
├── templates/index.template.html
├── styles.css                   # 页面样式与客户变量
├── app.js
├── scripts/
│   ├── build.py                # 网页和 Obsidian 构建及本机严格校验
│   ├── build_obsidian.py       # Markdown、双链和私有来源索引生成器
│   ├── test_obsidian.py        # Obsidian 结构、链接和隐私检查
│   ├── prepare_deploy.py       # 整理并检查 _site，仅用标准库
│   └── prepare_covers.py       # 可选封面重建，需 Pillow
├── .github/workflows/pages.yml # Pages 自动部署
├── .nojekyll
├── AGENTS.md
└── README.md
```

## 当前边界

- 这是公开成果与人工策划索引，不是历史会话或全部本机文件的搬运。
- 高达壁纸授权未确认，因此只登记说明，不复制图片。
- 自动化项目只登记公开摘要，不复制配置、凭据或会话内容。
- 公开版浏览器检查、隐私检查与设计记录见 [VALIDATION.md](VALIDATION.md) 与 [DESIGN.md](DESIGN.md)。
