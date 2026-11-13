# Connectivity and power: parts list (plan 1, low-cost version)

None of the board's ports are reached from outside the case. Everything goes through panel-mount jacks:

- **USB:** the XU4 has 3 USB ports.
  - 1 → your spare hub, inside the case: sound card, keyboard, touch screen.
  - 2 → one dual panel extension, for the kid.
- **Ethernet:** goes to the back panel through a short extension.
- **Power:** one 12 V brick → 5 V converter → XU4, fan, speaker amplifier.

Already owned, not in the list: the spare USB hub, a short HDMI cable, lever connectors (Wago-type).

Prices checked on 13 Nov 2026. Three shops:
- **Gotronic** (French, sells single pieces): shipping 2.90 € by tracked letter, free from 30 €.
  Bulky items may need a relay point instead (4.50 €).
- **Amazon.fr** for the 4 items Gotronic doesn't have. Delivery is usually free from 35 € without Prime
  (check at checkout).
- **Soundimports.eu** (Dutch speaker shop) for the 2 speakers.

## Power layout

```
mains ── ledmo 12 V 5 A brick ── panel DC jack (5.5 x 2.1) ── 12 V → 5 V 6 A converter ──┬── XU4 (DC plug)
                                                                                          ├── 80 mm fan
                                                                                          └── speaker amplifier
```

The screen, keyboard and sound card get their power through USB.

## Sound layout

```
sound card ── plug + bare wires ──► audio board (on the base, against the left wall):
                                      cut-off jack ── headphones
                                        │ switch contacts (closed when nothing is plugged in)
                                        └──► amplifier (5 V) ──► 2 speakers
```

With nothing plugged in, the signal goes through the jack's switch contacts to the amplifier, so the speakers
play. Plugging in headphones opens those contacts, so only the headphones play. The ground goes to both.
Check the FS352's pinout on arrival (which pins are the switch contacts) before soldering.

## Amazon.fr: 40.95 €

| # | Part | Product | € |
|---|---|---|---|
| 1 | 12 V brick | [ledmo 12 V 5 A 60 W](https://www.amazon.fr/dp/B07PGLXK4X) (4.4★, 6.3k). 5.5 x 2.1 mm plug, EU wall plug, 1.1 m cable, 2-year warranty. Pick the 5 A version. | 14.98 |
| 2 | Panel USB ports | [Cablecc dual stacked USB 3.0 panel extension, 50 cm](https://www.amazon.fr/dp/B098NNN6GB) (4.3★, 18). 2 ports in one cut-out, in the right side wall (mouse side). | 7.99 |
| 3 | Ethernet | [SIENOC RJ45 male to female, panel mount with screws, 0.3 m](https://www.amazon.fr/dp/B01EF000NM) (4.4★, 168) | 6.99 |
| 4 | Sound card | [UGREEN USB to 3.5 mm](https://www.amazon.fr/dp/B08Y8CZB2S) (4.6★, 3.5k). Works on Linux without drivers. (Gotronic's two USB sound cards are discontinued.) | 10.99 |

## Soundimports.eu: 12.90 € + shipping

| # | Part | Product | Qty | € |
|---|---|---|---|---|
| 15 | Speakers | [Dayton Audio CE32A-8, 1¼" mini speaker](https://www.soundimports.eu/en/dayton-audio-ce32a-8.html). 8 Ω, 2 W RMS, 240 Hz-20 kHz, 77.9 dB. 32 mm round, 14.5 mm deep. They go in the face, left and right of the screen, surface mounted: dropped into a 31.5 mm cut-out from the front, cone open, glued from behind. The page showed "backorder" on 13 Nov. | 2 | 12.90 |

## Gotronic: 31.75 €

| # | Part | Product | Qty | € |
|---|---|---|---|---|
| 5 | 12 → 5 V converter | [Joy-IT SBC-Buck04-5V, 10-40 V in, 5 V 6 A 30 W, IP64](https://www.gotronic.fr/art-convertisseur-5v-6a-49518.htm) (code 39569). 34 x 67 x 22 mm, 15 cm wires. | 1 | 10.50 |
| 6 | Panel DC jack | [Embase alim SC215, 5.5 x 2.1 mm](https://www.gotronic.fr/art-embase-alim-sc215-123.htm) (48147). **8 mm hole**, in the back panel. | 1 | 1.90 |
| 7 | XU4 power plug | [DC male plug to screw terminal](https://www.gotronic.fr/art-fiche-alim-male-a-bornier-49718.htm) (49365). No soldering. | 1 | 1.90 |
| 8 | Wire, red | [FC75R 0.75 mm² flexible](https://www.gotronic.fr/art-fil-de-cablage-fc75r-15206.htm) (48449), sold by the metre | 2 m | 1.10 |
| 9 | Wire, black | [FC75N 0.75 mm² flexible](https://www.gotronic.fr/art-fil-de-cablage-fc75n-15203.htm) (48448), sold by the metre | 2 m | 1.10 |
| 10 | Power button | [R1381B momentary push button](https://www.gotronic.fr/art-bouton-poussoir-r1381b-33055.htm) (07098). Small: **5 mm hole**, 7 mm cap. In the left side wall. Wired in parallel with the XU4's onboard button (**check the pads**). | 1 | 1.50 |
| 11 | Spacers | [10 plain 3 mm plastic spacers](https://www.gotronic.fr/art-10-entretoises-lisses-3mm-135.htm) (11550), 3 mm long. 4 go under the audio board. | 1 | 0.50 |
| 12 | Screws | [10 M3 screws + nylon nuts](https://www.gotronic.fr/art-jeu-de-10-vis-ecrous-nylon-19237.htm) (11585). 4 for the audio board, 2 for the RJ45, 2 for the dual USB. | 1 | 2.40 |
| 13 | Cable ties | [100 black ties 2.5 x 100 mm](https://www.gotronic.fr/art-100-colliers-noirs-tf98b-23186.htm) (11845). Through the slot pairs in the base: they hold the converter and the hub. | 1 | 1.30 |
| 14 | Amplifier | [Velleman WPI411, PAM8403 2 x 3 W, 5 V](https://www.gotronic.fr/art-amplificateur-stereo-2-x-3-w-wpi411-31215.htm) (36615). Solder pads. | 1 | 6.60 |
| 16 | Headphone jack with cut-off | [FS352 3.5 mm stereo jack with cut-off contacts](https://www.gotronic.fr/art-embase-femelle-fs352-4816.htm) (08463). Mounted on a circuit board: plugging in headphones mutes the speakers. | 1 | 0.60 |
| 17 | Audio board | [BCS050 perfboard 50 x 100 mm, round pads, 2.54 mm pitch](https://www.gotronic.fr/art-plaque-d-essais-bcs050-6931.htm) (12470). Cut it to 50 x 40 mm and put the jack and the amplifier on it. It sits on the base on 4 spacers, screwed from below, with the jack's front against the inside of the left side wall, behind the headphone hole. | 1 | 1.40 |
| 18 | Sound card cable | [3.5 mm stereo plug to 3 bare wires, 50 cm](https://www.gotronic.fr/art-cordon-jack-vers-fils-denudes-sterf-37803.htm) (37803). From the sound card to the audio board, no cable to cut. | 1 | 0.95 |

## Totals

| | € |
|---|---|
| Amazon.fr | 40.95 |
| Gotronic | 31.75 |
| Soundimports.eu | 12.90 |
| **Total, with sound** | **85.60** |
| Shipping | Amazon and Gotronic: 0 if their free-shipping thresholds apply, otherwise 3-8 €. Soundimports (Netherlands): check at checkout. |

The previous version was 180 € + 40 € for sound. What changed:
- Parts you already have (hub, HDMI, lever connectors).
- Single pieces instead of packs.
- A generic brick and converter instead of the Mean Well + Bauer pair. The new converter gives 6 A instead
  of 10 A. Without the powered hub, the 5 V load is about 5 A, so it fits, but with less margin.

## Things to check

- **Screen power:** the touch screen now gets its power through the spare hub. If that hub has no power
  supply of its own and the screen needs more than about 0.5-0.9 A, it may flicker. Check the screen's spec.
  If it draws too much, plug it straight into the XU4 instead of the hub.
- **Loudness:** the CE32A is small and not very sensitive (77.9 dB). From the PAM8403 (about 1.5 W per side
  into 8 Ω, which suits its 2 W rating) it gives roughly 80 dB at 1 m. That's fine for a kid sitting at the
  screen, not for filling a room.
- **Sound volume:** the amplifier has no volume knob, so the speaker volume is set in the OS. The OS volume
  also sets the headphones, but they never play at the same time as the speakers.
- **Power button:** small (7 mm) but cheap. For a bigger kid-friendly button, use the 16 mm metal ones on
  Amazon (pack of 5, 5.99 €).
- **Panel holes:** they're in the model now (`out/*/layout.png`). On arrival, measure the RJ45 and dual USB
  extensions (opening, screw spacing), the FS352 jack height and your spare hub, and update the
  `rj45_*`, `usb_*` and `hub` parameters before cutting. Also check that the DC jack and button threads
  are long enough for 6 mm plywood. If not, thin the wood around the hole from the inside with a Forstner bit.
