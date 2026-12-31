# PureMetal tech demo: wind over grass

The method of the wind is Jos Stam's, "Stable Fluids", 1999. This program is an independent implementation in PureMetal,
written by Claude, Anthropic's AI model. The font is Lato, under the SIL Open Font License (`OFL.txt`).

## Earlier work

"Stable Fluids" is the paper this demo rests on: a flow stays calm at any step when every cell looks back along the wind for what it
gets, and a pressure is then worked out that lets nothing pile up. Grass drawn as single blades that bend in a wind has been in many
games and papers. No other project's code, text or data was read or used here.

## What it shows

A meadow on a hill with seven standing stones, a tree and a windmill, on the Nintendo 64. Gusts come in at the windward edge and cross
the hill. The grass bends in waves that part round the stones, 256 leaves fly along the same currents, the tree's crown leans, and the
mill's sails turn faster when a gust reaches them. One wind does all of it.

| Control | |
|---|---|
| Stick | left, right: turn the wind; up, down: stronger, weaker |
| B | a gust across the grass before the eye |
| A or Z | the next view |
| L, R | fewer blades, more |
| C | left, right: turn; up, down: walk |
| Start | the tour from its start |

A title card of two pages opens the demo, six seconds a page; any button goes on. The tour takes 55 seconds. After ten seconds without
a hand on the controller it goes on.

| View | |
|---|---|
| The meadow | the finished picture |
| Blades alone | the blades without anything else |
| No wind | the same meadow, the wind taken from the grass, the crown and the sails; no leaves |
| The wind | the solver's own field: its speed as color on the ground, its direction and speed as arrows; no blades |

The lines on the screen are measured: the blades in the picture; pictures a second; the late pictures, made in more than two fields or
shown for more; the RSP's time for the wind; the CPU's; the time until the RDP's last pixel; the whole picture's.

## How it works

1. The RDP draws the sky, the ground and what stands far off, with depth.
2. Beside that the RSP works out the wind on 48 x 48 cells, one a unit of ground: it carries the speeds along, adds the gusts and what
   the whirls have lost, and finds the pressure that keeps the flow from piling up and out of the stones.
3. The wind bends the grass: every cell has a lean with a spring, so a gust leaves it swinging. The RSP also makes the ground's texture
   out of it, so that the waves run on where no blades grow.
4. The RSP writes the blades, far to near, one triangle each, bent by the lean at their place. The stones, the tree and the mill are
   drawn between them, in an order the CPU has laid down.
5. The RSP moves the leaves by the wind at their cells and hands the RDP a small picture for each, with a depth.
6. Beside all that the CPU prepares the next picture.

## Measured

In the emulator, on its 4 MB machine, over one round of the tour: 1,665 pictures at 30 a second, none late, none over 30 ms.

| | average | most |
|---|---|---|
| The whole picture, ms (two fields are 33.4) | 23.0 | 27.1 |
| The CPU, beside the RSP and the RDP, ms | 8.5 | 14.7 |
| The wind, on the RSP, ms | 5.26 | 5.35 |
| Blades a picture (the arrows' view has none) | 2,847 | 3,224 |
| The blades' commands, bytes; there is room for 393,216 | | 309,576 |
| The 3D pipeline's commands, bytes; there is room for 196,608 | | 156,384 |

No picture had fewer than 1,968 blades, and the load controller never came near its lowest step: the grass stood at 101 on the average
and at 81 at least, on a scale from 24 to 220. The longest picture is one on the way up to the stones, with 2,688 blades. The CPU's
most is in the view of the arrows, which it draws itself.

On a console the RDP takes longer over the blades than in the emulator. The load controller answers by thinning the grass: the meadow
stands at about 1,050 to 1,200 blades there, and the whole picture takes 26 to 27 ms. The tour runs at 30 pictures a second with 11
late pictures in a round. The wind takes the RSP 5.5 ms, as in the emulator.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python with Pillow and numpy, and PureMetal Forge with its `tools` folder. The cartridge is `Wind.z64` in the output folder;
the built one is in [`../cartridges`](../cartridges). It runs on 4 MB. The build stops when a text on the screen does not fit its
place or a file its room.

## Files

| File | |
|---|---|
| `wind.n64` | the program: the picture's passes, the tour, the controller, the memory map, the result words |
| `wd_scene.n64` | the meshes, what is in sight, the order of the blades and the things |
| `wd_prog.n64rsp` | the RSP program: the library's 3D pipeline and the segments below |
| `wd_advect.n64rsp`, `wd_force.n64rsp`, `wd_press.n64rsp` | the wind (RSP assembly) |
| `wd_grass.n64rsp`, `wd_leaves.n64rsp` | the blades; the leaves (RSP assembly) |
| `wd_ids.pmi` | the numbers both processors use |
| `wd_scene.pmi` | where the things stand; written by `wd_assets.py` |
| `wd_assets.py` | the ground, the meshes, the blades' pattern, the leaves; the build's checks |
| `build.ps1` | the build |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its license |

## Decisions

- **The blades have no depth.** A test of it would cost the RDP more than the blade does. They are drawn from far to near instead, patch
  by patch, and what stands in the grass has its place in that order.
- **Every pixel a blade touches is drawn**, not only those whose middle it covers. Far blades are thinner than a pixel and would
  break up into dots.
- **One load controller.** A picture stays for two fields. It follows the whole picture's time and the blades' bytes, and moves how
  thick the grass stands. Each view has its own number, because each costs the RDP something else.
- **The leaves are cut out, not blended**: a pixel is a leaf's or it is not. Large blended layers are what the RDP is slow at.
- **Each blade is one triangle.** Two would let it curve and would halve their number.

## What is not done

On a console the grass is thinner than the emulator's figures say, and a few pictures of a round come late; see "Measured".

The order of the blades and the things is by patches of one unit. A model of it on the PC found 58 faults
in 4,000 views taken at random, most of them on a diagonal or at the picture's edge: there a few blades can stand before a stone that
should hide them.

The wind is flat: it has no height and does not know the hill. The leaves rise by its speed, not by a draught. The blades cast no
shadows. A leaf that leaves the field comes in again on the other side.

The buttons A, B, Z and C were tried in the emulator, held for half a second, and did what they should; the tour came back by itself
afterwards. L was held too, but in a view that shows no blades. The stick, R and Start have not been tried.
