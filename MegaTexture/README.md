# PureMetal tech demo: LoD and mega textures

The idea shown here - mega textures on the Nintendo 64: a picture far larger than the 4 KB texture memory, kept as mipmap levels cut into pieces that fit it and loaded as the view needs them - was demonstrated on real hardware by James Lambert in "megatextures", his entry for the 2023 N64brew game jam (video: "How I implemented MegaTextures on real Nintendo 64 hardware"). This program is an independent implementation in PureMetal, made from the public description of the idea. It contains none of his code, tools or art.

## What it shows

A hall of 64 x 16 x 64 units on the Nintendo 64. Its floor, ceiling and four walls are six pictures of up to 1,985 x 1,985
texels, 25 MB together, on a console with 4 KB of texture memory. The camera makes a tour; take the controller and it is
yours.

| Control | |
|---|---|
| Stick | walk, turn |
| C up, C down | look up, look down |
| C left, C right | step aside |
| Cross up, cross down | LoD bias: coarser and fewer tiles, finer and more |
| A or Z | the next view |
| Start | past the title card; the tour from its start |

After ten seconds without a hand on it the tour goes on. The three views: the mega texture; the same with every tile tinted
by the level it was drawn from; the plain way, each surface from its coarsest tiles alone.

The lines on the screen: the view, the pack's size, pictures a second; tiles drawn, tiles loaded during the picture before,
tiles found in the cache and tiles missing (drawn from a coarser one); the LoD bias in force, the CPU's time a picture, the
time from the first hand-over to the RDP's last pixel, and the pictures that came late. The library has no figures for the
RSP's and the RDP's load, so there are none.

## Building

    .\build.ps1 [-StandIn | -Pack <mega.mtx>] [-Out <folder>] [-Forge <PureMetalForge.exe>]

| | the pictures | needs |
|---|---|---|
| `.\build.ps1` | the real pack, drawn by `mt_gen.py` into the output folder when it is not there yet, then checked | Python with Pillow and numpy, under a minute the first time |
| `.\build.ps1 -StandIn` | tiles that carry their surface, level, row and column, by `mt_testpack.py` | Python alone, a second or two |
| `.\build.ps1 -Pack <mega.mtx>` | a pack already made, copied into the output folder | Python alone |

The cartridge is `MegaTexture.z64` in the output folder (without `-Out`, this folder), 25 MB. It runs on 4 MB, without an
Expansion Pak. The built cartridge is in [`../cartridges`](../cartridges).

## Files

| File | |
|---|---|
| `mega_texture.n64` | the program: hall, camera, controller, text, the memory map |
| `mt_engine.n64` | the engine: choice of tiles, cache, loads, draws. It knows nothing of the hall |
| `mt_prog.n64rsp` | the RSP program: the library's 3D pipeline |
| `mt_gen.py` | the real pack: draws the six pictures, makes their levels, cuts the tiles |
| `mt_testpack.py` | the stand-in pack, and `--verify` for any pack |
| `build.ps1` | the build |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its licence |

## Decisions

- **A missing tile's ancestor is loaded whole**, with the RDP tile's coordinate shift, and drawn with one of 256 unit meshes
  that differ in their texture coordinates. A child's part of an ancestor does not start on a whole texel, which a load of a
  part would need.
- **Pinned levels**: the two coarsest of every surface; for the floor three, so that no ancestor is more than four levels
  up. 106 tiles.
- **The ground**: the coarsest tiles in view are drawn first, without the Z buffer, and every tile reaches a quarter of a
  texel past its edge. Together they close the hairs that rounding leaves where a coarse tile meets two finer ones.
  `#SHOW_HOLES = 1` in `mega_texture.n64` clears the picture to magenta first, so that a hole would show.
- **The budget** of 256 tiles is held by an automatic bias. It also follows the CPU's measured time: it rises when the last
  picture took more than 27 ms of the 33.3 that 30 pictures a second allow, and comes down only when it took less than 21
  and the tiles are few enough.
- **The ceiling** has U = +x and V = -z, the floor V = +z: seen from below its print is not mirrored, and it reads upright
  for a viewer who faces north, where the tour opens.
- **The walls' coarsest level** is 4 x 1 tiles, so the plain view is 18 quads, not 6.
- **The tour** starts again when it ends.

## What is not done

Two neighbouring levels are not blended into each other, so a tile changes its level at once.
