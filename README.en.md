# ampsim-cardputerzero

[日本語](README.md) | **English**

**Turn a CardputerZero into a guitar amp.** Plug your guitar into a USB audio interface, and you get 10 sounds, a tuner, and your own presets on the device itself.

![Main screen](docs/images/en/main.png)

- 48 kHz, processed in 64-sample blocks, with about 4 ms of queued output
- 8x oversampled distortion (can be switched to 4x)
- Finds the USB audio interface automatically, and lets you choose when there are several
- C++ audio engine, Python (pygame) screen
- English and Japanese screens. Press `L` to switch

👉 **[Install](INSTALL.en.md)** / **[Build from source](BUILD.en.md)** / **[How it works, and pitfalls](docs/TECHNICAL.en.md)**

🤖 **Using an AI agent such as Claude Code?** Ask it to "install this by following [AGENTS.md](AGENTS.md)".

## Screens

| Page 2: amp, cabinet, boost, echo | Tuner | Saving your own sound |
|---|---|---|
| ![Page 2](docs/images/en/page2.png) | ![Tuner](docs/images/en/tuner.png) | ![Save](docs/images/en/save.png) |

## Sounds

| Key | Name | Character |
|---|---|---|
| `1` | Clean | Clean, with a spring-style reverb |
| `2` | Thrash | Heavy distortion with a tight low end |
| `3` | KK | Even heavier, for thrash metal |
| `4` | Angus | Vintage rock that responds to how hard you play |
| `5` | JIMI | Fuzz |
| `6` | Van | Smooth distortion with a light echo |
| `7` | RB | 70s hard rock with less distortion |
| `8` `9` `0` | BLUES / ROCK / LEAD | **Slots you can overwrite with your own sounds** |

These are approximations based on typical settings. They were not measured from real amplifiers.

## Controls

| Key | Action |
|---|---|
| `1` to `0` / `Tab` | Choose a sound |
| `Z` `C` | Select a knob, IN or OUT |
| `F` `X` | Change the value (hold to repeat) |
| `Fn`+`S` / `Fn`+`D` | Volume down / up |
| `P` | Page 2 (amp, cabinet, boost, echo) |
| `S` / `N` | Save as your own sound in `8` `9` `0` / rename it |
| `T` | Tuner: standard, half step down, whole step down, drop D, C and B, with A = 430 to 450 Hz |
| `R` / `Backspace` | Reset menu / reset this sound (white dots mark the default positions) |
| `Space` | Mute |
| `O` / `D` | Quality 8x or 4x / choose the audio device again |
| `L` | 日本語 / English |
| `H` / `Esc` twice | Help / quit |

The first language follows the system setting: Japanese if `LANG` is Japanese, otherwise English.

## If a faint hiss comes and goes

A hiss that appears now and then while you are not playing means that noise is opening the noise gate. On sounds with echo, you hear it again about 0.3 seconds later. **Raise `GATE` on page 1 in steps of 0.5, and stop at the lowest value that removes it** (around 3.0 is typical). If it is too high, sustained notes are cut off early. The value is remembered for each sound.

The right value depends on your guitar, the room and the input level. A faint, constant hiss on high-gain sounds is normal, as on a real amplifier.

## Tested with

- CardputerZero Lite (Raspberry Pi CM0), official image based on Debian 13, kernel 6.18
- PreSonus Studio 24c, guitar in input 1: works connected directly
- MOTU M2: **needs a self-powered USB hub**. Connected directly, its display stayed off and it did not work

The audio engine uses 52 to 69% of the one core reserved for it (8x, across the 10 sounds).

**Not tested yet:** audio interfaces other than these two, battery life, and unplugging USB while playing.
**Known issue:** the sound can occasionally drop out when something else on the device is working hard ([details](docs/TECHNICAL.en.md#dropouts)).

## Related

- [tuner-cardputerzero](https://github.com/vrtest1/tuner-cardputerzero): a tuner that uses the built-in microphone

## License

**GNU AGPLv3** ([LICENSE](LICENSE)), because the audio engine uses [JUCE](https://juce.com) 8, which is dual-licensed under the AGPLv3 and a commercial license. JUCE itself is not included in this repository.

This is an unofficial personal project. It is not affiliated with M5Stack, PreSonus, any amplifier or guitar maker, or any artist. The sound names only hint at a style.

⚠️ Turn the volume down before you try it for the first time, especially with headphones.
