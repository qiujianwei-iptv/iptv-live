#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
秋风影视 · 云端本地包生成器（GitHub Actions 版）

基线优先级：qf_base.json → qf_base.b64 → own_sites.json（仓库自有线路库）
+ 潇洒   https://9877.kstore.space/sun.json        （AES Hex 密文，用 jm.lli.vin 还原）
+ 王二小 http://tvbox.xn--4kq62z5rby2qupq9ub.top     （必须带 okhttp UA，响应头是图片）
→ 改名、分 jar、精确屏蔽、排序 → 写 tvbox_local.json

tvbox_local.json 正是秋风影视「🔄 线路包更新」硬编码去拉的地址
（raw.githubusercontent.com/qiujianwei-iptv/iptv-live/main/tvbox_local.json），
所以云端一提交，电视上点线路包更新（或下次启动）就能拿到最新站点表。

jar 模式（环境变量 QF_JAR_MODE，默认 local）：
  local  —— 站点 jar 写 clan://localhost/tvbox/xxx.jar，电视 /storage/emulated/0/tvbox/ 里
            要有 qf.jar、xiaosa.jar、wangerxiao.jar 三个文件（与已验证的本地包一致）
  remote —— 站点 jar 写上游原始地址;md5;，由 APP 自己下载缓存，免拷 jar，能自动跟随上游换包
"""

import base64
import gzip
import json
import os
import re
import sys
import urllib.request

UA_OKHTTP = "okhttp/3.12.13"
TIMEOUT = 45
BASE_B64 = "qf_base.b64"
BASE_JSON = "qf_base.json"
OUT_FILE = "tvbox_local.json"
JAR_WATCH = "jar_watch.json"

XIAOSA_URL = "https://9877.kstore.space/sun.json"
XIAOSA_DECRYPT = "https://jm.lli.vin/?action=decrypt"
WANGER_URL = "http://tvbox.xn--4kq62z5rby2qupq9ub.top"

JAR_MODE = (os.environ.get("QF_JAR_MODE") or "local").strip().lower()

JAR_QF = "clan://localhost/tvbox/qf.jar"
JAR_XIAOSA_LOCAL = "clan://localhost/tvbox/xiaosa.jar"
JAR_WANGER_LOCAL = "clan://localhost/tvbox/wangerxiao.jar"

FIXED_NAMES = ("秋风线路", "配置 • 中心", "本地 • 视频")

# 上游新增站里要丢掉的自有/框架 key（只比对 '|' 前那段）
FRAMEWORK_KEYS = {
    "豆瓣", "Douban", "Doubanaaaa", "Wexconfig", "配置中心",
    "本地", "MyPan", "push_agent", "推送",
}

BLOCK_RE = re.compile(r"观影|观映|盘库|蜗牛")

# 非影视类站点（哪类想恢复就删掉对应正则）
CATEGORY_BLOCK = [
    re.compile(r"听书|有声书|评书|相声|小品"),
    re.compile(r"儿歌|儿童"),
    re.compile(r"体育|NBA|足球|篮球|赛事"),
    re.compile(r"音乐|歌曲|KTV|演唱会"),
    re.compile(r"戏曲|京剧|越剧|豫剧|黄梅|评剧"),
]

FRAMEWORK_BLOCK = [
    re.compile(r"手机\s*•?\s*推送"),
    re.compile(r"csp_Push$"),
    re.compile(r"豆瓣|Douban"),
    re.compile(r"Doubanaaaa"),
]

PY_EXT_RE = re.compile(r"\.py(\?|$)")
PY_API_RE = re.compile(r"^(py://|csp_LocalPython)")


def http_get(url, ua=UA_OKHTTP):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read()


OWN_SITES = "own_sites.json"


def base_from_own_sites():
    """仓库里的自有线路库（唯一真相，106 站）当基线：站点全部用 qf.jar（聚合 jar）"""
    o = json.load(open(OWN_SITES, encoding="utf-8"))
    xs = o.get("xs") or {}
    sites = []
    for s in xs.get("sites") or []:
        n = {k: v for k, v in s.items() if k not in ("jar", "jarnote", "_origin", "_since")}
        n.setdefault("type", 3)
        n["jar"] = JAR_QF
        sites.append(n)
    cfg = {k: v for k, v in xs.items() if k != "sites"}
    cfg["sites"] = sites
    cfg["spider"] = JAR_QF
    return cfg


def load_base():
    if os.path.exists(BASE_JSON):
        return json.load(open(BASE_JSON, encoding="utf-8"))
    if os.path.exists(BASE_B64):
        raw = open(BASE_B64, encoding="utf-8").read().strip()
        return json.loads(gzip.decompress(base64.b64decode(raw)).decode("utf-8"))
    if os.path.exists(OWN_SITES):
        cfg = base_from_own_sites()
        print(f"基线改用仓库自有线路库 {OWN_SITES}：{len(cfg['sites'])} 站")
        return cfg
    raise SystemExit(f"❌ 找不到基线：{BASE_JSON} / {BASE_B64} / {OWN_SITES} 都没有")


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
    head = re.split(r"•", name or "", maxsplit=1)[0].strip() or (name or "").strip()
    return "清爽·" + head


def rename_wanger(name):
    clean = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", name or "")
    return "放牛·" + (clean or (name or "").strip())


def jar_spec(cfg, local_path):
    """remote 模式用上游 spider 里的 jar 规格；local 模式用本地文件路径"""
    spec = str((cfg or {}).get("spider") or "").strip()
    if JAR_MODE == "remote" and (";md5;" in spec and spec.lower().startswith("http")):
        return spec
    return local_path


def merge_upstream(sites, seen, rename, jar, tag, log):
    out, blocked = [], []
    for s in sites:
        if int(s.get("type") or 0) != 3:
            continue
        key = str(s.get("key") or "")
        head = key.split("|")[0].strip()
        if head in FRAMEWORK_KEYS or norm_key(key) in {k.lower() for k in FRAMEWORK_KEYS}:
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
        o.pop("jar", None)
        o["name"] = rename(str(s.get("name") or ""))
        o["jar"] = jar
        out.append(o)
    log.append(f"{tag} 新增 {len(out)} 站（屏蔽 {len(blocked)}）")
    return out


def main():
    log = []
    base = load_base()
    base_sites = base.get("sites") or []
    log.append(f"基线 {len(base_sites)} 站，jar 模式={JAR_MODE}")

    seen = {norm_key(s.get("key")) for s in base_sites}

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

    new_x = merge_upstream(
        (xiaosa or {}).get("sites") or [], seen, rename_xiaosa,
        jar_spec(xiaosa, JAR_XIAOSA_LOCAL), "清爽·", log,
    ) if xiaosa else []
    new_w = merge_upstream(
        (wanger or {}).get("sites") or [], seen, rename_wanger,
        jar_spec(wanger, JAR_WANGER_LOCAL), "放牛·", log,
    ) if wanger else []

    # 上游 jar 有无变动（换包时提醒重拷本地 jar）
    watch = {}
    for name, cfg in (("xiaosa", xiaosa), ("wangerxiao", wanger)):
        spec = str((cfg or {}).get("spider") or "")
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

    fixed, update, rest, blocked_base = [], None, [], []
    for s in base_sites:
        name = str(s.get("name") or "")
        if "线路包更新" in name:
            s = dict(s)
            s["name"] = "🔄 线路包更新（勿点）"
            update = s
            continue
        if name in FIXED_NAMES:
            fixed.append(s)
            continue
        why = blocked_reason(s)
        if why:
            blocked_base.append(f"基线 {name}（{why}）")
            continue
        rest.append(s)
    if blocked_base:
        log.append(f"基线屏蔽 {len(blocked_base)} 站")

    allsites = rest + new_x + new_w
    four_k = [s for s in allsites if "4K" in str(s.get("name") or "")]
    others = [s for s in allsites if "4K" not in str(s.get("name") or "")]

    ordered = list(fixed)
    if update:
        ordered.append(update)
    ordered += four_k + others

    keys = [str(s.get("key")) for s in ordered]
    if len(keys) != len(set(keys)):
        raise SystemExit("❌ 存在重复 key，拒绝提交")

    out = {k: v for k, v in base.items() if k != "sites"}
    out["spider"] = JAR_QF
    out["sites"] = ordered

    with open(OUT_FILE, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    log.append(f"产出 {OUT_FILE}：{len(ordered)} 站（4K {len(four_k)} 个）")
    print("\n".join(log))

    if len(ordered) < 150:
        raise SystemExit(f"❌ 站点数 {len(ordered)} 少于 150，疑似上游异常，拒绝提交")


if __name__ == "__main__":
    sys.exit(main())
