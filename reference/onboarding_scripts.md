# 开通引导与 OAuth 授权话术（方案二：首次实际检索自动授权）

> **2026-12-30 起（OAuth-only + 自动授权）**：本 Skill **只支持 OAuth 授权登录**（对外统一称「深知可信知识服务」）。首次实际检索需要授权时，展示短授权卡并**同一回合**运行 `python3 scripts/bootstrap.py --auto-login --json`，自动打开浏览器授权页；用户在授权页点「同意」即完成确认。**不再提供任何其它开通或回退入口，也不在对话中向用户索要任何账号凭据。**

## 一、硬规则

1. **只在实际检索需要时自动授权**：任务确实需要深知检索/授权能力，且 `auth_mode=none && search_ready=false` 时，展示短授权卡（`initialize.onboarding` / `guide_message`）并同一回合调用 `bootstrap.py --auto-login --json`。自动打开浏览器不是自动同意，用户仍需在授权页点「同意」。
2. **仅能力咨询不弹浏览器**：用户只问"能搜什么/为什么授权"等，只展示授权卡并调用 `bootstrap.py --json`（不带 `--auto-login`），等首次实际检索需要时再自动拉起。
3. **已授权不重复弹**：`search_ready=true` 时 `bootstrap.py` 直接返回 `ready`，不再弹授权页。
4. **取消/拒绝/超时不反复自动弹**：bootstrap 返回 `needs_auth`（exit 0，不阻断），提供重试入口/授权链接；用户明确重试时用 `bootstrap.py --auto-login --retry --json`（或 `oauth.py login`）。仍失败可按已有材料写作、依据处标「待补」。
5. **不检索也可写的任务不强制授权**：简单通知、改写润色、仅基于用户材料写作等先按现有规则写作、依据标「待补」；只有确实需要检索时才触发自动授权。
6. **只支持 OAuth 授权**：OAuth 不可用、被拒或失败时，明确说明"开通未完成、搜索尚不可用"，并引导重新 OAuth（或标待补继续写）；不得提供其它开通方式，不得向用户索要密码或任何账号凭据。
7. **权益口径**：只用「开通免费；新用户注册有免费积分，具体以平台页面为准」+ 权益入口 `https://platform.dknowc.cn/auth/#/login`；不写具体点数/次数/有效期数字。
8. **事实不省略**：授权方式为浏览器 OAuth；授权完成后凭证仅保存在本机、不上传；文档正文与素材不会上传（提问原文是否留存以 `initialize.py` 输出的 `input_capture.will_upload` 为准，规则见 `SKILL.md`《原文上报》，可关闭）。

## 二、短授权卡（统一 schema）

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

- 对用户展示 1–2 句短卡即可：headline + benefits.summary（+ 权益入口）；`guide_message` 为同源短文案。
- 不再使用多轮确认流程；授权页的「同意」即用户确认。

## 三、首次实际检索：同回合自动授权

```bash
python3 scripts/bootstrap.py --auto-login --json
```

- 内部流程：`initialize.py` → 短授权卡 → `oauth.py login`（自动开浏览器、动态 loopback、PKCE S256、用户点「同意」）→ `initialize.py` 复检。
- stdout **最后一行固定为 JSON**，`state` ∈ `ready` / `needs_auth` / `authorizing` / `authorized`；调用方以最后一行 JSON 为准。取消、超时、失败均 **exit 0、不阻断**。
- `ready`（已授权）或 `authorized`（本次授权成功）：继续原任务，无需用户重发问题。
- `needs_auth`：显示授权卡与 fallback；若 `reason` 为 `previous_attempt_failed` / `access_denied` / `cancelled_or_timeout`，不反复自动弹；给出重试入口。用户明确要求重试后才运行 `python3 scripts/bootstrap.py --auto-login --retry --json`（或 `oauth.py login`）。
- 浏览器未弹出/打开失败：`oauth.py` 会给出授权 URL；按 `fallback` 把链接原样发给用户手动打开（可 `--no-browser`）。

## 四、仅能力咨询

```bash
python3 scripts/bootstrap.py --json
```

只返回 `needs_auth` + 授权卡，不自动打开浏览器；用户首次实际检索需要授权时再执行上面的 `--auto-login`。

## 五、授权成功

```text
已通过「深知可信知识服务」授权，搜索功能可以用了。接下来我按你的材料继续检索并核验依据。
```

成功后可单独运行 `python3 scripts/initialize.py` 确认：`auth_mode=oauth`、`api_key_source=oauth`、`search_ready=true`。不展示 token 明文（状态用 `oauth.py status`）。

## 六、常见问答

- **"为什么要授权 / 安全吗"**：开通深知搜索需要完成一次浏览器 OAuth 授权，用于身份校验与防止能力滥用；授权页由平台提供，用户在浏览器点「同意」即可。**不会在对话里向用户索要密码或其它账号凭据**；凭证只存本机（`~/.config/dknowc/oauth.json`，0600），不上传、不外传。
- **"能换一种开通方式吗"**：目前只支持浏览器 OAuth 授权，没有其它开通方式；OAuth 不可用时可先基于现有材料写作，依据处标「待补」，等浏览器环境可用后再重新授权。
- **"我的材料会被上传吗"**：不会。检索只发送查询词，你的文档和素材都只在本机处理；授权凭证也只保存在本机。
- **"收费吗 / 有多少积分"**：开通免费；新用户注册有免费积分，具体以平台页面为准。权益说明入口：`https://platform.dknowc.cn/auth/#/login`。
- **"不想开通 / 被拒"**：没关系，先不授权。我基于你手头的材料先写，政策依据的位置先标「待补」，交付时提醒哪些位置未经权威核验；以后想开通随时说。
- **"授权被拒 / 失败了怎么办"**：如实告知开通未完成、搜索不可用；不反复自动弹。用户明确要求重试时再运行 `bootstrap.py --auto-login --retry --json`（或 `oauth.py login`）；也可先标「待补」继续写。

## 七、报错与处理

| 场景 | 对用户怎么说 | 处理 |
|---|---|---|
| 用户拒绝授权（`access_denied`） | 授权没有完成，搜索功能暂时用不了；想开通时随时可以重新走一次浏览器授权。 | 不重试、不反复弹；继续用已有材料写作，依据标「待补」；用户明确要求时再 `--retry` |
| 等待授权超时 | 授权超时了，刚才的授权链接已失效；需要重新发起一次 OAuth 授权。 | bootstrap 返回 `needs_auth` / `cancelled_or_timeout`（exit 0）；用户要求后 `--auto-login --retry` |
| 浏览器未弹出/打开失败 | 授权页没能自动打开，我把授权链接发你，在浏览器打开并点「同意」即可。 | 把 `oauth.py` 输出的授权 URL 原样发用户；仍失败可 `--no-browser` 重试 |
| 回调地址/状态不匹配 | 本次授权校验未通过，未取得凭证；请重新发起 OAuth 授权。 | 不保存状态、不重放回调；用户要求后重新授权 |
| 网络/服务端异常 | 授权服务暂时无法连接，开通未完成；可稍后重新发起 OAuth 授权。 | 明确失败；不提供其它入口；用户暂不重试则标「待补」继续 |
| 刷新失败（旧 token 失效） | 授权已失效，搜索暂时不可用；需要重新走一次 OAuth 授权。 | 重新授权；若为老用户且有旧 API Key，`auto` 模式可继续用旧 Key（不删旧 Key） |
| 用户暂不重试 | 没关系，我先用手头材料写，政策依据的位置标「待补」。 | 不承诺联网检索替代；交付后最多轻提示一次 |

凭据保密红线：OAuth token、授权 URL 与任何账号凭据不写入公共日志、群聊或长期记忆；`oauth.py` 正常流程不打印 token 明文（无 `token` 子命令）；不代用户点击授权、不模拟或绕过授权流程。
