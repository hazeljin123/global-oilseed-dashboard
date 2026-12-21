#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""增量抓取 NASA POWER (MERRA-2) 根区/表层土壤湿度日值。

策略（与 fetch_all.py 的 NDVI 增量逻辑一致）：
1. 探针请求读取 POWER 当前最新有效观测日（过滤 -999 填充值）
2. 与本地每序列 CSV 的最后日期比较
3. 有新观测 / 本地缺文件 / --force → 并发抓取，带 15 天重叠窗口合并（吸收数据修订）
4. 写 data/power_state.json

用法：
  python3 scripts/fetch_soil.py
  python3 scripts/fetch_soil.py --force
"""
import sys, json, time, urllib.request, urllib.parse, concurrent.futures
from pathlib import Path
from datetime import datetime, timedelta, timezone

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
import soil_config as S

OUT = BASE / "data" / "power"
STATE = BASE / "data" / "power_state.json"
CN_TZ = timezone(timedelta(hours=8))
FILL = -999.0
OUT.mkdir(parents=True, exist_ok=True)


def now_cn():
    return datetime.now(CN_TZ)


def ymd(d):
    return d.strftime("%Y%m%d")


def build_url(lat, lon, start, end):
    p = [("parameters", f"{S.PARAM},{S.PARAM2}"), ("community", "AG"),
         ("latitude", lat), ("longitude", lon), ("start", start), ("end", end),
         ("format", "JSON")]
    return S.API + "?" + urllib.parse.urlencode(p)


def fetch_json(url, timeout=90):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def parse_series(obj):
    """返回 {YYYYMMDD: (root, top)}，过滤填充值；空则视为失败。"""
    try:
        par = obj["properties"]["parameter"]
        root = par[S.PARAM]
        top = par.get(S.PARAM2, {})
    except (KeyError, TypeError):
        return {}
    out = {}
    for k, v in root.items():
        try:
            rv = float(v)
        except (ValueError, TypeError):
            continue
        if rv == FILL or rv < 0:
            continue
        try:
            tv = float(top.get(k, FILL))
        except (ValueError, TypeError):
            tv = FILL
        if tv == FILL or tv < 0:
            tv = rv  # 表层缺失则用根区值占位，避免整行丢弃
        out[k] = (round(rv, 4), round(tv, 4))
    return out


def fetch_point(lat, lon, start, end, retries=2):
    """带重试：判据是解析后非空，而非 HTTP 状态。"""
    url = build_url(lat, lon, start, end)
    for attempt in range(retries + 1):
        try:
            data = fetch_json(url)
            series = parse_series(data)
            if series:
                return series
        except Exception as e:
            if attempt == retries:
                print(f"    fetch error {lat},{lon}: {str(e)[:60]}")
        if attempt < retries:
            time.sleep(0.8 * (attempt + 1))
    return {}


def probe_latest():
    """读一个代表点最近 45 天，返回最新有效观测日 YYYYMMDD。"""
    end = now_cn().strftime("%Y%m%d")
    start = (now_cn() - timedelta(days=45)).strftime("%Y%m%d")
    s = fetch_point(-12.5, -56.0, start, end)
    return max(s) if s else None


def load_local(path):
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("date,"):
            continue
        parts = line.split(",")
        if len(parts) < 3:
            continue
        try:
            out[parts[0]] = (float(parts[1]), float(parts[2]))
        except ValueError:
            continue
    return out


def write_local(path, series):
    lines = ["date,GWETROOT,GWETTOP"]
    for k in sorted(series):
        r, t = series[k]
        lines.append(f"{k},{r},{t}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def fetch_one(task, latest, force=False):
    key, lat, lon, sm, nm, is_region = task
    out = OUT / f"{key}.csv"
    local = load_local(out)
    if not force and local and max(local) >= latest:
        return (key, "skip", len(local))
    start = "20180101" if (not local or force) else ymd(
        datetime.strptime(max(local), "%Y%m%d") - timedelta(days=15))
    series = fetch_point(lat, lon, start, latest)
    if not series:
        return (key, "error", len(local))
    local.update(series)  # 合并：新数据覆盖，历史保留
    write_local(out, local)
    return (key, "ok", len(local))


def main():
    force = "--force" in sys.argv
    latest = probe_latest()
    print(f"[probe] POWER 最新有效观测 = {latest}")
    if not latest:
        print("[abort] 无法获取 POWER 最新观测，跳过（数据保持原样）")
        sys.exit(2)

    tasks = S.all_coords()
    missing = sum(1 for k, *_ in tasks if not (OUT / f"{k}.csv").exists())
    print(f"[check] 共 {len(tasks)} 序列，本地缺 {missing} 个")

    ok = err = skip = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for key, status, n in ex.map(lambda t: fetch_one(t, latest, force), tasks):
            if status == "ok":
                ok += 1
            elif status == "error":
                err += 1
                print(f"  ERROR {key}")
            else:
                skip += 1
    print(f"[done] 抓取 {ok}，跳过 {skip}，失败 {err}")

    # 完整性：只要关键国家级序列有效且覆盖到最新观测窗口，就更新 state
    critical = [k for k, *_ in S.country_tasks()]
    good = sum(1 for k in critical if (OUT / f"{k}.csv").exists() and
               len(load_local(OUT / f"{k}.csv")) > 1000)
    if good >= len(critical) - 1:
        state = {"latest_obs": latest, "updated_at": now_cn().isoformat(timespec="seconds"),
                 "series": len(tasks)}
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[state] 已记录 latest_obs={latest}, 关键序列完好 {good}/{len(critical)}")
    else:
        print(f"[state] 关键序列仅 {good}/{len(critical)} 完好，未更新 state（下次重试）")


if __name__ == "__main__":
    main()
