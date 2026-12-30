#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云端产物校验：与电脑端同一套规则，不合格就整个 job 失败，不提交。"""
import json
import re

d = json.load(open("tvbox_local.json", encoding="utf-8"))
s = d["sites"]
names = [x["name"] for x in s]
keys = [x["key"] for x in s]
print("站点数", len(s), "spider", d["spider"])

assert len(s) >= 60, "站点数异常（<60）"
assert len(keys) == len(set(keys)), "重复 key"
assert d["spider"] == "clan://localhost/tvbox/qf.jar", "spider 异常"
assert all(x.get("jar") for x in s), "有站点缺 jar"

# 框架站：4 个 + 线路包更新在第 5 位
head = ["秋风线路", "配置 • 中心", "我的 • 网盘", "本地 • 视频"]
assert names[:4] == head, "前 4 站不符: %s" % names[:4]
assert "线路包更新" in names[4], "第 5 站应为线路包更新: %s" % names[4]
assert "MyPan" in keys, "缺 我的 • 网盘"
assert "Wexconfig" not in keys, "网盘 • 配置（Wexconfig）应已下线"
assert "网盘 • 配置" not in names, "仍存在「网盘 • 配置」重复项"

# 4K 紧接线路包更新、连续成块
k4 = [i for i, n in enumerate(names) if re.search("4k", n, re.I)]
assert k4, "没有任何 4K 站"
assert k4[0] == 5, "4K 未紧接线路包更新，首条在 index %d" % k4[0]
assert k4 == list(range(k4[0], k4[-1] + 1)), "4K 未连续成块"

# jar 只允许 qf.jar / xiaosa.jar，不得出现王二小那套
allowed = {"clan://localhost/tvbox/qf.jar", "clan://localhost/tvbox/xiaosa.jar"}
bad_jar = ["%s=%s" % (x["name"], x["jar"]) for x in s if x["jar"] not in allowed]
assert not bad_jar, "非法 jar: %s" % bad_jar[:3]
assert not any("wangerxiao" in x["jar"] for x in s), "仍有站点挂 wangerxiao.jar（王二小没停干净）"
kept = [x["name"] for x in s if not x["jar"].endswith("qf.jar")]
assert len(kept) <= 12, "保留原 jar 过多(%d): %s" % (len(kept), kept[:5])
qf = len(s) - len(kept)

# 同名线路去重（忽略 4K 后缀与「秋风·」前缀）
norm = [re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", re.sub(r"(?i)4k", "", re.sub(r"^(清爽|放牛|秋风)·", "", n))) for n in names]
dup = {x for x in norm if norm.count(x) > 1 and x}
assert not dup, "同名线路未去重: %s" % sorted(dup)[:5]

# 非影视站不得出现
banned = ("听书", "有声书", "评书", "相声", "小品", "儿歌", "儿童",
          "体育", "NBA", "足球", "篮球", "赛事", "音乐", "歌曲", "KTV", "演唱会",
          "戏曲", "京剧", "越剧", "豫剧", "黄梅", "评剧",
          "舞曲", "跳舞", "荐片", "急救", "少儿", "呦呦", "蜻蜓", "养生", "高中",
          "课堂", "教育", "看球",
          "观影", "观映", "盘库", "蜗牛")
hit = [n for n in names if any(b in n for b in banned)]
assert not hit, "非影视站没屏干净: %s" % hit[:5]
assert not any("秒播" in n for n in names), "王二小秒播站没停干净"

print("校验通过: %d 站，4K %d 个（第 6-%d 位），%d 站挂 qf.jar，%d 站保留原 jar，无重名"
      % (len(s), len(k4), 5 + len(k4), qf, len(kept)))
