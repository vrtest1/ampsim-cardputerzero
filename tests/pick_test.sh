#!/bin/bash
# 機器の選択だけを、偽の /proc/asound で試す（USB にも音にも触らない）
R=$(dirname "$0")/run-ampd.sh; [ -f "$R" ] || R=$(dirname "$0")/../run-ampd.sh
T=$(mktemp -d); trap 'rm -r "$T"' EXIT; fail=0
mk() { mkdir -p "$T/$1/card$2"; echo "$3" >"$T/$1/card$2/id"; echo 1234:5678 >"$T/$1/card$2/usbid"; printf '%s at usb-3f980000.usb-1.%s, high speed : USB Audio\n\n%b' "$4" "$2" "$5" >"$T/$1/card$2/stream0"; }
both='Playback:\nCapture:\n'
mk one 2 S24c "PreSonus Studio 24c" "$both"; mk one 3 DAC "Some DAC" 'Playback:\n'
mk two 2 S24c "PreSonus Studio 24c" "$both"; mk two 3 M2 "MOTU M2" "$both"; mkdir -p "$T/none/card1"
t() { local want=$1 set=$2 in=$3; shift 3; got=$(printf '%s' "$in" | AMPSIM_PROC="$T/$set" "$R" "$@" | tail -1); [ "$got" = "$want" ] && echo "PASS $set $*" || { echo "FAIL $set $*: $got"; fail=1; }; }
t 'device S24c|1|PreSonus Studio 24c' one '' --meter &
t 'device M2|2|MOTU M2' two $'M2\n' --meter &
t 'device M2|2|MOTU M2' two '' --meter --card M2 &
t 'device S24c|2|PreSonus Studio 24c' two $'S24c\n' --meter --card M2 --ask &
t 'device S24c|2|PreSonus Studio 24c' two $'S24c\n' --meter --card GONE &
t 'device S24c|2|PreSonus Studio 24c' two '' &
t 'error no USB audio device' none '' --meter &
wait
