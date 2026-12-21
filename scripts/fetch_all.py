#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""增量抓取全部 GLAM NDVI 数据（国家级 + 地区级）。

策略：
1. 用一个"探针"请求读取 GLAM 当前最新观测日期（END DATE 末行）
2. 与本地 state.json 记录的上次观测日期比较
3. 若有新观测（或 --force / 本地缺文件）→ 并发重抓全部国家级+地区级数据
4. 更新 state.json

用法：
  python3 scripts/fetch_all.py            # 增量：有新数据才抓
  python3 scripts/fetch_all.py --force    # 强制全量重抓
"""
import sys, json, re, urllib.request, urllib.parse, concurrent.futures
from pathlib import Path
from datetime import datetime

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
import crops_config as C

OUTC = BASE / "data" / "glam_crops"
OUTR = BASE / "data" / "glam_regions"
STATE = BASE / "data" / "fetch_state.json"
API = "https://glam1.gsfc.nasa.gov/api/gettbl/v4"

for d in (OUTC, OUTR):
    d.mkdir(parents=True, exist_ok=True)


def build_url(mask, ids, sm, nm, years=None):
    years = years or C.YEARS
    p = [("version", "v17.1"), ("sat", "VJ1"), ("mask", mask), ("shape", "ADM"),
         ("ids", ids), ("ts_type", "seasonal")]
    p += [("years", str(y)) for y in years]
    p += [("start_month", str(sm)), ("num_months", str(nm)), ("format", "csv")]
    return API + "?" + urllib.parse.urlencode(p)


def fetch_text(url, timeout=90):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def probe_latest():
    """读探针数据末尾 END DATE，返回 (最新观测日期, Created时间)。失败返回 (None, None)"""
    url = build_url(C.MASK["soy_br"], "28430", 9, 5, years=[2026])
    try:
        txt = fetch_text(url, timeout=60)
    except Exception as e:
        print(f"[probe] 探测失败: {str(e)[:80]}")
        return None, None
    lines = [l for l in txt.splitlines() if l[:4].isdigit()]
    latest = lines[-1].split(",")[2] if lines else None  # END DATE
    m = re.search(r"Created on ([\d\-: ]+)", txt)
    created = m.group(1).strip() if m else None
    return latest, created


def fetch_one(task, force=False):
    key, mask, ids, sm, nm, is_region = task
    out = (OUTR if is_region else OUTC) / f"{key}.csv"
    if out.exists() and not force:
        return (key, "skip", "")
    try:
        txt = fetch_text(build_url(mask, ids, sm, nm))
        out.write_text(txt, encoding="utf-8")
        n = sum(1 for l in txt.splitlines() if l[:4].isdigit())
        return (key, "ok", f"{n}行")
    except Exception as e:
        return (key, "error", str(e)[:60])


def main():
    force = "--force" in sys.argv
    latest, created = probe_latest()
    print(f"[probe] GLAM 最新观测={latest} Created={created}")
    if latest is None:
        print("[abort] 无法获取 GLAM 最新观测，跳过本次更新（数据保持原样）")
        sys.exit(2)

    state = {}
    if STATE.exists():
        try:
            state = json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:
            state = {}
    prev = state.get("latest_obs")

    # 判断是否需要更新
    need = force or latest != prev
    missing = 0
    tasks = [(k, m, i, s, n, False) for k, m, i, s, n in C.country_tasks()]
    tasks += [(k, m, i, s, n, True) for k, m, i, s, n in C.region_tasks()]
    for key, mask, ids, sm, nm, is_region in tasks:
        out = (OUTR if is_region else OUTC) / f"{key}.csv"
        if not out.exists():
            missing += 1
    if missing:
        need = True
        print(f"[check] 本地缺 {missing} 个文件，触发抓取")

    if not need:
        print(f"[skip] 无新观测（仍是 {latest}），面板数据已是最新")
        return

    print(f"[update] {'强制' if force else '检测到新观测'} → 重抓 {len(tasks)} 个序列")
    ok = err = 0
    # need=True 时必须覆盖重抓（否则文件已存在会被 skip，数据不更新）
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for key, status, msg in ex.map(lambda t: fetch_one(t, True), tasks):
            if status == "ok":
                ok += 1
            elif status == "error":
                err += 1
                print(f"  ERROR {key}: {msg}")
    print(f"[done] 成功 {ok}，失败 {err}")

    if err == 0:
        state = {"latest_obs": latest, "created": created,
                 "updated_at": datetime.now().astimezone().isoformat(timespec="seconds")}
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[state] 已记录 latest_obs={latest}")
    else:
        print("[state] 有失败项，未更新 state（下次重试）")


if __name__ == "__main__":
    main()
