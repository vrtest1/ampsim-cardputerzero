# How it works, and pitfalls

[日本語](TECHNICAL.md) | **English**

## Signal path
```text
input → boost → amp circuit (8x oversampled) → gate → cabinet (convolution) → echo → reverb → output (limiter)
```
- The cabinets are not recordings. They are minimum-phase impulse responses calculated from typical frequency curves
- `log cosh` and `tanh` in the distortion use lookup tables. In the audible sections, the difference from the exact math is -121 dB or less
- The audio thread runs as `SCHED_FIFO` pinned to core 3. The screen and the tuner use cores 0 to 2

## dwc2 USB and audio
This happened with kernel 6.18 and a PreSonus Studio 24c.

**Symptom:** each time a USB audio stream stops, `dmesg` shows `dwc2_hc_halt() Channel can't be halted` and a host channel is lost. After about 7 stops, capture and playback both return I/O errors, and replugging does not help.

**Workaround:**
- Rebinding the driver recovers it. `run-ampd.sh` does this at every start
  ```bash
  echo 3f980000.usb | sudo tee /sys/bus/platform/drivers/dwc2/unbind
  echo 3f980000.usb | sudo tee /sys/bus/platform/drivers/dwc2/bind
  ```
- The stream is never stopped while the app runs. `stop_threshold` is set to `boundary`, and after a dropout only the position is corrected with `snd_pcm_forward`

## Dropouts
**Confirmed cause:** redrawing the whole screen about 9 times a second made the audio processing about 1.5 times slower, even though it runs on another core. The likely reason is contention for shared memory. The app now draws only the rows that changed, which cut one redraw from 14.4 ms to 2.4 ms of CPU time.

**Still open:** heavy work elsewhere on the device can occasionally cause a dropout. The audio thread was also once recorded waiting for about 8 ms, and the cause was not found.

Each dropout is logged in `/tmp/ampsim.log` with the time and the longest duration of each stage. The log is cleared when the app is reopened. Starting and stopping `ftrace` caused dropouts too, so be careful when investigating.

## CPU load
Near-silent input costs more than playing does. Measure the load in silence too.

## ampd commands (standard input)
| Command | Meaning |
|---|---|
| `preset 0..5` | Clean / KK / Angus / JIMI / Van / Thrash |
| `voice 0..4` | Circuit: Clean / Thrash / Angus / JIMI / Van |
| `set gain 7` | Knobs: gain bass mid treble presence master gate reverb, 0 to 10 |
| `cab 0\|1` | 2x12 / 4x12 |
| `boost AMOUNT BAND` | Amount 0 to 10. Band 0 low, 1 mid, 2 high |
| `echo AMOUNT MS REPEATS` | Amount 0 to 10, 50 to 780 ms, repeats 0 to 10 |
| `in dB` `out dB` `mute 0\|1` | Input gain, volume, mute |
| `os 4\|8` `buf 2..8` | Oversampling, number of queued output blocks |
| `tuner 0\|1` `quit` | Tuner, quit |
