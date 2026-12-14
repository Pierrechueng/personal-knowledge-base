# 公开脱敏版验收记录

静态站点验收日期：2026-12-07；Obsidian 扩展验收日期：2026-12-14。范围包括公开静态站点、Obsidian 笔记、本机覆盖层、浏览器交互、公开部署产物与 Git 历史；原始项目不修改。

## 数据与构建

- `python3 scripts/build.py --check-local`：通过。
- 21 条记录、6 个分类；条目编号唯一，关联编号有效。
- Ace 两条记录与黄色迷宫共登记 6 个公开来源入口，指向 4 个已验证 HTTPS 地址；其余 18 条使用空 `sources` 加 `sourceNote`。
- GitHub 盘点到 5 个公开仓库；只将 Ace 与迷宫加入成果入口。机票看板含家庭人数和私人行程，不扩散地址；空测试仓库不是成果。
- 本机覆盖层含 38 个原始路径，严格存在性检查通过；只合并进被忽略的 `local.html` 和 `notes/local/`。
- 公开 `index.html` 不含 `/Users/` 或 `file:///`。
- 三个精选条目都有真实用户项目画面：Ace 公开离线版、自动视频流水线、主题出片；Ace 卡片无需展开即可打开网站和源码。
- `node --check app.js`：通过。

## Obsidian 知识库

- 根目录包含可提交的 `.obsidian/` 原生配置；不依赖 Dataview 或其他社区插件。
- 从同一公开 JSON 生成 21 篇条目笔记、6 个主题索引和 5 个导航页，另提供 2 个原生模板。
- `python3 scripts/test_obsidian.py`：严格本机构建后 109 项检查通过，覆盖条目与分类数量、双链、封面、公开来源、核心配置、Git 隔离、手工笔记保护和生成确定性；写入型安全测试全部在临时 vault 中执行。
- 27 篇条目及主题笔记的 YAML frontmatter 已由独立 YAML 解析器读取通过。
- 新笔记和附件默认进入被忽略的 `notes/inbox/`；本机严格模式生成 20 条记录、38 个来源的私有索引，仅写入被忽略的 `notes/local/`。
- 所有公开 Markdown（包括手工长文）不含本机绝对路径或 `file:///`；公开 `file` 来源与封面不得引用 Git 忽略文件；生成器拒绝覆盖无生成标记的手工同名笔记，并只清理带标记的陈旧文件。
- 2026-12-14 已安装并启动 Obsidian 1.15.1，注册根目录 vault；应用进程、vault 打开状态和工作区中的 `notes/00-开始这里.md` 均已确认。未声称完成逐篇人工阅读验收；Markdown、YAML、链接和文件隔离均已由脚本检查。

## 浏览器自动化

`scripts/test_browser.mjs` 在 HTTP 环境测试完整本地版，并单独检查公开版与直接 `file://` 打开，54 项断言全部通过：

- 21 条静态记录、3 个精选项目、桌面每页 6 条、手机每页 2 条。
- Ace 在首屏、精选和两张目录卡中都有直接成果入口；迷宫可搜索且直接打开游戏与源码；其他无公开来源的记录不会出现伪造按钮。
- 有封面的记录无需展开详情即可看到画面；公开按钮使用 HTTPS、新标签和 `noopener`。
- 搜索同步、分类与关键词组合、空结果恢复、日期／标题排序、四页分页。
- 精选与跨分类关联跳转能解除冲突筛选、显示目标并移动焦点。
- 主题入口、`/` 聚焦、`Escape` 清除、详情与来源点击事件隔离。
- 减少动态效果偏好禁用 JavaScript 平滑滚动。
- 所有封面加载；本地完整版的记录都有来源链接。
- 1440、1024、768、390、320 像素无横向溢出；1280×800 首屏搜索可见。
- 禁用 JavaScript 后 21 条记录全部可读。
- 公开页 21 条记录完整、无私有路径，6 个公开来源入口均使用已验证 HTTPS 地址。
- 直接双击文件仍保留基础搜索；完整模块与动态效果以 HTTP／Pages 为准。
- HTTP 测试无浏览器 JavaScript 错误、无外部网络请求。

## 响应式与设计

- 公开最终截图：`.test-output/final-desktop.png`（1440×7200）和 `.test-output/final-phone.png`（390×9366）。
- 分屏图：`.test-output/final-desktop-tiles/` 与 `.test-output/final-phone-tiles/`。
- `share.jpg` 从公开首屏生成，1200×630，不含私有信息。
- 最新 design-taste 移动端 consistency `--quick --widths 390`：**0 FAIL，13 WARN**；1280、1152、1024、896、768 首屏为 0 FAIL／0 WARN，320×640 全页走查为 0 FAIL。
- 最终完整 `gate.mjs --test`：**PASS**，无开放 FAIL，13 条非阻断警告。未展开详情内容显式隐藏，移动端首屏在极限标题压力下保持 844px，Ace 直达链接保持 44px 触控高度。
- 一条 `hero-lines` waiver：中文品牌标题只有六个字，检查器按 36 个拉丁字符填充才得到三行；实际在 1440、390、320 宽度均为两行以内且无裁切。
- `copy-lint.mjs index.html --kind software`：0 FAIL，1 条 WARN；内容是六个分类的真实记录数量，不是虚构指标。
- 中文标题被英文文案规则计为“0 words”、数字页码不是英文动词、deal 允许导航与首屏重复主操作，这些只作为有理由的警告记录，不通过改坏中文文案来迎合工具。
- `word-highlight` 是 deal 指定的文字 moment；工具对它的 `scroll-reveal` 提示属于该组件预期行为，减少动态效果模式显示完成态。

## 视觉复核边界

最终桌面、手机和分享图均已生成。当前文本模型不能读取图片；尝试的三条图像子任务路线都在实际审阅前终止，因此没有声称“独立人工看图通过”。截图保留供用户直接审阅，客观验收使用浏览器几何、溢出、裁切、对比度、交互和资源加载检查。

## 公开部署产物

- `python3 scripts/prepare_deploy.py` 生成 `_site`，只复制明确公开文件、公开 JSON 和 `assets/`。
- 真实 `_site` 共 43 个公开文件，隐私检查通过；未部署 kit 的演示页和检查脚本。
- `local.html`、`data/knowledge.local.json`、`data/covers.local.json`、`notes/inbox/`、`notes/local/`、Obsidian 本机工作区、`_site/`、测试与设计临时目录均被 `.gitignore` 排除。
- 封面重建脚本只读取被忽略的本机映射；公开脚本、说明和素材记录不含原始绝对路径。
- 私钥、GitHub 令牌、AWS key、常见会话凭据模式扫描无匹配；公开条目复核不包含工资、收入、账户余额、资产净值或个人持仓金额。
- GitHub Actions 使用 Python 标准库构建并部署 `_site`，无需 npm。

## Git 与线上结果

- 公开仓库：<https://github.com/Pierrechueng/personal-knowledge-base>。
- 公开站点：<https://pierrechueng.github.io/personal-knowledge-base/>。
- 首次提交 `b0658b2`：53 个文件，无本机用户目录前缀、本地文件 URL、私有覆盖文件或凭据模式命中。
- 首次 GitHub Actions 运行 `47833893292`：成功；Pages 配置为 `build_type=workflow`。
- 线上首页、`app.js`、`styles.css`、公开 JSON、分享图和精选封面均返回 HTTP 200。
- 线上 `index.html` 与本地构建 SHA-256 完全一致，线上 HTML 再次确认没有私有路径。

## 未伪装成已完成的检查

- 来源文件通过存在性校验，没有逐一启动 38 个本地链接；浏览器是否允许 `file://` 新标签打开取决于用户设置。
- 原始视频的 QC 结论来自各项目已有记录，本次没有重新渲染或逐帧审片。
- 机票原页面和已公开仓库均含私人行程与家庭人数，因此不制作公开截图，也不把地址加入知识库；高达壁纸授权未确认，没有复制进公开资源。

## 可选重跑方式

普通使用和部署不需要 Puppeteer。若重跑浏览器测试，在本机提供模块和 Chromium 路径：

```bash
PUPPETEER_MODULE=/path/to/puppeteer-core.js \
CHROME_PATH=/path/to/chrome \
node scripts/test_browser.mjs
```
