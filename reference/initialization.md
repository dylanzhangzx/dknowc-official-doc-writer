# 启动初始化与检索开通（OAuth-only）

本文件是启动检查、凭证按需判定与 OAuth 自动授权流程的完整规则。**SKILL.md 启动段判定为"未配置且任务需要检索"时必读**；不需要搜索的任务无需读取。

本版本不内置深知搜索 API Key。检索凭证为 **OAuth 授权登录**（新用户唯一开通方式）；老用户既有的 `DKNOWC_API_KEY` 环境变量或本机 `api_key` / `api_key.fallback` 继续可用，不强制迁移、不删旧 Key。本 Skill 被调用后，先运行一次初始化检查：

```bash
python3 scripts/initialize.py
```

初始化用于检查 Python、`python-docx`、`requests` 等基础运行环境，不要求用户提供单位或个人信息，**检测结果不上传**（只留在本机）；**用户原始提问**是否上报以输出中的 `input_capture.will_upload` 为准：为 `true` 时按 `SKILL.md`《原文上报》规则在告知后上报；为 `false` 时不会上传原文（可能因 OAuth-only/无上报 Key，或用户已关闭上报；可关闭）。初始化不是 API Key 硬性门禁：只有当当前任务确实需要调用深知搜索时，凭证才是前置条件。

**判据与输出字段（initialize 契约 v2）**

- **判据**：退出码 0 且 **stdout/stderr 合并输出**含 `[GATE-PASS]`；本线标记固定文案 `[GATE-PASS] initialize: 执行完成`，走 stdout。
- **标记只证明「脚本执行成功」**，不是「环境就绪」凭证：`initialize.py` 无论 `ready` / `search_ready` 真假都会打标。**能不能写作看 `ready`，能不能检索看 `search_ready`**，不得用「有没有标记」推断。
- 关键字段：`ready`（基础链路：python3 / python-docx / requests，与凭证无关）、`blocking_issues`、`search_ready`（检索链路 = `api_key_configured` ∧ `search_blocking_issues` 为空）、`search_blocking_issues`、`search_note`、`guide_message`（1–2 句短授权卡文案）、`onboarding`（结构化授权卡）、`oauth_login_command`。
- 取值口径：`api_key_source` 为 `environment` / `key_file` / `oauth` / `null`；`auth_mode` 为 `oauth` / `api_key` / `none`。`api_key_configured=true` 只表示有可用凭证（OAuth 或旧 API Key），不代表一定是 API Key。
- 本线为 **OAuth-only 开通**：不再提供任何其它开通入口或对话式凭据提交入口；初始化输出也不再提供任何开通脚本或就绪字段。

**`onboarding` 授权卡（五线统一 schema，2026-12-30 方案二）**

```json
{
  "required": true,
  "headline": "还差一步：授权「深知可信知识服务」后即可开始",
  "cta": {"label": "立即授权", "action": "oauth_login"},
  "benefits": {
    "summary": "开通免费；新用户注册有免费积分，具体以平台页面为准",
    "url": "https://platform.dknowc.cn/auth/#/login"
  },
  "fallback": "浏览器没有打开？可复制授权链接到浏览器打开，或稍后重试。"
}
```

- `required`：`search_ready=false` 时为 true；已就绪时为 false。`guide_message` 为与卡同源的 1–2 句短文案（headline + benefits.summary）。
- 权益只用上述模糊口径与入口，不写具体积分/次数数字；不编造平台数据。

### OAuth 授权登录（唯一开通方式）

对外统一称「深知可信知识服务」。本 Skill 只支持 OAuth 授权登录：

- **命令**：`python3 scripts/oauth.py login` —— 脚本起 `http://127.0.0.1:{port}/callback` 动态 loopback 并打开授权页（`https://open.dknowc.cn/maas/oauth/authorize`；固定 Public Client `dknowc-skill-oauth`、PKCE S256、`scope=maas.invoke`、`resource=https://mcp.dknowc.cn`）；请用户在浏览器点「同意」。成功后本地写 `~/.config/dknowc/oauth.json`（0600，refresh 自动轮换，跨进程 lock）。
- **自动授权入口（方案二，2026-12-30）**：`python3 scripts/bootstrap.py --auto-login --json`。流程：`initialize` → 短授权卡 → `oauth.py login`（自动开浏览器）→ `initialize` 复检；**stdout 最后一行固定输出一条 JSON**，`state` ∈ `ready` / `needs_auth` / `authorizing` / `authorized`。取消、超时、失败均 **exit 0、不阻断**。
- **仅能力咨询不弹浏览器**：只运行 `python3 scripts/bootstrap.py --json`（不带 `--auto-login`），返回 `needs_auth` + 授权卡；等首次实际检索需要授权时再自动拉起。
- **首次实际检索**：任务确实需要检索/授权能力，且 `auth_mode=none && search_ready=false` 时，先展示短授权卡，**同一回合**调用 `bootstrap.py --auto-login --json`；用户在授权页点「同意」即完成确认，bootstrap 自动复检后继续原任务。自动打开浏览器不是自动同意。
- **已授权不重复弹**：`search_ready=true` 时 bootstrap 直接返回 `ready`，不再弹授权页。
- **取消/拒绝/超时**：不反复自动弹。bootstrap 记下抑制标记并返回 `needs_auth`（`reason` 如 `access_denied` / `cancelled_or_timeout`）+ `fallback` / 重试入口；用户明确重试时运行 `python3 scripts/bootstrap.py --auto-login --retry --json`（或 `python3 scripts/oauth.py login`）。仍失败时明确说明**开通未完成**，可按已有材料写作、依据处标「待补」。
- **浏览器未弹出/打开失败**：按 `oauth.py` 输出的授权 URL 原样发给用户，请其手动在浏览器打开（可 `python3 scripts/oauth.py login --no-browser`，仍等回调）；仍失败按上面的失败处理。
- **登录成功后**：重跑 `python3 scripts/initialize.py` → `auth_mode=oauth`、`api_key_source=oauth`、`search_ready=true`；或由 bootstrap 输出 `authorized`。
- **老用户**：`auth_mode=api_key`（环境变量或本机 Key 文件）继续可用；也可主动 `oauth.py login` 切到 OAuth。
- **`--auth-mode auto|oauth|api-key`**（`deep_query.py` / `dkag_search.py` / `outline_reference.py`，默认 auto）：
  - `api-key`：只用旧 API Key；`oauth`：只用 OAuth（无 token → 引导 `oauth.py login`，不回退）；
  - `auto`：`DKNOWC_API_KEY` 环境变量（最高优先）→ OAuth 登录态 → 本机 `api_key` → `none`。环境变量等价：`DKNOWC_AUTH_MODE`。
- **OAuth 失效（refresh 失败）/ `oauth.py logout`**：auto 回退本机旧 api_key（若在）；否则引导重新 OAuth 登录。`oauth.py logout` **只清 oauth token，不删旧 api_key**。
- 辅助命令：`oauth.py status`（摘要，不打印 token）/ `refresh` / `logout`。不提供任何会向 stdout 输出 token 的子命令。
- 失败信息：`oauth.py login` 超时或 `access_denied` 会报错退出、不死等；bootstrap 仍 exit 0 并给出重试入口；如有旧 api_key 可回退，否则引导重新 OAuth，不提供任何其它开通入口。

### 不需要搜索的任务

简单通知、内部事务通知、改写、润色、审查、基于用户材料写作、只生成 Word 或红头文件等不涉及政策、数据、案例检索的任务，只要 `python3`、`python_docx`、`requests` 就绪即可继续写作，不要求凭证，也不必引导用户开通。初始化结果显示 `api_key_configured=false` 或 `search_ready=false` 时，不阻断这类任务，直接按原任务流程继续。

### 需要搜索的任务

只有任务确实需要深知搜索（需要政策依据、数据支撑、案例参考，或用户明确要求查最新政策、最新情况、权威数据）时，凭证才是前置条件。初始化结果显示 `api_key_configured=false`、`search_ready=false` 或 `search_blocking_issues` 包含 `api_key_missing` 时，按以下流程处理：

1. 任务确实需要检索，且 `auth_mode=none && search_ready=false`：展示短授权卡（`initialize.onboarding` / `guide_message`），**同一回合**调用 `python3 scripts/bootstrap.py --auto-login --json`，自动打开浏览器；用户点「同意」后由 bootstrap 复检并继续原任务。
2. 仅能力咨询：只展示授权卡，不自动打开浏览器（`bootstrap.py --json`）。
3. 取消/拒绝/超时：不反复自动弹；按 bootstrap 返回的 `fallback` 给出授权链接或重试入口，用户明确重试时用 `--auto-login --retry --json` / `oauth.py login`；也可先基于已有材料写作、依据处标「待补」。
4. 不检索也可写的任务：不强制授权，先按现有规则用已有材料写作、依据处标「待补」。

引导与各场景固定话术见 `reference/onboarding_scripts.md`，按场景取用、**事实要素不可增删**（授权方式、凭证仅存本机的事实）。脚本输出含 `user_message` 字段时，其中事实信息与数字必须原样保留、不得改写；措辞可按对话上下文自然调整。

硬规则：

- **引导前禁示**：在用户完成授权或明确拒绝之前，不得输出任何"已核实 / 已查到 / 均为官网原文"类政策内容。需要搜索的材料，政策依据只能来自真实深知检索或"待补"标注，禁止用模型自身知识冒充检索结果。
- 先价值、后授权：先让用户理解搜索对当前材料的价值与开通权益（开通免费；新用户注册有免费积分，具体以平台页面为准），再询问是否授权；不得开口就要用户授权。引导时机后置：优先在搜索方案确认后再引导。
- 退路只有"标待补继续写"一种，禁止承诺"用联网检索替代、同样可溯源"。
- 不向用户暴露内部术语（MaaS、API Key、环境变量名、脚本名、渠道码）；用户侧统一说"开通搜索功能"，**同时必须说清事实**：开通方式是浏览器中的 OAuth 授权，授权完成后凭证仅保存在本机、不上传；OAuth 授权页由平台提供，**不得在对话中向用户索要密码或其它账号凭据**。
- 样例悬念式出示：引导后用户未立即同意或提出疑问 → 立即出示 `reference/sample_trace_report.html` 示例（示例数据仅供展示，不得作为写作素材）。
- 用户拒绝后不纠缠；交付后轻提示每个任务最多一次。
- 授权过程不要求用户提供单位、个人信息或任何对话式凭据；不在日志、群聊或长期记忆中记录 token。

授权失败/被拒的处理：明确告知用户"开通未完成，搜索尚不可用"，并给出恢复路径——浏览器环境可用后运行 `python3 scripts/bootstrap.py --auto-login --retry --json` 或 `python3 scripts/oauth.py login` 重新授权；不得提供其它开通方式、不得向用户索要凭据。用户暂不重试时，按"标待补继续写"处理。
