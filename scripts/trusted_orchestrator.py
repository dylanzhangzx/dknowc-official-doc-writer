#!/usr/bin/env python3
"""可信搜索优先编排（3.10.3 默认检索路由）。

对一份公文任务的结构化检索计划，执行：
  并发初始检索 → 落盘/清洗 → 合并去重 → 覆盖检查 → 针对缺口补搜（有轮次/预算上限）
  → 可选深度搜索兜底（仅当补搜后仍低覆盖；默认关闭）
并产出 report.json / merged.json / evidence.md / outline_seed.md。

计划（JSON）字段：
  task_id, task_text, subject, regions, requirements{...}, initial_queries[], supplement_rules[],
  fallback{...}
每个 query: {cid, route, purpose, query, region?, search_type?, search_channel?, reason?}
- route=policy -> search_type=policy
- route=data/case -> search_type=govSite + search_channel=govSearch，除非显式给出
- route=affair -> search_type=affair
所有调用通过 dkag_search.py --clean；ctx 使用现有 OAuth 登录态，不打开浏览器。
"""
from __future__ import annotations
import argparse, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed, wait, FIRST_COMPLETED
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
SEARCH_RESULTS_DIR = SKILL_ROOT / "official-docs" / "search-results"
DEFAULT_MAX_CALLS = 12
MAX_CONCURRENCY = 4


def clamp_concurrency(requested):
    """强制有效并发在 1..MAX_CONCURRENCY，返回 (effective, requested)。"""
    requested = int(requested)
    return max(1, min(requested, MAX_CONCURRENCY)), requested


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def safe_name(s: str) -> str:
    return "".join(c if (c.isalnum() or c in "_-") else "_" for c in s)


def infer_type(q):
    if q.get("search_type"):
        return q["search_type"]
    return {"policy": "policy", "affair": "affair"}.get(q.get("route"), "govSite")


def infer_channel(q, stype):
    if q.get("search_channel"):
        return q["search_channel"]
    return "govSearch" if stype == "govSite" else ""


RATE_LIMIT_MARKERS = ("429", "rate limit", "too many requests", "限流", "请求过于频繁")


def is_rate_limited(rec):
    """识别限流信号：支持注入 rate_limited 字段、status_code=429 或错误文本标记。"""
    if not isinstance(rec, dict):
        return False
    if rec.get("rate_limited") or rec.get("status_code") in (429, "429"):
        return True
    msg = " ".join(str(rec.get(k) or "") for k in ("api_error", "message", "stderr_tail", "exception")).lower()
    return any(tok in msg for tok in RATE_LIMIT_MARKERS)


def build_cmd(q, raw_path):
    """Build dkag_search CLI command. All output must be under SEARCH_RESULTS_DIR."""
    stype = infer_type(q); channel = infer_channel(q, stype)
    cmd = ["python3", "scripts/dkag_search.py", q["query"], "--purpose", q.get("purpose") or q.get("route") or "检索",
           "--clean", "--search-type", stype, "--output", str(raw_path)]
    if channel:
        cmd += ["--search-channel", channel]
    if q.get("region"):
        cmd += ["--service-area", q["region"]]
    if q.get("time"):
        cmd += ["--time", q["time"]]
    return cmd


def run_one(q, raw_dir, timeout):
    cid = safe_name(q["cid"])
    raw_path = raw_dir / f"{cid}.json"
    rec = {"cid": q["cid"], "round": q.get("_round", 0), "route": q.get("route"), "purpose": q.get("purpose"),
           "query": q["query"], "region": q.get("region") or "", "search_type": infer_type(q),
           "search_channel": infer_channel(q, infer_type(q)), "reason": q.get("reason") or "initial",
           "raw": str(raw_path), "started_at": now_iso(), "cmd": build_cmd(q, raw_path)}
    t0 = time.perf_counter()
    try:
        env = os.environ.copy(); env["PYTHONDONTWRITEBYTECODE"] = "1"
        p = subprocess.run(rec["cmd"], cwd=str(SKILL_ROOT), capture_output=True, text=True, timeout=timeout, env=env)
        rec["rc"] = p.returncode; rec["stdout_tail"] = (p.stdout or "")[-400:]; rec["stderr_tail"] = (p.stderr or "")[-800:]
        rec["error"] = p.returncode != 0
    except subprocess.TimeoutExpired as e:
        rec["rc"] = 124; rec["error"] = True; rec["stderr_tail"] = "timeout after %ss" % timeout
    rec["elapsed_s"] = round(time.perf_counter() - t0, 3)
    rec["raw_exists"] = raw_path.exists(); rec["raw_bytes"] = raw_path.stat().st_size if raw_path.exists() else 0
    rec["articles"] = None; rec["policyFiles"] = None; rec["paragraphs"] = None; rec["tid"] = None
    rec["quota_exhausted"] = False; rec["parse_error"] = None
    if raw_path.exists():
        try:
            d = json.loads(raw_path.read_text(encoding="utf-8"))
            arts = d.get("articles") or []
            rec["articles"] = len(arts); rec["policyFiles"] = len(d.get("policyFiles") or [])
            rec["paragraphs"] = sum(len(a.get("段落") or []) for a in arts)
            rec["tid"] = d.get("tid") or (d.get("search_meta") or {}).get("tid")
            rec["quota_exhausted"] = bool(d.get("quota_exhausted"))
            rec["status_code"] = d.get("status_code")
            if d.get("error") or d.get("cleaned") is False:
                rec["error"] = True; rec["api_error"] = str(d.get("message") or d.get("msg") or "")[:300]
            rec["rate_limited"] = is_rate_limited(rec)
        except Exception as e:
            rec["parse_error"] = str(e)[:200]; rec["error"] = True
    else:
        rec["error"] = True
    if "rate_limited" not in rec:
        rec["rate_limited"] = is_rate_limited(rec)
    return rec


def merge_files(files, out_path):
    """Call the existing merge script with absolute paths (guard-safe)."""
    files = [str(f) for f in files if Path(f).exists()]
    if not files:
        return None, {"rc": None, "stderr": "no files"}
    out_path = out_path.resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["python3", "scripts/merge_search_results.py"] + files + ["--output", str(out_path)]
    p = subprocess.run(cmd, cwd=str(SKILL_ROOT), capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        return None, {"rc": p.returncode, "stderr": (p.stderr or "")[-1000:], "stdout": (p.stdout or "")[-400:]}
    try:
        return json.loads(out_path.read_text(encoding="utf-8")), {"rc": 0}
    except Exception as e:
        return None, {"rc": 0, "stderr": "merged json parse error: " + str(e)}


def article_type(a):
    return str(a.get("文章类型") or a.get("deep_group_type") or a.get("检索类型") or "")


def article_text(a):
    parts = [a.get("文章标题") or "", a.get("发布或实施机构") or "", a.get("发文字号") or ""]
    for p in a.get("段落") or []:
        parts.append(p.get("标题") or ""); parts.append(p.get("内容") or "")
    return "\n".join(parts)


def match_topic(text, topic):
    """关键词命中；支持 exclude_any（如「增值税」需排除「土地增值税」）。"""
    t = text or ""
    for ex in topic.get("exclude_any") or []:
        if ex: t = t.replace(ex, " ")
    return any(k and k in t for k in (topic.get("any") or []))


def score_article(a, plan):
    """排序分：地域、标题/正文偏好、主题命中、排除噪声词；不删除原证据。"""
    req = plan.get("requirements") or {}
    rk = plan.get("ranking") or {}
    title = str(a.get("文章标题") or "")
    full = article_text(a)
    url = str(a.get("源网址") or a.get("url") or "")
    score = 0.0
    for r in req.get("required_regions") or []:
        if is_local(a, r): score += 4.0
    for k in rk.get("prefer_title_any") or []:
        if k and k in title: score += 3.0
    for k in rk.get("prefer_text_any") or []:
        if k and k in full: score += 1.0
    for k in rk.get("prefer_url_any") or []:
        if k and k in url: score += 2.0
    for k in rk.get("penalize_title_any") or []:
        if k and k in title: score -= 4.0
    for k in rk.get("penalize_url_any") or []:
        if k and k in url: score -= 2.0
    for t in req.get("topics") or []:
        if match_topic(title, t): score += 2.0
        elif match_topic(full, t): score += 0.8
    for t in req.get("title_topics") or []:
        if match_topic(title, t): score += 3.0
    if article_type(a).lower() == "policy": score += 0.5
    return round(score, 2)


def rank_and_select(articles, plan, max_n=None):
    """按相关度排序；确保每个 required_region 至少有一条本地证据进入写作选集，再按分数补足。"""
    req = plan.get("requirements") or {}
    scored = sorted(articles, key=lambda a: score_article(a, plan), reverse=True)
    if not max_n: max_n = int(plan.get("max_evidence_for_writing", 15))
    selected = []
    # 关键题名证据保底（例如必须有一篇“乡镇层级”或“企业所得税”标题证据）
    for t in req.get("title_topics") or []:
        if t.get("required"):
            for a in scored:
                if match_topic(str(a.get("文章标题") or ""), t):
                    if a not in selected: selected.append(a)
                    break
    regions = req.get("required_regions") or []
    if len(regions) > 1:
        # 跨地域比较：先给每个地域分配均衡名额，防止相关度分数把名额全部吸到某一个城市。
        per_region = max(1, int(max_n) // len(regions))
        for r in regions:
            locals_r = [a for a in scored if is_local(a, r)]
            for a in locals_r[:per_region]:
                if a not in selected: selected.append(a)
    else:
        for r in regions:
            cand = next((a for a in scored if is_local(a, r)), None)
            if cand is not None and cand not in selected:
                selected.append(cand)
    for a in scored:
        if len(selected) >= max_n: break
        if a not in selected: selected.append(a)
    selected = selected[:max_n]
    return selected, [{"文章标题": a.get("文章标题"), "score": score_article(a, plan), "办理地域": a.get("办理地域") or "", "文章类型": article_type(a)} for a in selected]


def region_aliases(region):
    r = str(region or "").strip()
    aliases = {r}
    for suffix in ["特别行政区", "维吾尔自治区", "壮族自治区", "回族自治区", "自治区", "省", "市"]:
        if r.endswith(suffix) and len(r) > len(suffix):
            aliases.add(r[:-len(suffix)])
    # 常见简称：北京/上海/深圳/四川
    return sorted(aliases)


def is_local(a, region):
    """地域命中：以办理地域为主，标题/发布机构为辅（信任搜索返回的办理地域最直接）。"""
    al = region_aliases(region)
    hay = " ".join([str(a.get("办理地域") or ""), str(a.get("发布或实施机构") or ""), str(a.get("文章标题") or "")])
    if any(x and x in hay for x in al):
        return True
    return False


def assess(articles, policy_files, plan):
    """覆盖检查。返回 gaps 列表与各维度计数。"""
    req = plan.get("requirements") or {}
    text_all = "\n".join(article_text(a) for a in articles)
    title_all = "\n".join(str(a.get("文章标题") or "") for a in articles)
    pf_titles = "\n".join(str(p.get("title") or "") for p in (policy_files or []))
    text_all += "\n" + pf_titles
    title_all += "\n" + pf_titles
    types = [article_type(a) for a in articles]
    policy_n = sum(1 for t in types if t.lower() == "policy")
    nonpolicy_n = len(articles) - policy_n
    if not any(types):
        policy_n = sum(1 for a in articles if a.get("发文字号") or "政策" in (a.get("文章标题") or "") or "办法" in (a.get("文章标题") or ""))
        nonpolicy_n = len(articles) - policy_n
    region_hits = {}
    for r in req.get("required_regions") or []:
        region_hits[r] = sum(1 for a in articles if is_local(a, r))
    topic_hits = {}
    for t in req.get("topics") or []:
        topic_hits[t["name"]] = match_topic(text_all, t)
    title_topic_hits = {}
    for t in req.get("title_topics") or []:
        title_topic_hits[t["name"]] = match_topic(title_all, t)
    region_title_hits = {}
    for t in req.get("per_region_title_topics") or []:
        r = t.get("region") or ""
        region_title_hits[r + ":" + t["name"]] = any(is_local(a, r) and match_topic(str(a.get("文章标题") or ""), t) for a in articles)
    gaps = []
    for t in req.get("title_topics") or []:
        if not title_topic_hits.get(t["name"]):
            gaps.append("missing_title_topic:" + t["name"])
    for t in req.get("per_region_title_topics") or []:
        r = t.get("region") or ""
        if not region_title_hits.get(r + ":" + t["name"]):
            gaps.append("missing_region_title:" + r + ":" + t["name"])
    for t in req.get("topics") or []:
        if not topic_hits.get(t["name"]):
            gaps.append("missing_topic:" + t["name"])
    for r, n in region_hits.items():
        if n < int(req.get("min_local_per_region", 1)):
            gaps.append("missing_region:" + r)
    if policy_n < int(req.get("min_policy_articles", 0)):
        gaps.append("missing_policy")
    if nonpolicy_n < int(req.get("min_nonpolicy_articles", 0)):
        gaps.append("missing_data_case")
    if len(articles) < int(req.get("min_articles", 0)):
        gaps.append("too_few:" + str(len(articles)))
    if req.get("min_nonpolicy_per_region"):
        for r in req.get("required_regions") or []:
            n = sum(1 for a in articles if is_local(a, r) and (article_type(a).lower() != "policy"))
            if n < int(req["min_nonpolicy_per_region"]):
                gaps.append("missing_case_region:" + r)
    return {
        "articles": len(articles), "paragraphs": sum(len(a.get("段落") or []) for a in articles),
        "policy_articles": policy_n, "nonpolicy_articles": nonpolicy_n,
        "region_hits": region_hits, "topic_hits": topic_hits,
        "title_topic_hits": title_topic_hits, "region_title_hits": region_title_hits,
        "gaps": gaps, "low_confidence": bool(gaps),
    }

def make_supplements(gaps, plan, already, max_calls):
    """由缺口生成/匹配补搜 query；优先显式 supplement_rules，其次通用兜底。"""
    subject = plan.get("subject") or plan.get("task_text") or ""
    rules = plan.get("supplement_rules") or []
    out = []; seen = set(already)
    def add(q, reason):
        if len(out) >= max_calls: return
        key = (q.get("query"), q.get("region") or "", infer_type(q))
        if key in seen: return
        seen.add(key); q = dict(q); q["reason"] = reason; q["_round"] = -1
        out.append(q)
    for gap in gaps:
        matched = False
        for rule in rules:
            if rule.get("gap") == gap:
                for q in rule.get("queries") or []:
                    add(q, gap); matched = True
        if matched: continue
        kind, _, val = gap.partition(":")
        if kind == "missing_region":
            for q in [
                {"cid": "sup_region_policy_" + safe_name(val), "route": "policy", "purpose": "政策依据型",
                 "query": f"{val}{subject}政策", "region": val, "search_type": "policy"},
                {"cid": "sup_region_case_" + safe_name(val), "route": "case", "purpose": "参考案例型",
                 "query": f"{val}{subject}做法", "region": val, "search_type": "govSite", "search_channel": "govSearch"},
            ]:
                add(q, gap)
        elif kind == "missing_topic":
            topic = next((t for t in (plan.get("requirements") or {}).get("topics") or [] if t.get("name") == val), {})
            q = topic.get("query") or f"{subject}{val}"
            add({"cid": "sup_topic_" + safe_name(val), "route": "policy", "purpose": "政策依据型",
                 "query": q, "region": plan.get("default_region") or "", "search_type": "policy"}, gap)
        elif kind == "missing_policy":
            add({"cid": "sup_policy", "route": "policy", "purpose": "政策依据型",
                 "query": plan.get("policy_query") or f"{subject}政策", "region": plan.get("default_region") or "",
                 "search_type": "policy"}, gap)
        elif kind == "missing_title_topic":
            topic = next((t for t in (plan.get("requirements") or {}).get("title_topics") or [] if t.get("name") == val), {})
            q = topic.get("query") or f"{subject}{val}"
            add({"cid": "sup_title_" + safe_name(val), "route": topic.get("route") or "policy", "purpose": topic.get("purpose") or "政策依据型",
                 "query": q, "region": topic.get("region") or plan.get("default_region") or "",
                 "search_type": topic.get("search_type") or ("policy" if (topic.get("route") or "policy") == "policy" else "govSite"),
                 "search_channel": topic.get("search_channel") or ("govSearch" if (topic.get("route") or "policy") != "policy" else "")}, gap)
        elif kind == "missing_region_title":
            parts = val.split(":", 1); r = parts[0]; nm = parts[1] if len(parts) > 1 else ""
            add({"cid": "sup_rtitle_" + safe_name(r) + "_" + safe_name(nm), "route": "case", "purpose": "参考案例型",
                 "query": f"{r}{subject}{nm}", "region": r, "search_type": "govSite", "search_channel": "govSearch"}, gap)
        elif kind == "missing_data_case":
            add({"cid": "sup_case", "route": "case", "purpose": "参考案例型",
                 "query": plan.get("case_query") or f"{subject}做法", "region": plan.get("default_region") or "",
                 "search_type": "govSite", "search_channel": "govSearch"}, gap)
        elif kind == "missing_case_region":
            add({"cid": "sup_case_" + safe_name(val), "route": "case", "purpose": "参考案例型",
                 "query": f"{val}{subject}做法", "region": val, "search_type": "govSite", "search_channel": "govSearch"}, gap)
        elif kind == "too_few":
            add({"cid": "sup_more", "route": "case", "purpose": "参考案例型",
                 "query": plan.get("case_query") or f"{subject}经验做法", "region": plan.get("default_region") or "",
                 "search_type": "govSite", "search_channel": "govSearch"}, gap)
    return out


def run_queries(queries, raw_dir, concurrency, timeout, round_no, max_attempts=None, runner=None):
    """并发执行检索；额度异常的硬停批与普通失败的单路串行重试。

    规则：
    - 并发硬上限 4：无论调用方传入多大并发，实际工作线程数不超过 MAX_CONCURRENCY；
    - 任一路返回 quota_exhausted=true：立即停止整批，不再发起任何新调用/重试/补搜/深搜兜底；
      已提交的并发任务不再追加，取消尚未开始的 future。
    - 非额度技术失败的路：在预算内单独串行重试一次（每次仅一次），仍失败即止。
    - 成功/空结果为素材缺口，不按技术失败重试；空结果由覆盖审计进入补搜。
    - 限流（429 / rate-limit 文本 / 注入 rate_limited）：降低并发（先降为 3；再次或初始并发≤3 时逐路串行），
      已发出的并发任务只收结果，不追加新调用；重试始终串行。
    返回 (recs, wall_s, quota_stop, retry_count, attempts, rate_limit_hits, serial_fallback, technical_failure)。
    """
    if not queries:
        return [], 0.0, False, 0, 0, 0, False, False
    runner = runner or run_one
    if max_attempts is None:
        max_attempts = len(queries)
    max_attempts = max(0, int(max_attempts))
    for q in queries:
        q["_round"] = round_no
    t0 = time.perf_counter()
    recs, attempts, retry_count = [], 0, 0
    quota_stop = False
    rate_limit_hits = 0
    serial_fallback = False
    pending = list(queries)
    running = {}
    initial_workers = max(1, min(int(concurrency), len(queries), MAX_CONCURRENCY))
    workers = initial_workers
    with ThreadPoolExecutor(max_workers=workers) as ex:
        while pending or running:
            while pending and not quota_stop and attempts < max_attempts and len(running) < workers:
                q = pending.pop(0)
                fut = ex.submit(runner, q, raw_dir, timeout)
                running[fut] = q
                attempts += 1
            if not running:
                break
            done, _ = wait(list(running.keys()), return_when=FIRST_COMPLETED)
            for fut in done:
                q = running.pop(fut)
                try:
                    rec = fut.result()
                except Exception as exc:
                    rec = {"cid": q["cid"], "query": q["query"], "error": True, "quota_exhausted": False, "exception": str(exc)}
                recs.append(rec)
                if rec.get("quota_exhausted"):
                    quota_stop = True
                    pending.clear()
                elif is_rate_limited(rec):
                    rate_limit_hits += 1
                    if rate_limit_hits >= 2 or initial_workers <= 3:
                        serial_fallback = True
                        workers = 1
                    else:
                        workers = 3
            if quota_stop:
                # 取消尚未开始的 future；已在执行的并发任务只收结果，不再发起任何新调用。
                for fut in list(running):
                    if fut.cancel():
                        running.pop(fut, None)
                for fut, q in list(running.items()):
                    try:
                        recs.append(fut.result())
                    except Exception as exc:
                        recs.append({"cid": q["cid"], "query": q["query"], "error": True, "quota_exhausted": False, "exception": str(exc)})
                    running.pop(fut, None)
                break
    order = {q["cid"]: i for i, q in enumerate(queries)}
    recs.sort(key=lambda r: order.get(r.get("cid"), 999))
    if not quota_stop:
        by_cid = {r.get("cid"): r for r in recs}
        failed = [q for q in queries if by_cid.get(q["cid"], {}).get("error") and not by_cid[q["cid"]].get("quota_exhausted")]
        for q in failed:
            if quota_stop or attempts >= max_attempts:
                break
            rq = dict(q)
            rq["cid"] = q["cid"] + "_retry1"
            rq["retry_of"] = q["cid"]
            rq["_round"] = round_no
            attempts += 1
            try:
                rec = runner(rq, raw_dir, timeout)
            except Exception as exc:
                rec = {"cid": rq["cid"], "query": rq["query"], "error": True, "quota_exhausted": False, "exception": str(exc)}
            rec["retry_of"] = q["cid"]
            rec["attempt"] = 2
            recs.append(rec)
            retry_count += 1
            if rec.get("quota_exhausted"):
                quota_stop = True
                break
            if rec.get("error"):
                # 重试后仍为不可恢复技术失败：立即停止后续重试，由调用方按非零退出/全状态处理。
                break
    retried_ok = {r.get("retry_of") for r in recs if r.get("retry_of") and not r.get("error") and not r.get("quota_exhausted")}
    technical_failure = any(r.get("error") and not r.get("quota_exhausted") and r.get("cid") not in retried_ok for r in recs)
    return recs, round(time.perf_counter() - t0, 3), quota_stop, retry_count, attempts, rate_limit_hits, serial_fallback, technical_failure


def resolve_workdir(workdir_arg):
    """workdir 必须在 official-docs/search-results 内（resolve + relative_to 严格包含，不接受前缀相似目录）。"""
    p = Path(workdir_arg).expanduser()
    if not p.is_absolute():
        p = SEARCH_RESULTS_DIR / p
    resolved = p.resolve()
    try:
        resolved.relative_to(SEARCH_RESULTS_DIR.resolve())
    except ValueError:
        raise ValueError(f"workdir 必须位于 official-docs/search-results 内: {workdir_arg}")
    return resolved


def resolve_report_path(report_arg, workdir):
    """--report 相对路径按 Skill 根目录解析（与 official-docs/search-results/... 示例一致）；绝对路径原样。"""
    if not report_arg:
        return (workdir / "report.json").resolve()
    p = Path(report_arg).expanduser()
    return p.resolve() if p.is_absolute() else (SKILL_ROOT / p).resolve()


def run_deep_fallback(plan, raw_dir, timeout, deep_runner=None, convert_runner=None):
    """深度 V2 最后兜底；深搜与转换必须沿用同方向 purpose，保住 3 个方案项分组。"""
    fb = plan.get("fallback") or {}
    queries = list(fb.get("queries") or [{
        "cid": "deep_fallback", "query": plan.get("policy_query") or plan.get("subject") or plan.get("task_text"),
        "region": plan.get("default_region") or "", "purpose": "政策依据型",
    }])[:3]
    def default_deep(q, raw, tmo):
        cmd = ["python3", "scripts/deep_query.py", q["query"], "--purpose", q.get("purpose") or "政策依据型", "--json-only", "--output", str(raw)]
        if q.get("region"):
            cmd += ["--service-area", q["region"]]
        t0 = time.perf_counter()
        try:
            p = subprocess.run(cmd, cwd=str(SKILL_ROOT), capture_output=True, text=True, timeout=tmo)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            rc = 124
        quota = False
        if raw.exists():
            try:
                quota = bool(json.loads(raw.read_text(encoding="utf-8")).get("quota_exhausted"))
            except Exception:
                quota = False
        return {"rc": rc, "exists": raw.exists(), "bytes": raw.stat().st_size if raw.exists() else 0, "elapsed_s": round(time.perf_counter() - t0, 3), "quota_exhausted": quota}
    def default_convert(q, rec, out):
        cp = subprocess.run(["python3", "scripts/deep_convert.py", rec["raw"], "--purpose", rec.get("purpose") or q.get("purpose") or "政策依据型", "--output", str(out)], cwd=str(SKILL_ROOT), capture_output=True, text=True, timeout=120)
        return {"rc": cp.returncode, "out": str(out), "exists": out.exists()}
    deep_runner = deep_runner or default_deep
    convert_runner = convert_runner or default_convert
    f_recs, conv, quota_stop = [], [], False
    for q in queries:
        cid = safe_name(q.get("cid") or "deep_fallback")
        raw = raw_dir / ("deep_" + cid + ".json")
        try:
            r = deep_runner(q, raw, timeout)
        except Exception as exc:
            r = {"rc": 99, "exists": raw.exists(), "bytes": 0, "error": str(exc), "quota_exhausted": False}
        rec = {"cid": q.get("cid") or "deep_fallback", "query": q["query"], "region": q.get("region") or "",
               "purpose": q.get("purpose") or "政策依据型", "raw": str(raw)}
        rec.update(r or {})
        f_recs.append(rec)
        if rec.get("quota_exhausted"):
            quota_stop = True
            break
    if not quota_stop:
        for q, rec in zip(queries, f_recs):
            if Path(rec.get("raw", "")).exists():
                out = raw_dir / ("conv_" + Path(rec["raw"]).name)
                cr = convert_runner(q, rec, out)
                conv.append({"cid": q.get("cid"), "purpose": rec.get("purpose"), **cr})
                if cr.get("exists"):
                    rec["normalized"] = str(out)
    return {"triggered": True, "reason": "补搜后仍低覆盖：" + ",".join(plan.get("_gaps") or []), "calls": f_recs, "conversion": conv, "quota_stop": quota_stop}

def write_evidence(merged, report, plan, out_dir):
    all_arts = merged.get("articles") or []
    arts, scored = rank_and_select(all_arts, plan)
    ranked = {"task_id": plan.get("task_id"), "max_evidence_for_writing": int(plan.get("max_evidence_for_writing", 15)),
              "all_articles": len(all_arts), "selected_articles": len(arts),
              "selected": arts, "scores": scored}
    (out_dir / "evidence_ranked.json").write_text(json.dumps(ranked, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# 证据清单（可信搜索优先编排·排序后）", "", f"任务：{report.get('task_text','')}", "",
             f"去重后证据 {len(all_arts)} 篇，按相关度与地域覆盖选出 {len(arts)} 篇供写作；调用 {report['totals']['calls']} 次；搜索阶段 {report['totals']['wall_s']} 秒。", ""]
    for i, a in enumerate(arts, 1):
        lines.append(f"## [{i}] {a.get('文章标题') or '无标题'}")
        meta = []
        for k in ["发布或实施机构", "办理地域", "发布日期", "发文字号", "文章类型", "检索通道"]:
            if a.get(k): meta.append(f"{k}：{a[k]}")
        lines += ["；".join(meta), f"源网址：{a.get('源网址') or ''}", ""]
        for p in (a.get("段落") or [])[:2]:
            lines.append(f"- {p.get('标题') or ''}：{(p.get('内容') or '')[:280]}")
        lines.append("")
    (out_dir / "evidence.md").write_text("\n".join(lines), encoding="utf-8")


def write_outline_seed(report, plan, out_dir):
    lines = ["# 大纲初稿（覆盖导向）", "", f"任务：{plan.get('task_text','')}", ""]
    for t in (plan.get("requirements") or {}).get("topics") or []:
        lines.append(f"- 要点：{t.get('name')}（关键词：{', '.join(t.get('any') or [])}）")
    lines += ["", "建议结构：一、政策依据与适用范围；二、现状/数据与问题；三、做法/案例；四、下一步安排；五、需说明的口径与缺口。"]
    (out_dir / "outline_seed.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--workdir", required=True, help="必须在 official-docs/search-results 下的运行目录")
    ap.add_argument("--report", help="报告输出路径（相对路径按 Skill 根解析；可位于外部，例如 /tmp/...）；默认 <workdir>/report.json")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=45, help="可信搜索单条请求超时秒数")
    ap.add_argument("--deep-timeout", type=int, default=600, help="深度 V2 兜底单条超时秒数（默认 600，与 deep_query.py 语义对齐）")
    ap.add_argument("--allow-deep-fallback", action="store_true")
    args = ap.parse_args()
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    try:
        workdir = resolve_workdir(args.workdir)
    except ValueError as exc:
        print(str(exc), file=sys.stderr); sys.exit(2)
    workdir.mkdir(parents=True, exist_ok=True)
    raw_dir = workdir / "raw"; raw_dir.mkdir(parents=True, exist_ok=True)
    started = now_iso(); t_start = time.perf_counter()
    budget = plan.get("budget") or {}
    max_calls = int(budget.get("max_calls", DEFAULT_MAX_CALLS)); max_rounds = int(budget.get("max_rounds", 2))
    max_sup_per_round = int(budget.get("max_supplement_calls_per_round", 4))
    concurrency, requested_concurrency = clamp_concurrency(plan.get("concurrency", args.concurrency))
    initial = [dict(q) for q in plan.get("initial_queries") or []]
    all_recs = []; rounds = []
    if len(initial) > max_calls:
        initial = initial[:max_calls]
    recs, wall, quota_stop, retries, attempts, rate_limit_hits, serial_fallback, technical_failure = run_queries(initial, raw_dir, concurrency, args.timeout, 0, max_attempts=max_calls)
    all_recs += recs
    rounds.append({"round": 0, "kind": "initial", "wall_s": wall, "concurrency": min(concurrency, max(1, len(initial))),
                   "calls": [r["cid"] for r in recs], "reason": "启动查询（拆解后并发）",
                   "attempts": attempts, "retries": retries, "quota_stop": quota_stop, "rate_limit_hits": rate_limit_hits, "serial_fallback": serial_fallback, "technical_failure": technical_failure})
    merged_path = workdir / "merged.json"
    merged, merge_info = merge_files([r["raw"] for r in all_recs if r.get("raw_exists") and not r.get("error")], merged_path)
    assessment = assess((merged or {}).get("articles") or [], (merged or {}).get("policyFiles") or [], plan) if merged else {"gaps": ["no_initial_merge"], "low_confidence": True, "articles": 0}
    rounds[-1]["assessment"] = assessment
    executed = [(q["query"], q.get("region") or "", infer_type(q)) for q in initial]
    round_no = 1
    while (not quota_stop) and (not technical_failure) and assessment.get("low_confidence") and round_no <= max_rounds and len(all_recs) < max_calls:
        remaining = max_calls - len(all_recs)
        sups = make_supplements(assessment.get("gaps") or [], plan, executed, min(max_sup_per_round, remaining))
        if not sups:
            break
        recs, wall, quota_stop, retries, attempts, rate_limit_hits, serial_fallback, technical_failure = run_queries(sups, raw_dir, concurrency, args.timeout, round_no, max_attempts=remaining)
        all_recs += recs
        executed += [(q["query"], q.get("region") or "", infer_type(q)) for q in sups]
        merged, merge_info = merge_files([r["raw"] for r in all_recs if r.get("raw_exists") and not r.get("error")], merged_path)
        assessment = assess((merged or {}).get("articles") or [], (merged or {}).get("policyFiles") or [], plan) if merged else {"gaps": ["merge_failed"], "low_confidence": True, "articles": 0}
        rounds.append({"round": round_no, "kind": "supplement", "wall_s": wall, "concurrency": min(concurrency, max(1, len(sups))),
                       "calls": [r["cid"] for r in recs], "reasons": [r.get("reason") for r in recs],
                       "queries": [{"cid": q["cid"], "query": q["query"], "region": q.get("region") or "", "type": infer_type(q), "reason": q.get("reason")} for q in sups],
                       "attempts": attempts, "retries": retries, "quota_stop": quota_stop, "rate_limit_hits": rate_limit_hits, "serial_fallback": serial_fallback, "technical_failure": technical_failure, "assessment": assessment})
        round_no += 1
    # Deep fallback is the last resort; never called after quota_exhausted.
    deep_fallback = {"triggered": False, "calls": [], "reason": None, "quota_stop": False}
    deep_calls_n = 0
    if quota_stop:
        deep_fallback["skipped_reason"] = "quota_exhausted"
    elif technical_failure:
        deep_fallback["skipped_reason"] = "technical_failure"
    elif args.allow_deep_fallback and assessment.get("low_confidence"):
        plan["_gaps"] = assessment.get("gaps") or []
        deep_fallback = run_deep_fallback(plan, raw_dir, args.deep_timeout)
        deep_calls_n = len(deep_fallback.get("calls") or [])
        if deep_fallback.get("quota_stop"):
            quota_stop = True
        elif any((r.get("rc") not in (0, None)) and not r.get("quota_exhausted") for r in (deep_fallback.get("calls") or [])):
            technical_failure = True
        f_recs = deep_fallback.get("calls") or []
        if not quota_stop:
            files = [r["raw"] for r in all_recs if r.get("raw_exists") and not r.get("error")] + [r["normalized"] for r in f_recs if r.get("normalized")]
            if files:
                merged, merge_info = merge_files(files, merged_path)
                assessment = assess((merged or {}).get("articles") or [], (merged or {}).get("policyFiles") or [], plan) if merged else assessment
            deep_fallback["assessment_after"] = assessment
        rounds.append({"round": round_no, "kind": "deep_fallback", "calls": [r["cid"] for r in f_recs],
                       "purposes": [r.get("purpose") for r in f_recs], "reason": deep_fallback["reason"],
                       "quota_stop": quota_stop, "assessment": assessment})
    finished = now_iso(); wall_total = round(time.perf_counter() - t_start, 3)
    ok_calls = [r for r in all_recs if not r.get("error") and r.get("raw_exists") and r.get("articles")]
    totals = {"calls": len(all_recs) + deep_calls_n, "trusted_calls": len(all_recs), "deep_calls": deep_calls_n,
              "successful_nonempty_calls": len(ok_calls), "calls_with_articles": len(ok_calls),
              "empty_or_error": sum(1 for r in all_recs if r.get("error") or not r.get("articles")),
              "retries": sum(1 for r in all_recs if r.get("retry_of")), "quota_exhausted": quota_stop,
              "rate_limit_hits": sum(1 for r in all_recs if is_rate_limited(r)), "serial_fallback": any(x.get("serial_fallback") for x in rounds),
              "technical_failure": technical_failure,
              "wall_s": wall_total, "raw_bytes": sum(r.get("raw_bytes", 0) for r in all_recs),
              "articles_after_dedup": len((merged or {}).get("articles") or []),
              "policy_files": len((merged or {}).get("policyFiles") or []),
              "supplement_rounds": sum(1 for r in rounds if r["kind"] == "supplement"),
              "deep_fallback_triggered": deep_fallback["triggered"]}
    report = {"task_id": plan.get("task_id"), "task_text": plan.get("task_text"), "arm": "trusted_first_orchestrator",
              "started_at": started, "finished_at": finished, "plan_decomposition": plan.get("decomposition"),
              "budget": budget, "concurrency": concurrency, "concurrency_requested": requested_concurrency,
              "concurrency_cap": MAX_CONCURRENCY, "concurrency_clamped": concurrency != requested_concurrency,
              "calls": all_recs, "rounds": rounds,
              "assessment": assessment, "deep_fallback": deep_fallback, "totals": totals,
              "quota_exhausted": quota_stop, "technical_failure": technical_failure, "stopped_reason": "quota_exhausted" if quota_stop else ("technical_failure" if technical_failure else None),
              "retries": totals["retries"], "rate_limit_hits": totals["rate_limit_hits"], "serial_fallback": totals["serial_fallback"], "merge": merge_info, "merged_path": str(merged_path),
              "evidence_path": str(workdir / "evidence.md")}
    report_path = resolve_report_path(args.report, workdir)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if merged and not quota_stop:
        write_evidence(merged, report, plan, workdir); write_outline_seed(report, plan, workdir)
        ranked = json.loads((workdir / "evidence_ranked.json").read_text(encoding="utf-8"))
        report["ranking"] = {"selected": ranked["scores"], "all_articles": ranked["all_articles"], "selected_articles": ranked["selected_articles"]}
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"task_id": report["task_id"], "calls": totals["calls"], "trusted_calls": totals["trusted_calls"], "deep_calls": totals["deep_calls"],
                      "concurrency": concurrency, "concurrency_requested": requested_concurrency, "concurrency_clamped": report["concurrency_clamped"],
                      "wall_s": totals["wall_s"], "articles": totals["articles_after_dedup"], "gaps": assessment.get("gaps"),
                      "supplement_rounds": totals["supplement_rounds"], "deep_fallback": totals["deep_fallback_triggered"],
                      "retries": totals["retries"], "quota_exhausted": quota_stop, "technical_failure": technical_failure, "stopped_reason": report["stopped_reason"],
                      "report": str(report_path)}, ensure_ascii=False), flush=True)
    return 2 if quota_stop else (3 if technical_failure else 0)


if __name__ == "__main__":
    sys.exit(main())
