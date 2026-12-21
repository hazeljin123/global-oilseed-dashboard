#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
巴西大豆主产区 NDVI 历年季节性图生成器
----------------------------------------
数据源：HDX / WFP - Brazil NDVI at Subnational Level
  (NASA MODIS MOD13C1/MYD13C1 合成, 8-day, 州级)
输入：/tmp/ndvi5y.csv (62MB)
输出：brazil_ndvi/ndvi_seasonality.html

字段：date, adm_level, adm_id, PCODE, n_pixels, vim(NDVI均值), vim_avg(历史均值), viq(相对指数=vim/vim_avg*100)
PCODE 前两位 = IBGE 州码
"""

import csv
import json
import html
from collections import defaultdict
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
OUT = BASE / "ndvi_seasonality.html"
SRC = Path("/tmp/ndvi5y.csv")

# 巴西大豆主产区（IBGE 州码 + 2026/27 CONAB 产量占比）
STATES = {
    "51": {"name": "马托格罗索 MT", "share": 26.0, "color": "#ef5350"},
    "41": {"name": "巴拉那 PR",     "share": 15.0, "color": "#ffb74d"},
    "43": {"name": "南里奥格兰德 RS","share": 13.0, "color": "#4dd0e1"},
    "52": {"name": "戈亚斯 GO",     "share": 11.2, "color": "#26a69a"},
    "50": {"name": "南马托格罗索 MS","share": 8.0,  "color": "#ab47bc"},
    "29": {"name": "巴伊亚 BA",     "share": 5.0,  "color": "#66bb6a"},
    "31": {"name": "米纳斯 MG",     "share": 5.0,  "color": "#42a5f5"},
}

def load():
    """按州+年份+旬 聚合 viq（相对指数）"""
    buckets = defaultdict(list)  # (state_code, year, doy_bin) -> [viq...]
    date_min, date_max = None, None
    with SRC.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            code = r["PCODE"][2:4] if r["PCODE"].startswith("BR") else r["PCODE"][:2]
            if code not in STATES:
                continue
            d = r["date"]
            if not d:
                continue
            try:
                y, m, dd = int(d[:4]), int(d[5:7]), int(d[8:10])
                viq = float(r["viq"])
                vim = float(r["vim"])
            except (ValueError, KeyError):
                continue
            # 旬：1-36 (每月 1/11/21 日 -> 上中下旬)
            dekad = (m - 1) * 3 + (1 if dd <= 10 else 2 if dd <= 20 else 3)
            buckets[(code, y, dekad)].append(viq)
            date_min = min(date_min or d, d)
            date_max = max(date_max or d, d)
    # 每旬取均值
    series = defaultdict(dict)  # state -> year -> {dekad: viq}
    for (code, y, dekad), vals in buckets.items():
        series[code].setdefault(y, {})[dekad] = sum(vals) / len(vals)
    return series, date_min, date_max

def render(series, dmin, dmax):
    years = sorted({y for s in series.values() for y in s})
    latest = years[-1] if years else None
    # 每个州：各年 viq 按月（1-12）聚合
    state_data = {}
    for code, s in STATES.items():
        byyear = {}
        for y, dekads in series.get(code, {}).items():
            bymonth = defaultdict(list)
            for dek, v in dekads.items():
                m = (dek - 1) // 3 + 1
                bymonth[m].append(v)
            byyear[y] = {m: sum(vs)/len(vs) for m, vs in bymonth.items()}
        state_data[code] = byyear

    # ---------- SVG 季节性图 ----------
    def svg_for(code):
        byyear = state_data[code]
        W, H = 520, 260
        pad_l, pad_r, pad_t, pad_b = 42, 12, 16, 30
        vals = [v for yr in byyear.values() for v in yr.values()]
        if not vals:
            return '<div class="empty">无数据</div>'
        ymin, ymax = max(80, min(vals) - 5), min(125, max(vals) + 5)
        def X(m): return pad_l + (m - 1) / 11 * (W - pad_l - pad_r)
        def Y(v): return H - pad_b - (v - ymin) / (ymax - ymin) * (H - pad_t - pad_b)
        parts = []
        # 100 基准线
        if ymin <= 100 <= ymax:
            y100 = Y(100)
            parts.append(f'<line x1="{pad_l}" y1="{y100:.1f}" x2="{W-pad_r}" y2="{y100:.1f}" stroke="#3a4a60" stroke-dasharray="4 3"/>')
        # 网格 + 月份标签
        for m in range(1, 13):
            parts.append(f'<text x="{X(m):.1f}" y="{H-pad_b+16}" fill="#7b8a9e" font-size="9" text-anchor="middle">{m}</text>')
        for gv in [ymin, (ymin+ymax)/2, ymax]:
            gy = Y(gv)
            parts.append(f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{W-pad_r}" y2="{gy:.1f}" stroke="#1e2a3a"/>')
            parts.append(f'<text x="{pad_l-5}" y="{gy+3:.1f}" fill="#7b8a9e" font-size="9" text-anchor="end">{gv:.0f}</text>')
        # 各年曲线
        palette = ["#546e7a", "#78909c", "#90a4ae", "#4dd0e1", "#ffb74d", "#ef5350", "#26a69a"]
        for i, y in enumerate(years):
            pts = [(m, byyear[y][m]) for m in sorted(byyear[y])]
            if len(pts) < 2:
                continue
            poly = " ".join(f"{X(m):.1f},{Y(v):.1f}" for m, v in pts)
            color = palette[i % len(palette)]
            width = 2.6 if y == latest else 1.4
            op = 1.0 if y == latest else 0.55
            parts.append(f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="{width}" opacity="{op}"/>')
        return f'<svg viewBox="0 0 {W} {H}" class="chart">' + "".join(parts) + "</svg>"

    # 图例
    palette = ["#546e7a", "#78909c", "#90a4ae", "#4dd0e1", "#ffb74d", "#ef5350", "#26a69a"]
    legend = "".join(f'<span class="lg"><i style="background:{palette[i%len(palette)]}"></i>{y}</span>' for i, y in enumerate(years))

    # 州卡片（产量占比 + 图）
    cards = ""
    for code, s in STATES.items():
        byyear = state_data[code]
        latest_yr = max(byyear) if byyear else None
        latest_vals = byyear.get(latest_yr, {})
        avg = sum(latest_vals.values()) / len(latest_vals) if latest_vals else None
        avg_txt = f"{avg:.1f}" if avg is not None else "—"
        cards += f'''<div class="card">
<div class="chead"><span class="dot" style="background:{s['color']}"></span><b>{s['name']}</b><span class="share">产量占比 {s['share']}%</span></div>
<div class="csub">{latest_yr} 年均 viq {avg_txt}　·　100=常年</div>
{svg_for(code)}
</div>'''

    # 占比表
    rows = ""
    for code, s in sorted(STATES.items(), key=lambda kv: -kv[1]["share"]):
        rows += f'<tr><td>{s["name"]}</td><td>{s["share"]}%</td></tr>'

    doc = f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>巴西大豆主产区 NDVI 季节性</title>
<style>
:root{{--bg:#0d1420;--panel:#141d2b;--line:#243244;--txt:#e8eef7;--sub:#7b8a9e}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--txt);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;font-size:14px}}
.wrap{{max-width:1140px;margin:0 auto;padding:28px 20px 50px}}
h1{{font-size:22px;margin:0 0 6px}}h2{{font-size:16px;color:#4dd0e1;margin:28px 0 12px}}
.sub{{color:var(--sub);font-size:12px}}
.grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:16px;margin-top:18px}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}}
.chead{{display:flex;align-items:center;gap:8px}}.dot{{width:9px;height:9px;border-radius:50%}}
.share{{margin-left:auto;color:#ffb74d;font-size:12px}}
.csub{{color:var(--sub);font-size:11px;margin:6px 0}}
.chart{{width:100%;height:auto;display:block}}
.lg{{display:inline-flex;align-items:center;gap:4px;margin-right:12px;font-size:11px;color:var(--sub)}}
.lg i{{width:14px;height:3px;display:inline-block;border-radius:2px}}
.panel{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px;margin-top:16px}}
table{{width:100%;border-collapse:collapse;font-size:13px}}td{{padding:7px;border-bottom:1px solid var(--line)}}td:last-child{{text-align:right;color:#4dd0e1;font-weight:600}}
.empty{{color:var(--sub);padding:20px;text-align:center}}
@media(max-width:760px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">
<h1>巴西大豆主产区 NDVI 历年季节性</h1>
<div class="sub">数据 {dmin} → {dmax} · NASA MODIS（WFP/HDX，州级 8 日合成）· viq=相对常年指数（100=历史均值）· 横轴为月份</div>
<div class="panel"><span class="sub">年份：</span>{legend}</div>
<div class="grid">{cards}</div>
<h2>各州大豆产量占比（2026/27 CONAB 及结构占比）</h2>
<div class="panel"><table>{rows}</table></div>
</div></body></html>'''
    return doc

def main():
    series, dmin, dmax = load()
    print(f"loaded {len(series)} states, {dmin}..{dmax}")
    OUT.write_text(render(series, dmin, dmax), encoding="utf-8")
    (DATA / "ndvi_series.json").write_text(json.dumps(series, ensure_ascii=False), encoding="utf-8")
    print("wrote", OUT)

if __name__ == "__main__":
    main()
