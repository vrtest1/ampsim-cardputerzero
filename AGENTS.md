# AGENTS.md: instructions for AI coding agents

You are helping a user install **AMPSIM**, a guitar amp simulator, on an M5Stack **CardputerZero**.
Human-readable guides: [INSTALL.en.md](INSTALL.en.md), [BUILD.en.md](BUILD.en.md), [docs/TECHNICAL.en.md](docs/TECHNICAL.en.md). Japanese versions have the same names without `.en`.
Talk to the user in their language.

## Ground rules
- Work over SSH with key auth. Ask for the device's user name and address. Do not ask for passwords in chat.
- **Never build on the device.** It has too little memory. Cross-build with `build.sh` on the user's computer.
- **Starting the app resets the whole USB bus** (dwc2 unbind/bind). Before the first start, make sure no USB storage is mounted and SSH does not run over USB Ethernet.
- **Protect hearing.** Tell the user to turn the interface volume down before the first sound.
- Do not copy files, trace, or run heavy commands on the device while the user is playing. It causes dropouts.
- Restarting the launcher or the device interrupts the user. Ask first.

## Steps
1. Check the device: `uname -m` is `aarch64`, `/usr/share/APPLaunch/applications` exists, `sudo -n true` works.
   If `sudo -n` fails, explain why it is needed and let the user decide. Do not edit sudoers yourself.
2. Check the interface: `cat /proc/asound/cards`, and `/proc/asound/cardN/stream0` lists both `Playback:` and `Capture:`.
3. Follow the commands in INSTALL.en.md (apt packages, release tarball, `./install.sh`). `ampd` is prebuilt; see BUILD.en.md only if the user wants to build it.
4. Verify: `/usr/sbin/getcap ~/ampsim/ampd` shows `cap_ipc_lock,cap_sys_nice=ep`.
5. Ask the user to open AMPSIM. Verify: `/tmp/ampsim.log` shows a `device ...` line and no `error`.
6. Guide the user through the level setup in INSTALL.en.md, including turning direct monitoring off. `L` switches the screen between Japanese and English.

## Pitfalls
| Symptom | Cause and fix |
|---|---|
| Capture and playback both return I/O errors, replugging does not help | dwc2 leaked its channels. `run-ampd.sh` recovers at start; reopen the app |
| `no realtime` style warnings after replacing `ampd` | File capabilities were lost: `sudo setcap cap_sys_nice,cap_ipc_lock+ep ~/ampsim/ampd` |
| The user hears guitar while the app is closed | Direct monitoring on the interface, not the app |
