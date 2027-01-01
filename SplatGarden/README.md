# PureMetal tech demo: a garden of splats

A walk through a garden at night on the Nintendo 64. The ground, the stones, the trees, the flowers, the lamps and the mist are
49,131 soft, overlapping splats, of which about 3,500 are drawn in a picture, 20 pictures a second at 256 x 192. It walks by itself,
and whoever moves the stick walks on from there. It needs the Expansion Pak (8 MB).

The demo is an AI-generated test of a compiler and a library, written by Claude, Anthropic's AI model.

The idea of the primitive and its projection is that of Bernhard Kerbl, Georgios Kopanas, Thomas Leimkühler and George Drettakis,
"3D Gaussian Splatting for Real-Time Radiance Field Rendering", 2023. None of their code or data is used. The font is Lato, under
the SIL Open Font License (`OFL.txt`).

**The garden was made for this demo. It is not trained from photographs.** Rules and a fixed seed make it when the demo is built.

**What is made of ordinary polygons** is a dark mesh of 592 quads under the splats: it fills the gaps between them, and what stands
behind it is not seen.

## What it shows

A title card of two pages opens it, six seconds a page. Then the walk goes once around the garden in 65 seconds and begins again,
for ever: along the path between stones and lamps, in to the water and a halt there, on past a stone, out to the edge, a halt before
the whole garden, and back to the path.

| Control | |
|---|---|
| Stick | left, right: turn; up, down: walk |
| C left, C right | step aside |
| Start | back to the tour |

The controller in port 1 takes over as soon as its stick is moved or a button is pressed. After 15 seconds without a touch, or at once
by Start, the demo finds its way back to its path and goes on with its tour. The short line at the top says whose walk it is. Without
a controller the tour goes on for ever. Nothing is written to a controller or a Controller Pak, and nothing rumbles.

The line at the bottom shows the splats drawn, the pictures a second, and how long the last drawing took. Without the Expansion Pak the
demo says that it needs it, and stays there.

## How it works

1. **The walk** is a stick's two numbers for every picture, made when the demo is built (`sg_level.py`), and the places that they lead
   to, over the ground and around the things that stand on it. A visitor's stick goes through the same walking on the console
   (`sl_walk.n64`, `sv_walk.n64`). A place and a direction give the camera.
2. **The CPU chooses.** The garden is cut into 168 cells. For those in the picture it finds how much of each can be drawn in the time
   there is (`sd_choose.n64`).
3. **The CPU sorts** the chosen splats, the farthest first, and finds which of them must be tested against the Z buffer, because a
   test costs time (`sm_order.n64`).
4. **The RSP projects** each one into a leaning rectangle (`sg_splats.n64rsp`), and **the RDP blends** it with a Gaussian falloff.
5. **How long that took decides how many come next.** A drawing should take 48 ms of the 50 there are. Over that, the next pictures
   get fewer splats at once. Under it, they get more, slowly.

## On a console

| Over one round of the tour | average | most |
|---|---|---|
| Splats drawn in a picture | 3,470 | 5,565 |
| The drawing, ms (three fields are 50) | 39.3 | 48.5 |
| The CPU, beside the RSP and the RDP, ms | 19.1 | 32.5 |

The fewest splats are 295, where the walk turns close to the bank at the garden's edge. The tour runs at 20 pictures a second.

## Earlier work

[`../GaussSplats`](../GaussSplats) is a still life made of the same primitive; its README names splats on other old consoles and the
nearest work on the Nintendo 64. No other project's code, text or data was read or used here.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python with numpy, and with Pillow for the fonts, and PureMetal Forge with its `tools` folder. The cartridge is
`SplatGarden.z64` in the output folder; the built one is in [`../cartridges`](../cartridges).

## Files

| File | |
|---|---|
| `splat_garden.n64` | the program: the start, the title card, the tour |
| `sg_garden.n64` | the pictures: the camera, the budget, the drawing, the halts, the text, the memory map |
| `sd_choose.n64` | which cells are in the picture and how much of each, in VR4300 assembly and in plain language |
| `sm_order.n64` | the order, far to near, and the choice of the Z test, in VR4300 assembly and in plain language |
| `sl_walk.n64`, `sv_walk.n64` | walking over the ground and around the things; what the stick means, and the camera |
| `ho_hand.n64` | the hand-over: the tour, the visitor, the way back |
| `sg_splats.n64rsp` | the splats' RSP command, with the formulas |
| `sg_prog.n64rsp`, `gs_ids.pmi` | the RSP program: the library's 3D pipeline and the splats; the numbers both processors use |
| `sg_level.py` | the tour and the ways back to it; runs all the generators below |
| `sl_make.py`, `sl_cells.py` | the ground, the things and the walking; every splat and the dark mesh |
| `so_order.py`, `sm_order.py`, `sv_level.py`, `ho_ways.py` | the splats in cells and groups; what the ground can hide; what one walks on; the map of ways |
| `build.ps1` | the build |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its license |

## Decisions

- **One triangle command a splat.** The falloff is round, so of all the slanted rectangles around an ellipse the one with a level top
  and bottom serves as well as any. The RDP draws that shape with one command.
- **Every splat is drawn in 95 % of its size**, with a falloff picture that shows just that part. Outside of it no pixel would be
  written, but it would be paid for. The faint ones, the mist, are drawn in 81.5 %, with a falloff picture of their own.
- **The Z test splat by splat.** Most splats have nothing of the dark mesh before them. They are drawn without the test.
- **While one stands, the picture stays.** As long as the camera is the same, nothing is chosen, sorted or drawn, so nothing flickers.
  In the tour the next other picture is prepared meanwhile.
- **Three pictures share the memory**, so one may take a little longer than its 50 ms when others took less.
- **The way back is a map.** For every small square of the garden it holds the next step on the shortest way to the path, around stones,
  trees, lamps and the water.

## What is not done

The order is that of the splats' centers, so two that cross can change places at once when the camera moves, and edges can tremble a
little. The colors do not change with the direction of view, as they do in the paper. Seen from very near, single splats show.
