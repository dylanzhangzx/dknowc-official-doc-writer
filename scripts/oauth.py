#!/usr/bin/env python3
"""深知公文写作 · OAuth 登录（Authorization Code + PKCE S256，固定 Public Client）.

正式合同（2026-12-24 平台确认：OAuth 生产已发布）：
- authorize: https://open.dknowc.cn/maas/oauth/authorize
- token:     https://open.dknowc.cn/maas/oauth/token
- client_id: dknowc-skill-oauth（Public Client，无 client_secret）
- 动态 loopback: http://127.0.0.1:{port}/callback（每次 login 先 bind 0 取实端口；
  authorize 与 token 换票使用完全相同的 redirect_uri 字符串）
- scope: maas.invoke；可选 attribution 查询参数（值 = X-Dknowc-Attribution 同款）
- token 存 ~/.config/dknowc/oauth.json（0600）；refresh 轮换、跨进程锁、原子写。
- 同 client 多 Skill 共用同一 oauth.json；老 api_key 保留（由 auth.py 回退，不删除）。

CLI：
    python3 scripts/oauth.py login              # 开浏览器授权（loopback 回调）
    python3 scripts/oauth.py login --no-browser # 只打印授权 URL（仍等回调）
    python3 scripts/oauth.py status             # 登录态摘要（不打印 token）
    python3 scripts/oauth.py refresh            # 强制刷新一次
    python3 scripts/oauth.py logout             # 本地清 oauth token（不动 api_key）
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import secrets
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

CLIENT_ID = "dknowc-skill-oauth"
SCOPE = "maas.invoke"
RESOURCE = "https://mcp.dknowc.cn"
DEFAULT_BASE = "https://open.dknowc.cn/maas"
CALLBACK_PATH = "/callback"
TIMEOUT = 300
SCHEMA_VERSION = 2
HTTP_TIMEOUT = 30


# ── Local OAuth callback result page ───────────────────────────────────
# Kept byte-identical in all five Skill copies: trusted-search, legal,
# official-doc, PPT and tax. It is self-contained (inline CSS, inline base64
# logo, no remote assets) because the callback is served by a local loopback
# HTTP server and must still render while the browser is offline.
_CALLBACK_RESULT_COPY = {
    "success": ("is-success", "✓", "已收到授权结果", "请关闭此页面并回到对话确认登录状态。"),
    "cancelled": ("is-cancelled", "×", "授权已取消", "本次授权未完成，可关闭此页面并回到对话；如需连接，请重新发起授权。"),
    "error": ("is-error", "!", "授权未完成", "授权未完成，请关闭此页面并回到对话后重试。"),
    "state_mismatch": ("is-error", "!", "授权未完成", "回调校验未通过，请关闭此页面并回到对话后重新发起授权。"),
    "missing_code": ("is-error", "!", "授权未完成", "未收到授权结果，请关闭此页面并回到对话后重试。"),
}
_CALLBACK_LOGO_DATA_URI = "data:image/png;base64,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"
_CALLBACK_PAGE_CSS = """* { box-sizing: border-box; }
html, body { min-height: 100%; }
body {
  margin: 0;
  min-height: 100vh;
  color: #241531;
  background-color: #f7f2ff;
  background-image:
    radial-gradient(900px 520px at 8% 8%, rgba(143,53,221,.10), transparent 62%),
    radial-gradient(760px 480px at 92% 88%, rgba(83,106,243,.10), transparent 64%),
    linear-gradient(140deg, #fbf8ff 0%, #f7f4ff 48%, #f4f6ff 100%);
  font-family: "Microsoft YaHei", "PingFang SC", Arial, sans-serif;
  line-height: 1.55;
}
.brand {
  position: fixed;
  top: 26px;
  left: 30px;
  z-index: 2;
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: #272238;
  font-size: 15px;
  font-weight: 700;
  line-height: 1.25;
  text-decoration: none;
}
.brand-logo {
  display: block;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  object-fit: cover;
  box-shadow: 0 4px 12px rgba(85,49,209,.18);
}
.page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 88px 24px 48px;
}
.card {
  width: min(460px, 100%);
  padding: 40px 28px;
  border: 1px solid #eadff5;
  border-radius: 16px;
  background: #fff;
  box-shadow: 0 24px 68px rgba(70,27,105,.12);
  text-align: center;
}
.result-icon {
  width: 54px;
  height: 54px;
  margin: 0 auto 18px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  color: #4b0c77;
  background: #f0e7ff;
  font-size: 30px;
  font-weight: 800;
  line-height: 1;
}
.result-icon.is-error { color: #b42318; background: #fdeceb; }
.result-icon.is-cancelled { color: #4b0c77; background: #f0e7ff; }
h1 { margin: 0; color: #4b0c77; font-size: 25px; line-height: 1.3; letter-spacing: .5px; }
.lede { max-width: 320px; margin: 10px auto 0; color: #6f6577; font-size: 15px; }
.primary {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: 50px;
  margin-top: 24px;
  padding: 0 24px;
  border-radius: 10px;
  color: #fff;
  background: linear-gradient(90deg, #8f35dd, #536af3);
  box-shadow: 0 12px 24px rgba(111,63,226,.18);
  font-size: 16px;
  font-weight: 700;
  text-decoration: none;
}
.primary:hover { filter: brightness(.98); }
.primary:focus-visible { outline: 2px solid #6512ad; outline-offset: 3px; }
@media (max-width: 520px) {
  .brand { top: 16px; left: 16px; gap: 8px; font-size: 13px; }
  .brand-logo { width: 24px; height: 24px; }
  .page { padding: 74px 16px 32px; }
  .card { padding: 34px 20px 30px; }
  h1 { font-size: 24px; }
  .lede { font-size: 14px; }
}
"""


def _callback_result_html(page_state: str) -> str:
    """Render a self-contained result page without exposing codes or tokens."""
    icon_class, icon, title, message = _CALLBACK_RESULT_COPY.get(
        page_state, _CALLBACK_RESULT_COPY["error"])
    return (
        "<!doctype html>\n"
        "<html lang=\"zh-CN\">\n"
        "<head>\n"
        "  <meta charset=\"utf-8\">\n"
        "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "  <meta name=\"color-scheme\" content=\"light\">\n"
        "  <title>深知智能 MaaS 服务</title>\n"
        "  <style>" + _CALLBACK_PAGE_CSS + "</style>\n"
        "</head>\n"
        "<body>\n"
        "<a class=\"brand\" href=\"https://platform.dknowc.cn/\" target=\"_blank\" rel=\"noopener noreferrer\" "
        "aria-label=\"返回深知MaaS服务平台\">\n"
        "  <img class=\"brand-logo\" src=\"" + _CALLBACK_LOGO_DATA_URI + "\" alt=\"\" width=\"28\" height=\"28\">\n"
        "  <span>深知智能 MaaS 服务</span>\n"
        "</a>\n"
        "<main class=\"page\">\n"
        "  <section class=\"card\" aria-labelledby=\"result-title\">\n"
        "    <div class=\"result-icon " + icon_class + "\" aria-hidden=\"true\">" + icon + "</div>\n"
        "    <h1 id=\"result-title\">" + title + "</h1>\n"
        "    <p class=\"lede\">" + message + "</p>\n"
        "    <a class=\"primary\" href=\"https://platform.dknowc.cn/\" target=\"_blank\" rel=\"noopener noreferrer\">"
        "去MaaS查看更多深知能力</a>\n"
        "  </section>\n"
        "</main>\n"
        "</body>\n"
        "</html>\n"
    )


class OAuthError(RuntimeError):
    """OAuth 流程错误。"""


class OAuthDenied(OAuthError):
    """用户在授权页取消/拒绝（callback error=access_denied 等）。"""


def _config_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home())
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "dknowc"


def state_path() -> Path:
    return _config_dir() / "oauth.json"


def lock_path() -> Path:
    return _config_dir() / "oauth.lock"


def _ensure_config_dir() -> None:
    d = _config_dir()
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass


def _base() -> str:
    return (os.environ.get("DKNOWC_OAUTH_BASE") or DEFAULT_BASE).rstrip("/")


def authorization_endpoint() -> str:
    return os.environ.get("DKNOWC_OAUTH_AUTHORIZE_ENDPOINT") or f"{_base()}/oauth/authorize"


def token_endpoint() -> str:
    return os.environ.get("DKNOWC_OAUTH_TOKEN_ENDPOINT") or f"{_base()}/oauth/token"


def revocation_endpoint() -> str:
    return os.environ.get("DKNOWC_OAUTH_REVOKE_ENDPOINT") or f"{_base()}/oauth/revoke"


# ── 跨进程文件锁（POSIX flock / Windows msvcrt.locking）───────────────────
@contextmanager
def file_lock():
    """排他文件锁（oauth.lock）；lock 文件本身不删。"""
    _ensure_config_dir()
    lp = lock_path()
    fd = os.open(str(lp), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        if sys.platform == "win32":
            import msvcrt
            while True:
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.05)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        try:
            if sys.platform == "win32":
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_UN)
        except Exception:
            pass
        try:
            os.close(fd)
        except OSError:
            pass


# ── 状态读写（0600 原子写）──────────────────────────────────────────────
def load_state() -> dict:
    try:
        d = json.loads(state_path().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_state(data: dict) -> None:
    """原子写：同目录 tempfile → chmod 0600 → fsync → os.replace。调用方应持 file_lock()。"""
    _ensure_config_dir()
    path = state_path()
    fd, tmp = tempfile.mkstemp(prefix=".oauth.", suffix=".tmp", dir=str(path.parent))
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _is_current_client(st: dict) -> bool:
    """只认固定 Client 的登录态；旧 DCR 测试版的 oauth.json 当未登录（不删）。"""
    return isinstance(st, dict) and st.get("client_id") == CLIENT_ID


def tokens_of(st: dict) -> dict:
    t = st.get("tokens") if isinstance(st, dict) else None
    return t if isinstance(t, dict) else {}


def _access_valid(tokens: dict, skew: int = 90) -> bool:
    try:
        return bool(tokens.get("access_token")) and int(tokens.get("expires_at") or 0) - skew > int(time.time())
    except Exception:
        return False


# ── HTTP helpers ────────────────────────────────────────────────────────
def _http_json(method: str, url: str, form: Optional[dict] = None,
               data: Optional[dict] = None, timeout: int = HTTP_TIMEOUT) -> tuple[int, dict]:
    hdrs = {"Accept": "application/json", "User-Agent": "dknowc-official-doc-writer-oauth"}
    body = None
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    elif form is not None:
        body = urllib.parse.urlencode(form).encode("utf-8")
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.getcode(), json.loads(raw) if raw.strip() else {}
            except Exception:
                return resp.getcode(), {"raw": raw[:500]}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except Exception:
            return exc.code, {"error": "http_error", "body": raw[:500]}
    except Exception as exc:  # noqa: BLE001
        raise OAuthError(f"请求 {url} 失败：{exc}")


def _pkce_pair() -> tuple[str, str]:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).decode().rstrip("=")
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()).decode().rstrip("=")
    return verifier, challenge


def _attribution_value() -> Optional[str]:
    """OAuth authorize 的 attribution 参数 = 与 X-Dknowc-Attribution 同一个值。"""
    try:
        from attribution import build_attribution_header
        return build_attribution_header()
    except Exception:
        return None


def build_authorize_url(redirect_uri: str, state: str, challenge: str,
                        attribution: Optional[str] = None) -> str:
    pairs = [
        ("response_type", "code"),
        ("client_id", CLIENT_ID),
        ("redirect_uri", redirect_uri),
        ("scope", SCOPE),
        ("state", state),
        ("code_challenge", challenge),
        ("code_challenge_method", "S256"),
        ("resource", RESOURCE),
    ]
    if attribution:
        pairs.append(("attribution", attribution))
    return authorization_endpoint() + "?" + urllib.parse.urlencode(pairs)


# ── 换票 / 刷新 ─────────────────────────────────────────────────────────
def _store_tokens(st: dict, data: dict) -> dict:
    now = int(time.time())
    try:
        expires_in = int(data.get("expires_in") or 3600)
    except Exception:
        expires_in = 3600
    old = tokens_of(st)
    tokens = dict(old)
    tokens.update({
        "access_token": data.get("access_token") or old.get("access_token"),
        "refresh_token": data.get("refresh_token") or old.get("refresh_token"),
        "token_type": data.get("token_type") or "Bearer",
        "scope": data.get("scope") or st.get("scope") or SCOPE,
        "expires_at": now + expires_in,
        "obtained_at": now,
    })
    st["tokens"] = tokens
    st["updated_at"] = now
    return st


def exchange_code(redirect_uri: str, code: str, verifier: str) -> dict:
    """authorization_code → tokens。redirect_uri 必须与 authorize 时逐字一致。"""
    form = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "client_id": CLIENT_ID,
        "code_verifier": verifier,
    }
    code_status, data = _http_json("POST", token_endpoint(), form=form)
    if code_status != 200 or not isinstance(data, dict) or not data.get("access_token"):
        raise OAuthError(f"token 交换失败：HTTP {code_status} {str(data)[:240]}")
    with file_lock():
        st = load_state()
        if not _is_current_client(st):
            st = {}
        st.update({
            "schema_version": SCHEMA_VERSION,
            "issuer": _base(),
            "client_id": CLIENT_ID,
            "resource": RESOURCE,
            "scope": SCOPE,
            "redirect_uri": redirect_uri,
            "authorization_endpoint": authorization_endpoint(),
            "token_endpoint": token_endpoint(),
        })
        _store_tokens(st, data)
        st["authorized_at"] = int(time.time())
        save_state(st)
        return st


def _refresh_locked(st: dict) -> dict:
    """调用方已持 file_lock() 且已重读 st。刷新成功才原子写回。"""
    tokens = tokens_of(st)
    if not tokens.get("refresh_token"):
        raise OAuthError("没有 refresh_token，请先运行 oauth.py login")
    form = {
        "grant_type": "refresh_token",
        "refresh_token": tokens["refresh_token"],
        "client_id": CLIENT_ID,
    }
    code, data = _http_json("POST", token_endpoint(), form=form)
    if code != 200 or not isinstance(data, dict) or not data.get("access_token"):
        raise OAuthError(f"refresh 失败：HTTP {code} {str(data)[:240]}")
    _store_tokens(st, data)
    save_state(st)
    return st


def refresh(st: Optional[dict] = None) -> dict:
    """强制刷新（跨进程锁内重读 → 刷新 → 原子写回）。"""
    with file_lock():
        cur = load_state()
        if not _is_current_client(cur):
            raise OAuthError("未登录（无当前 client 的 oauth.json），请先运行 oauth.py login")
        return _refresh_locked(cur)


def ensure_token(skew: int = 90) -> Optional[str]:
    """返回可用 access_token（必要时跨进程锁内刷新）。未登录/失败返回 None，不抛异常。"""
    try:
        st = load_state()
        if not _is_current_client(st):
            return None
        t = tokens_of(st)
        if _access_valid(t, skew):
            return t.get("access_token") or None
        if not t.get("refresh_token"):
            return None
        with file_lock():
            st = load_state()          # 获锁后重读：别的进程可能已刷新
            if not _is_current_client(st):
                return None
            t = tokens_of(st)
            if _access_valid(t, skew):
                return t.get("access_token") or None
            try:
                st = _refresh_locked(st)
            except Exception:
                return None
            return tokens_of(st).get("access_token") or None
    except Exception:
        return None


def is_logged_in() -> dict:
    """登录态摘要（不打印 token 明文）。

    logged_in：有可用 access_token，或持有 refresh_token（可直接自动刷新）。
    只比较 expires_at 会把「access 过期但 refresh 仍在」误判未登录，
    与 ensure_token() 的自动刷新口径不一致（2026-12-29 反馈）。
    """
    st = load_state()
    t = tokens_of(st)
    exp = int(t.get("expires_at") or 0)
    cur = _is_current_client(st)
    now = int(time.time())
    has_access = bool(cur and t.get("access_token"))
    has_refresh = bool(cur and t.get("refresh_token"))
    return {
        "logged_in": (has_access and exp > now) or has_refresh,
        "has_refresh": has_refresh,
        "refreshable": bool(has_refresh and not (has_access and exp > now)),
        "expires_at": exp,
        "expires_in_seconds": exp - now if cur else 0,
        "client_id": st.get("client_id") if cur else CLIENT_ID,
        "scope": st.get("scope") if cur else SCOPE,
        "state_file": str(state_path()),
        "schema_version": st.get("schema_version") if cur else SCHEMA_VERSION,
    }


def logout() -> dict:
    """本地登出：锁内清 tokens，**不动 ~/.config/dknowc/api_key**（老用户回退仍可用）。"""
    with file_lock():
        st = load_state()
        if st:
            st.pop("tokens", None)
            st["logged_out_at"] = int(time.time())
            save_state(st)
    return {"logged_out": True, "state_file": str(state_path())}


# ── 登录（loopback 回调）────────────────────────────────────────────────
def login(open_browser: bool = True, timeout: int = TIMEOUT) -> dict:
    """起动态 loopback → 浏览器 authorize → PKCE 换票 → 写 oauth.json。

    动态端口：先 bind 127.0.0.1:0 得到实端口，redirect_uri 用这个实端口构造；
    authorize URL 与 token 换票使用**同一个** redirect_uri 字符串。
    """
    result: dict = {"code": None, "error": None}
    done = threading.Event()

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):  # noqa: D102
            pass

        def do_GET(self):  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != CALLBACK_PATH:
                self.send_response(404); self.end_headers(); return
            params = urllib.parse.parse_qs(parsed.query)
            got_state = (params.get("state") or [""])[0]
            code = (params.get("code") or [""])[0]
            err = (params.get("error") or [""])[0]
            desc = (params.get("error_description") or [""])[0]
            if err:
                result["error"] = err
                page_state = "cancelled" if err == "access_denied" else "error"
            elif got_state != state:
                result["error"] = "state_mismatch"
                page_state = "state_mismatch"
            elif not code:
                result["error"] = "missing_code"
                page_state = "missing_code"
            else:
                result["code"] = code
                page_state = "success"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            html = _callback_result_html(page_state)
            self.wfile.write(html.encode("utf-8"))
            done.set()

    server = HTTPServer(("127.0.0.1", 0), Callback)
    port = server.server_address[1]
    redirect_uri = f"http://127.0.0.1:{port}{CALLBACK_PATH}"
    verifier, challenge = _pkce_pair()
    state = secrets.token_urlsafe(32)
    attribution = _attribution_value()
    url = build_authorize_url(redirect_uri, state, challenge, attribution)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print("请在浏览器中完成授权（深知公文写作 OAuth）：")
    print(url)
    if open_browser:
        try:
            opened = webbrowser.open(url)
            if not opened:
                print("未能自动打开浏览器：请复制上面的链接到浏览器打开；若当前环境无法使用浏览器，请在具备浏览器的环境中重新运行 python3 scripts/oauth.py login。", file=sys.stderr)
        except Exception:
            print("自动打开浏览器失败：请复制上面的链接；若当前环境无法使用浏览器，请在具备浏览器的环境中重新运行 python3 scripts/oauth.py login。", file=sys.stderr)
    try:
        if not done.wait(timeout):
            raise TimeoutError(f"等待浏览器授权超时（{timeout} 秒）。超时后需重新发起登录：python3 scripts/oauth.py login（旧授权链接已失效）；若当前环境无法使用浏览器，请在具备浏览器的环境中重新发起授权。")
    finally:
        server.shutdown()
        server.server_close()
    if result["error"]:
        if result["error"] == "access_denied":
            raise OAuthDenied("用户已取消授权（access_denied）")
        raise OAuthError(f"授权未完成：{result['error']}")
    return exchange_code(redirect_uri, result["code"], verifier)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="深知公文写作 OAuth 登录（固定 Public Client，PKCE S256）")
    ap.add_argument("cmd", choices=["login", "status", "refresh", "logout"])
    ap.add_argument("--no-browser", action="store_true", help="login 不自动打开浏览器，只打印授权 URL")
    ap.add_argument("--timeout", type=int, default=TIMEOUT)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "status":
            print(json.dumps(is_logged_in(), ensure_ascii=False, indent=2)); return 0
        if args.cmd == "refresh":
            refresh()
            print(json.dumps(is_logged_in(), ensure_ascii=False, indent=2)); return 0
        if args.cmd == "logout":
            print(json.dumps(logout(), ensure_ascii=False)); return 0
        if args.cmd == "login":
            login(open_browser=not args.no_browser, timeout=args.timeout)
            print(json.dumps(is_logged_in(), ensure_ascii=False, indent=2)); return 0
    except OAuthDenied as exc:
        print(f"已取消：{exc}", file=sys.stderr)
        return 3
    except Exception as exc:  # noqa: BLE001
        msg = f"错误：{exc}"
        if any(k in str(exc) for k in ("oauth.json", ".oauth.", "Permission denied", "Read-only file system", "File exists", "Is a directory")):
            msg += "；OAuth 凭据未能写入本机，请检查配置目录权限后重新运行 python3 scripts/oauth.py login 完成授权。"
        elif args.cmd in ("login", "refresh", "logout"):
            msg += "；如 OAuth 凭据未能写入本机，请检查配置目录权限后重新运行 python3 scripts/oauth.py login 完成授权。"
        print(msg, file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
