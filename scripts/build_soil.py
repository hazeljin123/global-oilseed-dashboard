#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全球主要油料作物 土壤湿度 双层面板（NASA POWER / MERRA-2 根区土壤湿度）

与 NDVI 面板 build_dual.py 同构：
  层1 按品种 → 国家级主产区代表点根区土壤湿度
  层2 按国家 → 主产地区代表点根区土壤湿度
  提供【绝对值 / 距平(vs 2018-2025)】视图切换、年份图例、hover tooltip
输入：data/power/<key>.csv (date,GWETROOT,GWETTOP)
输出：global_oilseed_soil.html
"""
import sys
from pathlib import Path
from datetime import datetime, timedelta

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
import soil_config as S
import crops_config as C

PWR = BASE / "data" / "power"
OUT = BASE / "global_oilseed_soil.html"

PALETTE = {2019:"#7b3fa0",2020:"#d32f2f",2021:"#e67e00",2022:"#b8860b",
           2023:"#1b8a4b",2024:"#00838f",2025:"#2952cc",2026:"#c2185b"}
MONTH_NAMES = ["1月","2月","3月","4月","5月","6月","7月","8月","9月","10月","11月","12月"]
B0, B1 = S.BASELINE


def load_rows(key, sm):
    """返回 [(season_year, mm, dd, root, top), ...]（跨年生长季归属起始年）"""
    p = PWR / f"{key}.csv"
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        parts = line.split(",")
        if len(parts) < 3 or parts[0] == "date":
            continue
        try:
            root = float(parts[1]); top = float(parts[2])
        except ValueError:
            continue
        ds = parts[0]
        try:
            y, mm, dd = int(ds[:4]), int(ds[4:6]), int(ds[6:8])
        except Exception:
            continue
        season_year = y if mm >= sm else y - 1
        out.append((season_year, mm, dd, root, top))
    return out


def aggregate_8day(rows, sm):
    """把日值聚合为生长季内 8 日一格（与 GLAM NDVI 8天合成节拍一致），
    大幅压缩 SVG 体积。返回 (season_year, mm, dd, root, top)。
    mm/dd 取该格内的代表日期（中间那天）。"""
    from collections import defaultdict
    buckets = defaultdict(list)
    for sy, mm, dd, root, top in rows:
        pos = pos_in_season(mm, dd, sm)
        bin_idx = int(pos * 30 / 8)  # 每 8 天一格
        buckets[(sy, bin_idx)].append((mm, dd, root, top))
    out = []
    for (sy, bin_idx), vals in buckets.items():
        # 按自然日期排序取中点
        vals.sort(key=lambda v: (v[0], v[1]))
        mm, dd, _, _ = vals[len(vals)//2]
        root = sum(v[2] for v in vals)/len(vals)
        top = sum(v[3] for v in vals)/len(vals)
        out.append((sy, mm, dd, round(root,4), round(top,4)))
    out.sort(key=lambda r: (r[0], r[1], r[2]))
    return out


def clim_by_key(power_csv_map):
    """每个序列用【自己】2018-2025 的历史算 (mm,dd) 常年基准（±3日滑动）。

    关键：距平 = 本地当日 - 本地常年，绝不能跨所有产区混算全球统一基准。
    否则气候常态（如印尼常年湿、哈萨克常年干）会被误显示成距平信号。
    """
    from collections import defaultdict
    clim_all = {}
    for key, sm in power_csv_map.items():
        p = PWR / f"{key}.csv"
        if not p.exists():
            continue
        acc = defaultdict(list)
        for line in p.read_text(encoding="utf-8").splitlines():
            parts = line.split(",")
            if len(parts) < 3 or parts[0] == "date":
                continue
            ds = parts[0]
            y = int(ds[:4])
            if not (B0 <= y <= B1):
                continue
            try:
                root = float(parts[1])
            except ValueError:
                continue
            acc[(int(ds[4:6]), int(ds[6:8]))].append(root)
        # ±3 天滑动，抑制单日噪声
        clim = {}
        for mm in range(1, 13):
            for dd in range(1, 32):
                vals = []
                for delta in range(-3, 4):
                    d = datetime(2000, mm, 1) + timedelta(days=dd - 1 + delta)
                    if d.month == mm:
                        vals += acc.get((mm, d.day), [])
                if vals:
                    clim[(mm, dd)] = sum(vals) / len(vals)
        clim_all[key] = clim
    return clim_all


def pos_in_season(mm, dd, sm):
    return (mm - sm) + (dd - 1) / 30.0 if mm >= sm else (12 - sm + mm) + (dd - 1) / 30.0


def real_year(r, sm):
    sy, mm, dd = r[0], r[1], r[2]
    return sy if mm >= sm else sy + 1


def make_chart(rows, sm, nm, mode, years, clim):
    idx = 3 if mode == "abs" else 5  # rows(增强后): (sy,mm,dd,root,top,anom)
    by_year = {}
    for r in rows:
        ry = real_year(r, sm)
        date_txt = f"{ry}-{r[1]:02d}-{r[2]:02d}"
        val = r[3] if mode == "abs" else r[5]
        by_year.setdefault(r[0], []).append((pos_in_season(r[1], r[2], sm), val, date_txt, ry))
    W, H = 440, 210
    pl, pr, pt, pb = 38, 8, 10, 28
    allv = [v for ys in by_year.values() for _, v, _, _ in ys]
    if not allv:
        return '<div class="empty">无数据</div>'
    vmin, vmax = min(allv), max(allv)
    if mode == "abs":
        ymin, ymax = max(0, vmin - 0.03), min(1, vmax + 0.03)
    else:
        pad = max(0.01, (vmax - vmin) * 0.15)
        ymin, ymax = vmin - pad, vmax + pad
    def X(p): return pl + p / nm * (W - pl - pr)
    def Y(v): return H - pb - (v - ymin) / (ymax - ymin) * (H - pt - pb)
    parts = []
    step = max(1, nm // 6)
    GRID, TXT = "#dfe5ec", "#64748b"
    for k in range(0, nm + 1, step):
        lab = MONTH_NAMES[(sm - 1 + k) % 12]
        x = X(k)
        parts.append(f'<line x1="{x:.1f}" y1="{pt}" x2="{x:.1f}" y2="{H-pb}" stroke="{GRID}"/>')
        parts.append(f'<text x="{x:.1f}" y="{H-pb+13}" fill="{TXT}" font-size="9" text-anchor="middle">{lab}</text>')
    if mode == "anom" and ymin <= 0 <= ymax:
        y0 = Y(0)
        parts.append(f'<line x1="{pl}" y1="{y0:.1f}" x2="{W-pr}" y2="{y0:.1f}" stroke="#d32f2f" stroke-dasharray="5 4" stroke-width="1.5"/>')
        parts.append(f'<text x="{W-pr-2}" y="{y0-5:.1f}" fill="#d32f2f" font-size="9" text-anchor="end">常年</text>')
    ticks = [ymin, (ymin+ymax)/2, ymax] if mode == "abs" else [ymin, 0, (ymin+ymax)/2, ymax]
    for gv in ticks:
        if gv < ymin or gv > ymax:
            continue
        gy = Y(gv)
        parts.append(f'<line x1="{pl}" y1="{gy:.1f}" x2="{W-pr}" y2="{gy:.1f}" stroke="{GRID}"/>')
        parts.append(f'<text x="{pl-4}" y="{gy+3:.1f}" fill="{TXT}" font-size="9" text-anchor="end">{gv:+.2f}</text>')
    latest = max(years) if years else None
    for y in years:
        pts = sorted(by_year.get(y, []))
        if len(pts) < 2:
            continue
        poly = " ".join(f"{X(p):.1f},{Y(v):.1f}" for p, v, _, _ in pts)
        color = PALETTE.get(y, "#333")
        w = 3.2 if y == latest else 1.7
        op = 1.0 if y == latest else 0.8
        parts.append(f'<polyline class="dline" data-year="{y}" points="{poly}" fill="none" stroke="{color}" stroke-width="{w}" opacity="{op}" stroke-linejoin="round"/>')
        for p, v, date_txt, ry in pts:
            cx, cy = X(p), Y(v)
            parts.append(f'<circle class="pt" cx="{cx:.1f}" cy="{cy:.1f}" r="7" fill="transparent" '
                         f'data-date="{date_txt}" data-val="{v:.3f}" data-year="{y}" data-calyear="{ry}" '
                         f'data-color="{color}" data-unit="m³/m³"/>')
    return f'<svg viewBox="0 0 {W} {H}" class="chart">' + "".join(parts) + "</svg>"


def mini_legend(years):
    parts = []
    for y in years:
        color = PALETTE.get(y) or "#94a3b8"
        parts.append(f'<span class="lg-item" data-year="{y}" title="点击隐藏/显示 {y} 年"><i style="background:{color}"></i>{y}</span>')
    return '<div class="mini-lg">' + "".join(parts) + '</div>'


def latest_anom(rows):
    if not rows:
        return None
    def realdate(r):
        sy, mm, dd = r[0], r[1], r[2]
        # 用自然年排序（r[0] 是生长季年，跨年作物需 +1）
        # 统一用毫米日排序即可：取最后 3 个自然日期
        return (sy if mm >= 1 else sy + 1, mm, dd)
    ordered = sorted(rows, key=lambda r: (r[0], r[1], r[2]))
    vals = [r[5] for r in ordered[-3:] if r[5] is not None]
    return sum(vals)/len(vals) if vals else None


def season_label(rows, sm):
    if not rows:
        return "—"
    sy = max(r[0] for r in rows)
    return f"{sy}年" if sm == 1 else f"{sy}/{str(sy+1)[-2:]} 季"


def build():
    # 收集所有 key 的 CSV 路径，构建统一基准
    cmap = {}
    for k, n, s, sm, nm in S.country_tasks():
        cmap[k] = sm
    for k, sm, nm in S.region_tasks():
        cmap[k] = sm
    clim_map = clim_by_key(cmap)

    def enrich(rows, key):
        cl = clim_map.get(key, {})
        out = []
        for sy, mm, dd, root, top in rows:
            base = cl.get((mm, dd))
            anom = (root - base) if base is not None else None
            out.append((sy, mm, dd, root, top, anom))
        return out

    country_data, region_data = {}, {}
    for k, n, s, sm, nm in S.country_tasks():
        country_data[k] = {"rows": enrich(aggregate_8day(load_rows(k, sm), sm), k), "sm": sm, "nm": nm}
    for k, sm, nm in S.region_tasks():
        region_data[k] = {"rows": enrich(aggregate_8day(load_rows(k, sm), sm), k), "sm": sm, "nm": nm}

    allrows = [r for c in country_data.values() for r in c["rows"]] + \
              [r for c in region_data.values() for r in c["rows"]]
    years = sorted({r[0] for r in allrows if r[5] is not None or r[3] is not None})
    mlegend = mini_legend(years)

    toc_country = "".join(f'<a href="#c-{i}" class="toc-item">{grp}</a>'
                          for i, grp in enumerate(C.COUNTRY_GROUPS.keys()))
    toc_region = "".join(f'<a href="#r-{i}" class="toc-item">{country}</a>'
                         for i, country in enumerate(C.REGION_GROUPS.keys()))
    toc = f'<div class="toc panel"><div class="toc-sec"><b>层1 · 按品种</b><div class="toc-links">{toc_country}</div></div>' \
          f'<div class="toc-sec"><b>层2 · 按国家</b><div class="toc-links">{toc_region}</div></div></div>'
    totop = '<a href="#top" class="totop" title="返回顶部">↑ 顶部</a>'

    h1 = ""
    for gi, (grp, items) in enumerate(C.COUNTRY_GROUPS.items()):
        h1 += f'<h2 id="c-{gi}" class="grp-title">{grp}{totop}</h2><div class="grid">'
        for key, name, share, mt, mask, cid, sm, nm, note in items:
            c = country_data[key]
            anom = latest_anom(c["rows"])
            atxt = f"{anom:+.3f}" if anom is not None else "—"
            cls = "green" if anom and anom > 0 else "red" if anom and anom < 0 else ""
            h1 += f'''<div class="card">
<div class="chead"><b>{name}</b><span class="share">全球产量 {share}%</span></div>
<div class="csub">{season_label(c["rows"],sm)} 根区土壤湿度距平 <span class="{cls}">{atxt}</span></div>
<div class="view-abs">{make_chart(c["rows"],sm,nm,"abs",years,clim_map)}{mlegend}</div>
<div class="view-anom" style="display:none">{make_chart(c["rows"],sm,nm,"anom",years,clim_map)}{mlegend}</div>
</div>'''
        h1 += '</div>'

    h2 = ""
    for ri, (country, (sm, nm, mt, mask, regs)) in enumerate(C.REGION_GROUPS.items()):
        h2 += f'<h2 id="r-{ri}" class="grp-title">{country}{totop}</h2><div class="grid">'
        for rname, rid, share in regs:
            fkey = f"{country}__{rname}"
            c = region_data[fkey]
            anom = latest_anom(c["rows"])
            atxt = f"{anom:+.3f}" if anom is not None else "—"
            cls = "green" if anom and anom > 0 else "red" if anom and anom < 0 else ""
            h2 += f'''<div class="card">
<div class="chead"><b>{rname}</b><span class="share">国内约 {share}%</span></div>
<div class="csub">{season_label(c["rows"],sm)} 根区土壤湿度距平 <span class="{cls}">{atxt}</span></div>
<div class="view-abs">{make_chart(c["rows"],sm,nm,"abs",years,clim_map)}{mlegend}</div>
<div class="view-anom" style="display:none">{make_chart(c["rows"],sm,nm,"anom",years,clim_map)}{mlegend}</div>
</div>'''
        h2 += '</div>'

    # 数据截止日
    last_date = ""
    for k in cmap:
        p = PWR / f"{k}.csv"
        if p.exists():
            lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l and not l.startswith("date,")]
            if lines:
                d = lines[-1].split(",")[0]
                if d > last_date:
                    last_date = d
    last_fmt = f"{last_date[:4]}-{last_date[4:6]}-{last_date[6:8]}" if last_date else "—"

    doc = f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>全球主要油料作物 土壤湿度（NASA POWER / MERRA-2）</title>
<style>
:root{{--bg:#f5f7fa;--panel:#fff;--line:#e2e8f0;--txt:#1e293b;--sub:#64748b;--green:#0f9d6e;--red:#d32f2f;--cyan:#1a6b8a;--amber:#b45309}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--txt);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;font-size:14px}}
.wrap{{max-width:1180px;margin:0 auto;padding:28px 20px 50px}}
h1{{font-size:22px;margin:0 0 6px;color:var(--cyan)}}h2{{font-size:16px;color:var(--cyan);margin:28px 0 12px}}
h2.grp-title{{font-size:18px;color:var(--cyan);border-left:4px solid var(--cyan);padding-left:10px;margin-top:34px;scroll-margin-top:16px;display:flex;align-items:center;gap:10px}}
.totop{{margin-left:auto;font-size:11px;font-weight:500;color:#fff;background:var(--cyan);padding:3px 9px;border-radius:5px;text-decoration:none;white-space:nowrap}}
.layer-title{{font-size:20px;color:#fff;background:var(--cyan);border-radius:10px;padding:14px 18px;margin-top:36px}}
.layer-title .num{{display:inline-block;background:rgba(255,255,255,.25);color:#fff;border-radius:6px;padding:2px 9px;font-size:14px;font-weight:700;margin-right:10px}}
.sub{{color:var(--sub);font-size:12px}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:14px}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px;box-shadow:0 1px 3px rgba(0,0,0,.04)}}
.chead{{display:flex;align-items:center;gap:8px}}.share{{margin-left:auto;color:var(--amber);font-size:11px}}
.csub{{color:var(--sub);font-size:11px;margin:5px 0}}
.green{{color:var(--green)}}.red{{color:var(--red)}}
.chart{{width:100%;height:auto;display:block;overflow:visible}}.chart .pt{{cursor:crosshair}}
.mini-lg{{display:flex;flex-wrap:wrap;gap:3px 10px;justify-content:center;margin-top:2px;padding-top:6px;border-top:1px solid var(--line)}}
.mini-lg span{{display:inline-flex;align-items:center;gap:3px;font-size:10px;color:var(--sub)}}
.mini-lg i{{width:10px;height:3px;display:inline-block;border-radius:2px}}
.lg-item{{cursor:pointer;user-select:none;padding:1px 3px;border-radius:3px}}
.lg-item.off{{opacity:.32;text-decoration:line-through}}
.panel{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px;margin-top:16px}}
.empty{{color:var(--sub);padding:20px;text-align:center}}
.toggle{{display:inline-flex;background:#fff;border:1px solid var(--line);border-radius:8px;overflow:hidden;margin-right:16px}}
.toggle button{{background:transparent;color:var(--sub);border:none;padding:7px 16px;font-size:12px;cursor:pointer;font-weight:600}}
.toggle button.active{{background:var(--cyan);color:#fff}}
.toc{{display:flex;flex-wrap:wrap;gap:20px}}.toc-sec{{flex:1;min-width:260px}}.toc-sec>b{{color:var(--cyan);font-size:13px}}
.toc-links{{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}}
.toc-item{{display:inline-block;padding:5px 11px;background:#f1f5f9;border:1px solid var(--line);border-radius:6px;color:var(--txt);font-size:12px;text-decoration:none}}
.toc-item:hover{{background:var(--cyan);color:#fff;border-color:var(--cyan)}}
#tip{{position:fixed;pointer-events:none;display:none;z-index:9999;background:#1e293b;color:#fff;padding:7px 10px;border-radius:6px;font-size:12px;line-height:1.5;box-shadow:0 4px 12px rgba(0,0,0,.2);white-space:nowrap}}
.tip-val{{color:#7dd3fc}}
@media(max-width:900px){{.grid{{grid-template-columns:repeat(2,1fr)}}}}
@media(max-width:600px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body><div id="top"></div><div class="wrap">
<h1>全球主要油料作物 土壤湿度 — NASA POWER / MERRA-2</h1>
<div class="sub">根区土壤湿度(GWETROOT, m³/m³ 饱和度分数) · 主产区代表点格点值（非作物掩膜）· 各产区自身 {B0}–{B1} 常年基准 · 数据至 {last_fmt} · 距平=当日减本地常年(±3日滑动均值)</div>
<div class="panel">
<div class="toggle">
<button id="btn-abs" class="active" onclick="setView('abs')">绝对值 土壤湿度</button>
<button id="btn-anom" onclick="setView('anom')">距平（vs 常年）</button>
</div>
<span class="sub">鼠标移到折线点看日期 · 图例在每张图下方，点击可隐藏/显示年份</span>
</div>
{toc}
<div class="layer-title"><span class="num">层 1</span>按品种 · 各国主产区根区土壤湿度</div>
<div class="sub" style="margin-top:8px">口径：NASA POWER MERRA-2 再分析，0.5° 格点；取各国该作物主产带代表点的根区(0–100cm)土壤湿度日值，按生长季起始年分组。代表点为产区中心，非作物掩膜面积加权。</div>
{h1}
<div class="layer-title"><span class="num">层 2</span>分国家 · 主产地区根区土壤湿度</div>
<div class="sub" style="margin-top:8px">口径：同一批州/省主产区代表点。欧洲菜籽以主产国代替地区。国内占比为估算，仅标注用。</div>
{h2}
<div class="panel sub" style="margin-top:28px;line-height:1.8">
<b>口径说明：</b><br>
· <b>数据源</b>：NASA POWER Daily API（MERRA-2 再分析），参数 GWETROOT（根区 0–100cm 土壤湿度，饱和度分数）。GLAM 官方 API 仅提供 NDVI 时序，其地图虽展示 Copernicus 土壤水指数(SWI)，但无公开时序接口，故采用同属 NASA 体系、可程序化日更的 MERRA-2 根区土壤湿度。<br>
· <b>距平基准</b>：每个产区用【自身】{B0}–{B1} 年同日均值（±3 日滑动）作常年基准，正值=偏湿，负值=偏干。已修正为本地基准，不再混用全球平均——否则印尼棕榈会永远显示偏湿、哈萨克葵籽永远显示偏干（那是气候常态，不是距平）。<br>
· <b>代表点（重要口径限制）</b>：POWER 为 0.5° 格点再分析数据，<b>没有作物掩膜</b>。每个作物/地区取主产带中心一个代表点，反映的是该点水分趋势，不等于"该作物种植区内的面积加权土壤湿度"，也不做产量加权。<br>
· 土壤湿度反映作物根区水分供给，过湿(涝渍)与过干(干旱)均不利于生长；需结合 NDVI 与天气综合判断。
</div>
</div>
<div id="tip"></div>
<script>
var tip=document.getElementById('tip');
var hiddenYears={{}};
document.addEventListener('click',function(e){{
  var lg=e.target.closest('.lg-item'); if(!lg) return;
  var yr=lg.getAttribute('data-year'); hiddenYears[yr]=!hiddenYears[yr]; var hide=hiddenYears[yr];
  document.querySelectorAll('.lg-item[data-year="'+yr+'"]').forEach(function(el){{el.classList.toggle('off',hide);}});
  document.querySelectorAll('.dline[data-year="'+yr+'"]').forEach(function(el){{el.style.display=hide?'none':'';}});
  document.querySelectorAll('.pt[data-year="'+yr+'"]').forEach(function(el){{el.style.display=hide?'none':'';}});
  tip.style.display='none';
}});
document.querySelectorAll('a[href^="#"]').forEach(function(a){{
  a.addEventListener('click',function(ev){{var t=document.querySelector(this.getAttribute('href'));if(t){{ev.preventDefault();t.scrollIntoView({{behavior:'smooth',block:'start'}});}}}});
}});
document.addEventListener('mouseover',function(e){{
  var t=e.target; if(t.classList && t.classList.contains('pt')){{
    var d=t.getAttribute('data-date'), y=t.getAttribute('data-calyear'), v=t.getAttribute('data-val'), c=t.getAttribute('data-color');
    var p=d.split('-'); var dateCn=p[0]+'年'+parseInt(p[1])+'月'+parseInt(p[2])+'日';
    tip.innerHTML='<div>'+dateCn+'</div><div><span style="color:'+c+'">●</span> '+y+' · 土壤湿度 <span class="tip-val">'+v+'</span></div>';
    tip.style.display='block';
  }}
}});
document.addEventListener('mousemove',function(e){{
  if(tip.style.display==='block'){{var x=e.clientX+14,y=e.clientY+14;if(x+tip.offsetWidth>window.innerWidth)x=e.clientX-tip.offsetWidth-14;tip.style.left=x+'px';tip.style.top=y+'px';}}
}});
document.addEventListener('mouseout',function(e){{if(e.target.classList && e.target.classList.contains('pt')){{tip.style.display='none';}}}});
function setView(mode){{
  var abs=document.querySelectorAll('.view-abs'),anom=document.querySelectorAll('.view-anom');
  if(mode==='abs'){{abs.forEach(function(e){{e.style.display='block';}});anom.forEach(function(e){{e.style.display='none';}});document.getElementById('btn-abs').classList.add('active');document.getElementById('btn-anom').classList.remove('active');}}
  else{{abs.forEach(function(e){{e.style.display='none';}});anom.forEach(function(e){{e.style.display='block';}});document.getElementById('btn-anom').classList.add('active');document.getElementById('btn-abs').classList.remove('active');}}
  tip.style.display='none';
}}
</script>
</body></html>'''
    OUT.write_text(doc, encoding="utf-8")
    print("wrote", OUT, len(doc), "bytes", "years:", years[:1], "-", years[-1:] if years else "none")


if __name__ == "__main__":
    build()
