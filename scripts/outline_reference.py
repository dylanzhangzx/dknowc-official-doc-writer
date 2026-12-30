#!/usr/bin/env python3
"""调用公文范文大纲接口，生成写作结构参考。"""

from __future__ import annotations

import sys as _sys

if hasattr(_sys.stdout, "reconfigure"):
    _sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(_sys.stderr, "reconfigure"):
        _sys.stderr.reconfigure(encoding="utf-8")


import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Optional

import requests

# #223：一次逻辑工具调用一个 toolCallId（脚本级单例，重试复用同一个 ID）
try:
    from attribution import new_tool_call_id as _new_tool_call_id
    _TOOL_CALL_ID = _new_tool_call_id()
except Exception:
    _TOOL_CALL_ID = ""


SKILL_ROOT = Path(__file__).resolve().parent.parent
API_KEY_ENV = "DKNOWC_API_KEY"
OUTLINE_RESULTS_DIR = SKILL_ROOT / "official-docs" / "outline-results"
OUTLINE_API_URL = "https://open.dknowc.cn/llm-api/proxy-builtin/official-doc-outline/v1"
MIN_QUERY_LENGTH = 2
MAX_QUERY_LENGTH = 1200
DEFAULT_TIMEOUT = 180


def is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def safe_filename(text: str, max_length: int = 60) -> str:
    name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in text.strip())
    name = "_".join(part for part in name.split("_") if part)
    return (name or "outline")[:max_length]


def resolve_output_json(output_path: Optional[str], query: str) -> Path:
    if output_path:
        raw_path = Path(output_path).expanduser()
    else:
        raw_path = Path(f"{safe_filename(query)}_范文大纲.json")

    if raw_path.is_absolute():
        resolved = raw_path.resolve()
    elif raw_path.parent == Path("."):
        resolved = (OUTLINE_RESULTS_DIR / raw_path.name).resolve()
    else:
        resolved = (SKILL_ROOT / raw_path).resolve()

    if resolved.suffix.lower() != ".json":
        resolved = resolved.with_suffix(".json")
    if not is_relative_to(resolved, OUTLINE_RESULTS_DIR.resolve()):
        raise ValueError(f"输出文件必须位于范文大纲结果目录内: {OUTLINE_RESULTS_DIR}")
    return resolved


def load_api_key(config_path: Optional[Path] = None) -> str:
    if config_path is not None:
        raise ValueError(f"当前版本不再读取 config.ini，请通过环境变量 {API_KEY_ENV} 配置 API Key。")

    try:
        from api_key import resolve_api_key
        api_key, _key_source = resolve_api_key()
    except ImportError:
        api_key = os.environ.get(API_KEY_ENV, "").strip()
    if not api_key or api_key in {"your_api_key_here", "你的深知搜索 API Key"}:
        raise ValueError(f"API Key 为空，请通过环境变量 {API_KEY_ENV} 配置有效 API Key。")
    return api_key


def validate_query(query: str) -> str:
    value = query.strip()
    if len(value) < MIN_QUERY_LENGTH:
        raise ValueError(f"写作需求过短，最少需要 {MIN_QUERY_LENGTH} 个字符")
    if len(value) > MAX_QUERY_LENGTH:
        raise ValueError(f"写作需求过长，超过限制（最大 {MAX_QUERY_LENGTH} 字符）")
    return value


def call_outline_api(query: str, api_key: str, timeout: int, auth_mode: str = "api_key") -> tuple[int, dict | str, float]:
    start = time.time()
    _headers = {"Content-Type": "application/json"}
    if auth_mode == "oauth":
        _headers["Authorization"] = f"Bearer {api_key}"
    else:
        _headers["api-key"] = api_key
    # 来源声明（X-Dknowc-Attribution，仅统计用、不参与鉴权）：
    # 读包根 attribution.json + SKILL.md 的 version；读取失败不加头、不阻断请求。
    try:
        from attribution import build_maas_headers
        _headers.update(build_maas_headers(tool_call_id=_TOOL_CALL_ID))
    except Exception:
        pass
    response = requests.post(
        OUTLINE_API_URL,
        headers=_headers,
        json={"query": query},
        timeout=timeout,
    )
    elapsed = round(time.time() - start, 2)
    try:
        body: dict | str = response.json()
    except ValueError:
        body = response.text
    return response.status_code, body, elapsed


class AuthRequiredError(ValueError):
    """没有可用凭证（OAuth 未登录 / 未配置 API Key）。"""


def auth_required_message(auth_mode: Optional[str]) -> str:
    """无可用凭证时的 message，与鉴权模式口径一致。"""
    mode = (auth_mode or os.environ.get("DKNOWC_AUTH_MODE") or "auto").strip().lower()
    if mode == "oauth":
        return "没有可用凭证：请先运行 python3 scripts/oauth.py login 完成 OAuth 登录。"
    if mode in ("api-key", "api_key", "apikey"):
        return f"没有可用凭证：请配置环境变量 {API_KEY_ENV}。"
    return ("没有可用凭证：请先运行 python3 scripts/oauth.py login 完成 OAuth 登录"
            f"（或配置环境变量 {API_KEY_ENV}）。")


def build_output(query: str, status_code: int, body: dict | str, elapsed: float,
                 auth_mode: str = "api_key") -> dict:
    # request_meta.auth 必须与实际鉴权一致：OAuth 模式实际走 Authorization: Bearer。
    auth_note = "oauth bearer token" if auth_mode == "oauth" else f"api-key from {API_KEY_ENV}"
    result = {
        "request_meta": {
            "query": query,
            "url": OUTLINE_API_URL,
            "elapsed_seconds": elapsed,
            "status_code": status_code,
            "auth": auth_note,
        },
        "raw_response": body,
    }

    if not isinstance(body, dict):
        result.update({
            "success": False,
            "reason": "接口未返回 JSON",
            "outline_available": False,
        })
        return result

    data = body.get("data")
    outline_available = (
        status_code == 200
        and body.get("code") == 200
        and isinstance(data, dict)
        and data.get("success") is True
        and isinstance(data.get("outline"), list)
        and len(data.get("outline")) > 0
    )
    result.update({
        "success": status_code == 200 and body.get("code") == 200,
        "outline_available": outline_available,
        "response_id": body.get("id"),
        "message": body.get("msg"),
    })
    if isinstance(data, dict):
        result["outline_title"] = data.get("outline_title")
        result["doc_type"] = data.get("doc_type")
        result["structure_summary"] = data.get("structure_summary")
        result["outline"] = data.get("outline")
        result["style_notes"] = data.get("style_notes")
        result["risk_notes"] = data.get("risk_notes")
        result["reason"] = data.get("reason") if data.get("success") is False else None
    else:
        result["reason"] = body.get("msg") or "接口未返回 data 对象"
    return result


def main():
    parser = argparse.ArgumentParser(description="公文范文大纲接口调用工具")
    parser.add_argument("query", help="用户写作需求，包含文种、主题、用途和写作重点")
    parser.add_argument("--output", help="输出 JSON 文件名或 official-docs/outline-results/ 下的路径")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="请求超时时间，默认 180 秒")
    parser.add_argument("--auth-mode", choices=("auto", "oauth", "api-key"), default=None,
                        help="鉴权模式：auto 默认（OAuth 优先，旧 api_key 回退）｜oauth 仅 OAuth｜api-key 仅 API Key")
    args = parser.parse_args()

    try:
        query = validate_query(args.query)
        _auth_mode_used = "api_key"
        try:
            from auth import resolve_auth
            _res = resolve_auth(args.auth_mode)
        except ImportError:
            _res = None
        if _res is not None:
            if _res.mode == "none":
                raise AuthRequiredError(auth_required_message(args.auth_mode))
            api_key = _res.token
            _auth_mode_used = _res.mode
        else:
            api_key = load_api_key()
        output_path = resolve_output_json(args.output, query)
        status_code, body, elapsed = call_outline_api(query, api_key, args.timeout, auth_mode=_auth_mode_used)
        result = build_output(query, status_code, body, elapsed, auth_mode=_auth_mode_used)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        summary = {
            "output": str(output_path.relative_to(SKILL_ROOT)),
            "status_code": status_code,
            "elapsed_seconds": elapsed,
            "request_success": result.get("success"),
            "outline_available": result.get("outline_available"),
            "outline_title": result.get("outline_title"),
            "doc_type": result.get("doc_type"),
            "outline_count": len(result.get("outline") or []),
            "reason": result.get("reason"),
            "next_action": "confirm_outline_and_search_suggestions" if result.get("outline_available") else "ignore_outline_and_continue_314_flow",
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        if status_code != 200:
            return 1
        return 0
    except AuthRequiredError as exc:
        print(json.dumps({
            "success": False,
            "outline_available": False,
            "error": str(exc),
        }, ensure_ascii=False, indent=2), file=sys.stderr)
        # 与 deep_query.py / dkag_search.py 一致：无凭证用退出码 2。
        return 2
    except Exception as exc:
        print(json.dumps({
            "success": False,
            "outline_available": False,
            "error": str(exc),
        }, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
