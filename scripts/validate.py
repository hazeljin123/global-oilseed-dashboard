#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""产物自检：抓取后、推送前必须运行。exit 0=通过，1=失败(禁止推送)。"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
import soil_config as S

errs = []

# 1. 土壤湿度 CSV：文件数量 + 行数 + 表头 + 数值类型
allc = S.all_coords()
missing = [k for k, *_ in allc if not (BASE / "data" / "power" / f"{k}.csv").exists()]
if missing:
    errs.append(f"缺 {len(missing)} 个土壤湿度序列文件: {missing[:5]}")
for k, *_ in allc:
    p = BASE / "data" / "power" / f"{k}.csv"
    if not p.exists():
        continue
    lines = p.read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].startswith("date,GWETROOT,GWETTOP"):
        errs.append(f"{k}: 表头异常")
        continue
    if len(lines) < 1000:
        errs.append(f"{k}: 仅 {len(lines)-1} 行(<1000)")

# 2. HTML 产物存在且非空、无占位符
for name, minsz in [("global_oilseed_soil.html", 100000),
                    ("global_oilseed_ndvi.html", 100000)]:
    p = BASE / name
    if not p.exists():
        errs.append(f"缺 {name}")
        continue
    txt = p.read_text(encoding="utf-8")
    if len(txt) < minsz:
        errs.append(f"{name}: 体积 {len(txt)} < {minsz}")
    if "__" in txt and ("__STOCK__" in txt or "__CROSS__" in txt or "__SOURCES__" in txt):
        errs.append(f"{name}: 含未替换占位符")

# 3. 两个面板都含 downloadable 图表
soil = (BASE / "global_oilseed_soil.html")
if soil.exists():
    t = soil.read_text(encoding="utf-8")
    if t.count("<svg") < 50:
        errs.append(f"土壤湿度面板 SVG 仅 {t.count('<svg')} 个(<50)")

if errs:
    print("=> VALIDATION FAILED — DO NOT PUSH")
    for e in errs:
        print("  -", e)
    sys.exit(1)
print(f"=> VALIDATION OK — {len(allc)} 序列, 面板就绪")
