#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
秋风影视 · 云端本地包生成器（纯上游版 · 143 站口径）

每天直接抓
  潇洒   https://9877.kstore.space/sun.json        （AES Hex 密文，用 jm.lli.vin 还原）
  王二小 http://tvbox.xn--4kq62z5rby2qupq9ub.top     （必须带 okhttp UA，响应头是图片）
保留 6 个自己的框架站（秋风线路 / 配置 • 中心 / 我的 • 网盘 / 网盘 • 配置 / 本地 • 视频 / 🔄 线路包更新），
再改名、统一 spider 到 qf.jar、同名去重、精确屏蔽、排序 → 写 tvbox_local.json

排序铁律（脚本内置自检，不满足直接拒绝提交）：
  框架站 5 站 → 🔄 线路包更新 → 全部带 4K 字样站点连续块 → 其余站点

spider 统一：能进 qf.jar 的站点一律挂 clan://localhost/tvbox/qf.jar，
这样「网盘 • 配置 / 我的 • 网盘」这一处配置的网盘 token 对所有网盘/分享/盘搜站生效。
qf.jar 里确实没有对应类的 11 站保留上游原 jar。
"""

import json
import os
import re
import sys
import urllib.request

UA_OKHTTP = "okhttp/3.12.13"
TIMEOUT = 45
OUT_FILE = "tvbox_local.json"
JAR_WATCH = "jar_watch.json"

XIAOSA_URL = "https://9877.kstore.space/sun.json"
XIAOSA_DECRYPT = "https://jm.lli.vin/?action=decrypt"
WANGER_URL = "http://tvbox.xn--4kq62z5rby2qupq9ub.top"

JAR_MODE = (os.environ.get("QF_JAR_MODE") or "local").strip().lower()

JAR_QF = "clan://localhost/tvbox/qf.jar"
JAR_XIAOSA_LOCAL = "clan://localhost/tvbox/xiaosa.jar"
JAR_WANGER_LOCAL = "clan://localhost/tvbox/wangerxiao.jar"

FIXED_SITES = [
    {"key": "豆瓣", "name": "秋风线路", "type": 3, "api": "csp_Douban", "searchable": 0},
    {"key": "配置中心", "name": "配置 • 中心", "type": 3, "api": "csp_Config",
     "searchable": 0, "changeable": 0, "indexs": 0, "style": {"type": "rect", "ratio": 1.618}},
    {"key": "MyPan", "name": "我的 • 网盘", "type": 3, "api": "csp_MyPanGuard",
     "searchable": 0, "changeable": 0, "indexs": 0, "style": {"type": "list"}},
    {"key": "Wexconfig", "name": "网盘 • 配置", "type": 3, "api": "csp_PanConfigGuard",
     "searchable": 0, "changeable": 0, "indexs": 0, "style": {"type": "list"}},
    {"key": "本地", "name": "本地 • 视频", "type": 3, "api": "csp_LocalFile"},
    {"key": "QfUpdate", "name": "🔄 线路包更新", "type": 3, "api": "csp_QfUpdate",
     "searchable": 0, "changeable": 0, "indexs": 0, "style": {"type": "list"}, "_self": True},
]
FIXED_KEYS = {s["key"] for s in FIXED_SITES}
FIXED_HEAD = 5

XIAOSA_ONLY_APIS = {
    "csp_Qiwei", "csp_Pomo", "csp_AppTe", "csp_KanJuMe",
    "csp_ACFun", "csp_AnimeVivy", "csp_AnimeGHG",
}
WANGER_ONLY_APIS = {
    "csp_WexAiGuLuGuard", "csp_WexAiPingGuoGuard",
    "csp_WexAiJuZhiGuard", "csp_AnimeVivyTVGuard",
}

CONTAINER_SRC = "own_sites.json"
CONTAINER_KEEP = ("wallpaper", "logo", "danmaku", "lives", "parses", "rules",
                  "hosts", "doh", "flags", "ads")

FRAMEWORK_KEYS = {
    "豆瓣", "Douban", "Doubanaaaa", "Wexconfig", "配置中心",
    "本地", "MyPan", "push_agent", "推送", "QfUpdate",
}

BLOCK_RE = re.compile(r"观影|观映|盘库|蜗牛")

CATEGORY_BLOCK = [
    re.compile(r"听书|有声书|评书|相声|小品"),
    re.compile(r"儿歌|儿童"),
    re.compile(r"体育|NBA|足球|篮球|赛事"),
    re.compile(r"音乐|歌曲|KTV|演唱会"),
    re.compile(r"戏曲|京剧|越剧|豫剧|黄梅|评剧"),
    re.compile(r"舞曲|跳舞|荐片|急救|少儿|呦呦|蜻蜓|养生|高中"),
]

FRAMEWORK_BLOCK = [
    re.compile(r"手机\s*•?\s*推送"),
    re.compile(r"csp_Push$"),
    re.compile(r"豆瓣|Douban"),
    re.compile(r"Doubanaaaa"),
]

PY_EXT_RE = re.compile(r"\.py(\?|$)")
PY_API_RE = re.compile(r"^(py://|csp_LocalPython)")

FOURK_RE = re.compile(r"4k", re.I)


def http_get(url, ua=UA_OKHTTP):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read()


def config_container():
    cfg = {}
    if os.path.exists(CONTAINER_SRC):
        try:
            o = json.load(open(CONTAINER_SRC, encoding="utf-8"))
            xs = o.get("xs") or {}
            for k in CONTAINER_KEEP:
                if k in xs:
                    cfg[k] = xs[k]
        except Exception as e:  # noqa: BLE001
            print(f"⚠️ {CONTAINER_SRC} 读取失败，用最小骨架：{e}")
    return cfg


def fetch_xiaosa():
    body = json.dumps({"input": XIAOSA_URL}).encode("utf-8")
    req = urllib.request.Request(
        XIAOSA_DECRYPT, data=body,
        headers={"User-Agent": "okhttp/3.14.9", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw = r.read().decode("utf-8", "ignore")
    o = json.loads(raw)
    text = o.get("decrypted") or o.get("result") or o.get("data")
    if isinstance(text, dict):
        return text
    if not text:
        raise RuntimeError("潇洒解密接口返回空：" + raw[:200])
    return json.loads(text)


def fetch_wanger():
    return json.loads(http_get(WANGER_URL).decode("utf-8-sig", "ignore"))


def norm_key(key):
    return (key or "").strip().lower()


def blocked_reason(site):
    name = str(site.get("name") or "")
    key = str(site.get("key") or "")
    api = str(site.get("api") or "")
    for rx in FRAMEWORK_BLOCK + CATEGORY_BLOCK:
        if rx.search(name) or rx.search(key) or rx.search(api):
            return rx.pattern
    if BLOCK_RE.search(name) or BLOCK_RE.search(key):
        return "不可用关键词"
    if PY_EXT_RE.search(api) or PY_API_RE.search(api):
        return "py站(网络py壳不支持)"
    return None


def rename_xiaosa(name):
    raw = name or ""
    head = re.split(r"•", raw, maxsplit=1)[0].strip() or raw.strip()
    if FOURK_RE.search(raw) and not FOURK_RE.search(head):
        head += "4K"
    return "清爽·" + head


def rename_wanger(name):
    clean = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", name or "")
    return "放牛·" + (clean or (name or "").strip())


def jar_spec(cfg, local_path):
    spec = str((cfg or {}).get("spider") or "").strip()
    if JAR_MODE == "remote" and (";md5;" in spec and spec.lower().startswith("http")):
        return spec
    return local_path


def pick_jar(api, upstream_jar):
    a = str(api or "")
    if a in XIAOSA_ONLY_APIS or a in WANGER_ONLY_APIS:
        return upstream_jar, False
    if JAR_MODE == "remote" and upstream_jar.lower().startswith("http"):
        return upstream_jar, False
    return JAR_QF, True


def merge_upstream(sites, seen, rename, jar, tag, log):
    out, blocked = [], []
    for s in sites:
        if int(s.get("type") or 0) != 3:
            continue
        key = str(s.get("key") or "")
        head = key.split("|")[0].strip()
        if head in FRAMEWORK_KEYS or norm_key(key) in {k.lower() for k in FRAMEWORK_KEYS}:
            continue
        if key in FIXED_KEYS:
            continue
        why = blocked_reason(s)
        if why:
            blocked.append(f"{tag}{s.get('name')}（{why}）")
            continue
        nk = norm_key(key)
        if nk in seen:
            continue
        seen.add(nk)
        o = dict(s)
        o.pop("jarnote", None)
        o.pop("_origin", None)
        o.pop("_since", None)
        o.pop("jar", None)
        o["name"] = rename(str(s.get("name") or ""))
        o["jar"] = pick_jar(o.get("api"), jar)[0]
        out.append(o)
    log.append(f"{tag} 新增 {len(out)} 站（屏蔽 {len(blocked)}）")
    return out


def line_name(name):
    t = re.sub(r"^(清爽|放牛)·", "", name or "")
    t = FOURK_RE.sub("", t)
    return re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", t)


def dedupe_same_line(sites, log):
    pick, dropped = {}, []
    for s in sites:
        ln = line_name(str(s.get("name") or "")) or str(s.get("name") or "")
        if ln not in pick:
            pick[ln] = s
            continue
        kept = pick[ln]
        if FOURK_RE.search(str(s.get("name") or "")) and not FOURK_RE.search(str(kept.get("name") or "")):
            dropped.append(f"{kept.get('name')}→{s.get('name')}")
            pick[ln] = s
        else:
            dropped.append(f"{s.get('name')}(与{kept.get('name')}重复)")
    if dropped:
        log.append(f"同名线路去重 {len(dropped)} 条：" + "；".join(dropped))
    else:
        log.append("同名线路去重：本次无重复")
    return list(pick.values())


def check_order(ordered, total4k):
    names = [str(s.get("name") or "") for s in ordered]
    keys = [str(s.get("key") or "") for s in ordered]
    if keys[:FIXED_HEAD] != [s["key"] for s in FIXED_SITES[:FIXED_HEAD]]:
        return f"前 {FIXED_HEAD} 站不是框架站：{keys[:FIXED_HEAD]}"
    upd_key = FIXED_SITES[FIXED_HEAD]["key"]
    if keys[FIXED_HEAD] != upd_key:
        return f"第 {FIXED_HEAD + 1} 站应为线路包更新，实际 {keys[FIXED_HEAD]}"
    start = FIXED_HEAD + 1
    if start >= len(names):
        return "线路包更新之后没有站点"
    if not FOURK_RE.search(names[start]):
        return f"线路包更新之后第一站不是 4K：{names[start]}"
    n = 0
    while start + n < len(names) and FOURK_RE.search(names[start + n]):
        n += 1
    if n != total4k:
        return f"4K 连续块 {n} 站 ≠ 4K 总数 {total4k}（说明有 4K 站散落在后面）"
    return None


def main():
    log = []
    cfg = config_container()

    seen = {norm_key(k) for k in FIXED_KEYS}

    xiaosa = wanger = None
    try:
        xiaosa = fetch_xiaosa()
        log.append(f"潇洒 OK：{len(xiaosa.get('sites') or [])} 站")
    except Exception as e:  # noqa: BLE001
        log.append(f"⚠️ 潇洒抓取失败，本次跳过：{e}")
    try:
        wanger = fetch_wanger()
        log.append(f"王二小 OK：{len(wanger.get('sites') or [])} 站")
    except Exception as e:  # noqa: BLE001
        log.append(f"⚠️ 王二小抓取失败，本次跳过：{e}")

    if not xiaosa and not wanger:
        raise SystemExit("❌ 潇洒和王二小都没抓到，本次不做提交（保留上一版）")

    new_x = merge_upstream(
        (xiaosa or {}).get("sites") or [], seen, rename_xiaosa,
        jar_spec(xiaosa, JAR_XIAOSA_LOCAL), "清爽·", log,
    ) if xiaosa else []
    new_w = merge_upstream(
        (wanger or {}).get("sites") or [], seen, rename_wanger,
        jar_spec(wanger, JAR_WANGER_LOCAL), "放牛·", log,
    ) if wanger else []

    watch = {}
    for name, c in (("xiaosa", xiaosa), ("wangerxiao", wanger)):
        spec = str((c or {}).get("spider") or "")
        if ";md5;" in spec:
            watch[name] = spec.split(";md5;")[-1].strip()
    old = {}
    if os.path.exists(JAR_WATCH):
        try:
            old = json.load(open(JAR_WATCH, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            old = {}
    changed = [k for k, v in watch.items() if old.get(k) and old.get(k) != v]
    if changed:
        log.append("⚠️ 上游 jar 已更换：" + "、".join(changed) + "（local 模式需重拷对应 jar）")
    if watch:
        json.dump(watch, open(JAR_WATCH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    fixed = [dict(s, jar=JAR_QF) for s in FIXED_SITES]
    allsites = dedupe_same_line(new_x + new_w, log)
    four_k = [s for s in allsites if FOURK_RE.search(str(s.get("name") or ""))]
    others = [s for s in allsites if not FOURK_RE.search(str(s.get("name") or ""))]

    head = fixed[:FIXED_HEAD]
    upd = fixed[FIXED_HEAD]
    ordered = head + [upd] + four_k + others

    bad = check_order(ordered, len(four_k))
    if bad:
        raise SystemExit(f"❌ 排序自检失败：{bad}")
    log.append(f"排序：框架站 {FIXED_HEAD} → 线路包更新(第{FIXED_HEAD + 1}位) "
               f"→ 4K 连续块 {len(four_k)} 站（第{FIXED_HEAD + 2}-{FIXED_HEAD + 1 + len(four_k)}位）"
               f"→ 其余 {len(others)} 站；校验 PASS")
    kept_now = [f"{s.get('name')}（{s.get('api')}）" for s in ordered if str(s.get("jar")) != JAR_QF]
    qf_now = sum(1 for s in ordered if str(s.get("jar")) == JAR_QF)
    log.append(f"spider 统一：{qf_now} 站挂 qf.jar（含 {FIXED_HEAD + 1} 个框架站，"
               f"网盘 token 只在「网盘 • 配置 / 我的 • 网盘」配一次）；"
               f"{len(kept_now)} 站保留原 jar：{'、'.join(kept_now) or '无'}")

    keys = [str(s.get("key")) for s in ordered]
    if len(keys) != len(set(keys)):
        raise SystemExit("❌ 存在重复 key，拒绝提交")

    nq = sum(1 for s in ordered if str(s.get("name") or "").startswith("清爽·"))
    nf = sum(1 for s in ordered if str(s.get("name") or "").startswith("放牛·"))

    out = dict(cfg)
    out["spider"] = JAR_QF
    out["sites"] = ordered

    with open(OUT_FILE, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    log.append(f"产出 {OUT_FILE}：{len(ordered)} 站"
               f"（清爽 {nq} / 放牛 {nf} / 4K {len(four_k)}）")
    print("\n".join(log))

    if len(ordered) < 130:
        raise SystemExit(f"❌ 站点数 {len(ordered)} 少于 130，疑似上游异常，拒绝提交")


if __name__ == "__main__":
    sys.exit(main())
