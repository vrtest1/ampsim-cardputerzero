# ampsim-cardputerzero

**CardputerZero をギターアンプにする**アプリです。USB オーディオインターフェースにギターをつなぐと、10 種類の音、チューナー、自分の音作りが本体だけで使えます。

![メイン画面](docs/images/main.png)

- 48kHz、64 サンプル単位で処理。出力の待ちは約 4 ミリ秒
- 歪みは 8 倍オーバーサンプリング（4 倍にも切り替え可）
- USB オーディオ機器は自動検出。複数あるときは画面で選択
- 音の処理は C++、画面は Python（pygame）

👉 **入れ方: [INSTALL.md](INSTALL.md)** ／ **ソースから作る: [BUILD.md](BUILD.md)** ／ **しくみと、はまりどころ: [docs/TECHNICAL.md](docs/TECHNICAL.md)**

🤖 **AI エージェント（Claude Code など）に任せる場合:** 「このリポジトリの [AGENTS.md](AGENTS.md) に従って入れて」と頼んでください。

## 画面

| 2 ページ目（回路・ブースト・エコー） | チューナー | 自分の音を保存 |
|---|---|---|
| ![2ページ目](docs/images/page2.png) | ![チューナー](docs/images/tuner.png) | ![保存](docs/images/save.png) |

## 音

| キー | 名前 | 傾向 |
|---|---|---|
| `1` | Clean | きれいな音。スプリング風リバーブ |
| `2` | Thrash | 低音を締めた深い歪み |
| `3` | KK | さらに深く歪むスラッシュメタル |
| `4` | Angus | 古いロック。弾く強さで歪みが変わる |
| `5` | JIMI | ファズ |
| `6` | Van | なめらかな歪みと薄いエコー |
| `7` | RB | 歪みを控えめにした 70 年代ハードロック |
| `8` `9` `0` | BLUES / ROCK / LEAD | **自分の音で上書きできる場所** |

どれも実機のアンプを測ったものではなく、設定の傾向をもとに作った「それ風」の音です。

## 操作

| キー | 働き |
|---|---|
| `1`〜`0` / `Tab` | 音の切り替え |
| `Z` `C` | ノブ・IN・OUT を選ぶ |
| `F` `X` | 値を変える（長押しで連続） |
| `Fn`+`S` / `Fn`+`D` | 音量を下げる / 上げる |
| `P` | 2 ページ目（回路、キャビネット、ブースト、エコー） |
| `S` / `N` | 自分の音として `8` `9` `0` に保存 / 名前を変える |
| `T` | チューナー（レギュラー、半音下げ、1 音下げ、ドロップ D・C・B。基準 430〜450Hz） |
| `R` / `Backspace` | 初期化 / この音だけ初期値に戻す（白い点が初期位置） |
| `Space` | 消音 |
| `O` / `D` | 音質 8 倍・4 倍 / 機器を選び直す |
| `H` / `Esc` 2 回 | ヘルプ / 終了 |

## 動作確認した環境

- CardputerZero Lite（Raspberry Pi CM0）、Debian 13 ベースの公式イメージ、kernel 6.18
- PreSonus Studio 24c（In 1 にギター）

負荷は音の処理用の 1 コアに対して 52〜69%（8 倍、10 音）です。

**まだ確認していないこと:** 24c 以外のオーディオインターフェース、電池だけで使ったときの持ち時間、演奏中に USB を抜いたときの動き。
**分かっている問題:** 本体で重い処理が重なると、まれに音が切れます（[詳細](docs/TECHNICAL.md#音切れ)）。

## 構成

```text
ampmain.py        画面（pygame）。ampd を起動し、標準入出力でやり取りする
czui/             CardputerZero の画面・キーボード・電池の表示
src/              音の処理。ampd.cpp（ALSA 入出力）、AmpEngine.h（アンプ）、Tuner.h（音程の検出）など
run-ampd.sh       USB の初期化と機器の検出をして ampd を動かす
amp               画面なしで使うコマンド
install.sh        本体に入れて、ランチャーに登録する
build.sh          Mac / Linux でのクロスビルド
package.sh        配布用のファイルを作る
tests/            試験
```

## English summary

A real-time guitar amp simulator for the **M5Stack CardputerZero** (Raspberry Pi CM0) with a USB audio interface.

- 5 amp circuits, 10 sounds (3 user slots), 2 cabinets, boost, tape echo, reverb, noise gate, and a tuner with drop tunings
- 48 kHz, 64-sample blocks, about 4 ms of queued output, 8x oversampling; 52–69 % of one Cortex-A53 core
- C++ audio daemon (JUCE DSP, direct ALSA, `SCHED_FIFO` on its own core) and a pygame UI that redraws only the rows that changed
- Works around a `dwc2` USB host problem where every audio stream stop leaks a channel; see [docs/TECHNICAL.md](docs/TECHNICAL.md)

Tested only with a PreSonus Studio 24c. The UI is in Japanese.

## ライセンス

**GNU AGPLv3**（[LICENSE](LICENSE)）。音の処理に [JUCE](https://juce.com) 8（AGPLv3 / 商用のデュアルライセンス）を使っているためです。JUCE 本体はこのリポジトリに含みません。

非公式の個人プロジェクトです。M5Stack、PreSonus、アンプやギターのメーカー、アーティストとは関係ありません。音の名前は傾向を表すためのものです。

⚠️ 最初は音量を下げてから試してください。ヘッドホンでは特に注意してください。
