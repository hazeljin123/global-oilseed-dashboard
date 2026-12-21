#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
巴西大豆主产区 NDVI 季节性面板（USDA/NASA GLAM 大豆掩膜口径）
---------------------------------------------------------------
数据源：NASA GLAM gettbl v4
  mask = GDA-CropID-Brazil_2025_Soybeans-1st-harvest（纯大豆田掩膜）
  sat  = VJ1 (NOAA-20 VIIRS 8-day 500m)
  shape= ADM L1（州级）
  ts_type=seasonal，9月起5个月，2020-2026
输出：brazil_ndvi/glam_soybean_ndvi.html
提供【绝对值 / 距平】两种视图切换
"""

from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
GLAM = BASE / "data" / "glam"
OUT = BASE / "glam_soybean_ndvi.html"

STATES = {
    "MT": {"name": "马托格罗索 MT", "share": 26.0, "color": "#ef5350", "id": 4876},
    "PR": {"name": "巴拉那 PR",     "share": 15.0, "color": "#ffb74d", "id": 4881},
    "RS": {"name": "南里奥格兰德 RS","share": 13.0, "color": "#4dd0e1", "id": 4885},
    "GO": {"name": "戈亚斯 GO",     "share": 11.2, "color": "#26a69a", "id": 4874},
    "MS": {"name": "南马托格罗索 MS","share": 8.0,  "color": "#ab47bc", "id": 4877},
    "BA": {"name": "巴伊亚 BA",     "share": 5.0,  "color": "#66bb6a", "id": 4871},
    "MG": {"name": "米纳斯 MG",     "share": 5.0,  "color": "#42a5f5", "id": 4878},
}

# 高对比度年份配色（2026最新年份加粗显示）
PALETTE = {
    2020: "#ef5350",  # 红
    2021: "#ff9800",  # 橙
    2022: "#ffee58",  # 黄
    2023: "#66bb6a",  # 绿
    2024: "#26c6da",  # 青
    2025: "#7e9cff",  # 蓝
    2026: "#ff5c9d",  # 玫红（最新）
}

def load(abbr):
    """返回 {year: [(ordinal_day, sample, mean, anom), ...]}"""
    p = GLAM / f"{abbr}.csv"
    if not p.exists():
        return {}
    lines = p.read_text(encoding="utf-8").splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("ORDINAL DATE,")), None)
    if start is None:
        return {}
    out = {}
    for l in lines[start+1:]:
        parts = l.split(",")
        if len(parts) < 10 or not parts[0][:4].isdigit():
            continue
        year = int(parts[0][:4])
        try:
            sample = float(parts[4]); mean = float(parts[6]); anom = float(parts[8])
        except ValueError:
            continue
        out.setdefault(year, []).append((int(parts[0].split("-")[1]), sample, mean, anom))
    return out

def render():
    data = {a: load(a) for a in STATES}
    years = sorted({y for d in data.values() for y in d})
    latest = max(years) if years else None

    def chart(abbr, mode):
        """mode='abs' 绝对值 / mode='anom' 距平"""
        d = data[abbr]
        W, H = 520, 250
        pl, pr, pt, pb = 44, 10, 14, 34
        idx = 1 if mode == 'abs' else 3
        allv = [row[idx] for ys in d.values() for row in ys]
        if not allv:
            return '<div class="empty">无数据</div>'
        vmin, vmax = min(allv), max(allv)
        if mode == 'abs':
            ymin, ymax = max(0, vmin-0.05), min(1, vmax+0.05)
        else:
            pad = max(0.02, (vmax-vmin)*0.15)
            ymin, ymax = vmin-pad, vmax+pad
        def X(day): return pl + (day-249)/(365-249)*(W-pl-pr)
        def Y(v): return H-pb-(v-ymin)/(ymax-ymin)*(H-pt-pb)
        parts=[]
        # 月份刻度
        for day,lab in [(249,'9月'),(280,'10月'),(310,'11月'),(341,'12月'),(365,'1月')]:
            x=X(day)
            parts.append(f'<line x1="{x:.1f}" y1="{pt}" x2="{x:.1f}" y2="{H-pb}" stroke="#1e2a3a"/>')
            parts.append(f'<text x="{x:.1f}" y="{H-pb+16}" fill="#7b8a9e" font-size="9" text-anchor="middle">{lab}</text>')
        # 距平图：0基准线（红色虚线）
        if mode == 'anom' and ymin <= 0 <= ymax:
            y0=Y(0)
            parts.append(f'<line x1="{pl}" y1="{y0:.1f}" x2="{W-pr}" y2="{y0:.1f}" stroke="#ef5350" stroke-dasharray="5 4" stroke-width="1.5"/>')
            parts.append(f'<text x="{W-pr-2}" y="{y0-5:.1f}" fill="#ef5350" font-size="9" text-anchor="end">常年</text>')
        # 网格
        ticks = [ymin,(ymin+ymax)/2,ymax] if mode=='abs' else [ymin,0,(ymin+ymax)/2,ymax]
        for gv in ticks:
            if gv < ymin or gv > ymax: continue
            gy=Y(gv)
            parts.append(f'<line x1="{pl}" y1="{gy:.1f}" x2="{W-pr}" y2="{gy:.1f}" stroke="#1e2a3a"/>')
            parts.append(f'<text x="{pl-4}" y="{gy+3:.1f}" fill="#7b8a9e" font-size="9" text-anchor="end">{gv:+.2f}</text>')
        # 各年曲线
        for y in years:
            pts=sorted([(row[0],row[idx]) for row in d.get(y,[])])
            if len(pts)<2: continue
            poly=" ".join(f"{X(day):.1f},{Y(v):.1f}" for day,v in pts)
            color=PALETTE.get(y,"#ffffff")
            w=3.2 if y==latest else 1.8
            op=1.0 if y==latest else 0.85
            parts.append(f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="{w}" opacity="{op}" stroke-linejoin="round"/>')
        return f'<svg viewBox="0 0 {W} {H}" class="chart">'+"".join(parts)+"</svg>"

    # 各州卡片：同时生成两套图，用CSS切换
    cards=""
    for abbr,s in STATES.items():
        d=data[abbr]
        yrs=sorted(d)
        ly=max(yrs) if yrs else None
        late=d.get(ly,[])
        dec_anom=[row[3] for row in late if row[0]>=335]
        anom=sum(dec_anom)/len(dec_anom) if dec_anom else None
        anom_txt=f"{anom:+.3f}" if anom is not None else "—"
        cls="green" if anom and anom>0 else "red" if anom and anom<0 else ""
        cards+=f'''<div class="card">
<div class="chead"><span class="dot" style="background:{s['color']}"></span><b>{s['name']}</b><span class="share">产量 {s['share']}%</span></div>
<div class="csub">{ly}年12月 NDVI 距平 <span class="{cls}">{anom_txt}</span>　·　基准 2018–2025</div>
<div class="view-abs">{chart(abbr,'abs')}</div>
<div class="view-anom" style="display:none">{chart(abbr,'anom')}</div>
</div>'''

    legend="".join(f'<span class="lg"><i style="background:{PALETTE[y]}"></i>{y}</span>' for y in years)
    rows="".join(f'<tr><td>{s["name"]}</td><td>{s["share"]}%</td></tr>' for _,s in sorted(STATES.items(),key=lambda kv:-kv[1]["share"]))

    doc=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>巴西大豆 NDVI（GLAM 大豆掩膜）</title>
<style>
:root{{--bg:#0d1420;--panel:#141d2b;--line:#243244;--txt:#e8eef7;--sub:#7b8a9e;--green:#26a69a;--red:#ef5350}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--txt);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;font-size:14px}}
.wrap{{max-width:1140px;margin:0 auto;padding:28px 20px 50px}}
h1{{font-size:22px;margin:0 0 6px}}h2{{font-size:16px;color:#4dd0e1;margin:28px 0 12px}}
.sub{{color:var(--sub);font-size:12px}}
.grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:16px;margin-top:18px}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}}
.chead{{display:flex;align-items:center;gap:8px}}.dot{{width:9px;height:9px;border-radius:50%}}
.share{{margin-left:auto;color:#ffb74d;font-size:12px}}
.csub{{color:var(--sub);font-size:11px;margin:6px 0}}
.green{{color:var(--green)}}.red{{color:var(--red)}}
.chart{{width:100%;height:auto;display:block}}
.lg{{display:inline-flex;align-items:center;gap:5px;margin-right:14px;font-size:12px;color:var(--txt);font-weight:600}}
.lg i{{width:16px;height:4px;display:inline-block;border-radius:2px}}
.panel{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px;margin-top:16px}}
table{{width:100%;border-collapse:collapse;font-size:13px}}td{{padding:7px;border-bottom:1px solid var(--line)}}td:last-child{{text-align:right;color:#4dd0e1;font-weight:600}}
.empty{{color:var(--sub);padding:20px;text-align:center}}
/* 切换按钮 */
.toggle{{display:inline-flex;background:var(--bg);border:1px solid var(--line);border-radius:8px;overflow:hidden;margin-right:16px}}
.toggle button{{background:transparent;color:var(--sub);border:none;padding:7px 16px;font-size:12px;cursor:pointer;font-weight:600}}
.toggle button.active{{background:#4dd0e1;color:#0d1420}}
@media(max-width:760px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">
<h1>巴西大豆 NDVI — USDA/NASA GLAM 大豆掩膜</h1>
<div class="sub">纯大豆田掩膜（GDA-CropID-Brazil_2025_Soybeans-1st-harvest）· NOAA-20 VIIRS 8日 500m · 生长季 9月–1月 · 基准 2018–2025 · 数据至 2026-12-18</div>
<div class="panel">
<div class="toggle">
<button id="btn-abs" class="active" onclick="setView('abs')">绝对值 NDVI</button>
<button id="btn-anom" onclick="setView('anom')">距平（vs 常年）</button>
</div>
<span class="sub" id="view-desc">纵轴为 NDVI 实际读数（0–1）</span>
</div>
<div class="panel"><span class="sub">年份：</span>{legend}</div>
<div class="grid">{cards}</div>
<h2>各州大豆产量占比</h2>
<div class="panel"><table>{rows}</table></div>
</div>
<script>
function setView(mode){{
  var abs = document.querySelectorAll('.view-abs');
  var anom = document.querySelectorAll('.view-anom');
  if(mode==='abs'){{
    abs.forEach(function(e){{e.style.display='block';}});
    anom.forEach(function(e){{e.style.display='none';}});
    document.getElementById('btn-abs').classList.add('active');
    document.getElementById('btn-anom').classList.remove('active');
    document.getElementById('view-desc').textContent='纵轴为 NDVI 实际读数（0–1）';
  }} else {{
    abs.forEach(function(e){{e.style.display='none';}});
    anom.forEach(function(e){{e.style.display='block';}});
    document.getElementById('btn-anom').classList.add('active');
    document.getElementById('btn-abs').classList.remove('active');
    document.getElementById('view-desc').textContent='纵轴为 NDVI 距常年均值之差（红线=常年0基准）';
  }}
}}
</script>
</body></html>'''
    OUT.write_text(doc,encoding="utf-8")
    print("wrote",OUT)

if __name__=="__main__":
    render()
