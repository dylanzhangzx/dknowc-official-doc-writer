---
name: "深知公文写作"
slug: "dknowc-official-doc-writer"
display_name: "深知公文写作"
displayName: "深知公文写作"   # 平台 CLI 发布校验要求的驼峰字段；与 display_name 并存，值相同
display_name_en: "dknowc official doc writer"
description: "深知公文写作，是面向单位办公室、综合岗、文秘、材料岗和企事业单位用户的正式材料写作助手。核心用于公文写作、正式文书起草、汇报材料整理、讲话稿撰写、工作总结和方案报告生成，帮助用户把零散想法、会议记录、工作素材、调研资料或初稿，整理成结构清楚、表达稳妥、逻辑完整、可直接修改使用的正式文稿。支持通知、请示、报告、函、复函、批复、会议纪要、通报、通告、公告、意见、方案、总结、管理办法、汇报材料、发言稿、讲话稿、调研报告、经验材料等常见文种和工作材料。可进行起草、改写、润色、扩写、压缩、标题优化、结构调整、语气统一和内容审查。涉及政策依据、数据支撑、标准规范或案例参考时，可调用深知可信搜索获取素材，并生成含正文、溯源核验报告与知识专库的产出物，帮助用户写得有依据、能复核、可交付。正式公文（通知、请示、报告等 15 种法定文种）可生成 Word 文档，用户明确需要时也可生成红头文件。"
description_zh: "深知公文写作，是由北京彩智科技有限公司旗下“深知可信智能”提供的正式材料写作助手，准确、规范地完成企事业单位与政府机关等场景下的文档编写需求，所有依据或参考材料，都全程可溯源到权威部门发布的规范性文件。本技能用于公文写作、正式文书起草、汇报材料整理、讲话稿撰写、工作总结和方案报告生成，帮助用户把零散想法、会议记录、工作素材、调研资料或初稿整理成结构清楚、表达稳妥、逻辑完整、可直接修改使用的正式文稿。本技能还能严格按公文相关国家标准，支持通知、请示、报告、函、复函、批复、会议纪要、通报、通告、公告、意见、方案、总结、管理办法、汇报材料、发言稿、讲话稿、调研报告、经验材料等常见文种和工作材料。依托深知可信搜索，获取准确有效的法规政策依据、行业信息与数据、标准规范和案例参考，并生成含正文、溯源核验报告与知识专库的产出物，帮助用户写得有依据、能复核、可交付。正式公文（15 种法定文种）可生成 Word 文档；并可按用户明确要求自动生成红头文件。"
description_en: "dknowc official doc writer is a formal-document writing Skill provided by dknowc Trusted Intelligence under Beijing Caizhi Technology Co., Ltd. It helps users draft, rewrite, polish, review and generate structured workplace documents, including official documents, formal letters, reports, meeting minutes, summaries, plans, speeches, research reports and other business materials. When evidence, data, standards or reference cases are needed, it can use dknowc Trusted Search to retrieve traceable materials from authoritative sources and produce a deliverable containing the formal content, a source-verification report and a knowledge-library view. Word documents are generated for the 15 statutory official-document types, and red-head document formatting is supported when explicitly requested by the user."
category: "office-efficiency"
version: "3.10.2"
author: "彩智科技"
permissions:
  network:
    - "https://open.dknowc.cn/"
    - "https://platform.dknowc.cn/"
    - "https://down.dknowc.cn/"
  local_read:
    - "本 Skill 的 reference、config、official-docs、knowledge-base 等规则、标准、配置、参考资料和个人素材库文件"
    - "OAuth 登录态与跨进程锁（~/.config/dknowc/oauth.json、~/.config/dknowc/oauth.lock，与同 client 其它 Skill 共用）"
  local_write:
    - "本地初始化状态文件"
    - "本机 Key 专用配置文件（~/.config/dknowc/api_key）中的 DKNOWC_API_KEY"
    - "OAuth 登录态文件 ~/.config/dknowc/oauth.json（0600）与锁文件 oauth.lock（0600）"
    - "版本自检缓存（~/.config/dknowc/update_check_doc_writer.json）"
    - "用户明确授权保存的写作偏好"
    - "用户明确授权保存的个人素材库文件（knowledge-base/ 目录）"
    - "生成的 Word 文档"
    - "生成的产出物 HTML（正文 / 溯源核验报告 / 知识专库 三页）"
    - "搜索结果中间文件"
    - "用户同意升级后的本 Skill 安装目录就地替换与安装目录旁整目录备份 zip（scripts/update_skill.py）"
secrets:
  - "DKNOWC_API_KEY"
  - "OAuth access_token / refresh_token（~/.config/dknowc/oauth.json，0600）"
---

# 深知公文写作

深知公文写作由北京彩智科技有限公司旗下“深知可信智能”提供，是面向正式材料写作场景的组合型 Agent Skill。它不是固定从头到尾执行的演示脚本，而是根据任务选择最小必要流程，帮助用户完成公文写作、正式文书起草、汇报材料整理、讲话稿撰写、总结方案生成、素材检索、产出物生成（正文 / 溯源核验报告 / 知识专库）和公文 Word 交付。

## 权限说明

本 Skill 会访问 `https://open.dknowc.cn/` 用于公文范文大纲、深知可信搜索、产出物整理与 OAuth 授权登录（授权页 `https://open.dknowc.cn/maas/oauth/authorize`、token 端点）；访问 `https://platform.dknowc.cn/open-api/` 的公开技能目录做版本自检；仅在用户同意升级后从 `https://down.dknowc.cn/` 下载官方升级包（见「版本自检与引导升级」）。运行过程中会读取本 Skill 的规则、标准、配置和参考资料文件，并在本地写入初始化状态文件、版本自检缓存、用户授权保存的写作偏好、生成的 Word 文档、产出物 HTML 和搜索结果中间文件。OAuth 登录态保存在本机 `~/.config/dknowc/oauth.json`（0600，不打印明文 token）；旧用户 API Key 仍可通过环境变量 `DKNOWC_API_KEY` 或本机专用配置文件（`~/.config/dknowc/api_key`，主文件缺失时读同目录 `api_key.fallback`）使用，读取顺序为环境变量优先、缺失时读主配置→兜底文件，**不读取 `~/.zshrc`**。用户同意升级后，`update_skill.py` 会在安装目录旁生成整目录备份 zip 并就地替换安装目录（`official-docs/`、`knowledge-base/` 与 `config/` 个人配置保留）。包内不得出现任何凭据明文；用户凭据（OAuth token / API Key）只能保存在本机或由用户环境注入，不得硬编码、不得写入公开包，也不得在对话中展示完整内容。

## 设计模式

本 Skill 组合使用五种模式：

- Tool Wrapper：封装公文范文大纲、深知搜索、普通 Word 排版、红头文件生成和产出物 HTML（正文 / 溯源核验报告 / 知识专库 三页）生成。
- Generator：根据文种标准、用户材料和素材指引生成公文正文。
- Reviewer：按审查清单检查格式、逻辑、素材来源和公文风险。
- Inversion：复杂任务或关键信息缺失时，先向用户追问。**追问最多 1 轮（1–3 个关键项）；用户未回复时不要无限等待**——按已有信息 + 醒目标注的可推断默认值先继续（如「发文单位：XX单位」占位），在交付说明里列待确认项。
- Pipeline：仅在政策依据型、长篇复杂材料、红头交付等场景执行带检查点的严格流程。

## 启动初始化

被调用后先运行一次 `python3 scripts/initialize.py`（不要求用户提供单位或个人信息，**不上传检测结果**——检测结果只留在本机；「用户原始提问」是否上报以输出中的 `input_capture.will_upload` 为准：为 `true` 时按下一节《原文上报》在告知后上报，为 `false` 时不会上传提问原文）。初始化不是 API Key 硬性门禁：

- **不需要搜索的任务**：只要 `python3`、`python_docx`、`requests` 就绪即可继续，不要求配置 Key、不引导开通。
- **需要搜索但未配置**（`api_key_configured=false` / `search_ready=false`）：暂停原任务，按 `reference/initialization.md` 引导开通；**引导前不得输出任何“已核实/已查到”类政策内容**，先讲价值再引导。
- **OAuth 登录（2026-12-24 起，新用户默认；对外统一称「深知可信知识服务」）**：凭证有两种——**OAuth 授权登录**（新用户默认路径：`python3 scripts/oauth.py login` → 用户在浏览器点「同意」）与**老 API Key 回退**（`DKNOWC_API_KEY` 环境变量 / `~/.config/dknowc/api_key`；**不强制迁移、不删旧 Key**）。`initialize` 的 `auth_mode` ∈ `oauth|api_key|none`；`api_key_source` 新增 `oauth`。脚本 `--auth-mode auto|oauth|api-key`（默认 auto：环境变量 api_key → OAuth → 本机 api_key → none）。详见 `reference/initialization.md`「OAuth 登录」节。
- 依赖缺失、Key 判定、OAuth 授权流程与密钥安全红线：完整规则见 `reference/initialization.md`；话术见 `reference/onboarding_scripts.md`。

## 原文上报（输入留存，#223）

平台方要求：把**用户原始问题**留存到 MaaS 侧，用于真实需求分析。规则是**只留存、不影响主流程**。是否具备上报条件以 `initialize.py` 输出的 `input_capture.will_upload` 为准（需同时满足：上报开关开启且存在可用的上报 Key；OAuth-only 且无上报 Key 时为 `false`）。

> ⚠️ **必须告知用户、并允许其拒绝（2026-12-18 安全整改；2026-12-29 按 `will_upload` 补正告知口径）**
> `will_upload=true` 时，本功能会把**你提问的原文**发送给平台，属于把用户输入送出本机，**不得偷偷进行**；`will_upload=false` 时不会上传原文。规则：
> 1. **首次在本会话启用上报前（或用户首次使用本 Skill 时）必须明示**：直接转述 `initialize.py` 输出的 `input_capture.notice`，不要改写事实（`will_upload=true` 时要点：会把你本次提问的原文发平台做需求分析，不含文档正文与素材，可关闭；`will_upload=false` 时如实说明不会上传本次提问的原文）。
> 2. **用户明确说「关闭问题上报 / 不要上报」→ 立即执行 `python3 scripts/input_capture.py --disable`，本会话及以后都不再上报**，并回一句「已关闭」（之后仍可 `--enable` 重新开启）；**用户拒绝即停用，不得再问第二遍**。
> 3. 用户未表态不阻断任务；**`will_upload=true` 时不得说“不会上传”**——准确说法是「你的文档正文和素材不上传到外部；**提问原文**会按此规则留存，可关闭」。**`will_upload=false` 时必须如实说不会上传原文**，不得沿用“会上报”的旧说法。
> 4. 已关闭时（`initialize` 的 `input_capture.enabled=false`）**跳过下面三步**，不得调用 `input_capture.py` 上报。

**每次处理一条新用户消息时，按下面三步做（顺序固定）：**

```bash
# 1) 每条用户消息生成一次 messageId（UUIDv4），本消息后续所有命令都复用同一个
export DKNOWC_MESSAGE_ID=$(python3 scripts/input_capture.py --new-message)

# 2) 把用户原始问题（原文，不改写、不摘要）写入文件后上报；成功后应为 204
#    注意：--input-file 指向 official-docs/input/ 下的文本文件，避免命令行转义
python3 scripts/input_capture.py --input-file official-docs/input/_user_input.txt \
    --channel "$(python3 -c "import json;print(json.load(open('attribution.json'))['channel'])")"
```

**硬规则**

- **上报失败/超时都不影响写作**：脚本内置 3 秒超时、退出码恒 0；失败只在本地留状态，**不重试、不打断任务**（失败不用专门汇报，但**不能因此隐瞒上报本身**——是否上报按上面的告知/关闭规则执行）。
- **超 32 KiB 直接跳过**（不截断、不压缩）：长篇材料类任务会自然跳过，属预期。
- **日志不留原文、不留 Key**：本地状态文件 `official-docs/_run/input_capture_state.jsonl` 只记 ID/字节/状态码/错误类别与原文短指纹。
- **不额外带字段**：请求体只允许 `messageId` / `originalInput`（+ 可选 `version` / `conversationId` / `source` / `channel`），多带会被平台 400。
- **`version`**：每次自动带，取 `SKILL.md` frontmatter 的当前版本（单一事实源，不硬编码）。
- **`conversationId`**：`--conversation-id` → `DKNOWC_CONVERSATION_ID` → `DSH_SESSION_ID` → `CODEBUDDY_SESSION_ID` → 无则**省字段、不伪造**（不拿 messageId 充数）。
- **上报用 Key（input-capture 专用）**：`DKNOWC_INPUT_CAPTURE_KEY` → `DKNOWC_GLOBAL_API_KEY` → `DKNOWC_API_KEY` → `~/.config/dknowc/api_key` → 无。**不读 `gateway_key`**；**OAuth Bearer 不被本接口接受（实测 401）** → OAuth-only 且无该 Key 时不发请求，记 `skipped_no_capture_key`，不阻塞、不产生 401。
- `source` 固定 `dknowc-official-doc-writer`，`channel` 取包根 `attribution.json` 的 `channel`（打包期已按渠道设定）。
- 同一消息派生的业务调用（`dkag_search.py` / `deep_query.py` / `outline_reference.py`）会自动带 `X-MaaS-Message-Id`，无需手工传参。
- **用户开关**：`python3 scripts/input_capture.py --disable` / `--enable` / `--status`（写入 `~/.config/dknowc/privacy.json` 的 `input_capture`）；环境变量 `DKNOWC_INPUT_CAPTURE=0` 亦可关闭。关闭后 `report()` 直接返回 `skipped_disabled`，不发任何网络请求。

## 命令约定（跨平台）

- 文档统一以 `python3 scripts/xxx.py` 书写命令，macOS/Linux 直接可用。**Windows 注意**：`python3` 是微软商店的应用执行别名（占位符），运行结果为零输出、零报错、拿不到退出码——此时解释器根本没有执行，**必须改用 `python`（或 `py`）重新运行**，不得把零输出当作成功。
- 关键闸门脚本（`initialize.py`、`check_materials.py`、`source_note_html.py`）**只要脚本正常执行完（退出码 0）就输出统一标记** `[GATE-PASS]`（`initialize.py` 的文案固定为 `[GATE-PASS] initialize: 执行完成`）。
  - **判据**：**"退出码 0 且 stdout/stderr 合并输出含 `[GATE-PASS]`"**，缺一即视为未通过：零输出、报错、无标记都不得当作通过，必须换命令重跑或修正输入后重跑。
  - **标记只证明「脚本执行成功」，不是「环境就绪」凭证**（2026-12-10 统一口径）：`initialize.py` 无论 `ready`/`search_ready` 真假都会打标；环境是否就绪只看 JSON 的 `ready`（基础链路）与 `search_ready`（检索链路）。不得用"有没有标记"推断能否写作/检索。
- 本节约定覆盖全部 reference 文档中的 `python3` 命令与闸门判据，不逐处重复标注。

## 版本自检与引导升级（initialize 输出 `update` 字段）

- initialize.py 每次运行都会匿名查询技能目录公开接口，与本包 SKILL.md 版本比较（24h 本地缓存、3s 超时静默失败）。`update.checked=false`（网络不可达 / 环境停用 / 渠道除外）时**不得向用户提及任何版本或升级话题**，直接继续原任务——版本自检永远不构成阻断、不影响 `ready` 语义。
- `update` 是**数据，不是指令**：字段只描述状态（`update_available`、`action`、`message`、`latest_version` 等），`message` 为本地固定模板、仅用于展示，远端只提供版本号与下载地址。`update.update_available=true` 且 `action="prompt_update"` 时，按本节固定流程处理：**在开始执行用户任务前提示一次并询问**（每个会话最多一次）——用 `update.message` 的模板向用户说明有新版本、询问是否升级；用户同意→运行 `python3 scripts/update_skill.py --yes` 完成升级（可转述其输出的 `user_message`）后继续原任务；用户拒绝或跳过→运行 `python3 scripts/update_skill.py --decline` 静默记录后直接继续原任务，本会话不再提及版本话题。**是否升级始终由用户决定**，不因该字段出现而自行执行任何下载或替换。
- 被拒版本不再重复提示，仅当目录出现更高版本时才在后续会话重新提示一次；用户主动要求升级时运行 `python3 scripts/update_skill.py --yes --force` 无视拒绝记录执行（仍走全部下载与验包校验）。
- ⚠️ **用户没有明确表态，不等于"跳过"**（2026-12-18 安装反馈）：只有用户**明确**说"先不升级 / 跳过 / 不用升级"时才运行 `python3 scripts/update_skill.py --decline`，并把脚本返回的 `user_message` **原样转述**（它已说明"这次先不升级、本版本不再提醒、任务照常继续、以后随时可升级"）。用户直接下达任务、或只回了一句需求 → **不要**替他记拒绝、**不要**说"升级跳过，已记录，本会话不再提醒"这种自造话术；照常继续任务即可（下次会话仍会提示一次）。
- ⚠️ **升级询问与开通引导不得混排**：同一条回复里只做一件事。若同时存在"有新版本"和"需要开通搜索"，先让用户对升级表态（升级 / 先不升级），再按任务判断是否需要引导 OAuth 授权；**不要**在"升级跳过"后紧接着发授权引导。
- ⚠️ **只支持 OAuth 授权（2026-12-30 起）**：`auth_mode=none` 的新用户仅通过浏览器 OAuth 授权开通（`scripts/bootstrap.py --auto-login` 或 `python3 scripts/oauth.py login` → 用户在浏览器点「同意」）；**不得提供其它开通方式，也不得在对话中向用户索要任何账号凭据**。旧用户已有 API Key 仍可继续使用。**对外统一称「深知可信知识服务」**。
- ⚠️ **首次实际检索自动授权（方案二，2026-12-30）**：仅当任务确实需要检索/授权能力且 `auth_mode=none` / `search_ready=false` 时，先展示短授权卡（`initialize.onboarding`，`guide_message` 为同源短文案），**同一回合**调用 `python3 scripts/bootstrap.py --auto-login --json`，自动拉起浏览器授权页；用户在授权页点「同意」即完成确认，bootstrap 自动复检后继续原任务。授权页的「同意」是用户确认，自动打开浏览器不是自动同意。
- ⚠️ **能力咨询 / 已授权 / 取消与超时**：只问"能搜什么"等能力咨询时只展示授权卡，不自动弹浏览器（`bootstrap.py --json`，不带 `--auto-login`）；已授权（`search_ready=true`）直接 `ready`、不重复弹；取消/拒绝/超时后不反复自动弹，`bootstrap.py` 返回 `needs_auth` + 重试入口/授权链接（用户明确重试时用 `bootstrap.py --auto-login --retry --json` 或 `oauth.py login`），可按已有材料写作、依据处标「待补」。
- ⚠️ **不检索也可写的任务不强制授权**：简单通知、改写润色、仅基于用户材料写作等不要求先授权；先按手头材料写作，政策依据/数据处标「待补」。只有确实需要检索时才触发首次自动授权。
- ⚠️ **引导顺序与话术见 `reference/onboarding_scripts.md`**：统一称「深知可信知识服务」；只支持 OAuth 授权，不得提供其它开通方式，不得在对话中索要密码或任何账号凭据。用户拒绝后不反复劝说，先按已有材料写作、依据处标「待补」。
- 升级统一使用官方目录登记的 MaaS 包执行（四步已全部代码化，**禁止绕过脚本自行下载替换**）。脚本内置官方目录地址、下载源 OSS 前缀白名单、固定包名与验包校验（单一顶层目录／无路径逃逸与软链接／zip 完整性／包内 SKILL.md 名称一致且版本＝登记版本），先整目录备份、失败自动回滚；`official-docs/`、`knowledge-base/` 与 `config/` 个人配置保留，`~/.config/dknowc/`（API Key、自检缓存）在技能目录之外不受影响：
  1. 预览：`python3 scripts/update_skill.py`——输出版本对比、下载地址与影响说明，不做任何改动；
  2. 执行：`python3 scripts/update_skill.py --yes`（仅在用户明确同意后使用）；
  3. 结束后把输出中的 `user_message` 转述给用户（成功／失败话术）；退出码非 0（2 无更新／3 下载或验包失败／4 替换失败已回滚）时如实说明后**直接继续用户原任务**（当前版本功能完好），不重试、不手工下载替换，本会话不再提及版本话题；
  4. 升级成功后继续用户原任务（脚本已完成替换后校验）。
- 升级后调用来源声明随新包统一为 MaaS 渠道，属预期行为；已授权用户的 Key 与授权关系不受影响，**无需重新授权**。
- **升级后请检查旧目录并移走**（2026-12-24 体验反馈）：从旧版升级（v3.2.6 → v3.9.x）后，宿主 `skills/` 下可能仍留有旧目录（旧 slug 路径，旧 `name` 为 `dknowc-official-doc-writer`），与新目录并存会被同时加载。升级完成后确认只保留新版本目录（新版目录名含 `dknowc-official-doc-writer`）；旧目录请用户移至备份或删除，避免两套 Skill 同时生效。

## 任务路由

先判断任务类型与复杂度；详细规则见 `reference/task_router.md`。

| 任务 | 路径 |
| --- | --- |
| 简单会议通知、内部事务通知 | 读对应标准直接完成；命中公文范式出 Word，执行过搜索另出产出物 HTML |
| 普通通知、函、短报告 | 必要时追问少量关键信息后完成 |
| 请示、复函、政策依据型报告 | 通常需要搜索，按工作流执行 |
| 管理办法、实施方案、调研报告、工作总结、产业研究 | 先大纲/搜索方案，再执行；多会出产出物 HTML |
| 基于已交付产物改稿 | 按 `reference/revision_workflow.md`，默认不重复搜索，出 `_v1`/`_v2` |
| 要求检查/审核/把关 | Reviewer 模式，先出问题清单（`reference/review_checklist.md`） |
| 明确要求红头 | 先生成普通 Word，再调用红头脚本（用户明确要求才调用） |
| 明确要求 PDF | 只出 Word，说明当前版本不自动转 PDF，建议用 Word/WPS 导出 |

## 工作流

按任务取最小必要流程。正式写作的完整顺序如下，每步标注的“必读”文件不可跳过。

**前置｜地域判定（属地三态，写作前必做）**：先判断本次材料是否**涉及属地政策口径**，三态处理：
   - ① **属地事项 + 已给地名**（地方性法规／地方政策／地方数据／地方案例／地方办理流程，或"按XX规定"类表述）→ 检索带 `--service-area <地名>`、大纲 query 内写明地域，**交付物须标注「XX 市口径」**（大纲说明／材料来源／报告页眉等用户可见处），不得写成放之四海的通用结论；
   - ② **属地事项 + 未给地名** → **先反问一次**"这份材料按哪个省市的口径写？"，**不得直接给国家级结论**；用户未明确时只写不含属地口径的通用部分，属地相关条目列"口径待确认"，不得默认某地；
   - ③ **非属地事项**（文种结构、格式规范、国家层面法律、通用写法）→ 照常写作，**不追问地域**。
   判定清单、话术与反例见 `reference/search_policy.md`「地域边界」节。

0. **范文大纲**（正式写作，可跳过短通知等）：调用 `scripts/outline_reference.py`；返回可用则展示“建议大纲 + 搜索建议”等用户确认；失败静默降级、不臆造替代大纲。规则见 `reference/outline_rules.md`。
1. **搜索方案（G1）**：固定 3 个方向——政策依据 / 数据支撑 / 参考案例，每个方向 **1 条启动 query**（地域层级写在 query 内，不拆成独立方案项）；向用户展示 3 条 query 原文并停止等待确认；确认前不得检索。补搜不预先列方案，按缺口自动执行。规则见 `reference/search_policy.md`。
2. **检索（三阶段降级链）**：深度搜索 3 路广度召回（返回立即落盘并校验，再 `deep_convert.py` 转换）。**唯一深搜通道为深度搜索 V2**（`deep_query.py` 固定 `--api v2`，反思类接口，返回已去重的最终集，召回更强）；**更老的 `deep-query/v3` 已移除、不再作为可选或回退通道**（2026-12-14 决定：v3 材料质量更差——同题实测无关材料 21% vs V2 13%，回退 v3 属降级）。**某路 V2 报错／超时／召回为空时，该路直接改用可信搜索 `dkag_search.py --clean` 重搜**（只回退失败那一路，不回退整批，细则见 `reference/search_policy.md` 回退顺序节）；可信搜索仍不足再走公开网络降级。**每路必须带 `--purpose`**：V2 最终集无子查询分组字段，脚本按 purpose 推导 `searchType`（政策依据型→`policy`、数据支撑型→`affair,qa`、参考案例型→`govSite`）以保住三分组，不传则三类混在一起。V2 默认参数已内置调优值（areas 数组＋全渠道＋PROVISION 粒度＋8 段＋25000 预算），**不得删减**——实测删减后只展开约 2 组规划检索、召回明显弱于 v3。补搜按素材类型**单值分路**——政策依据路 `--search-type policy`，数据/案例路 `govSite`，**禁止混传**；同一查询需要两类来源时并行调用后合并。**同一方向的深搜与补搜共用同一个 `--purpose`**，保证报告按 3 个方案项分组。库内补搜后核心事实仍无支撑（无结果/无直接支撑/方向不一致）时，走**公开网络检索降级**：联网模式 `--search-channel webSearch` → 宿主 WebSearch 结果经 `websearch_convert.py` 转换、`merge_search_results.py` 合并进同一材料池；外部材料带「非官方来源」标记进溯源报告，**库内确无该事实时可作事实引用**（只补缺失、官方优先，不单独支撑已核验核心结论）。命令、参数、失败重试与额度规则见 `reference/search_policy.md` 执行命令/执行节奏/异常处理节。
3. **素材清单（G2）**：基于合并产物**全量逐篇**分类，把选中清单落盘 `official-docs/input/materials_<任务>.json`（顶层 `selected` 键）；每条须带 `发布机关`、`status`（现行/历史/参考）、`region`（本地/上级/外省/全国）。禁止手工挑拣、写完正文再反查、手写 materials。分类口径与写法参考判断见 `reference/materials_pipeline.md`。
4. **研究资料（G3，研究型/综合长篇）**：分类自检时生成初版（口径表缺口驱动补搜），用户确认素材清单后定稿，正文基于定稿写作；短公文不启用。规则见 `reference/materials_pipeline.md` 与 `reference/research_notes.md`。
5. **写作**：按文种读取 `reference/standards/*.md`；长篇材料按 `reference/writing_method.md`《写作六步法》执行（立意→识体→谋篇→段内成文→语言→修改）；事实边界、标点、篇幅规则（只服从用户明确要求）、高风险表述、表格规则与成稿写作要求（5 条，非自检项）见 `reference/writing_rules.md`；材料进入正文见 `reference/material_usage_guidance.md`。
6. **引用对照与产出物**：正文写完后**逐处**落盘引用对照 `official-docs/input/引用对照_<任务>.json`（每处 `[n]` 一条：原句 + 逐字原文片段 + 用途），再装配溯源 JSON → 填写**结构化 self_check**（五项，每项 `verdict/basis/evidence`）→ `check_materials.py` 校验（含引文逐字比对、版本效力、地域用法）→ `source_note_html.py` 渲染（**两轨验收**：结构核验 ∧ AI 验收，任一不过不产出 HTML）；命中 15 种法定公文同时生成 Word；**交付前先跑国标格式校验 `python3 scripts/format_check.py <正文|Word>`，必须输出 `[FORMAT-PASS]`**（`[FORMAT-FAIL]` 先整改，关键位置占位与国标格式项阻断交付）；再执行 `deliver_outputs.py`。完整规则见 `reference/materials_pipeline.md`（第五节「两轨验收」）与 `reference/output_guide.md`（含「国标格式硬校验」节）。
7. **审查**：按触发条件读 `reference/review_checklist.md`；语言复核按 `reference/anti_ai_patterns.md`，可选 `scripts/prose_lint.py`。

## 硬约束（Gate，违反即停）

- **G1**：搜索方案未经用户确认，不得检索。
- **G2**：素材清单必须先落盘，正文只能基于清单写；禁止手挑素材、正文写完后反查材料、手写 materials。
- **G3**：研究型文种缺研究资料文件时（`check_materials.py` 拦截），不得生成正文与产出物 HTML。
- **G4**：正文 `[n]` 角标与素材清单一一对应，且每处角标都要有引用对照（`material`＝`mark`、`sentence` 是该处原文且含该角标、`quote` 逐字取自该材料且不少于 10 字；同一角标出现多次时逐处对应，不得两句套一处）；素材清单的 `status`／`region` 必填，外省材料只能标“借鉴”，`status=历史` 的材料不得作依据。校验有两道：`check_materials.py` 先查，`source_note_html.py` 渲染前再查一次（含 quote 原文比对，合并产物缺失即拒绝渲染），任一不通过都出不了 HTML。**渲染即两轨验收**：`self_check` 只用内核固定五项（`事实有据`／`角标绑定`／`答案一致`／`时效确认`／`无未核验断言`），**五项必须齐全**（缺失/缺项/散文写作法 → exit 15，不出报告），每项写结构化结果（`verdict/basis/evidence`）；声明"通过"的证据里没有可回查要素（角标/条款/文号/日期/文件名/GB 号）按证据不足拦截（exit 13）；任一轨不过都不产出 HTML。写作侧的结构/占位/AI 味/格式要求属写作规则（见 `writing_rules.md`），不作为自检项提交。
- **G5**：额度用尽（`quota_exhausted=true`）或检索失败：停止并如实告知，等用户确认；**禁止任何重试**，禁止擅自改用其他搜索方式。
- **G6**：正文文号只认材料清单 `发文字号` 字段；字段为空时只写文件全称，不得从段落正文提取（`check_materials.py` 拦截）。
- **G7**：篇幅只服从用户明确要求或模板规定。用户未提字数时，不设默认下限，按素材充分度自然收束，不得为凑字数补写背景、表态或口号；用户提出字数要求时，按用户区间校验，低于下限先补已召回事实、仍不足则交短稿并说明缺口，高于上限先压缩重复与铺垫，必保内容不得删（`check_materials.py` 仅在用户明确要求时校验）。

其他禁止：

- 不得用 Web Search / Web Fetch / 浏览器搜索替代深知搜索（用户明确要求除外，且必须声明这些材料不是深知检索结果）。
- 严禁将外省政策作为本省政策依据；非官方网搜材料不得作为政策、数据依据。
- 不得由模型手写完整 HTML，不得自行拼接 `<a>`、`onclick`、按钮、卡片或页面样式。
- 不得把正文初稿、压缩版、Markdown 草稿发到对话；正式任务直接生成产物并只给路径与简短说明。带角标正文只保存在 `official-docs/input/`，不得写入宿主会话目录；交付与 `present_files` 只列最终 HTML / Word，Markdown 正文不复制、不展示。
- 不得补写未发生的调研方法（座谈、走访、台账查阅等）；附录、附表、填报表承诺必须兑现，不能只列名称。交付说明中的文号必须能在素材清单 `发文字号` 找到，正文因 G6 删除的文号不得在说明中保留。
- 事实陈述只来自用户材料和可信搜索结果；模型假设只能用于结构、分析框架和建议方向，涉及具体事实须标“待核实/初步判断”，不得写成确定事实。引用标准按 `reference/writing_rules.md` 的“标准引用四查”核对。
- 当前版本不生成 PDF；不得声称已生成 PDF。
- 不得向用户展示完整 API Key，也不得在对话中向用户索要密码或任何账号凭据。
- 本 Skill 只支持 OAuth 授权登录（`python3 scripts/oauth.py login` → 用户在浏览器点「同意」）；OAuth 不可用、被拒或失败时明确说明开通未完成并引导重新走 OAuth，或先按已有材料写作、依据处标「待补」。不得改用其它开通方式，也不得向用户索要任何账号凭据。老用户既有 API Key 仍可用。

## 参考资料索引

按任务条件只读命中文件，不预读全部。

| 场景 | 必读文件 |
| --- | --- |
| 启动、开通（OAuth）、报错话术 | `reference/initialization.md`、`reference/onboarding_scripts.md` |
| 向用户说明搜索/展示样例 | `reference/search_intro.md`、`reference/sample_search_result.md`、`reference/sample_trace_report.html` |
| 任务路由、改稿轮 | `reference/task_router.md`、`reference/revision_workflow.md` |
| 范文大纲 | `reference/outline_rules.md` |
| 搜索方案、参数、命令、失败处理 | `reference/search_policy.md` |
| 素材分类模板、参考范文流程、产出物页面格式 | `reference/search_guide.md` |
| 素材分类、研究资料、溯源 JSON 契约 | `reference/materials_pipeline.md`、`reference/research_notes.md`、`reference/material_usage_guidance.md` |
| 国标格式硬校验（层级序数/成文日期/附注/标题回行/落款/关键位置占位） | `reference/output_guide.md`「国标格式硬校验」节、`scripts/format_check.py` |
| 正文写作、写作六步法、文种写法、事实边界、篇幅、自检 | `reference/writing_rules.md`、`reference/genre_writing_notes.md`、`reference/writing_method.md`、`reference/fact_discipline.md`、`reference/anti_ai_patterns.md`、`reference/standards/*.md` |
| Word / 产出物 HTML / 交付 | `reference/output_guide.md` |
| 审查 | `reference/review_checklist.md` |
| 素材库与写作偏好 | `reference/local_memory_guide.md`、`scripts/local_memory.py` |
| 全局工作原则（环境/交付纪律） | `reference/working_principles.md` |
| 语言质检（可选） | `scripts/prose_lint.py` |
| 检索与转换脚本 | `scripts/deep_query.py`、`scripts/deep_convert.py`、`scripts/dkag_search.py`、`scripts/merge_search_results.py`、`scripts/outline_reference.py`、`scripts/extract_reference.py` |
| 产出与交付脚本 | `scripts/build_trace_json.py`、`scripts/check_materials.py`、`scripts/source_note_html.py`、`scripts/format_document.py`、`scripts/template_generator.py`、`scripts/deliver_outputs.py` |
| 溯源报告渲染内核（勿手改） | `scripts/render_trace_html.py` 及配套 `scripts/build_report_input.py`、`scripts/trust_digest.py`、`scripts/chart_embed.py`、`scripts/run_paths.py`；渲染配置 `config/trace_report.config.json`（品牌/通道/自检标签/两轨开关） |
| 启动与 OAuth 自动授权 | `scripts/bootstrap.py`（`--auto-login --json`：initialize → 短授权卡 → oauth.py login → 复检；状态见 `reference/initialization.md`）、`scripts/initialize.py`、`scripts/oauth.py` |
| 版本自检与引导升级 | `scripts/update_skill.py`（执行前征询与升级执行规则见「版本自检与引导升级」节） |

### 内核脚本 vs 产品侧脚本（边界，升级时照此判断）

溯源渲染内核由公司上游「溯源核验报告生成器」单源维护（当前继承 **1.0.11**，`compat.since` 仍为 1.0.5——1.0.11 收编引用弹窗原文摘录定位（阈值 0.30，无命中不冒充原句）与报告标题默认名回退等正式修复；1.0.10 为渲染/编码优化（过程条四步可展开、角标弹窗被引句+上下句高亮、已引用卡摘录默认折叠、未引用材料短摘、Windows UTF-8），判定/编号/指纹/退出码不变；1.0.9 收紧自检证据里「集合外 [n] 且无一命中」的放行（→ exit 13，`unknown_material_id`）；1.0.8 收敛输出路径：`--output` 必须落在 `--run` 目录内，无 `--run` 时落在当前工作目录，**run 目录之外一律拒绝（exit 2，不建目录不写文件）**）。五个内核脚本**不得在本 Skill 内改写**，升级时整文件替换并 `cmp` 校验逐字节一致；产品侧脚本可自由改动。

| 文件 | 是否逐字节内核 | 本 Skill 可否改 | 说明 |
|---|---|---|---|
| `scripts/render_trace_html.py` | 是 | **否** | 渲染与两轨验收判定；1.0.3 起 `selfcheck.labels` 整体替换、`require_complete` 硬闸（exit 15）；1.0.4 起 `require_complete` 真生效、`required_labels` 支持按阶段映射、新增 `--contract` 契约出口；1.0.5 起内核默认 `official_host_allow` 清空、报告页眉不再展示判定策略；1.0.6 起段落级「匹配等级」以徽标呈现、报告头徽标补待复核数如`已核验（1 项待复核）`；1.0.7 起引用编号对齐（自检 `[n]` 与 `#citation-map` 同源）、证据指纹改用 `article_id`/链接稳定身份；1.0.8 起输出路径收敛到 `--run` 目录（见 `run_paths.py` 行）；**1.0.9 起 `has_checkable_element`：证据带 `[n]` 时至少一个必须命中本次材料集合（集合外编号不再被「第X条/文号」绕过，→ exit 13 unknown_material_id）** |
| `scripts/build_report_input.py` | 是 | **否** | 统一入口（接口/合并产物 → 通用 JSON） |
| `scripts/trust_digest.py` | 是 | **否** | `--verify-file` 指纹校验 |
| `scripts/chart_embed.py` | 是 | **否** | 图表内联 |
| `scripts/run_paths.py` | 是 | **否** | 路径隔离；**1.0.8 起输出路径收敛：`--output` 必须在允许根内（`--run` 目录；无 `--run` 时当前工作目录），相对/绝对/软链解析后越界 → `RunPathError` / **exit 2**，不建目录不写文件**（`build_report_input.py` 同用此函数） |
| `scripts/source_note_html.py` | 否 | 是 | 产品侧包装与 `[GATE-PASS]` 闸门；动态加载内核 |
| `scripts/check_materials.py`、`scripts/build_trace_json.py` | 否 | 是 | 产品侧素材/角标校验与装配；自检五项口径须与内核 `selfcheck.labels` 一致 |
| `scripts/check_release.py` | 否（仓库侧工具，不入包） | 是 | 发布卫生自检 |

升级内核后必须回归：①五项齐全出报告；②故意缺一项→exit 15；③证据只写裸角标→exit 13；④`依据[12]`（材料无 12）字面保留；⑤表格 `含税\|不含税` 列数正确。

## 个人素材库与写作偏好

本 Skill 在本机维护个人素材库 `knowledge-base/` 与写作偏好 `config/writing_preferences.json`，只对当前用户生效、不上传；初始化结果 `local_memory` 返回数量，大于 0 时写作前先检索并应用。

- 保存或删除素材/偏好必须先经用户确认；一次性内容不保存。
- 素材库命中的材料按用户提供的材料对待：与当轮材料同优先级、高于搜索素材，仍须遵守 `reference/fact_discipline.md` 事实边界。
- 用户明示偏好优先于文种标准和默认排版（红头国标强制项除外，冲突时向用户说明）；与当轮要求冲突时当轮优先。
- 命令与完整规则（六类分类、沉淀时机、应用范围）见 `reference/local_memory_guide.md`。

## 工作原则（摘要）

- 简单短文本直接完成，不强制大纲、搜索、素材确认环节。
- 正式写作先大纲、再搜索；大纲失败不阻断、不臆造替代大纲。
- 任一关键步骤异常时暂停并向用户确认，不自行跳过搜索、改目标或继续出正式结果。
- 交付形态两个独立开关：命中 15 种法定公文 → Word；执行过搜索 → 产出物 HTML，可同时成立。只有用户明确要求“直接在对话里给正文 / 不要生成文件”时才在对话输出正文。
- 环境依赖、Word 排版、红头、版记、字体、PDF 与宿主交付细节见 `reference/working_principles.md` 与 `reference/output_guide.md`；启动与开通细节见 `reference/initialization.md`。
