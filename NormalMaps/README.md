# PureMetal tech demo: normal mapping

Wrinkled surfaces are from James Blinn, "Simulation of Wrinkled Surfaces", 1978. Normal maps for lighting in hardware are from Mark
Peercy, John Airey and Brian Cabral, "Efficient Bump Mapping Hardware", 1997. This program is an independent implementation in
PureMetal, written by Claude, Anthropic's AI model. The font is Lato.

## Earlier work

Normal mapping on the N64 was done before:

- n64graphicsdemo by James Lambert, 2022;
- an RSP normal-map test by SpookyIluha, 2023;
- the demo Castello by pekkavaa / Macau Exports, 2025;
- Raymarch64 by HailToDodongo, 2025: normal mapping in a ray-marched picture.

None of their code or text was read or used. What this demo does:

- it is deferred: the RDP draws the geometry's normals with the map applied into one buffer, and the stone's color into another;
- the RDP's two-cycle combiner turns the map into the world's directions, from one reading of one IA16 texture;
- the RSP's vector unit lights those buffers with several moving lights, and works out the light's angle and a highlight for each pixel.

How they differ is not claimed.

## What it shows

A temple of carved reliefs, runes, bricks and cobbles, on the Nintendo 64. Its walls are flat. A picture tells for each point of the
stone which way it leans, and eight colored lights that move through the hall give it light, shade and highlights from that.

| Control | |
|---|---|
| Stick | a light in your hand, over the wall that is seen there |
| C up, C down | walk |
| C left, C right | turn |
| Cross up, down | look up, look down |
| Cross left, right | step aside |
| L, R | two lights fewer or more, from 4 to 16, if the pace allows: the load controller lights as many as it finds time for |
| A or Z | the next view |
| Start | the tour from its start |

A title card of two pages opens the demo, six seconds a page; any button goes on. The tour takes 53 seconds. After ten seconds
without a hand on the controller it goes on.

What the controller does is seen on the screen about 100 ms after the picture's first command, because two pictures are under way at once.

| View | |
|---|---|
| Lit, with normal maps | the finished picture |
| Lit, without | the same lights on the flat walls |
| Without and with | the left half without the maps, the right half with them |
| The normals | the buffer the RDP draws, as colors |
| The light alone | the light on white stone |

The lines under the picture are measured: the lights, pictures a second, the time of a picture's step, the time from a picture's first
command to the screen, the late pictures (shown more than three fields after the one before), the lighting on the RSP and the CPU's
time. They are the step's before.

## How it works

1. The RDP draws the normals, 320 x 176 in 32 bits, with a Z buffer. A texel of a map is two numbers, how much the stone leans across
   and down. For a flat wall the way to the world is a constant and two steps, so two cycles of the combiner do it.
2. The RDP draws the stone's own color into the picture itself, without any light.
3. The RSP lights the picture where it lies, in 440 tiles of 16 x 8 pixels. Each tile has a list of the lights that can reach it,
   made by the CPU. The RSP brings each normal to its length and works out the light's angle and the highlight for each pixel, and the
   place, the fall-off and the two directions for each 2 x 2 pixels.
4. The RDP draws the lights' glows, tested against the depth, and the lines.

**Two pictures at once.** While the RSP lights one picture, the RDP draws the normals and the stone of the next, and the CPU makes the
one after that ready.

## Measured

In the emulator, on its 4 MB machine, over one round of the tour: 1,070 pictures at 20 a second, none late, eight lights in every one.

| Milliseconds | average | most |
|---|---|---|
| The whole step (three fields are 50.1) | 27.8 | 37.7 |
| The normals, until the RSP has done its triangles | 4.6 | 7.6 |
| From the step's start until the lighting begins | 6.8 | 11.1 |
| The lighting, on the RSP | 19.3 | 26.0 |
| The glows and the lines | 1.4 | 4.3 |
| The CPU, beside all that | 12.6 | 17.0 |

The parts overlap, so they do not add up to the step.

A picture's step by the tour's legs (three fields are 50.1 ms):

| Leg | average | most |
|---|---|---|
| Along the hall, from the door | 32.1 | 34.1 |
| To the serpent | 34.2 | 36.1 |
| The serpent without the maps, then split | 25.9 | 29.9 |
| The serpent split, then past the columns | 29.5 | 30.8 |
| To the fishes | 32.1 | 35.4 |
| The normals, then the light alone | 20.2 | 26.9 |
| Across to the end wall | 25.8 | 29.7 |
| To the sun, then split | 22.0 | 23.1 |
| The sun, then down to the cobbles | 21.2 | 23.5 |
| Over the cobbles and back | 27.2 | 32.4 |
| Back to the door | 33.1 | 37.7 |

The lights reach 2,681 groups of 16 x 2 pixels a picture on the average, a light each, and 5,040 at most; a picture has 1,760 groups. A
picture's triangles made 78,200 bytes of RDP commands at most, in a buffer of 113,664.

In another run, of the build before the last two small changes, R was held with C up and C right after the first round: the lights went
from 8 to 10, 69 pictures, the longest step 36.9 ms, none late.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python with Pillow and numpy, and PureMetal Forge with its `tools` folder. The cartridge is `NormalMaps.z64` in the output
folder. It runs on 4 MB; the built one is in [`../cartridges`](../cartridges). The build stops when a text does not fit its place,
or a file the program loads does not fit its room.

## Files

| File | |
|---|---|
| `normal_maps.n64` | the program: the picture's passes, the tour, the controller, the load, the memory map, the result words |
| `nm_lights.n64` | the tiles' lists (CPU assembly) |
| `nm_prog.n64rsp` | the RSP program: the library's 3D pipeline and the lighting |
| `nm_light.n64rsp` | the lighting (RSP assembly), made by `rsp/put.py` |
| `rsp/` | what it is made from: a change is made there |
| `nm_ids.pmi`, `nm_texts.pmi` | the numbers both processors use; every text on the screen |
| `nm_art.py` | the temple, its carvings, the normal maps made from them |
| `nm_text.py`, `nm_room.py` | the build's two checks: the texts, the memory |
| `build.ps1` | the build |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its license |

## Decisions

- **A map has two numbers a texel.** The third part of a normal is always 1 before its length is set, so it is not stored. It leaves the
  RDP room to turn the map in one reading.
- **Lighting after drawing.** A light costs time only where it reaches, whatever is drawn there, and what is hidden is never lit.
- **A light stops at 0.9 of its radius.** Its fall-off is 0.04 there, and the last tenth would cost a fifth of its area.
- **Walls and reliefs have a form for near and one for far.** Each form's pieces share the corners of those beside it, which closes the
  joins. The maps come in three sizes.
- **One load controller.** When a picture's step takes more than 44.5 ms a light goes out, and one comes back under 41 ms.
- **The picture has 176 lines and the text a bar of its own.**

## What is not done

The times above are the emulator's. On a console the tour holds 20 pictures a second with none late and eight lights in every
picture; a picture's step takes 22 to 36 ms there and the lighting on the RSP 16 to 24 ms.

The load controller never had to take a light away in the tour. Of the hand controller only R, C up and C right were pressed, together,
in the emulator. The stick with its light, A, Z, L, Start, the other C buttons, the cross and the tour's return after ten seconds have not
been tried; nor have more than ten lights.

The lights cast no shadows. The carving is in the light only: seen from the side a wall is flat, and its outline is straight. The far
columns are round and have no carving. On a column close by, the edges between its faces can be seen. A light's place, its fall-off and
the two directions are worked out for 2 x 2 pixels, so they are coarse along the edges of things.

That the joins are closed was worked out on the PC for the whole tour, and looked at in about 140 pictures of it; the edges cut where a wall
passes the eye were not worked out.

A television may hide the lowest of the three lines of text.
