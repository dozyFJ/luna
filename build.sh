#!/usr/bin/env bash
# Build the LUNA ISO into ./out
#   ./build.sh                 fast dev build (zstd)
#   LUNA_RELEASE=1 ./build.sh  release build (xz, smaller, slower)
set -euo pipefail
cd "$(dirname "$0")"
sudo rm -rf work
sudo LUNA_RELEASE="${LUNA_RELEASE:-0}" mkarchiso -v -w work -o out .
sudo chown -R "$(id -u):$(id -g)" out
ls -lh out
