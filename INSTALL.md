# 入れ方

**日本語** | [English](INSTALL.en.md)

## 用意するもの
- CardputerZero（公式イメージ。SSH で入れること）
- 入力と出力の両方を持つ USB オーディオインターフェース。給電が足りずに起動しない機器（MOTU M2 など）は、電源付きの USB ハブを間に入れる
- ギター、ヘッドホンかスピーカー

## 手順
CardputerZero 本体（SSH かターミナル）で実行します。
```bash
sudo apt install -y python3-pygame python3-numpy libcap2-bin
curl -LO https://github.com/vrtest1/ampsim-cardputerzero/releases/latest/download/ampsim-cardputerzero.tar.gz
tar xzf ampsim-cardputerzero.tar.gz
cd ampsim-cardputerzero && ./install.sh
```
終わったら、ランチャーで **AMPSIM** を開きます。画面が英語のときは `L` で日本語になります。音の処理（`ampd`）はビルド済みです。自分で作る場合は [BUILD.md](BUILD.md) を見てください。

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
| 機器が見つからない | `cat /proc/asound/cards` に出ているか。機器の電源は入っているか。入らなければ電源付きの USB ハブを使う。つないだら `Enter` でやり直す |
| 生音しか聞こえない | ダイレクトモニターが入ったままになっていないか |
| 弾いていないのに「サー」が出たり消えたりする | `GATE` を 3.0 前後まで、0.5 ずつ上げる |
| 音が切れる | `O` で 4 倍にする。裏で重い処理が動いていないか。記録は `/tmp/ampsim.log` |

## 消し方
`~/ampsim`、`~/.config/cardputerzero-ampsim`、`/usr/share/APPLaunch/applications/ampsim.desktop`、`/usr/share/APPLaunch/share/images/ampsim.png` を消します。
