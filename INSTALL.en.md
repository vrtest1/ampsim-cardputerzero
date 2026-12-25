# Installing

[日本語](INSTALL.md) | **English**

## What you need
- A CardputerZero running the official image
- A USB audio interface with both input and output. If it does not power up (as with the MOTU M2), put a self-powered USB hub in between
- A guitar, and headphones or speakers

## Steps
Run these on the CardputerZero, over SSH or in its terminal.
```bash
sudo apt install -y python3-pygame python3-numpy libcap2-bin
curl -LO https://github.com/vrtest1/ampsim-cardputerzero/releases/latest/download/ampsim-cardputerzero.tar.gz
tar xzf ampsim-cardputerzero.tar.gz
cd ampsim-cardputerzero && ./install.sh
```
Then open **AMPSIM** from the launcher. The audio engine (`ampd`) is prebuilt. To build it yourself, see [BUILD.en.md](BUILD.en.md).

`install.sh` puts the files in `~/ampsim`, lets `ampd` run with real-time priority (`cap_sys_nice`, `cap_ipc_lock`), and adds the app to the launcher.

**Passwordless sudo is required.** The app uses it at every start to reset USB and set the CPU speed.

> ⚠️ Starting the app resets the whole USB bus, so **every other USB device, such as storage or wired Ethernet, disconnects for a few seconds**. Remove USB storage first.

## Setting the levels
1. Set the interface input to instrument (Hi-Z / Inst)
2. Turn up the interface's input knob as far as you can without lighting the clip light when you play hard
3. Leave IN at 0 dB in the app, and set the volume with OUT
4. **Turn direct monitoring off** (on the 24c, turn Mix toward Playback). Otherwise you hear the dry guitar on top of the amp

## Troubleshooting
| Symptom | Check |
|---|---|
| No audio device | Is it listed in `cat /proc/asound/cards`? Is the interface powered on? If not, use a self-powered USB hub. Press `Enter` to retry once it is connected |
| You only hear the dry guitar | Is direct monitoring still on? |
| A hiss comes and goes while you are not playing | Raise `GATE` in steps of 0.5, to around 3.0 |
| Dropouts | Press `O` for 4x. Is something else running? The log is `/tmp/ampsim.log` |

## Uninstalling
Delete `~/ampsim`, `~/.config/cardputerzero-ampsim`, `/usr/share/APPLaunch/applications/ampsim.desktop` and `/usr/share/APPLaunch/share/images/ampsim.png`.
