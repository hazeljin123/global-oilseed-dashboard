#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全球油料作物 NDVI 双层面板（USDA/NASA GLAM 作物掩膜口径）
第一层：按品种分组 → 各国国家级总体 NDVI（国家级边界 + 作物掩膜面积加权）
第二层：按国家分组 → 主产地区 NDVI（州/省级边界 + 同一掩膜）
物候阶段色带置于图顶部（★=关键期，棕榈除外）；年份图例置于每张图下方。配置统一读 crops_config.py。
输出：brazil_ndvi/global_oilseed_ndvi.html
"""
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
import crops_config as C
import phenology as P

GLAM = BASE / "data" / "glam_crops"
REG = BASE / "data" / "glam_regions"
OUT = BASE / "global_oilseed_ndvi.html"

# 白底配色：年份高对比且浅底可辨（黄色改深，避免白底看不清）
PALETTE = {
    2019: "#7b3fa0", 2020: "#d32f2f", 2021: "#e67e00", 2022: "#b8860b",
    2023: "#1b8a4b", 2024: "#00838f", 2025: "#2952cc", 2026: "#c2185b",
}
MONTH_NAMES = ["1月","2月","3月","4月","5月","6月","7月","8月","9月","10月","11月","12月"]


def load_rows(path, sm, nm=None):
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("ORDINAL DATE,")), None)
    if start is None:
        return []
    out = []
    for l in lines[start+1:]:
        parts = l.split(",")
        if len(parts) < 10 or not parts[0][:4].isdigit():
            continue
        try:
            sample = float(parts[4]); mean = float(parts[6]); anom = float(parts[8])
        except ValueError:
            continue
        ds = parts[1]
        try:
            yy, mm, dd = int(ds[:4]), int(ds[5:7]), int(ds[8:10])
        except Exception:
            continue
        # 过滤跨年边界野点：GLAM 每年会多返回一条“生长季起始月前一期”的观测
        # （如 5 月起始作物混入 4-30、11 月起始作物混入 10-31），
        # 其 pos 落在 [nm, 12] 区间，属下一生长季，画进本季会把折线拉出图外。
        pos = pos_in_season(mm, dd, sm)
        if nm is not None and (pos < -0.01 or pos > nm + 0.01):
            continue
        season_year = int(parts[0][:4]) if mm >= sm else int(parts[0][:4]) - 1
        out.append((season_year, mm, dd, sample, mean, anom))
    return out


def pos_in_season(mm, dd, sm):
    return (mm - sm) + (dd-1)/30.0 if mm >= sm else (12 - sm + mm) + (dd-1)/30.0


def real_year(r, sm):
    """数据点的实际日历年（跨年作物：起始月之前的月份属次年）"""
    sy, mm, dd = r[0], r[1], r[2]
    return sy if mm >= sm else sy + 1


def make_chart(rows, sm, nm, mode, years, country_key=None):
    idx = 3 if mode == "abs" else 5
    by_year = {}
    for r in rows:
        # (pos, value, 显示日期, 年份, 完整值文本)
        ry = real_year(r, sm)
        date_txt = f"{ry}-{r[1]:02d}-{r[2]:02d}"
        by_year.setdefault(r[0], []).append((pos_in_season(r[1], r[2], sm), r[idx], date_txt, ry))
    W, H = 440, 210
    pl, pr, pt, pb = 38, 8, 10, 28
    # 仅在有物候色带时顶部留高度；棕榈无物候阶段，绘图区占满
    phases = P.get_phases(country_key) if country_key else []
    band_h = 13 if phases else 0
    chart_top = pt + band_h
    allv = [v for ys in by_year.values() for _, v, _, _ in ys]
    if not allv:
        return '<div class="empty">无数据</div>'
    vmin, vmax = min(allv), max(allv)
    if mode == "abs":
        ymin, ymax = max(0, vmin-0.04), min(1, vmax+0.04)
    else:
        pad = max(0.015, (vmax-vmin)*0.15)
        ymin, ymax = vmin-pad, vmax+pad
    def X(p): return pl + p/nm*(W-pl-pr)
    # 绘图区从 chart_top（物候带下方）到 H-pb
    def Y(v): return H-pb-(v-ymin)/(ymax-ymin)*((H-pb)-chart_top)
    parts=[]
    # ===== 物候背景色带（画在最底层）=====
    for pkey, s, e, month in phases:
        name, color, critical = P.PHASE_META[pkey]
        s = max(0, min(s, nm)); e = max(0, min(e, nm))
        if e <= s: continue
        x0, x1 = X(s), X(e)
        parts.append(f'<rect x="{x0:.1f}" y="{pt}" width="{x1-x0:.1f}" height="{band_h}" fill="{color}" opacity="0.55"/>')
        # 色带上的阶段名（空间够才显示）；棕榈"全年"不显示字样
        # 关键期（开花/灌浆）加★，因底部物候图例已取消，关键期标记移到色带上
        if pkey != "annual" and x1 - x0 >= 26:
            label = name + ("★" if critical else "")
            parts.append(f'<text x="{(x0+x1)/2:.1f}" y="{pt+9.5}" fill="#1e293b" font-size="8" font-weight="600" text-anchor="middle">{label}</text>')
    # 网格与月份刻度
    step = max(1, nm//6)
    GRID="#dfe5ec"; TXT="#64748b"
    for k in range(0, nm+1, step):
        lab = MONTH_NAMES[(sm-1+k)%12]
        x=X(k)
        parts.append(f'<line x1="{x:.1f}" y1="{chart_top}" x2="{x:.1f}" y2="{H-pb}" stroke="{GRID}"/>')
        parts.append(f'<text x="{x:.1f}" y="{H-pb+13}" fill="{TXT}" font-size="9" text-anchor="middle">{lab}</text>')
    if mode == "anom" and ymin <= 0 <= ymax:
        y0=Y(0)
        parts.append(f'<line x1="{pl}" y1="{y0:.1f}" x2="{W-pr}" y2="{y0:.1f}" stroke="#d32f2f" stroke-dasharray="5 4" stroke-width="1.5"/>')
        parts.append(f'<text x="{W-pr-2}" y="{y0-5:.1f}" fill="#d32f2f" font-size="9" text-anchor="end">常年</text>')
    ticks = [ymin,(ymin+ymax)/2,ymax] if mode=="abs" else [ymin,0,(ymin+ymax)/2,ymax]
    for gv in ticks:
        if gv<ymin or gv>ymax: continue
        gy=Y(gv)
        parts.append(f'<line x1="{pl}" y1="{gy:.1f}" x2="{W-pr}" y2="{gy:.1f}" stroke="{GRID}"/>')
        parts.append(f'<text x="{pl-4}" y="{gy+3:.1f}" fill="{TXT}" font-size="9" text-anchor="end">{gv:+.2f}</text>')
    latest = max(years) if years else None
    for y in years:
        pts = sorted(by_year.get(y, []))
        if len(pts)<2: continue
        poly=" ".join(f"{X(p):.1f},{Y(v):.1f}" for p,v,_,_ in pts)
        color=PALETTE.get(y,"#333")
        w=3.2 if y==latest else 1.7
        op=1.0 if y==latest else 0.8
        parts.append(f'<polyline class="dline" data-year="{y}" points="{poly}" fill="none" stroke="{color}" stroke-width="{w}" opacity="{op}" stroke-linejoin="round"/>')
        # 数据点：透明命中圆 + 数据属性，供 JS tooltip 使用（data-year=生长季年用于图例隐藏，data-calyear=日历年用于显示）
        for p, v, date_txt, ry in pts:
            cx, cy = X(p), Y(v)
            val_txt = f"{v:.3f}"
            parts.append(
                f'<circle class="pt" cx="{cx:.1f}" cy="{cy:.1f}" r="7" fill="transparent" '
                f'data-date="{date_txt}" data-val="{val_txt}" data-year="{y}" data-calyear="{ry}" '
                f'data-color="{color}"/>'
            )
    return f'<svg viewBox="0 0 {W} {H}" class="chart">'+''.join(parts)+'</svg>'


def mini_legend(years):
    """每张图下方的紧凑年份图例（点击可隐藏/恢复对应年份折线）"""
    return '<div class="mini-lg">' + "".join(
        f'<span class="lg-item" data-year="{y}" title="点击隐藏/显示 {y} 年"><i style="background:{PALETTE[y]}"></i>{y}</span>' for y in years) + '</div>'


def latest_anom(rows, sm):
    if not rows: return None
    def realdate(r):
        sy,mm,dd = r[0],r[1],r[2]
        return (sy if mm>=sm else sy+1, mm, dd)
    ordered = sorted(rows, key=realdate)
    vals = [r[5] for r in ordered[-3:]]
    return sum(vals)/len(vals) if vals else None


def season_label(rows, sm):
    if not rows: return "—"
    sy = max(r[0] for r in rows)
    return f"{sy}年" if sm==1 else f"{sy}/{str(sy+1)[-2:]} 季"


def latest_obs_date():
    """扫描全部 CSV 的实际最新观测结束日（第3列 END DATE），不写死日期。"""
    last = ""
    for d in (GLAM, REG):
        for p in d.glob("*.csv"):
            for l in p.read_text(encoding="utf-8").splitlines():
                parts = l.split(",")
                if len(parts) >= 3 and parts[0][:4].isdigit() and len(parts[2]) == 10:
                    if parts[2] > last:
                        last = parts[2]
    return last or "未知"


def build():
    # 国家级
    country_data = {}
    for grp, items in C.COUNTRY_GROUPS.items():
        for key, name, share, mt, mask, cid, sm, nm, note in items:
            country_data[key] = {"rows": load_rows(GLAM/f"{key}.csv", sm, nm), "sm": sm, "nm": nm}
    # 地区级
    region_data = {}
    for country, (sm, nm, mt, mask, regs) in C.REGION_GROUPS.items():
        for rname, rid, share in regs:
            fkey = f"{country}__{rname}"
            region_data[fkey] = {"rows": load_rows(REG/f"{fkey}.csv", sm, nm), "sm": sm, "nm": nm}
    allrows = [r for c in country_data.values() for r in c["rows"]] + [r for c in region_data.values() for r in c["rows"]]
    years = sorted({r[0] for r in allrows})
    mlegend = mini_legend(years)
    obs_date = latest_obs_date()
    check_at = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    # 图例显示规则：每张图下方保留年份图例（点击可隐藏/恢复对应年份折线）；
    # 底部物候图例已取消，阶段信息在顶部色带上（棕榈无物候色带）。

    # 目录（锚点）
    toc_country = "".join(
        f'<a href="#c-{i}" class="toc-item">{grp}</a>'
        for i, grp in enumerate(C.COUNTRY_GROUPS.keys()))
    toc_region = "".join(
        f'<a href="#r-{i}" class="toc-item">{country}</a>'
        for i, country in enumerate(C.REGION_GROUPS.keys()))
    toc = f'''<div class="toc panel">
<div class="toc-sec"><b>层1 · 按品种</b><div class="toc-links">{toc_country}</div></div>
<div class="toc-sec"><b>层2 · 按国家</b><div class="toc-links">{toc_region}</div></div>
</div>'''

    totop = '<a href="#top" class="totop" title="返回顶部重新选择目录">↑ 顶部</a>'

    # 层1
    h1 = ""
    for gi, (grp, items) in enumerate(C.COUNTRY_GROUPS.items()):
        h1 += f'<h2 id="c-{gi}" class="grp-title">{grp}{totop}</h2><div class="grid">'
        for key, name, share, mt, mask, cid, sm, nm, note in items:
            c = country_data[key]
            anom = latest_anom(c["rows"], sm)
            atxt = f"{anom:+.3f}" if anom is not None else "—"
            cls = "green" if anom and anom>0 else "red" if anom and anom<0 else ""
            tag = '<span class="tag-special">专用掩膜</span>' if mt=="专用" else '<span class="tag-generic">通用掩膜</span>'
            h1 += f'''<div class="card">
<div class="chead"><b>{name}</b><span class="share">全球产量 {share}%</span></div>
<div class="csub">{tag} · {note}</div>
<div class="csub">{season_label(c["rows"],sm)} 最新 NDVI 距平 <span class="{cls}">{atxt}</span></div>
<div class="view-abs">{make_chart(c["rows"],sm,nm,"abs",years,key)}{mlegend}</div>
<div class="view-anom" style="display:none">{make_chart(c["rows"],sm,nm,"anom",years,key)}{mlegend}</div>
</div>'''
        h1 += '</div>'

    # 层2
    h2 = ""
    for ri, (country, (sm, nm, mt, mask, regs)) in enumerate(C.REGION_GROUPS.items()):
        tag = '<span class="tag-special">专用掩膜</span>' if mt=="专用" else '<span class="tag-generic">通用掩膜</span>'
        h2 += f'<h2 id="r-{ri}" class="grp-title">{country} <span style="font-size:12px;color:#64748b">{tag}</span>{totop}</h2><div class="grid">'
        ckey = P.REGION_TO_COUNTRY_KEY.get(country)
        for rname, rid, share in regs:
            fkey = f"{country}__{rname}"
            c = region_data[fkey]
            anom = latest_anom(c["rows"], sm)
            atxt = f"{anom:+.3f}" if anom is not None else "—"
            cls = "green" if anom and anom>0 else "red" if anom and anom<0 else ""
            h2 += f'''<div class="card">
<div class="chead"><b>{rname}</b><span class="share">国内约 {share}%</span></div>
<div class="csub">{season_label(c["rows"],sm)} 最新 NDVI 距平 <span class="{cls}">{atxt}</span></div>
<div class="view-abs">{make_chart(c["rows"],sm,nm,"abs",years,ckey)}{mlegend}</div>
<div class="view-anom" style="display:none">{make_chart(c["rows"],sm,nm,"anom",years,ckey)}{mlegend}</div>
</div>'''
        h2 += '</div>'

    doc=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>全球油料作物 NDVI 双层面板</title>
<style>
:root{{--bg:#f5f7fa;--panel:#ffffff;--line:#e2e8f0;--txt:#1e293b;--sub:#64748b;--green:#0f9d6e;--red:#d32f2f;--cyan:#1a8a5a;--amber:#b45309}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--txt);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;font-size:14px}}
.wrap{{max-width:1180px;margin:0 auto;padding:28px 20px 50px}}
h1{{font-size:22px;margin:0 0 6px;color:var(--cyan)}}h2{{font-size:16px;color:var(--cyan);margin:28px 0 12px}}
h2.grp-title{{font-size:18px;color:var(--cyan);border-left:4px solid var(--cyan);padding-left:10px;margin-top:34px;scroll-margin-top:16px;display:flex;align-items:center;gap:10px}}
.totop{{margin-left:auto;font-size:11px;font-weight:500;color:#fff;background:var(--cyan);padding:3px 9px;border-radius:5px;text-decoration:none;white-space:nowrap}}
.totop:hover{{background:#0f6e47}}
.layer-title{{font-size:20px;color:#fff;background:var(--cyan);border-radius:10px;padding:14px 18px;margin-top:36px}}
.layer-title .num{{display:inline-block;background:rgba(255,255,255,.25);color:#fff;border-radius:6px;padding:2px 9px;font-size:14px;font-weight:700;margin-right:10px}}
.sub{{color:var(--sub);font-size:12px}}
/* 每日更新状态栏：区分「数据实际截止日」与「页面自动检查时间」 */
.update-bar{{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:10px 0 6px;padding:9px 14px;background:#ecfdf5;border:1px solid #a7f3d0;border-radius:8px;font-size:12px;color:#065f46}}
.ub-dot{{width:8px;height:8px;border-radius:50%;background:#10b981;box-shadow:0 0 0 3px rgba(16,185,129,.18);flex:none}}
.ub-main b{{font-size:13px;color:#047857;font-weight:700}}
.ub-sep{{color:#6ee7b7}}
.ub-sub{{color:#047857;font-weight:600}}
.ub-note{{color:#047857;opacity:.75}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:14px}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px;box-shadow:0 1px 3px rgba(0,0,0,.04)}}
.chead{{display:flex;align-items:center;gap:8px}}
.share{{margin-left:auto;color:var(--amber);font-size:11px}}
.csub{{color:var(--sub);font-size:11px;margin:5px 0}}
.green{{color:var(--green)}}.red{{color:var(--red)}}
.chart{{width:100%;height:auto;display:block;overflow:visible}}
.chart .pt{{cursor:crosshair}}
.mini-lg{{display:flex;flex-wrap:wrap;gap:3px 10px;justify-content:center;margin-top:2px;padding-top:6px;border-top:1px solid var(--line)}}
.mini-lg span{{display:inline-flex;align-items:center;gap:3px;font-size:10px;color:var(--sub)}}
.mini-lg i{{width:10px;height:3px;display:inline-block;border-radius:2px}}
.lg-item{{cursor:pointer;user-select:none;padding:1px 3px;border-radius:3px;transition:opacity .15s}}
.lg-item:hover{{background:#eef2f6}}
.lg-item.off{{opacity:.32;text-decoration:line-through}}
/* 物候日历图例 */
.ph-lg{{display:flex;flex-wrap:wrap;gap:2px 8px;justify-content:center;margin-top:4px;padding:5px 4px;background:#f8fafc;border:1px dashed #d8e0e8;border-radius:6px}}
.ph-item{{display:inline-flex;align-items:center;gap:3px;font-size:9px;color:#475569;white-space:nowrap}}
.ph-item i{{width:9px;height:9px;display:inline-block;border-radius:2px;flex:none}}
.ph-item em{{font-style:normal;color:#94a3b8;font-size:8px}}
.panel{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px;margin-top:16px}}
.tag-special{{background:#e0f2f1;color:#00695c;padding:1px 7px;border-radius:4px;font-size:10px}}
.tag-generic{{background:#fef3c7;color:#92400e;padding:1px 7px;border-radius:4px;font-size:10px}}
.empty{{color:var(--sub);padding:20px;text-align:center}}
.toggle{{display:inline-flex;background:#fff;border:1px solid var(--line);border-radius:8px;overflow:hidden;margin-right:16px}}
.toggle button{{background:transparent;color:var(--sub);border:none;padding:7px 16px;font-size:12px;cursor:pointer;font-weight:600}}
.toggle button.active{{background:var(--cyan);color:#fff}}
/* 目录 */
.toc{{display:flex;flex-wrap:wrap;gap:20px}}
.toc-sec{{flex:1;min-width:260px}}
.toc-sec>b{{color:var(--cyan);font-size:13px}}
.toc-links{{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}}
.toc-item{{display:inline-block;padding:5px 11px;background:#f1f5f9;border:1px solid var(--line);border-radius:6px;color:var(--txt);font-size:12px;text-decoration:none;transition:background .15s}}
.toc-item:hover{{background:var(--cyan);color:#fff;border-color:var(--cyan)}}
/* tooltip */
#tip{{position:fixed;pointer-events:none;display:none;z-index:9999;background:#1e293b;color:#fff;padding:7px 10px;border-radius:6px;font-size:12px;line-height:1.5;box-shadow:0 4px 12px rgba(0,0,0,.2);white-space:nowrap}}
#tip .tip-date{{font-weight:700}}#tip .tip-val{{color:#7dd3fc}}
@media(max-width:900px){{.grid{{grid-template-columns:repeat(2,1fr)}}}}
@media(max-width:600px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body><div id="top"></div><div class="wrap">
<h1>全球主要油料作物 NDVI — USDA/NASA GLAM 双层面板</h1>
<div class="update-bar">
<span class="ub-dot"></span>
<span class="ub-main">数据更新至 <b>{obs_date}</b></span>
<span class="ub-sep">·</span>
<span class="ub-sub">每日自动检查 {check_at}（北京时间）</span>
<span class="ub-sep">·</span>
<span class="ub-note">GLAM 8 天一期，源端无新观测时数值不变</span>
</div>
<div class="sub">NOAA-20 VIIRS 8日 500m · 基准 2018–2025 · 按品种看国家总体，按下钻看主产地区</div>
<div class="panel">
<div class="toggle">
<button id="btn-abs" class="active" onclick="setView('abs')">绝对值 NDVI</button>
<button id="btn-anom" onclick="setView('anom')">距平（vs 常年）</button>
</div>
<span class="sub" id="view-desc">纵轴为 NDVI 实际读数（0–1）· 图表顶部彩色带为作物物候日历（★=开花/灌浆需水关键期）· 鼠标移到折线点可看日期</span>
</div>
{toc}

<div class="layer-title"><span class="num">层 1</span>按品种 · 各国国家级总体 NDVI</div>
<div class="sub" style="margin-top:8px">口径：GLAM 国家级行政边界 + 作物掩膜，对掩膜内所有像素做面积加权平均（每个 500m 像素等权）。不是产量加权，也不是 USDA 直接给出的产量评估。</div>
{h1}

<div class="layer-title"><span class="num">层 2</span>分国家 · 主产地区 NDVI</div>
<div class="sub" style="margin-top:8px">口径：同一作物掩膜 + 州/省级边界。国内占比为估算。欧洲菜籽以主产国(法国/德国/波兰/罗马尼亚)代替地区。</div>
{h2}

<div class="panel sub" style="margin-top:28px;line-height:1.8">
<b>口径说明：</b><br>
· <b>专用掩膜</b>=GLAM 作物专用地块掩膜（大豆/菜籽/葵籽/棕榈油），只统计该作物种植区；<b>通用掩膜</b>=GLAM 无该国该作物专用掩膜时用 JRC-EC 全球作物掩膜(含所有作物)，<b>并非纯作物</b>，仅作趋势参考（俄/阿根廷/哈萨克葵籽）。<br>
· 国家级数据是<b>面积加权</b>的 NDVI 均值，未按产量加权；产量占比仅供标注参考，不参与 NDVI 计算。<br>
· 跨年作物（大豆、冬菜籽）按生长季起始年分组，横轴为该作物生长季月份。<br>
· <b>物候日历</b>：非棕榈作物图顶部的彩色带为作物生育阶段（播种/出苗/开花/灌浆/收割），与横轴月份一一对齐，<b>★标记的开花期与灌浆期是需水关键期</b>，此阶段 NDVI 距平对单产影响最大。棕榈油为热带全年挂果、无明显季节分期，故不画物候色带。月份为典型年份参考，实际随品种、播期与气候波动。<br>
· 俄罗斯菜籽用欧亚春菜籽掩膜；克拉斯诺达尔因掩膜无覆盖改用斯塔夫罗波尔。<br>
· NDVI 反映植被绿度，与单产正相关但非等价；过湿、病害、光照不足可能使 NDVI 高而产量受损。
</div>
</div>
<div id="tip"></div>
<script>
var tip=document.getElementById('tip');
// 图例点击：隐藏/恢复对应年份折线（全局同步所有图表）
var hiddenYears={{}};
document.addEventListener('click',function(e){{
  var lg=e.target.closest('.lg-item');
  if(!lg) return;
  var yr=lg.getAttribute('data-year');
  hiddenYears[yr]=!hiddenYears[yr];
  var hide=hiddenYears[yr];
  // 所有图例项同步状态
  document.querySelectorAll('.lg-item[data-year="'+yr+'"]').forEach(function(el){{
    el.classList.toggle('off',hide);
  }});
  // 所有折线与数据点同步显隐
  document.querySelectorAll('.dline[data-year="'+yr+'"]').forEach(function(el){{
    el.style.display=hide?'none':'';
  }});
  document.querySelectorAll('.pt[data-year="'+yr+'"]').forEach(function(el){{
    el.style.display=hide?'none':'';
  }});
  tip.style.display='none';
}});
// 平滑滚动（目录/返回顶部）
document.querySelectorAll('a[href^="#"]').forEach(function(a){{
  a.addEventListener('click',function(ev){{
    var t=document.querySelector(this.getAttribute('href'));
    if(t){{ev.preventDefault();t.scrollIntoView({{behavior:'smooth',block:'start'}});}}
  }});
}});
// 事件委托：hover 折线上的数据点显示日期+数值
document.addEventListener('mouseover',function(e){{
  var t=e.target;
  if(t.classList && t.classList.contains('pt')){{
    var d=t.getAttribute('data-date');
    var y=t.getAttribute('data-calyear');
    var v=t.getAttribute('data-val');
    var c=t.getAttribute('data-color');
    // 日期格式化：YYYY-MM-DD → YYYY年M月D日
    var p=d.split('-');
    var dateCn=p[0]+'年'+parseInt(p[1])+'月'+parseInt(p[2])+'日';
    tip.innerHTML='<div class="tip-date">'+dateCn+'</div><div><span style="color:'+c+'">●</span> '+y+' · NDVI <span class="tip-val">'+v+'</span></div>';
    tip.style.display='block';
  }}
}});
document.addEventListener('mousemove',function(e){{
  if(tip.style.display==='block'){{
    var x=e.clientX+14, y=e.clientY+14;
    if(x+tip.offsetWidth>window.innerWidth) x=e.clientX-tip.offsetWidth-14;
    tip.style.left=x+'px'; tip.style.top=y+'px';
  }}
}});
document.addEventListener('mouseout',function(e){{
  if(e.target.classList && e.target.classList.contains('pt')){{ tip.style.display='none'; }}
}});
function setView(mode){{
  var abs=document.querySelectorAll('.view-abs'), anom=document.querySelectorAll('.view-anom');
  if(mode==='abs'){{
    abs.forEach(function(e){{e.style.display='block';}});anom.forEach(function(e){{e.style.display='none';}});
    document.getElementById('btn-abs').classList.add('active');document.getElementById('btn-anom').classList.remove('active');
    document.getElementById('view-desc').textContent='纵轴为 NDVI 实际读数（0–1）· 图表顶部彩色带为作物物候日历（★=开花/灌浆需水关键期）· 鼠标移到折线点可看日期';
  }} else {{
    abs.forEach(function(e){{e.style.display='none';}});anom.forEach(function(e){{e.style.display='block';}});
    document.getElementById('btn-anom').classList.add('active');document.getElementById('btn-abs').classList.remove('active');
    document.getElementById('view-desc').textContent='纵轴为 NDVI 距常年均值之差（红线=常年0基准）· 顶部彩色带为物候日历（★=关键期）· 鼠标移到折线点可看日期';
  }}
  tip.style.display='none';
}}
</script>
</body></html>'''
    OUT.write_text(doc, encoding="utf-8")
    print("wrote", OUT, len(doc), "bytes")


if __name__ == "__main__":
    build()
