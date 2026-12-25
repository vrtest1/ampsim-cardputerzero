#!/bin/bash
# Mac / Linux でクロスビルドする（zig を使用）。本体ではビルドしない（メモリが足りない）
#   JUCE の場所: 環境変数 JUCE（既定は ./JUCE）
#   build/libasound.so.2: 本体の /usr/lib/aarch64-linux-gnu/libasound.so.2 を写しておく
set -e
cd "$(dirname "$0")"; mkdir -p build
M=${JUCE:-JUCE}/modules
[ -d "$M" ] || { echo "JUCE がありません: git clone --depth 1 --branch 8.0.10 https://github.com/juce-framework/JUCE.git"; exit 1; }
[ -f build/libasound.so.2 ] || { echo "本体から build/libasound.so.2 を写してください（BUILD.md）"; exit 1; }
F=(-target aarch64-linux-gnu.2.36 -mcpu=cortex_a53 -O3 -std=c++17 -w -DNDEBUG=1 -DJUCE_GLOBAL_MODULE_SETTINGS_INCLUDED=1
   -DJUCE_STANDALONE_APPLICATION=1 -DJUCE_USE_CURL=0 -DJUCE_WEB_BROWSER=0 -DJUCE_MODULE_AVAILABLE_juce_core=1
   -DJUCE_MODULE_AVAILABLE_juce_audio_basics=1 -DJUCE_MODULE_AVAILABLE_juce_audio_formats=1 -DJUCE_MODULE_AVAILABLE_juce_dsp=1 -I"$M" -Isrc)
for m in juce_core juce_audio_basics juce_audio_formats juce_dsp; do
  [ -f build/$m.o ] || zig c++ "${F[@]}" -c "$M/$m/$m.cpp" -o build/$m.o &
done
[ -f build/ct.o ] || zig c++ "${F[@]}" -c "$M/juce_core/juce_core_CompilationTime.cpp" -o build/ct.o &
wait
zig c++ "${F[@]}" -s src/ampd.cpp build/*.o build/libasound.so.2 -lpthread -ldl -lrt -Wl,--allow-shlib-undefined -o build/ampd
echo "build/ampd OK"
