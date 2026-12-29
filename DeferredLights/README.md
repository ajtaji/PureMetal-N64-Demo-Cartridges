# PureMetal tech demo: deferred lighting with dozens of lights

Deferred shading goes back to Michael Deering and others, 1988, and to Takafumi Saito and Tokiichiro Takahashi, 1990. Lights sorted
into tiles of the screen are from Ola Olsson and Ulf Assarsson, "Tiled Shading", 2011. This program is an independent implementation
in PureMetal. The font is Lato.

## Earlier work

Deferred rendering on the N64: after HailToDodongo's Tiny3D high-resolution texture example, 2025
([22_bigtex](https://github.com/HailToDodongo/tiny3d/tree/main/examples/22_bigtex)). By its public description it draws texture
coordinates and shading into buffers of their own and looks the texels up in a second pass over the screen, so that a texture can be
far larger than the RDP's 4 KB.

How this demo differs; none of that project's code was read or used:

- what is put off here is the light, not the texture. There, the shading is already worked out when it goes into its buffer; here
  the first passes know nothing of any light;
- it keeps a buffer of normals and a depth buffer for the light, and finds each pixel's place in the room from them;
- the lights are sorted into tiles of the screen, and the RSP lights every pixel from the list of its tile.

The textures are the ordinary small ones, drawn by the RDP.

## What it shows

A dark crypt, 16 x 20 metres, with columns, arches, vaults and tombs, on the Nintendo 64. 32 to 48 small coloured lights wander
through it. Each lights the stone pixel by pixel with its own colour, reach and fall-off, and where they meet their colours add up.

| Control | |
|---|---|
| Stick | walk, turn |
| C up, C down | look up, look down |
| C left, C right | step aside |
| L, R | fewer lights, more: 8 to 48 |
| A or Z | the next view |
| Start | the tour from its start |

A title card of two pages opens the demo, six seconds a page; any button goes on. The tour takes 51 seconds. After ten seconds
without a hand on the controller it goes on.

| View | |
|---|---|
| Lit | the finished picture |
| Colour only | the stone's own colour with a fixed shade, before any light |
| Normals | which way the stone faces, as colours, at half the size |
| The light buffer | the light alone, at half the size |
| Lights a tile | the finished picture, each tile tinted by the length of its list: blue to 4, green to 9, yellow to 15, red to 23, then purple |

The lines on the screen are measured: the lights; pictures a second; the late pictures, made in more than three fields or shown for
more; the lights worked out for a tile, on the average and at most; the CPU's time and the whole picture's; the times of the normals,
of the stone together with the light, of the light alone, and of the multiplication.

## How it works

1. The RDP draws the stone's normals as colours, 160 x 120, with a depth buffer of that size.
2. The RDP draws the stone's colour, 320 x 240.
3. Beside that the RSP makes the light buffer, 160 x 120. For each tile of 16 x 16 screen pixels it takes the tile's list, leaves out
   the lights that do not reach the tile's depths, and lights the pixels eight at a time: the place from the depth, the normal, then
   each light's angle and fall-off.
4. Beside both the CPU moves the next picture's lights and puts each into the lists of the tiles it can reach.
5. The RDP multiplies the two buffers into the picture, and draws the lights themselves as glows behind whatever stands before them.

## Measured

In the emulator, on its 4 MB machine, over one round of the tour: 1,020 pictures at 20 a second, none late.

| Milliseconds | average | most |
|---|---|---|
| The whole picture (three fields are 50.14) | 37.3 | 44.7 |
| The normals, on the RSP | 5.9 | 7.7 |
| From there until the light begins | 6.7 | 10.0 |
| The stone and the light, beside each other | 24.8 | 31.2 |
| The light alone, on the RSP | 17.6 | 23.7 |
| The multiplication (in the view of the tiles with their tints) | 5.0 | 7.9 |
| The glows and the lines | 1.6 | 2.0 |
| The CPU, beside all that | 18.9 | 25.1 |

The longest picture is one with 48 lights in the east aisle. The tour had 45.8 lights on the average, never fewer than 32, and all 48
in 584 of its 780 lit pictures. The RSP worked out 3,283 lights a picture for the 300 tiles, 34 for the fullest one.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python with Pillow and numpy. The cartridge is `DeferredLights.z64` in the output folder. It runs on 4 MB; the built
one is in [`../cartridges`](../cartridges). `-Room` builds a plain room with two columns in the crypt's place, for tests of the buffers.

## Files

| File | |
|---|---|
| `deferred_lights.n64` | the program: the picture's passes, the tour, the controller, the memory map, the result words |
| `dl_lights.n64` | the lights moved and sorted into the tiles' lists (VR4300 assembly) |
| `dl_prog.n64rsp` | the RSP program: the library's 3D pipeline and the segment below |
| `dl_light.n64rsp` | the light buffer (RSP assembly) |
| `dl_ids.pmi` | the numbers both processors use |
| `dl_crypt.py` | the crypt, its stone, the lights' ways, the glow |
| `build.ps1` | the build |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its licence |

## Decisions

- **The light buffer has half the picture's size** each way. At the full size it would have four times the pixels, and there is no
  time for them. The stone keeps its full size, so its joints stay sharp under a soft light.
- **The RDP multiplies**, with its two textures at once and its own filter for the light. The RSP has no time left for it.
- **The normals have a pass of their own**, at half the size, and coarser meshes: a flat wall has the same normal all over it.
- **The fall-off** is colour x min(1, 3 x max(0, normal . way to the light)) x (1 - u) squared, u the squared distance in reaches. It
  ends at the reach, so a tile can leave a light out, and it needs no square root.
- **The light goes into the queue before the end of the colour buffer.** That end is a list the RSP can hand over only when the RDP
  has read all before it. Behind it the light waited until the stone was drawn, and the two stood in line.
- **Every picture's triangles begin in an empty buffer.** Otherwise a buffer would run full in the middle of a picture, and the RSP
  would wait there until the RDP has read it. The fullest picture of the tour makes 215,080 bytes of commands; a buffer holds 254 KB.
- **The stone is never brighter than 0.72.** The last step is stone x light x 2, and the RDP turns results of 1.5 and more into 0.
- **No pattern in the light buffer.** A dither there is made twice as large with the light and shows as a hatch. The last
  multiplication has the RDP's noise instead.
- **One load controller.** A picture stays for three fields. When one took more than 44 ms and the light was what it waited for, four
  lights go; below 40 ms two come back. In the tour it never goes below 32. When the stone was what it waited for, fewer lights would
  make the crypt darker and the picture no shorter.
- **Far off, the columns have fewer triangles**, in the normals and in the stone alike: from the second slice of the hall
  after the eye's own on, and in the other aisle when the eye is in one.
- **The walk ends 3.3 units before the aisles' ends.** From their corners one looks along the whole hall and across it, and that is
  more stone than one buffer holds.
- **The multiplication is recorded once, during the title card.** Its commands never change, and recording them takes the CPU several
  milliseconds. Done at the tour's first picture, it made that one the longest of all.

## What is not done

The times above are the emulator's. On a console the demo has run through its title card and its tour with no picture late; a
picture took about one to two milliseconds longer there (41.9 ms where the emulator has 39.9).

That the walk's views fit a buffer is worked out, not measured: a model of the triangles in view, which was within one per cent of the
tour's measured figure, gave at most 214 KB for 2,500 places and directions taken at random, and 227 KB for the worst found by
searching along the walls.

The lights cast no shadows and shine through walls and columns. The stone has no shine, only its colour. Along an edge the light of one
side runs up to a pixel or two into the other, and where a bright and a dark side meet the edge has steps. A list holds 63 lights at
most. The controller has not been tried by hand.
