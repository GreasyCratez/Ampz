# GreasyCratez Ampz 0.1.0

![Ampz](docs/screenshots/ampz.png)

Guitar amplifiers and loudspeaker cabinets for anything on an MPC: guitars, keys, drums, voices, whole loops.

| Page | What is on it |
|---|---|
| **AMP** | ten amps with their real tone controls, sag; twenty cabinets with microphone place, room air and Wild |
| **RIG** | Input, Gate, Tight, Edge; a second cabinet with Blend and Spread; amp or cabinet alone, Low and High Cut, one amp or two, Mix, Level |
| **BENT** | GC-104. Flip BEND up first: Starve, Crossover, Choke, Howl (the guitar too close to the cabinet), Hum, Loose Tube, Coupling Cap |

**Two amps** gives left and right an amp each, and costs about twice the work. 36 programs.

On an **MPC Sample** (firmware 1.4.0 or later, MIDI Config > Dev Enhancements (Beta) > Custom Plug-In Support) it is a Knob FX: Gain, Cabinet, Mix;
with Shift: Amp, Treble, Wild. Install it through the microSD card.

## Status (honest)

- **0.1.1**. Tested on an MPC Key 61 (MPC OS 3.11). Not tried on a 64-bit (Gen2) MPC or on an MPC Sample.
- The programs were written from how the engine works and levelled by measurement; expect to tune them by ear.
- Tests (`tests/`): silence in gives silence out, Mix 0 is the untouched input, every program stays in range, random use at 44.1 / 48 / 96 kHz with blocks of 1 to 512, no memory allocation while playing. Host simulator: no failures.
- CPU on the PC, one core: about 2.4 % with one amp. An MPC is several times slower; no figure from the hardware is claimed.

## Good to know

- An amplifier evens things out: quiet sounds come up, most of all with the high-gain amps. Use **Gate** if the pauses hiss.
- With **Mix** below 100 % the untouched sound is held back 15 samples so both line up.

## Where the sound comes from

Everything is written for this family (MIT). No samples, no captured impulses, no code copied. What we read to get there:

- tone stacks: David Yeh's [analysis](https://ccrma.stanford.edu/~dtyeh/tonestack) of the bass / middle / treble circuit; our filter matches the circuit's response to 0.01 dB (checked against Faust's [tonestacks](https://faustlibraries.grame.fr/libs/tonestacks/) component values)
- tube stages: the [DAFx-07 paper by Santagata, Sarti and Tubaro](https://re.public.polimi.it/retrieve/e0c31c0a-187b-4599-e053-1705fe0aef77/DAFx07-Sarti.pdf) and Pakarinen and Yeh's [review](https://www.effectrode.com/wp-content/uploads/2018/08/a_review_of_digital_techniques_for_modeling_guitar_amplifiers.pdf); an open project read for how it is organised: [ToobAmp](https://github.com/rerdavies/ToobAmp)
- cabinets: published loudspeaker curves; each cabinet here is a drawn curve, not a measurement of a product

The amp and cabinet names are descriptions of types. This plugin is not connected with or endorsed by any maker.

## Install

Copy the folder `GreasyCratez - VST - Ampz` into the `VST2 Plugins` folder of a drive in your MPC. Needs MPC OS 3.10.1 or later and
Preferences > Enhancements (Beta) > Enable Enhancements and External Plugin Support. On the MPC Sample use the microSD card (SD Card Access mode).

## Build

`python tools/build_all.py` inside the MPC Plugin SDK 1.2 (`<sdk>/plugins/Ampz`): tests, both ARM builds, skin, host simulator, previews, zip.


## Changes

- **0.1.1** (2026-12-25): fixes a high whistle (a G, about 392 Hz) that could build up in the Air room while you play. The room rings a little less; everything else is unchanged.
- **0.1.0** (2026-12-22): first release.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf) ·
[Reddit u/GreasyCratez](https://www.reddit.com/user/GreasyCratez/),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez).

## Licence

MIT ([LICENSE](LICENSE)), Copyright (c) 2026 GreasyCratez. Fonts: Barlow Semi Condensed and Titillium Web (SIL Open
Font License, see `tools/fonts/`).
