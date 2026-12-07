#!/usr/bin/env bash
# Build the luna-core package and the [luna] pacman repo into ./repo
#   tools/build-repo.sh                      version = latest git tag (or 0)
#   LUNA_VERSION=2026.12.07 tools/build-repo.sh
# ./repo then holds what a GitHub release publishes: luna.db, luna.files and the package.
set -euo pipefail
cd "$(dirname "$0")/.."

ver=${LUNA_VERSION:-$(git describe --tags --abbrev=0 2>/dev/null || true)}
ver=${ver#v}; ver=${ver:-0}
[[ $ver =~ ^[0-9A-Za-z._+]+$ ]] || { echo "bad version: $ver" >&2; exit 1; }

rm -rf repo pkg/luna-core/src pkg/luna-core/pkg
mkdir -p repo
(cd pkg/luna-core && LUNA_VERSION=$ver PKGDEST="$PWD/../../repo" makepkg -f --nodeps --noconfirm)
repo-add -q repo/luna.db.tar.gz repo/*.pkg.tar.zst
# real files instead of repo-add's symlinks: release assets can't be symlinks
for f in luna.db luna.files; do rm -f "repo/$f"; cp "repo/$f.tar.gz" "repo/$f"; done
rm -rf pkg/luna-core/src pkg/luna-core/pkg
echo "repo: luna-core $ver"; ls -l repo
