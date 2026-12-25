#!/bin/bash
# CardputerZero 本体で実行する。~/ampsim に入れて、ランチャーに AMPSIM を登録する
set -e
say() { case "${LC_ALL:-${LC_MESSAGES:-$LANG}}" in ja*) echo "$1" ;; *) echo "$2" ;; esac; }
cd "$(dirname "$0")"; D=$HOME/ampsim; A=/usr/share/APPLaunch
[ "$(uname -m)" = aarch64 ] || { say "CardputerZero 本体で実行してください" "Run this on the CardputerZero itself"; exit 1; }
B=ampd; [ -f "$B" ] || B=build/ampd
[ -f "$B" ] || { say "ampd がありません。Release から取るか、build.sh で作ってください" "ampd is missing. Use the release package, or build it with build.sh"; exit 1; }
[ -d "$A/applications" ] || { say "$A がありません（公式のランチャーが必要です）" "$A not found (the official launcher is required)"; exit 1; }
pgrep -x ampd >/dev/null && { say "AMPSIM を終了してから実行してください" "Quit AMPSIM first"; exit 1; }
sudo -n true 2>/dev/null || { say "パスワードなしの sudo が必要です（USB の初期化と CPU の設定に使います）" "Passwordless sudo is required (to reset USB and set the CPU speed)"; exit 1; }
python3 -c "import pygame, numpy" 2>/dev/null || { say "先に: sudo apt install -y python3-pygame python3-numpy" "First run: sudo apt install -y python3-pygame python3-numpy"; exit 1; }
mkdir -p "$D/czui"
cp "$B" "$D/ampd.new"; mv "$D/ampd.new" "$D/ampd"
cp ampmain.py amp run-ampd.sh run-ampsim.sh "$D/"; cp czui/*.py "$D/czui/"
chmod +x "$D"/{ampd,amp,run-ampd.sh,run-ampsim.sh}
sudo setcap cap_sys_nice,cap_ipc_lock+ep "$D/ampd"      # 音の処理を優先させるため
sudo cp ampsim.png "$A/share/images/ampsim.png"
printf '[Desktop Entry]\nType=Application\nName=AMPSIM\nExec=%s\nIcon=share/images/ampsim.png\nTerminal=false\n' "$D/run-ampsim.sh" | sudo tee "$A/applications/ampsim.desktop" >/dev/null
sync; say "入りました。ランチャーに AMPSIM が出ないときは、本体を再起動してください" "Installed. If AMPSIM is not in the launcher, restart the device"
