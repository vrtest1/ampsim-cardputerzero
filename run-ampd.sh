#!/bin/bash
# USB を初期化し、USB オーディオ機器を探して ampd を動かす。CPU は動作中だけ最高速に固定する。
# 使い方: run-ampd.sh [--meter] [--card ID] [--ask]
#   入力と出力の両方を持つ USB 機器を自動で使う。複数あるときは --card の機器、なければ
#   --meter（画面あり）なら一覧を出して標準入力から ID を受け取り、画面なしなら最初の機器を使う。--ask は必ず聞く
B=/sys/bus/platform/drivers/dwc2; U=3f980000.usb; G=/sys/devices/system/cpu/cpufreq/policy0/scaling_governor
opts=(); want=""; ask=""; meter=""
while [ $# -gt 0 ]; do
  case "$1" in --card) want=$2; shift ;; --ask) ask=1 ;; --meter) meter=1; opts+=(--meter) ;; esac; shift
done
ids=(); names=()
scan() {
  ids=(); names=()
  local d n
  for d in ${AMPSIM_PROC:-/proc/asound}/card[0-9]*; do
    [ -f "$d/usbid" ] && grep -q '^Playback:' "$d/stream0" 2>/dev/null && grep -q '^Capture:' "$d/stream0" || continue
    n=$(head -1 "$d/stream0"); ids+=("$(cat "$d/id")"); names+=("${n%% at usb-*}")
  done
}
if [ -z "$AMPSIM_PROC" ]; then       # AMPSIM_PROC は選択の試験用（一覧だけ差し替え、USB には触らない）
  old=$(cat $G); trap 'echo "$old" | sudo -n tee $G >/dev/null' EXIT
  echo $U | sudo -n tee $B/unbind >/dev/null; sleep 1; echo $U | sudo -n tee $B/bind >/dev/null
fi
for i in $(seq 40); do scan; [ ${#ids[@]} -gt 0 ] && break; sleep 0.25; done
[ ${#ids[@]} -gt 0 ] || { echo "error no USB audio device"; exit 1; }
sleep 1.5; scan                       # 2 台目以降が現れるのを待つ
pick=""
if [ ${#ids[@]} -eq 1 ]; then pick=0
else
  [ -z "$ask" ] && for i in "${!ids[@]}"; do [ "${ids[$i]}" = "$want" ] && pick=$i; done
  if [ -z "$pick" ] && [ -n "$meter" ]; then
    for i in "${!ids[@]}"; do echo "choice ${ids[$i]}|${names[$i]}"; done
    echo choose; read -r want || exit 1
    for i in "${!ids[@]}"; do [ "${ids[$i]}" = "$want" ] && pick=$i; done
  fi
  pick=${pick:-0}
fi
echo "device ${ids[$pick]}|${#ids[@]}|${names[$pick]}"
[ -n "$AMPSIM_PROC" ] && exit 0
echo performance | sudo -n tee $G >/dev/null
"$(dirname "$0")/ampd" "hw:CARD=${ids[$pick]}" "${opts[@]}"
