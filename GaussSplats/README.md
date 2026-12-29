# PureMetal tech demo: Gaussian splats

A still life on the Nintendo 64 made of soft, overlapping, slanted blobs of colour, up to 4,096 of them. There is no triangle mesh of
the fruit, the flowers, the vase or the cloth.

The idea of the primitive and its projection is that of "3D Gaussian Splatting for Real-Time Radiance Field Rendering", Kerbl,
Kopanas, Leimkühler and Drettakis, 2023. None of their code or data is used.

**The splats are fitted to a made scene. They are not trained from photographs.** `gs_make.py` describes the still life as signed
distance shapes and sheets, spreads splats over them and works their light out. The light is the same from every side.

**What is made of ordinary triangles** is the room: the wooden foot under the cloth, the floor and the wall.

## What it shows

A title card of two pages opens it, six seconds a page; any button goes on. Then the camera goes round the table for 51 seconds,
near the pear, the bowl and the flowers, once from above, and begins again. Take the controller and the camera is yours.

| Control | |
|---|---|
| Stick | round the table, up and down |
| C up, C down | nearer, farther |
| C left, C right | look lower, look higher |
| L, R | the ceiling of the number of splats: less, more (768 to 4,096) |
| A or Z | the next view |
| Start | the tour from its start |

After ten seconds without a hand on it the tour goes on. The views, which the tour also goes through:

| View | |
|---|---|
| Gaussian splats | soft, blended from the farthest to the nearest |
| Hard-edged ellipses | the same splats cut off sharply where they have faded to a quarter: the shape of each shows |
| Centres only | a dot for each splat |
| Splats / ellipses | both at once, with an edge that moves |

The lines on the screen are measured: the splats drawn and the number they were chosen from, pictures a second; the time of the
sort, of all the CPU's work, of the drawing up to the RDP's last pixel, of the whole picture; the pictures that came late.

It runs with 4 MB; the Expansion Pak is not needed. It shows 30 pictures a second.

**On a console** the RDP blends more slowly than the emulator's model of it: the same picture of 949 splats that the emulator
draws in 26.8 ms took 39.9 ms. The load controller therefore settles at its lowest number there, 768 splats chosen and about 480
to 600 of them drawn, and holds 30 pictures a second at about 28 ms a picture. The figures below are the emulator's, where it
settles at about twice that number.

Measured in the emulator over one round of the tour (1,530 pictures, none late):

| | average | most |
|---|---|---|
| Splats to choose from, the soft view | 1,271 | |
| Splats to choose from, all views | | 4,000 (the fewest: 960) |
| Splats drawn, all views | 958 | 2,465 |
| The sort | 3.1 ms | 7.7 ms |
| All the CPU's work | 7.1 ms | 11.9 ms |
| The whole picture, of the 33.4 ms there are | 26.2 ms | 32.2 ms |


## How it works

1. **The CPU sorts.** Splats that face away from the eye are left out, the others go through a counting sort with 2,048 places,
   farthest first, in VR4300 assembly (`gs_sort.n64`).
2. **The RSP projects.** One command takes the sorted numbers, fetches eight splats at a time, brings each one's centre and three
   axes into the picture and writes one leaning rectangle for it (`gs_splats.n64rsp`).
3. **The RDP blends.** Each rectangle is one textured triangle command with one picture of 32 x 32 texels, a Gaussian falloff,
   blended over what is there.

## Earlier work

Splats have been shown on other old consoles before this:

- on the SNES with the SuperFX chip: snes-gaussian-splatting by Dillon Cower, 2026, with round splats sorted into steps of depth;
- on the Dreamcast: dcsplat, 2026.

The nearest work on the Nintendo 64 is the particles of Tiny3D by HailToDodongo, 2024: an RSP program that turns points into
rectangles with a size, a colour and a depth test. They face the screen and are not sorted. No code or text of these projects was
read or used for this demo.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>]

It needs Python with numpy. The cartridge is `GaussSplats.z64` in the output folder.

    python -I gs_make.py <folder> --look picture.png

draws the still life on the PC (with Pillow), for whoever changes the scene.

## Files

| File | |
|---|---|
| `gauss_splats.n64` | the program: camera, room, views, load, text, the memory map, the result words |
| `gs_sort.n64` | the sort |
| `gs_splats.n64rsp` | the splats' RSP command, with the formulas |
| `gs_prog.n64rsp`, `gs_ids.pmi` | the RSP program; the numbers both processors use |
| `gs_make.py` | the still life and its splats |
| `build.ps1` | the build |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its licence |

## Decisions

- **One triangle command a splat.** The falloff is round, so of all the slanted rectangles round an ellipse the one with a level
  top and bottom serves as well as any. The RDP draws that shape with one command of 96 bytes, where two triangles take 192.
- **Three axes a splat, not two.** The third is short, across the surface. With it a splat seen from its edge does not vanish.
- **The list's order.** Each splat is the one farthest from all before it, so any first part of the list is a fair picture of
  the whole. The number can change from picture to picture; fewer splats are drawn larger.
- **One load controller** follows the whole picture's time. It changes the number of splats, and their size only when the fewest
  are still too many.
- **The RDP draws while the RSP still writes.** The list is handed over part by part.
- **Noise instead of a pattern for the dither.** A fixed pattern falls on the same pixels in every layer and adds up to a grid.

## What is not done

Every splat has one depth, so where one cuts through the wooden foot the cut is straight. The order is that of the centres, so
two large splats that cross can change places at once when the camera moves. The colours do not change with the direction of
view, as they do in the paper. With few splats small things (the grapes) lose their shape. The controller's functions have not
been tried by a run.
