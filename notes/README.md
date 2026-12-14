# Obsidian 笔记目录

请用 Obsidian 打开**仓库根目录**，不要只打开 `notes/`，否则 `.obsidian/` 配置和 `assets/` 中的封面无法按当前路径工作。

从 `notes/00-开始这里.md` 进入知识库。

## 目录分工

- `00-开始这里.md`、`01-全部条目.md`、`02-主题导航.md`、`03-公开成果.md`、`04-最近更新.md`：生成的导航页。
- `entries/`：每条公开知识对应一篇 Markdown，包含属性、摘要、事实、公开来源和双链。
- `categories/`：六个主题索引，生成内容与公开 JSON 同步。
- `templates/`：Obsidian 原生“公开长文”和“复盘记录”模板。
- `inbox/`：本机私有草稿与粘贴附件，已被 Git 忽略。
- `local/`：严格本机构建生成的私有原件索引，已被 Git 忽略。
- 其他子目录或 Markdown：可放置经过隐私、事实与版权复核的手工公开长文。

## 哪些文件不能直接改

`entries/`、`categories/` 和上述 5 个导航页都带有 `obsidian-generated` 标记。它们由 `data/knowledge.json` 生成，直接编辑会在下次构建时被覆盖。

新增或修改知识时：

1. 核对真实材料及其公开范围。
2. 编辑 `data/knowledge.json`，而不是生成笔记。
3. 手工公开长文使用清晰、稳定的文件名，保留材料日期、核验日期、来源和事实／观点／推断的区别。
4. 在对应条目中使用 `{ "label": "阅读完整笔记", "file": "notes/文件名.md" }`。
5. 运行 `python3 scripts/build.py` 和 `python3 scripts/test_obsidian.py`。
6. 在保存原始资料的电脑上另外运行 `python3 scripts/build.py --check-local`。

生成器只会删除带生成标记且已不在数据源中的旧条目或主题文件；没有该标记的手工笔记不会被当作陈旧产物清理。如果目标位置已经存在同名手工笔记，构建会拒绝覆盖。

## 私有边界

不要把密钥、Cookie、私人聊天、工资资产、账户信息、私人行程或授权未确认的全文放进公开笔记。`inbox/` 和 `local/` 被 Git 忽略不等于可以上传到其他同步服务；如需第三方同步，应另行检查其隐私范围。

完整规则见根目录 `AGENTS.md`。
