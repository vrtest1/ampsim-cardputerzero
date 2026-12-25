# ソースから作る

**日本語** | [English](BUILD.en.md)

本体ではメモリが足りないので、Mac か Linux でクロスビルドします。確認したのは macOS（Apple シリコン）と zig 0.17.1 です。

```bash
brew install zig
git clone --depth 1 --branch 8.0.10 https://github.com/juce-framework/JUCE.git
mkdir -p build
scp ユーザー名@本体のアドレス:/usr/lib/aarch64-linux-gnu/libasound.so.2 build/
./build.sh          # → build/ampd
```

JUCE が別の場所にあるときは `JUCE=/path/to/JUCE ./build.sh` とします。

本体へ入れるときは、`./package.sh` で作った `build/ampsim-cardputerzero.tar.gz` を本体へ写し、展開して `./install.sh` を実行します。

## 試験
| ファイル | 内容 | 動かす場所 |
|---|---|---|
| `tests/tuning_test.py` | 音名の判定、キー操作、自分の音の保存、英訳 | Mac（pygame が必要） |
| `tests/draw_test.py` | 部分描画が全体描画と 1 画素も違わないこと | Mac（pygame、numpy が必要） |
| `tests/pick_test.sh` | 機器の自動検出と選択 | どこでも |
| `tests/tuner_test.cpp` | 音程検出の誤差（合成した弦で最大 1.6 セント） | どこでも |
| `tests/extra.cpp` `tests/render.cpp` `tests/level.cpp` | ブーストとエコー、負荷、音量 | JUCE とリンクする |
| `tests/app_test.py` | 通し試験（オーディオインターフェースが必要） | 本体 |
