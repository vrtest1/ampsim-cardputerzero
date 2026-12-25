# 入れ方

## 用意するもの
- CardputerZero（公式イメージ。SSH で入れること）
- 入力と出力の両方を持つ USB オーディオインターフェース。給電が足りないときは、5V 電源を CardputerZero につなぐ
- ギター、ヘッドホンかスピーカー

## 手順
1. `ampd`（音の処理）を用意する。[Releases](../../releases) にあればそれを使い、なければ [BUILD.md](BUILD.md) の手順で作る。このフォルダの直下か `build/` に置く
2. フォルダごと本体へ写す（JUCE とビルドの途中のファイルは不要）
   ```bash
   rsync -a --exclude JUCE --exclude .git --include build/ --include build/ampd --exclude 'build/*' ./ ユーザー名@本体のアドレス:ampsim-src/
   ```
3. 本体で実行する
   ```bash
   sudo apt install -y python3-pygame python3-numpy libcap2-bin
   cd ~/ampsim-src && ./install.sh
   ```
4. ランチャーで **AMPSIM** を開く

`install.sh` は `~/ampsim` にファイルを置き、`ampd` に優先実行の権限（`cap_sys_nice`、`cap_ipc_lock`）を付け、ランチャーに登録します。

**パスワードなしの sudo が必要です。** 起動のたびに、USB の初期化と CPU の速度設定に使います。

> ⚠️ 起動時に USB 全体を初期化するので、**USB につないだほかの機器（ストレージ、有線 LAN など）も数秒切れます**。USB ストレージは外しておいてください。

## 音の合わせ方
1. インターフェースの入力を楽器用（Hi-Z / Inst）にする
2. 強く弾いて Clip が点かないところまで、インターフェースの入力つまみを上げる
3. アプリの IN は 0dB のまま、OUT で音量を決める
4. **ダイレクトモニターを切る**（24c は Mix を Playback 側へ）。切らないと、生音が重なって聞こえる

## 困ったとき
| 症状 | 確かめること |
|---|---|
| 機器が見つからない | `cat /proc/asound/cards` に出ているか。給電は足りているか |
| 生音しか聞こえない | ダイレクトモニターが入ったままになっていないか |
| 音が切れる | `O` で 4 倍にする。裏で重い処理が動いていないか。記録は `/tmp/ampsim.log` |

## 消し方
`~/ampsim`、`~/.config/cardputerzero-ampsim`、`/usr/share/APPLaunch/applications/ampsim.desktop`、`/usr/share/APPLaunch/share/images/ampsim.png` を消します。
