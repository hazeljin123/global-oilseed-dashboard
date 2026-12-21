#!/bin/bash
# 全球油料作物 NDVI + 土壤湿度面板一键更新：增量抓取 → 重建 → 自检
# 用相对路径，本地与 GitHub Actions 均可运行。
cd "$(dirname "$0")/.." || exit 1
PY="${PYTHON:-python3}"

echo "=== 1. 抓取 GLAM NDVI 新观测 ==="
$PY scripts/fetch_all.py

echo "=== 2. 抓取 NASA POWER 土壤湿度新观测 ==="
$PY scripts/fetch_soil.py

echo "=== 3. 重建面板 ==="
$PY scripts/build_dual.py
$PY scripts/build_soil.py

echo "=== 4. 产物自检 ==="
$PY scripts/validate.py || exit 1

echo "=== 5. 数据状态 ==="
cat data/fetch_state.json
echo ""
cat data/power_state.json
