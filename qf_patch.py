#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云端运行时补丁：把 merge_qf_local.py 改成「潇洒单上游 + 秋风口径」。
每次 Actions 运行都重新打一遍，保证仓库里的源文件不被改坏，也避免手改同步问题。
"""
import io

P = "merge_qf_local.py"
s = io.open(P, encoding="utf-8").read()

# 1) 删掉 FIXED_SITES 里的 Wexconfig 条目（字典跨两行，成对删）——「网盘 • 配置」与配置中心重复，已永久下线
lines = s.split("\n")
out, skip = [], 0
for l in lines:
    if skip:
        skip -= 1
        continue
    if '"key": "Wexconfig"' in l:
        skip = 1
        continue
    out.append(l)
s = "\n".join(out)
assert '"key": "Wexconfig"' not in s, "Wexconfig 条目未删干净"

# 2) py 站放行：秋风壳支持本地/网络 py，不再整体剔除 py 线路
old_py = (
    '    if PY_EXT_RE.search(api) or PY_API_RE.search(api):\n'
    '        return "py站(网络py壳不支持)"'
)
new_py = '    # py 站不再整体屏蔽（秋风壳支持本地/网络 py，坏站靠名字进屏蔽清单）'
assert s.count(old_py) == 1, "py 屏蔽锚点未唯一命中"
s = s.replace(old_py, new_py)

# 3) 非影视屏蔽补一条：课堂 / 教育 / 看球（与电脑端 _base\屏蔽清单.txt 同步）
old_cat = 're.compile(r"舞曲|跳舞|荐片|急救|少儿|呦呦|蜻蜓|养生|高中"),'
new_cat = old_cat + '\n    re.compile(r"课堂|教育|看球"),'
assert s.count(old_cat) == 1, "屏蔽分类锚点未唯一命中"
s = s.replace(old_cat, new_cat)

# 4) 停王二小、降门槛、框架站数 5 → 4
pairs = [
    ("wanger = fetch_wanger()", "wanger = None  # 王二小上游已停用（潇洒单上游）"),
    ("if len(ordered) < 130:", "if len(ordered) < 60:"),
    ("FIXED_HEAD = 5", "FIXED_HEAD = 4"),
]
for old, new in pairs:
    assert s.count(old) == 1, "锚点未唯一命中: " + old
    s = s.replace(old, new)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("补丁完成：王二小停用；Wexconfig 已删；py 放行；补 课堂|教育|看球；门槛 130→60；FIXED_HEAD 5→4")
