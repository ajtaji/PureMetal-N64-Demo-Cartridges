# PureMetal tech demo: Forward+, many lights in one forward pass

Forward+ is from Takahiro Harada, Jay McKee and Jason C. Yang, "Forward+: Bringing Deferred Lighting to the Next Level", Eurographics
2012. Giving each light a span of depth, so that a point leaves out those before and behind it, follows Ola Olsson, Markus Billeter
and Ulf Assarsson, "Clustered Deferred and Forward Shading", 2012. This program is an independent implementation in PureMetal, written by
Claude, Anthropic's AI model. The font is Lato.

## Earlier work

The two papers above describe the technique, for graphics processors that run a program for every pixel. In this collection the demo
`DeferredLights` also sorts lights into tiles of the screen. It draws the stone's color and normals into buffers, lights them
afterwards, pixel by pixel, and multiplies.

How this demo differs from `DeferredLights`: there is no buffer of normals and none of light. The hall is drawn once, already lit. So
glass that is blended over the picture can be lit like everything else. The price is that the light is as fine as the mesh.

## What it shows

A vaulted hall of about 92 x 115 feet at night, on the Nintendo 64, with pillars, niches and four panes of colored glass. 96 small
colored lights move through it, and where they meet their colors add up. The glass takes light from both its sides.

| Control | |
|---|---|
| A, Z | the next view, the last one |
| L, R | 16 lights fewer, 16 more: 32 to 128 |
| Stick | walk, turn |
| C up, C down | look up, look down |
| C left, C right | step aside |
| Start | back to the tour |

A title card of two pages opens the demo, six seconds a page; any button goes on. The tour takes 51 seconds. After ten seconds
without a hand on the controller it goes on.

| View | Pictures a second | |
|---|---|---|
| Forward+ | 30 | the finished picture |
| The tiles | 20 | each tile tinted by the length of its list |
| Every light, every vertex | 15 | the same picture made without the lists |
| Lights off | 30 | the hall in the light from everywhere |

The second and the third view are held at their pace, because they do not fit 30 a second; their line says so. The tour shows all four.

The lines on the screen are measured: the lights in the lists, of all; the lights a tile, on the average and at most; the sums of one
light at one vertex, of those it would take without the lists; the vertices lit; the milliseconds of the lists, of the light, of the
light without lists when it was last shown, and of the whole picture.

## How it works

1. The RSP moves the lights and makes the lists: 20 x 15 tiles of 16 x 16 pixels, up to 16 lights in each, the nearest ones first,
   each with its span of depth.
2. In four groups (walls, floor, vaults with their pillars, glass) the RSP lights the vertices of the meshes in view. A vertex looks up
   its tile and adds up the lights listed there: color x angle x fall-off. The library's 3D pipeline then draws the group, and the
   RDP multiplies the light with the stone. While it fills one group, the RSP lights the next.
3. The glass comes last, blended over the hall, from the same lists. After it the lights themselves are drawn as glows.
4. Beside that the CPU makes the next picture's camera and choice of meshes ready.

## Measured

All times are the emulator's, on its 4 MB machine, over one round of the tour: 1,400 pictures, none late. The first four pictures
after a change of the pace, 16 in all, are not judged.

| Milliseconds | average | most |
|---|---|---|
| The whole picture, Forward+ (two fields are 33.4) | 16.7 | 20.7 |
| The whole picture, the tiles | 22.3 | 29.2 |
| The whole picture, every light for every vertex | 34.3 | 36.4 |
| The whole picture, lights off | 17.4 | 18.3 |
| The lists, on the RSP | 0.5 | 0.8 |
| The light from the lists, on the RSP | 2.5 | 4.0 |
| The light without the lists, on the RSP | 16.8 | 18.0 |
| The CPU, beside all that | 11.4 | 13.6 |

Each view has its own stretch of the tour, so its times are those of other places in the hall than the next one's. That is why the
view without lights is not the shortest.

| | average | most |
|---|---|---|
| Vertices lit in a picture | 1,645 | 2,544 |
| Sums of one light at one vertex, with the lists | 3,780 | 6,112 |
| The same without the lists | 151,929 | |
| Lights in the lists, of 96 | 26 | |
| Lights in the fullest tile's list, of 16 places | | 14 |
| Bytes of RDP commands, of 261,120 | | 220,000 |

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python with Pillow and numpy, and PureMetal Forge with its `tools` folder. The cartridge is `ForwardPlus.z64` in the output
folder. It runs on 4 MB; the built one is in [`../cartridges`](../cartridges). The build works the tour out on the PC and stops
when a tile's list would have no free place left, a buffer
would be more than 90 % full, a picture would take more than 26 ms, the eye would come too near to a pane or a pillar, or a text would
not fit.

## Files

| File | |
|---|---|
| `forward_plus.n64` | the program: the picture, the tour, the controller, the memory map, the result words |
| `fp_prog.n64rsp` | the RSP program: the library's 3D pipeline and the two segments below |
| `fp_lists.n64rsp` | the lights moved and put into the tiles' lists, the glows (RSP assembly) |
| `fp_light.n64rsp` | the vertices lit from the lists (RSP assembly) |
| `fp_ids.pmi` | the numbers both processors use |
| `fp_assets.py` | the hall, its stone and glass, the lights' ways, the glow |
| `fp_check.py` | the tour worked out on the PC |
| `build.ps1` | the build |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its license |

## Decisions

- **Light for each vertex.** The RDP has no program for a pixel. So the meshes are fine where light can be seen: cells of about a foot and a half
  near the eye, of about four feet farther off, plain beyond the lights' reach.
- **Far patches are drawn as blocks.** Two or four plain patches of floor or vault that are all far become one piece.
- **Lists of 16 places.** If a list were full, the farthest light would be left out. On the tour that does not happen: at least two
  places are free in every list.
- **The hall is drawn from back to front where that is certain.** Floor and walls never hide each other and need no depth buffer; the
  vaults and pillars use it; the glass and the glows are only tested against it.
- **The lights' ways repeat with the tour**, so every round shows the same pictures, and the PC can check every field of it.

## What is not done

- The light is worked out for each vertex, not for each pixel. Between the vertices it is blended, so a pool of light has soft, slightly
  angular edges.
- Lights fade out between about 40 and 52 feet from the eye. Farther off they are neither listed nor drawn.
- The lights' places and ways are chosen: made from a number picked so that no tile's list runs full on the tour. With the controller, or
  with 112 or 128 lights, a list can run full.
- The lights cast no shadows and shine through walls and pillars. Nothing has a shine, only its color.
- The times in the tables are the emulator's. On a console the tour holds 30 pictures a second with none late, and the whole picture
  takes 13 to 22 ms there.
- The controller has not been tried by hand.
