# 深知公文写作

这是深知公文写作的分发版本。功能与该 Skill 完整功能一致，但不内置深知搜索 API Key。搜索凭证只对需要深知搜索的任务（查政策依据、数据支撑、案例参考、最新政策情况）是前置条件；不涉及搜索的简单通知、改写润色、只生成 Word 等任务可直接使用，不要求凭证。需要搜索时使用 **OAuth 授权登录**（`python3 scripts/oauth.py login`，用户在浏览器点「同意」）；本 Skill 只支持 OAuth 授权开通，不提供其他开通或凭据提交入口。老用户已有 API Key 仍可继续使用。

## 能力范围

- 深知可信搜索：通过 `scripts/dkag_search.py` 调用搜索接口获取政策、数据和案例素材。
- 公文范文大纲：通过 `scripts/outline_reference.py` 在搜索前获取范文参考大纲和搜索建议。
- 公文写作流程：由 `SKILL.md` 进行任务路由，按任务复杂度选择直接生成、追问、搜索、审查或严格流水线。
- 搜索编排：默认走可信搜索优先编排（拆解查询/地域/税种/对比项、并发、合并去重、排序、内容/章节级覆盖审计与有限补搜）；缺口由宿主 Agent 决定是否使用其可用 WebSearch 工具补搜，结果经 `websearch_convert.py` 收集合并；MaaS `--search-channel webSearch` 仅作为可选 API 能力/回退，不是前提；深度搜索 V2 只作为最后兜底。详见 `reference/search_policy.md` 与 `reference/search_guide.md` 第五节。
- 搜索策略：`reference/search_policy.md` 保留深知搜索逻辑、素材四分类和来源限制。
- 任务路由：`reference/task_router.md` 定义简单任务、常规任务、复杂任务和高风险任务的处理方式。
- 文种写法：`reference/genre_writing_notes.md` 按文种补充“怎么写、哪些不要补”，与 `reference/standards/*.md` 的格式标准配合使用。
- 质量审查：`reference/review_checklist.md` 定义公文内容、可信溯源、文种专项和 Word 输出检查项。
- Word 排版：通过 `scripts/format_document.py` 生成普通格式 `.docx`，支持标准 Markdown 表格和宽表横向页面。
- 产出物 HTML：执行过搜索时，通过 `scripts/source_note_html.py` 和 `scripts/render_trace_html.py` 生成单文件产出物 HTML（顶部切换 **正文（去索引） / 溯源核验报告 / 知识专库** 三页）：正文页为干净正式正文（与 Word 正文一致）；溯源核验报告页含 **AI 自验收**（过程回顾条）、核验单与带角标的正文（角标为可点击引文胶囊）；知识专库页按检索分组展示来源材料；原文链接原样给出、附存档快照兜底。顶栏「导出」可导出正文 Markdown（.md）或 PDF（正文 / 溯源核验报告）。文件名按用户需求（正文标题）生成，形如 `XXX.html`。
- 已有 Word 审查：通过 `scripts/review_document.py` 只读提取已有 `.docx` 的格式信息和待核验事实表述。
- 红头文件：通过 `scripts/template_generator.py` 代码化生成红头和表尾，不依赖 Word 模板。
- 个人素材库与写作偏好：`scripts/local_memory.py` 管理本机私有素材库与偏好（不随公开包分发）。
- PDF：当前版本不支持自动生成 PDF；用户明确要求 PDF 时，交付 `.docx` 并建议用户使用本机 Word/WPS 另存或导出为 PDF。

## 依赖

```bash
pip3 install python-docx requests
```

若执行上述命令时报 `error: externally-managed-environment`（PEP 668，macOS 自带 Python 与 Homebrew Python 常见），改用虚拟环境安装，再用该虚拟环境的解释器运行脚本：

```bash
python3 -m venv ~/.dknowc-venv
~/.dknowc-venv/bin/pip install python-docx requests
~/.dknowc-venv/bin/python scripts/initialize.py
```

`Python`、`python-docx`、`requests` 是运行本 Skill 的基础前置条件。初始化检查如显示 `ready=false`，应先完成缺失项处理，并重新检查通过后再继续执行搜索、写作、Word、红头或溯源核验报告 HTML 生成。有效凭证（OAuth 授权或旧 API Key）只对需要深知搜索的任务是前置条件；不涉及搜索的写作任务无需配置凭证。

标准公文字体不随 Skill 分发，字体也不作为初始化阻断项。Word 文档会写入公文常用字体名称；如打开端缺少对应字体，Word/WPS 可能自动替换，需以本机打开后的显示为准。

## 首次启动初始化

调用本 Skill 后，Agent 应先运行 `python3 scripts/initialize.py` 检查 Python、`python-docx`、`requests` 等基础运行环境。只要 `ready=true` 即可开始写作。

凭证按需获取：

- 不涉及搜索的任务（简单通知、改写润色、只生成 Word 等）：不要求凭证，可直接使用。
- 需要搜索的任务（查政策依据、数据支撑、案例参考、最新政策情况）：实际需要检索且 `auth_mode=none` / `search_ready=false` 时，展示短授权卡并在**同一回合**运行 `python3 scripts/bootstrap.py --auto-login --json`，自动打开浏览器授权页；用户在授权页点「同意」即完成。仅咨询能力时只显示卡（`bootstrap.py --json`）不弹浏览器；取消/超时/拒绝后不反复自动弹，给重试入口/链接；不提供其他开通入口。

## 需要搜索时，完成「深知可信知识服务」OAuth 授权

只有当前任务需要深知搜索（政策依据、数据支撑、案例参考，或查最新政策、最新情况）时，才需要完成授权（当前版本统一走脚本通道；MCP 通道暂未启用）。授权后，深知公文写作可调用深知可信搜索，从权威文件库中检索政策依据、权威数据和典型案例，检索结果附原文来源，便于写作时引用和核验。不涉及搜索的写作任务无需授权，可直接使用。引导话术见 `reference/onboarding_scripts.md`；向用户介绍搜索能力可参考 `reference/search_intro.md`。

本 Skill 只支持 OAuth 授权登录（对外统一称「深知可信知识服务」），不提供其他开通或凭据提交入口：

1. 首次实际检索需要授权时，运行：

```bash
python3 scripts/bootstrap.py --auto-login --json
```

内部依次执行 `initialize.py` → 短授权卡 → `oauth.py login`（自动打开浏览器）→ `initialize.py` 复检；最后一行 JSON 的 `state` 为 `ready` / `needs_auth` / `authorizing` / `authorized`。
2. 用户在浏览器授权页点「同意」即完成确认（无需在对话中提供任何账号凭据）；授权成功（`ready`/`authorized`）后继续原任务。
3. 仅了解「能搜什么」等能力咨询：运行 `python3 scripts/bootstrap.py --json`，只显示授权卡，不自动弹浏览器。
4. 浏览器未弹出、用户取消或超时：`bootstrap.py` 返回 `needs_auth`（exit 0，不阻断），给出 `fallback` 与重试入口；不反复自动弹。用户明确要求重试时用 `python3 scripts/bootstrap.py --auto-login --retry --json`（或 `python3 scripts/oauth.py login`）；仍失败可先按已有材料写作、依据处标「待补」。
5. 授权成功后也可单独运行 `python3 scripts/initialize.py` 确认：`auth_mode=oauth`、`api_key_source=oauth`、`search_ready=true`。

**老用户**：既有 API Key（`DKNOWC_API_KEY` 环境变量或 `~/.config/dknowc/api_key` / `api_key.fallback`）继续可用，不强制迁移、不删旧 Key；`--auth-mode auto|oauth|api-key` 可指定鉴权方式，默认 auto（环境变量 Key → OAuth → 本机 Key → none）。

搜索接口固定为：

```text
https://open.dknowc.cn/open-api/maas/dependable/v2/search
```

用户检索凭证（API Key）只能通过环境变量 `DKNOWC_API_KEY` 注入或本机专用配置文件（`~/.config/dknowc/api_key`，主文件缺失时读同目录 `api_key.fallback`）持久化，不得硬编码、不得写入公开包。脚本读取顺序为进程环境变量优先、缺失时自动读取配置文件（主配置 → 兜底文件），**不再读取历史 `~/.zshrc` 中的 Key 块**，无需重启宿主。OAuth 登录态保存在本机 `~/.config/dknowc/oauth.json`（0600），不打印明文 token。

## 交付形态

交付形态由两个独立开关决定（详见 `reference/task_router.md`）：

- **是否命中公文范式** → 决定要不要 Word：命中 15 种法定公文（决议、决定、命令、公报、公告、通告、意见、通知、通报、报告、请示、批复、议案、函、纪要，含复函与提醒函）时生成 `.docx`；用户明确要求 Word/红头时也生成 Word。
- **是否执行过深知搜索** → 决定要不要产出物 HTML：只要用过深知可信搜索或深度搜索，就生成单文件产出物 HTML（正文 / 溯源核验报告 / 知识专库 三页）。

两者可同时成立。非公文且执行过搜索时，交付产出物 HTML 并询问用户是否需要另出 Word。

## 版本说明

当前版本基于 `3.10.3`。

检索通道：统一走脚本通道（`trusted_orchestrator.py` / `dkag_search.py` / `deep_query.py` / `outline_reference.py`，需 OAuth 登录态或既有 API Key）。当前版本 MCP「深知可信工作台」通道暂未启用。WebSearch 补搜由执行 Skill 的宿主 Agent 决定使用其可用工具，结果经 `websearch_convert.py` 转换合并；MaaS `--search-channel webSearch` 仅作为可选 API 能力/回退，不是前提；宿主内置能力以目标宿主实测为准。

## 使用示例

范文大纲生成：

```bash
python3 scripts/outline_reference.py "请写一份关于基层治理工作的调研报告，重点包括背景、做法、问题和建议。"
```

普通 Word 生成：

```bash
python3 scripts/format_document.py official-docs/input/示例正文.md --output 示例正文.docx
```

红头 Word 生成：

```bash
python3 scripts/template_generator.py 通知 --input 示例正文.docx --org "XX单位" --doc-number "XX〔2026〕1号" --output 示例正文-红头.docx
```

搜索结果保存：

```bash
python3 scripts/dkag_search.py "人才服务政策" --area 某省 --purpose "核查当地人才服务政策依据" --clean --output result_policy.json
```

多次搜索合并：

```bash
python3 scripts/merge_search_results.py result_policy.json result_data.json --output merged.json
```

溯源核验报告 HTML：

```bash
python3 scripts/source_note_html.py official-docs/input/trace-report.json --output trace-report.html
```
