#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全球主要油料作物 NDVI 季节性面板（USDA/NASA GLAM 作物掩膜口径）
----------------------------------------------------------------
覆盖：大豆(阿根廷/美国)、棕榈(印尼/马来)、菜籽(加拿大/欧洲/澳洲)、
      葵籽(乌克兰/俄罗斯/阿根廷/哈萨克斯坦) + 巴西大豆(单独面板)
数据源：NASA GLAM gettbl v4，VJ1 (NOAA-20 VIIRS 8日 500m)
掩膜：优先作物专用掩膜，无专用掩膜的用通用作物掩膜(面板标注)
输出：brazil_ndvi/global_oilseed_ndvi.html
提供【绝对值 / 距平】视图切换；按作物大类分组
"""

from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
GLAM = BASE / "data" / "glam_crops"
OUT = BASE / "global_oilseed_ndvi.html"

# 高对比度年份配色（2026最新加粗）
PALETTE = {
    2019: "#8e6fd0", 2020: "#ef5350", 2021: "#ff9800", 2022: "#ffee58",
    2023: "#66bb6a", 2024: "#26c6da", 2025: "#7e9cff", 2026: "#ff5c9d",
}

# 作物分组 → [(key, 显示名, 产量占比%, 掩膜口径, 起始月, 月数, 备注)]
GROUPS = {
    "大豆": [
        ("arg_soy", "阿根廷大豆", 11.5, "专用", 10, 6, "南美大豆掩膜覆盖阿根廷"),
        ("us_soy",  "美国大豆",   27.0, "专用", 4,  6, "USDA NASS 大豆掩膜"),
    ],
    "棕榈油": [
        ("id_palm", "印尼棕榈油", 45.0, "专用", 1, 12, "全球棕榈油掩膜，热带全年"),
        ("my_palm", "马来棕榈油", 20.0, "专用", 1, 12, "全球棕榈油掩膜，热带全年"),
    ],
    "菜籽": [
        ("ca_canola", "加拿大菜籽", 23.1, "专用", 5, 6, "加拿大春菜籽掩膜"),
        ("eu_canola", "欧洲菜籽",   21.5, "专用", 9, 10, "欧洲冬菜籽掩膜(法国)"),
        ("au_canola", "澳大利亚菜籽", 7.5, "专用", 5, 7, "澳洲菜籽掩膜"),
    ],
    "葵花籽": [
        ("ua_sun",  "俄乌葵籽·乌克兰", 23.0, "专用", 4, 6, "乌克兰葵籽专用掩膜"),
        ("ru_sun",  "俄乌葵籽·俄罗斯", 29.0, "通用", 4, 6, "通用作物掩膜(无葵籽专用)"),
        ("arg_sun", "阿根廷葵籽",      14.0, "通用", 11, 6, "通用作物掩膜(无葵籽专用)"),
        ("kz_sun",  "哈萨克斯坦葵籽",   2.0, "通用", 4, 6, "通用作物掩膜(无葵籽专用)"),
    ],
}

MONTH_NAMES = ["1月","2月","3月","4月","5月","6月","7月","8月","9月","10月","11月","12月"]


def load(key):
    """返回 [(season_year, mm, dd, sample, mean, anom), ...]
    season_year = 生长季起始年（跨年作物：mm<起始月的归到上一年，保证同一生长季是一条完整曲线）"""
    p = GLAM / f"{key}.csv"
    if not p.exists():
        return []
    # 取该作物的生长季起始月（tuple: key,name,share,mtype,sm,nm,note）
    sm = next(i[4] for grp in GROUPS.values() for i in grp if i[0] == key)
    lines = p.read_text(encoding="utf-8").splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("ORDINAL DATE,")), None)
    if start is None:
        return []
    out = []
    for l in lines[start+1:]:
        parts = l.split(",")
        if len(parts) < 10 or not parts[0][:4].isdigit():
            continue
        year = int(parts[0][:4])
        try:
            sample = float(parts[4]); mean = float(parts[6]); anom = float(parts[8])
        except ValueError:
            continue
        ds = parts[1]  # START DATE, 形如 2025-09-01
        try:
            yy, mm, dd = int(ds[:4]), int(ds[5:7]), int(ds[8:10])
        except Exception:
            continue
        # 跨年生长季：起始月之前的月份(次年年初)归属上一生长季
        season_year = year if mm >= sm else year - 1
        out.append((season_year, mm, dd, sample, mean, anom))
    return out


def pos_in_season(mm, dd, start_month):
    """相对生长季起点的月位置(0-based)，处理跨年"""
    if mm >= start_month:
        return (mm - start_month) + (dd - 1) / 30.0
    return (12 - start_month + mm) + (dd - 1) / 30.0


def build():
    # 载入所有作物
    allc = {}
    for grp, items in GROUPS.items():
        for key, name, share, mtype, sm, nm, note in items:
            allc[key] = {
                "name": name, "share": share, "mtype": mtype,
                "sm": sm, "nm": nm, "note": note, "grp": grp,
                "rows": load(key),
            }

    years = sorted({r[0] for c in allc.values() for r in c["rows"]})
    latest = max(years) if years else None

    def chart(key, c, mode):
        """mode='abs' / 'anom'"""
        idx = 3 if mode == "abs" else 5  # rows: (year,mm,dd,sample,mean,anom)
        by_year = {}
        for r in c["rows"]:
            pos = pos_in_season(r[1], r[2], c["sm"])
            by_year.setdefault(r[0], []).append((pos, r[idx]))
        W, H = 480, 230
        pl, pr, pt, pb = 40, 10, 12, 30
        allv = [v for ys in by_year.values() for _, v in ys]
        if not allv:
            return '<div class="empty">无数据</div>'
        vmin, vmax = min(allv), max(allv)
        if mode == "abs":
            ymin, ymax = max(0, vmin - 0.04), min(1, vmax + 0.04)
        else:
            pad = max(0.015, (vmax - vmin) * 0.15)
            ymin, ymax = vmin - pad, vmax + pad
        xmax = c["nm"]
        def X(pos): return pl + pos / xmax * (W - pl - pr)
        def Y(v): return H - pb - (v - ymin) / (ymax - ymin) * (H - pt - pb)
        parts = []
        # 月份刻度（生长季内每月）
        for k in range(0, c["nm"] + 1):
            lab = MONTH_NAMES[(c["sm"] - 1 + k) % 12]
            x = X(k)
            parts.append(f'<line x1="{x:.1f}" y1="{pt}" x2="{x:.1f}" y2="{H-pb}" stroke="#1e2a3a"/>')
            parts.append(f'<text x="{x:.1f}" y="{H-pb+14}" fill="#7b8a9e" font-size="9" text-anchor="middle">{lab}</text>')
        # 距平0基准线
        if mode == "anom" and ymin <= 0 <= ymax:
            y0 = Y(0)
            parts.append(f'<line x1="{pl}" y1="{y0:.1f}" x2="{W-pr}" y2="{y0:.1f}" stroke="#ef5350" stroke-dasharray="5 4" stroke-width="1.5"/>')
            parts.append(f'<text x="{W-pr-2}" y="{y0-5:.1f}" fill="#ef5350" font-size="9" text-anchor="end">常年</text>')
        # Y轴网格
        ticks = [ymin, (ymin + ymax) / 2, ymax] if mode == "abs" else [ymin, 0, (ymin + ymax) / 2, ymax]
        for gv in ticks:
            if gv < ymin or gv > ymax:
                continue
            gy = Y(gv)
            parts.append(f'<line x1="{pl}" y1="{gy:.1f}" x2="{W-pr}" y2="{gy:.1f}" stroke="#1e2a3a"/>')
            parts.append(f'<text x="{pl-4}" y="{gy+3:.1f}" fill="#7b8a9e" font-size="9" text-anchor="end">{gv:+.2f}</text>')
        # 各年曲线
        for y in years:
            pts = sorted(by_year.get(y, []))
            if len(pts) < 2:
                continue
            poly = " ".join(f"{X(pos):.1f},{Y(v):.1f}" for pos, v in pts)
            color = PALETTE.get(y, "#ffffff")
            w = 3.2 if y == latest else 1.8
            op = 1.0 if y == latest else 0.8
            parts.append(f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="{w}" opacity="{op}" stroke-linejoin="round"/>')
        return f'<svg viewBox="0 0 {W} {H}" class="chart">' + "".join(parts) + "</svg>"

    # 最新观测距平(按实际日期取最后3期均值)
    def latest_anom(c):
        rows = c["rows"]
        if not rows:
            return None
        # 用 (自然年, 月, 日) 排实际日期
        def realdate(r):
            sy, mm, dd = r[0], r[1], r[2]
            # 跨年作物：mm<起始月属于次年
            yy = sy if mm >= c["sm"] else sy + 1
            return (yy, mm, dd)
        ordered = sorted(rows, key=realdate)
        vals = [r[5] for r in ordered[-3:]]
        return sum(vals) / len(vals)

    cards = ""
    for grp, items in GROUPS.items():
        cards += f'<h2 class="grp-title">{grp}</h2><div class="grid">'
        for key, name, share, mtype, sm, nm, note in items:
            c = allc[key]
            anom = latest_anom(c)
            anom_txt = f"{anom:+.3f}" if anom is not None else "—"
            cls = "green" if anom and anom > 0 else "red" if anom and anom < 0 else ""
            tag = '<span class="tag-special">专用掩膜</span>' if mtype == "专用" else '<span class="tag-generic">通用掩膜</span>'
            syears = sorted({r[0] for r in c["rows"]})
            maxsy = max(syears) if syears else None
            if nm == 12:  # 全年生作物（棕榈）
                season_txt = f"{maxsy}年"
            else:
                season_txt = f"{maxsy}/{str(maxsy+1)[-2:]} 季"
            cards += f'''<div class="card">
<div class="chead"><b>{name}</b><span class="share">全球产量 {share}%</span></div>
<div class="csub">{tag} · {note}</div>
<div class="csub">{season_txt} 生长季最新 NDVI 距平 <span class="{cls}">{anom_txt}</span>　·　基准 2018–2025</div>
<div class="view-abs">{chart(key, c, 'abs')}</div>
<div class="view-anom" style="display:none">{chart(key, c, 'anom')}</div>
</div>'''
        cards += "</div>"

    legend = "".join(f'<span class="lg"><i style="background:{PALETTE[y]}"></i>{y}</span>' for y in years)

    doc = f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>全球油料作物 NDVI（GLAM 作物掩膜）</title>
<style>
:root{{--bg:#0d1420;--panel:#141d2b;--line:#243244;--txt:#e8eef7;--sub:#7b8a9e;--green:#26a69a;--red:#ef5350;--cyan:#4dd0e1}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--txt);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;font-size:14px}}
.wrap{{max-width:1160px;margin:0 auto;padding:28px 20px 50px}}
h1{{font-size:22px;margin:0 0 6px}}h2{{font-size:16px;color:var(--cyan);margin:28px 0 12px}}
h2.grp-title{{font-size:18px;color:#ffb74d;border-left:3px solid #ffb74d;padding-left:10px;margin-top:32px}}
.sub{{color:var(--sub);font-size:12px}}
.grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:16px;margin-top:16px}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}}
.chead{{display:flex;align-items:center;gap:8px}}
.share{{margin-left:auto;color:#ffb74d;font-size:12px}}
.csub{{color:var(--sub);font-size:11px;margin:6px 0}}
.green{{color:var(--green)}}.red{{color:var(--red)}}
.chart{{width:100%;height:auto;display:block}}
.lg{{display:inline-flex;align-items:center;gap:5px;margin-right:14px;font-size:12px;color:var(--txt);font-weight:600}}
.lg i{{width:16px;height:4px;display:inline-block;border-radius:2px}}
.panel{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px;margin-top:16px}}
.tag-special{{background:#1b3a3a;color:#4dd0e1;padding:1px 7px;border-radius:4px;font-size:10px}}
.tag-generic{{background:#3a3120;color:#ffb74d;padding:1px 7px;border-radius:4px;font-size:10px}}
.empty{{color:var(--sub);padding:20px;text-align:center}}
.toggle{{display:inline-flex;background:var(--bg);border:1px solid var(--line);border-radius:8px;overflow:hidden;margin-right:16px}}
.toggle button{{background:transparent;color:var(--sub);border:none;padding:7px 16px;font-size:12px;cursor:pointer;font-weight:600}}
.toggle button.active{{background:#4dd0e1;color:#0d1420}}
@media(max-width:760px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">
<h1>全球主要油料作物 NDVI — USDA/NASA GLAM 作物掩膜</h1>
<div class="sub">按作物专用掩膜(优先)统计 · NOAA-20 VIIRS 8日 500m · 生长季按各作物/半球设定 · 基准 2018–2025 · 数据至 2026-12-18</div>
<div class="panel">
<div class="toggle">
<button id="btn-abs" class="active" onclick="setView('abs')">绝对值 NDVI</button>
<button id="btn-anom" onclick="setView('anom')">距平（vs 常年）</button>
</div>
<span class="sub" id="view-desc">纵轴为 NDVI 实际读数（0–1）</span>
</div>
<div class="panel"><span class="sub">年份：</span>{legend}</div>
{cards}
<div class="panel sub" style="margin-top:28px;line-height:1.8">
<b>口径说明：</b><br>
· <b>专用掩膜</b>=GLAM 提供的作物专用地块掩膜（如大豆、菜籽、葵籽、棕榈油），只统计该作物种植区；<b>通用掩膜</b>=GLAM 无该国该作物专用掩膜时，退而使用 JRC-EC 全球作物掩膜(含所有作物)，<b>并非纯作物</b>，仅作趋势参考。<br>
· 俄乌葵籽拆为乌克兰(专用)与俄罗斯(通用)两图；阿根廷/哈萨克斯坦葵籽因 GLAM 无专用掩膜，用通用掩膜近似。<br>
· 产量占比为 USDA PSD / 各国机构 2025/26 年度全球份额约数；葵籽占比为估算。<br>
· NDVI 反映植被绿度，与单产正相关但非等价；过湿、病害、光照不足可能使 NDVI 高而产量受损。
</div>
</div>
<script>
function setView(mode){{
  var abs=document.querySelectorAll('.view-abs'), anom=document.querySelectorAll('.view-anom');
  if(mode==='abs'){{
    abs.forEach(function(e){{e.style.display='block';}});anom.forEach(function(e){{e.style.display='none';}});
    document.getElementById('btn-abs').classList.add('active');document.getElementById('btn-anom').classList.remove('active');
    document.getElementById('view-desc').textContent='纵轴为 NDVI 实际读数（0–1）';
  }} else {{
    abs.forEach(function(e){{e.style.display='none';}});anom.forEach(function(e){{e.style.display='block';}});
    document.getElementById('btn-anom').classList.add('active');document.getElementById('btn-abs').classList.remove('active');
    document.getElementById('view-desc').textContent='纵轴为 NDVI 距常年均值之差（红线=常年0基准）';
  }}
}}
</script>
</body></html>'''
    OUT.write_text(doc, encoding="utf-8")
    print("wrote", OUT, len(doc), "bytes")


if __name__ == "__main__":
    build()
