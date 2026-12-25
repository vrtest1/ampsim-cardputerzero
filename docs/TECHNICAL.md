# しくみと、はまりどころ

**日本語** | [English](TECHNICAL.en.md)

## 信号の流れ
```text
入力 → ブースト → 回路（8 倍オーバーサンプリング） → ゲート → キャビネット（畳み込み） → エコー → リバーブ → 出力（リミッター）
```
- キャビネットの特性は録音ではなく、周波数の傾向から計算で作った最小位相の IR
- 歪みの `log cosh` と `tanh` は表引き。元の計算との差は、音のある区間で -121dB 以下
- 音の処理は `SCHED_FIFO` でコア 3 に固定し、画面とチューナーはコア 0〜2 で動かす

## dwc2 の USB とオーディオ
kernel 6.18 と PreSonus Studio 24c の組み合わせで起きた問題です。

**症状:** USB の音声ストリームを止めるたびに、`dmesg` に `dwc2_hc_halt() Channel can't be halted` が出てチャンネルが失われる。7 回ほどで録音も再生も I/O エラーになり、挿し直しても戻らない。

**対策:**
- ドライバを付け直すと戻る。`run-ampd.sh` が起動時に行う
  ```bash
  echo 3f980000.usb | sudo tee /sys/bus/platform/drivers/dwc2/unbind
  echo 3f980000.usb | sudo tee /sys/bus/platform/drivers/dwc2/bind
  ```
- 動作中はストリームを止めない。`stop_threshold` を `boundary` にして、音切れが起きたら `snd_pcm_forward` で位置だけ合わせ直す

## 音切れ
**確認できた原因:** 画面全体を毎秒約 9 回描くと、別のコアなのに音の計算が約 1.5 倍遅くなった（メモリの取り合いと推定）。変わった行だけを描くようにして、1 回の描画を 14.4ms から 2.4ms に減らした。

**残っている問題:** ほかの重い処理と重なると、まれに切れる。音のスレッドが約 8ms 待たされた記録も 1 回あるが、原因は特定できていない。

音切れは `/tmp/ampsim.log` に、時刻と段階ごとの最大時間つきで残る（アプリを開き直すと消える）。`ftrace` の開始と停止も音切れを起こしたので、調べるときは注意。

## 負荷
無音に近い入力のほうが重い。負荷は、弾いているときだけでなく無音でも測る。

## ampd のコマンド（標準入力）
| コマンド | 内容 |
|---|---|
| `preset 0..5` | Clean / KK / Angus / JIMI / Van / Thrash |
| `voice 0..4` | 回路: Clean / Thrash / Angus / JIMI / Van |
| `set gain 7` | ノブ（gain bass mid treble presence master gate reverb、0〜10） |
| `cab 0\|1` | 2x12 / 4x12 |
| `boost 量 音域` | 量 0〜10、音域 0 低め・1 中域・2 高域 |
| `echo 量 間隔 繰り返し` | 量 0〜10、間隔 50〜780ms、繰り返し 0〜10 |
| `in dB` `out dB` `mute 0\|1` | 入力、音量、消音 |
| `os 4\|8` `buf 2..8` | オーバーサンプリング、出力にためるブロック数 |
| `tuner 0\|1` `quit` | チューナー、終了 |
