#!/bin/bash
# CardputerZero 本体で実行する。~/ampsim に入れて、ランチャーに AMPSIM を登録する
set -e
cd "$(dirname "$0")"; D=$HOME/ampsim; A=/usr/share/APPLaunch
[ "$(uname -m)" = aarch64 ] || { echo "CardputerZero 本体で実行してください"; exit 1; }
B=ampd; [ -f "$B" ] || B=build/ampd
[ -f "$B" ] || { echo "ampd がありません。Release から取るか、build.sh で作ってください"; exit 1; }
[ -d "$A/applications" ] || { echo "$A がありません（公式のランチャーが必要です）"; exit 1; }
pgrep -x ampd >/dev/null && { echo "AMPSIM を終了してから実行してください"; exit 1; }
sudo -n true 2>/dev/null || { echo "パスワードなしの sudo が必要です（USB の初期化と CPU の設定に使います）"; exit 1; }
python3 -c "import pygame, numpy" 2>/dev/null || { echo "先に: sudo apt install -y python3-pygame python3-numpy"; exit 1; }
mkdir -p "$D/czui"
cp "$B" "$D/ampd.new"; mv "$D/ampd.new" "$D/ampd"
cp ampmain.py amp run-ampd.sh run-ampsim.sh "$D/"; cp czui/*.py "$D/czui/"
chmod +x "$D"/{ampd,amp,run-ampd.sh,run-ampsim.sh}
sudo setcap cap_sys_nice,cap_ipc_lock+ep "$D/ampd"      # 音の処理を優先させるため
sudo cp ampsim.png "$A/share/images/ampsim.png"
printf '[Desktop Entry]\nType=Application\nName=AMPSIM\nExec=%s\nIcon=share/images/ampsim.png\nTerminal=false\n' "$D/run-ampsim.sh" | sudo tee "$A/applications/ampsim.desktop" >/dev/null
sync; echo "入りました。ランチャーに AMPSIM が出ないときは、本体を再起動してください"
