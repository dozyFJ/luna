#!/usr/bin/env bash
# Build the LUNA ISO. Output goes to ./out
set -euo pipefail
cd "$(dirname "$0")"
sudo rm -rf work
sudo mkarchiso -v -w work -o out .
sudo chown -R "$(id -u):$(id -g)" out
ls -lh out
