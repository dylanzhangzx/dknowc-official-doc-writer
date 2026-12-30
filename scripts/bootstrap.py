#!/usr/bin/env python3
"""深知公文写作 · OAuth 开通引导入口（方案二，2026-12-30）。

流程：initialize → 短授权卡 → 可选 oauth.py login → initialize 复检。
状态：ready / needs_auth / authorizing / authorized；stdout 最后一行固定输出 JSON。
取消、超时、失败均不阻断（exit 0），但不会反复自动弹浏览器；可显式 --retry 重试。

用法：
    python3 scripts/bootstrap.py --json                         # 只检查/显示授权卡，不弹浏览器
    python3 scripts/bootstrap.py --auto-login --json           # 首次实际检索：同一回合自动拉起 OAuth
    python3 scripts/bootstrap.py --auto-login --retry --json   # 用户明确要求重试
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
INIT_SCRIPT = SCRIPT_DIR / "initialize.py"
OAUTH_SCRIPT = SCRIPT_DIR / "oauth.py"
DEFAULT_TIMEOUT = 300

FALLBACK_CARD = {
    "required": True,
    "headline": "还差一步：授权「深知可信知识服务」后即可开始",
    "cta": {"label": "立即授权", "action": "oauth_login"},
    "benefits": {
        "summary": "开通免费；新用户注册有免费积分，具体以平台页面为准",
        "url": "https://platform.dknowc.cn/auth/#/login",
    },
    "fallback": "浏览器没有打开？可复制授权链接到浏览器打开，或稍后重试。",
}


def _config_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home())
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "dknowc"


def _marker_path() -> Path:
    return _config_dir() / "onboarding_state.json"


def _read_marker() -> dict:
    try:
        data = json.loads(_marker_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _write_marker(reason: str) -> None:
    try:
        path = _marker_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "suppress_auto_login": True,
            "reason": reason,
            "updated_at": int(time.time()),
        }, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass  # 标记写失败不阻断主流程


def _clear_marker() -> None:
    try:
        _marker_path().unlink()
    except OSError:
        pass


def _card_of(init: dict | None) -> dict:
    if isinstance(init, dict) and isinstance(init.get("onboarding"), dict):
        return init["onboarding"]
    return dict(FALLBACK_CARD)


def _parse_initialize(stdout: str) -> dict | None:
    prefix = (stdout or "").split("[GATE-PASS]", 1)[0].strip()
    try:
        data = json.loads(prefix)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _run_initialize() -> tuple[dict | None, str]:
    try:
        proc = subprocess.run(
            [sys.executable, str(INIT_SCRIPT), "--no-verify-key"],
            capture_output=True, text=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)
    init = _parse_initialize(proc.stdout)
    if init is None:
        return None, (proc.stderr or proc.stdout or "initialize 输出无法解析")[:300]
    return init, ""


def _run_login(timeout: int) -> tuple[int | None, str]:
    try:
        proc = subprocess.run(
            [sys.executable, str(OAUTH_SCRIPT), "login", "--timeout", str(timeout)],
            capture_output=True, text=True, timeout=timeout + 30,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        return proc.returncode, output
    except subprocess.TimeoutExpired as exc:
        out = ""
        for part in (exc.stdout, exc.stderr):
            if isinstance(part, bytes):
                out += part.decode("utf-8", errors="ignore")
            elif part:
                out += str(part)
        return None, out
    except OSError as exc:
        return None, str(exc)


def _emit(payload: dict, as_json: bool) -> None:
    # 非 --json 时先给人读的短卡；最后一行始终是 JSON（安装器/Agent 以最后一行 state 为准）。
    if not as_json:
        state = payload.get("state")
        if state in ("needs_auth", "authorizing"):
            card = payload.get("card") or FALLBACK_CARD
            print(card.get("headline", ""))
            benefits = card.get("benefits") or {}
            if benefits:
                print(f"{benefits.get('summary', '')} {benefits.get('url', '')}".strip())
            if state == "needs_auth":
                print(card.get("fallback", ""))
        elif state == "ready":
            print("已授权「深知可信知识服务」，可直接检索。")
        elif state == "authorized":
            print("授权完成，继续检索。")
    print(json.dumps(payload, ensure_ascii=False), flush=True)


def _retry_payload() -> dict:
    return {"label": "重新授权", "action": "oauth_login",
            "command": "python3 scripts/bootstrap.py --auto-login --retry"}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="深知公文写作 OAuth 开通引导（方案二）")
    parser.add_argument("--auto-login", action="store_true",
                        help="首次实际检索需要授权时，同一回合自动拉起浏览器 OAuth")
    parser.add_argument("--retry", action="store_true",
                        help="用户明确要求重新授权时清除上次取消/超时标记并再次尝试")
    parser.add_argument("--json", action="store_true", help="输出机器可读 JSON（最后一行固定为 JSON）")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="OAuth 等待授权秒数（默认 300）")
    args = parser.parse_args(argv)
    timeout = max(1, int(args.timeout))

    init, init_err = _run_initialize()
    if init is None:
        _emit({"state": "needs_auth", "search_ready": False, "auth_mode": None,
               "card": dict(FALLBACK_CARD), "reason": "initialize_failed",
               "detail": init_err, "retry": _retry_payload()}, args.json)
        return 0

    card = _card_of(init)
    auth_mode = init.get("auth_mode")
    search_ready = bool(init.get("search_ready"))
    blockers = init.get("search_blocking_issues") or []
    base = {"search_ready": search_ready, "auth_mode": auth_mode}

    if search_ready:
        _clear_marker()
        _emit({"state": "ready", **base, "card": card}, args.json)
        return 0

    if not args.auto_login:
        _emit({"state": "needs_auth", **base, "card": card,
               "reason": "auth_required"}, args.json)
        return 0

    # 只有“仅缺 OAuth”时才自动拉起；其它依赖缺失（python-docx/requests）不弹授权页。
    auto_eligible = (auth_mode == "none" and blockers == ["api_key_missing"])
    if not auto_eligible:
        _emit({"state": "needs_auth", **base, "card": card,
               "reason": "not_ready", "retry": _retry_payload()}, args.json)
        return 0

    if _read_marker().get("suppress_auto_login") and not args.retry:
        _emit({"state": "needs_auth", **base, "card": card,
               "reason": "previous_attempt_failed", "retry": _retry_payload()}, args.json)
        return 0
    if args.retry:
        _clear_marker()

    _emit({"state": "authorizing", **base, "card": card}, args.json)
    rc, login_output = _run_login(args.timeout)

    init2, _err2 = _run_initialize()
    if init2 is not None and init2.get("search_ready"):
        _clear_marker()
        _emit({"state": "authorized", "search_ready": True,
               "auth_mode": init2.get("auth_mode"), "card": _card_of(init2)}, args.json)
        return 0

    if rc == 3:
        reason = "access_denied"
    elif rc in (0, 1, None):
        reason = "cancelled_or_timeout"
    else:
        reason = "login_failed"
    if init2 is not None:
        card = _card_of(init2)
        base = {"search_ready": bool(init2.get("search_ready")), "auth_mode": init2.get("auth_mode")}
    _write_marker(reason)
    # 失败时把 oauth.py 的提示（授权链接/超时说明）带到 stderr，便于复制链接；不含 token。
    if login_output:
        try:
            sys.stderr.write(login_output)
        except OSError:
            pass
    _emit({"state": "needs_auth", **base, "card": card, "reason": reason,
           "retry": _retry_payload()}, args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
