# Building from source

[日本語](BUILD.md) | **English**

The device does not have enough memory, so cross-build on a Mac or Linux computer. This was tested on macOS (Apple silicon) with zig 0.17.1.

```bash
brew install zig
git clone --depth 1 --branch 8.0.10 https://github.com/juce-framework/JUCE.git
mkdir -p build
scp USER@DEVICE:/usr/lib/aarch64-linux-gnu/libasound.so.2 build/
./build.sh          # -> build/ampd
```

If JUCE is somewhere else, use `JUCE=/path/to/JUCE ./build.sh`.

To install your build, run `./package.sh`, copy `build/ampsim-cardputerzero.tar.gz` to the device, extract it, and run `./install.sh`.

## Tests
| File | What it checks | Where it runs |
|---|---|---|
| `tests/tuning_test.py` | Note detection, keys, saved sounds, translations | Mac (needs pygame) |
| `tests/draw_test.py` | Partial redraws match full redraws pixel for pixel | Mac (needs pygame and numpy) |
| `tests/pick_test.sh` | Finding and choosing the audio device | Anywhere |
| `tests/tuner_test.cpp` | Pitch error (at most 1.6 cents with synthesized strings) | Anywhere |
| `tests/extra.cpp` `tests/render.cpp` `tests/level.cpp` | Boost and echo, CPU load, loudness | Link with JUCE |
| `tests/app_test.py` | End to end (needs an audio interface) | The device |
