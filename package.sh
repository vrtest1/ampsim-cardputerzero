#!/bin/bash
# 配布用の ampsim-cardputerzero.tar.gz を作る（build.sh のあとで）
set -e
cd "$(dirname "$0")"; N=ampsim-cardputerzero; T=$(mktemp -d); mkdir -p "$T/$N/czui"
cp build/ampd ampmain.py amp run-ampd.sh run-ampsim.sh install.sh ampsim.png LICENSE README.md README.en.md INSTALL.md INSTALL.en.md "$T/$N/"; cp czui/*.py "$T/$N/czui/"
chmod 755 "$T/$N"/{ampd,amp,*.sh}; chmod 644 "$T/$N"/{ampmain.py,ampsim.png,LICENSE,*.md} "$T/$N"/czui/*.py
COPYFILE_DISABLE=1 tar --uid 0 --gid 0 --uname root --gname root -C "$T" -czf "build/$N.tar.gz" "$N"; rm -r "$T"
tar tzvf "build/$N.tar.gz"
