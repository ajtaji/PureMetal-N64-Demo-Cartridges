# PureMetal tech demo: the grand hall

The idea shown here - mega textures on the Nintendo 64: a picture far larger than the 4 KB texture memory, kept as mipmap levels cut into pieces that fit it and loaded as the view needs them - was demonstrated on real hardware by James Lambert in "megatextures", his entry for the 2023 N64brew game jam (video: "How I implemented MegaTextures on real Nintendo 64 hardware"). This program is an independent implementation in PureMetal, made from the public description of the idea. It contains none of his code, tools or art.

The teapot is Martin Newell's classic Utah Teapot.

## What it shows

The hall of the MegaTexture demo, 64 x 16 x 64 units under 25 MB of pictures, with a chrome teapot on a dais in its middle.
The teapot shows the hall in its surface. Two lights circle it and light it.
A fountain of sparks falls from each light and bounces on the floor, and a column of them turns round the teapot; the RSP
projects them and the RDP sorts them by depth against everything else.
The bright parts of the picture glow (bloom).

It needs the Expansion Pak (8 MB); without it a message says so. It shows 20 pictures a second.

A title card of two pages opens it, about six seconds a page; any button goes on. Then the camera makes a tour of about a
minute: in from the south, round the teapot, close round it, up over the column of sparks, down along the floor to the plaque
on the south wall, along the west wall and back. Take the controller and the camera is yours.

| Control | |
|---|---|
| Stick | walk, turn |
| C up, C down | look up, look down |
| C left, C right | step aside |
| Cross up, cross down | LoD bias: coarser and fewer tiles, finer and more |
| L, R | fewer particles, more: 256 to 1,024 |
| A or Z | the next view |
| Start | the tour from its start |

After ten seconds without a hand on it the tour goes on. The views, which the tour also goes through once on its way round the
teapot:

| View | |
|---|---|
| The grand hall | everything |
| No bloom | the same without the glow |
| No particles | the same without the sparks |
| LoD colours | every tile of the hall tinted by the level it was drawn from; without the bloom, which would colour the tints |
| The teapot plain | the teapot with its light but without its reflection |
| Coarsest level | the hall from its coarsest tiles alone |

The lines on the screen: the view, the pack's size, pictures a second as measured; tiles drawn, loaded, found in the cache and
missing (drawn from a coarser one); the LoD bias in force, the CPU's time a picture, the time from the first hand-over to the
RDP's last pixel, the pictures that came late; the particles drawn and in the air, the whole picture's time and the longest yet.

## Building

    .\build.ps1 [-StandIn | -Pack <mega.mtx>] [-Out <folder>] [-Forge <PureMetalForge.exe>]

The switches are those of `..\MegaTexture\build.ps1`: the hall's real pack (Python with Pillow and numpy), its stand-in pack, or
a pack already made. The cartridge is `GrandHall.z64` in the output folder (without `-Out`, this folder), 25 MB; the built one is in
[`../cartridges`](../cartridges). The hall's engine, its picture tools and the
font are used from the MegaTexture folder; nothing of them is copied here.

## Files

| File | |
|---|---|
| `grand_hall.n64` | the program: the things in the hall, camera, controller, text, the memory map, the result words |
| `gh_prog.n64rsp` | the RSP program: the library's 3D pipeline and the segments below |
| `gh_sphere.n64rsp` | the chrome: light and reflection coordinates (from the demo SphereUV) |
| `gh_sparks.n64rsp`, `gh_physics.n64` | the particles: drawing on the RSP, movement on the CPU (from the demo TexParticles) |
| `gh_bloom.n64rsp` | the bloom: bright parts at an eighth of the size, blurred (from the demo HdrBloom) |
| `gh_ids.pmi` | the numbers both processors use |
| `gh_assets.py` | the teapot's mesh, the reflection made from the hall's pack, the sparks' pictures |
| `build.ps1` | the build |

## Decisions

- **The reflection** is one picture of 64 x 32 texels, the hall as a mirror ball in its middle shows it to a viewer in the
  south, made from the pack when the cartridge is built. It belongs to the room, not to the camera, as in SphereUV: it slides
  over the chrome as the camera goes round. So it is right from the south and an approximation from elsewhere.
- **The next picture is prepared inside the present one**, while the RSP and the RDP draw: camera, blocks, choice of tiles.
- **The sparks live in the room.** The physics of TexParticles starts its fountain in the middle of its own space; a spark that
  has just started is moved to its light, and from then on it flies free while the light goes on.
- **One load controller.** It follows the whole picture's time, CPU and RDP together. Every picture stays for three fields,
  20 pictures a second: at two the hall's print had to be given up for the time. When a picture took more than 46 ms of the
  50, first the particles go, 32 a picture down to 256; then the hall's LoD bias rises.
  On the way back the bias comes down first.
- **The hall is drawn at 72 % of its light**, just below what the bloom takes for bright. Its pages are white; with a threshold
  alone they would glow more than the sparks and wash their print out. The glow's colour is lifted towards a warm white,
  because the blender fades from the picture to a colour and a dark one would dim the walls.
- **The spout is a mesh of its own**, drawn with its back sides: its mouth is open, and without them it had holes.
- **The bloom starts at line 36**, as in HdrBloom: the picture's top 36 lines do not glow.

## What is not done

The tour stands still for a moment at each of its stops. Two neighbouring levels of the hall are not blended into each other, so
a tile changes its level at once.
