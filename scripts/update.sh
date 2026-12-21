#!/bin/bash
# 全球油料作物 NDVI 面板一键更新：增量抓 GLAM 数据 → 重建面板
# 用相对路径，本地与 GitHub Actions 均可运行。
cd "$(dirname "$0")/.." || exit 1
PY="${PYTHON:-python3}"

echo "=== 1. 检查并抓取 GLAM 新观测 ==="
$PY scripts/fetch_all.py

echo "=== 2. 重建面板 ==="
$PY scripts/build_dual.py

echo "=== 3. 数据状态 ==="
cat data/fetch_state.json
