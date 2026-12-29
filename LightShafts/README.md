# PureMetal tech demo: light shafts

The technique is Kenny Mitchell's: "Volumetric Light Scattering as a Post-Process", GPU Gems 3, 2007. This program is an independent implementation in PureMetal for the Nintendo 64's RSP and RDP. The nave, its pictures and its meshes were made for it (`ls_assets.py`).

The font is Lato (`Lato-Regular.ttf`, under the licence in `OFL.txt`).

## What it shows

A ruined nave. The sun stands behind the tracery of the great window, later behind the columns of the fallen side, and its light
streams through the dusty air: shafts that sweep as the sun and the camera move, cut by every bar and column.

After the scene is drawn the RSP finds the open sky in the Z buffer, makes a small picture of it that is bright towards the sun,
and blurs that picture along the rays to the sun's place on the screen. The RDP lays the result over the scene.

It runs with 4 MB of memory and shows 20 pictures a second.

A title card of two pages opens it, six seconds a page; any button goes on. Then the camera makes a tour of 45 seconds and
begins again. Take the controller and the camera and the sun are yours; after ten seconds without a hand on it the tour starts
again.

| Control | |
|---|---|
| Stick | walk, turn |
| C up, C down | look up, look down |
| C left, C right | step aside |
| Cross | moves the sun |
| L, R | thinner air, denser |
| A or Z | the next view |
| Start | the tour from its start |

The views, which the tour also goes through:

| View | |
|---|---|
| Light shafts | everything |
| No shafts | the scene as it was drawn |
| The mask | the open sky, lit towards the sun, before the blur |
| The shafts alone | what is laid over the scene |
| Without, with | the left half without the shafts, the right half with them |

The lines on the screen, all measured: the view, pictures a second, pictures that came late; the CPU's time for the picture, the
time until the scene was drawn, the whole picture's time; the mask's size and its time on the RSP, the three blur passes' time on
the RSP, the density.

## How it works

**The mask**, 160 x 120, comes from the Z buffer. The sky and the sun are drawn without depth, so where the buffer still holds the
value it was cleared to there is open sky. Two bells of light round the sun's place, a narrow one and a wide one, say how bright.

**The blur** goes along the rays to the sun. A picture made smaller towards a point has every texel moved along its ray to that
point, so the picture added to smaller copies of itself is blurred along the rays. Three passes do it: copies at 63, 62 and 61
sixty-fourths, then at 15, 14 and 13 sixteenths, then at 12, 10, 8 and 6 sixteenths. Each pass multiplies the reach of the one
before. The RSP's vector unit resizes a line from loads at neighbouring addresses with a table of weights each.

**The laying over** is the ordinary blend towards the sun's colour, by t x (2 - t), where t is how bright the shaft is, 0 to 1. The
rise grows flat towards 1, so that the light falls off smoothly from the sun's disc. The RDP's alpha dither spreads the blend's 32
steps, which would show as rings. The RDP's own adding would wrap from full brightness to dark.

**The sun may leave the picture.** The blur takes any place for it, and the shafts fade with the angle between the view and the sun.

**The load controller** follows the whole picture's time. It gives up half the dust, then all of it, and last it makes the mask
80 x 60.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>]

It needs Python with Pillow and numpy. The cartridge is `LightShafts.z64` in the output folder (without `-Out`, this folder);
the built one is in [`../cartridges`](../cartridges).

## Files

| File | |
|---|---|
| `light_shafts.n64` | the program: the scene, the camera, the sun, the blur's numbers, the load controller, the text |
| `ls_shafts.n64rsp` | the mask and the blur, on the RSP |
| `ls_prog.n64rsp`, `ls_ids.pmi` | the RSP program they are part of, and the numbers both sides share |
| `ls_assets.py` | makes the meshes and the pictures |
| `build.ps1` | builds it all |

## What is not done

The shafts take no notice of depth: light in front of a near column and behind
a far one is the same light.
