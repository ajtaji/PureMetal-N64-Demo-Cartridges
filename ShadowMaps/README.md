# PureMetal tech demo: depth-compared shadow maps

Shadow maps are from Lance Williams, "Casting Curved Shadows on Curved Surfaces", 1978. Their softened comparison is from William
Reeves, David Salesin and Robert Cook, "Rendering Antialiased Shadows with Depth Maps", 1987. This program is an independent
implementation in PureMetal, written by Claude, Anthropic's AI model. The font is Lato, under the SIL Open Font License (`OFL.txt`).

## Earlier work

Realtime shadows on the N64: n64graphicsdemo by James Lambert, 2021. It shows a shadow volume, and a shadow image drawn off the
screen and projected onto the scene.

How this demo differs; none of that project's code or text was read or used:

- what is drawn from the light's place is its depth, not a picture of the shadow;
- the RSP compares that depth with the picture's own, pixel by pixel. So there is no choice of what throws a shadow on what: things
  shade the ground, each other and themselves.

## What it shows

The court of a cloister at night, on the Nintendo 64. A lantern swings on its chain, and the shadows of the columns, the statue, the
well and the turning wheel swing with it. They are worked out anew for every picture; none is painted in. A small blue lamp circles
through the court. It gives light, but casts no shadows.

| Control | |
|---|---|
| Stick | walk, turn |
| C up, C down | look up, look down |
| C left, C right | step aside |
| L, R | the bias, 0.00 to 0.40 |
| A or Z | the next view |
| Start | the tour from its start |

A title card of two pages opens the demo, six and a half seconds a page; any button goes on. The tour takes 52 seconds. After ten
seconds without a hand on the controller it goes on.

| View | |
|---|---|
| Off and on | the left half without shadows, the right half with them |
| Shadow maps | the finished picture |
| No shadows | the same without the last step |
| The light's depths | the map: what the lantern sees, near things bright |
| The shade alone | how much of the lantern's light arrives, at half the size, smoothed |

**The bias** is how much nearer to the lantern something must be before it counts as in the way. With too little of it a lit surface
shades itself in specks, because the map's texels are coarser than the surface's slope. With too much, a shadow comes loose from what
throws it and thin shadows are lost. The tour shows both beside the statue and says so on the screen; 0.10 is the demo's own.

The lines under the picture are measured: the map's size, the bias, pictures a second, the late pictures (made in more than three
fields or shown for more), the times of the court with the map, of the comparison, of the softening, and of the whole picture.

## How it works

1. The RDP draws the court, 320 x 216, with a Z buffer, lit as if nothing stood in the way.
2. The RDP draws what casts a shadow from the lantern's place, 160 x 160. Its Z buffer is the map.
3. The CPU, beside both, writes the picture's lines and makes the next picture ready.
4. The RSP takes every second pixel of every second line, eight at a time. The place in the map is a straight-line function of the
   pixel's column, its line and the reciprocal of its depth, so it takes three sums and one reciprocal a pixel. The lookup is moved by a
   pattern of 4 x 4 pixels.
5. The RSP takes the mean of 4 x 4 answers, which turns the pattern into a soft edge. A neighbor whose depth differs by some ten 
   percent is another thing and is left out.
6. The RDP lays night blue over the picture, as much as light is missing, smoothed to the full size. The lantern, its ropes, the
   glows and the lines come after that.

## Measured

In the emulator, on its 4 MB machine, over one round of the tour: 1,050 pictures at 20 a second, none late.

| Milliseconds | average | most |
|---|---|---|
| The whole picture (three fields are 50.14) | 36.3 | 40.3 |
| The court, until the RSP has done its triangles | 11.0 | 14.8 |
| The map, until the RSP has done its triangles | 4.3 | 5.1 |
| The RDP alone, until both are drawn | 7.4 | 9.7 |
| The comparison, on the RSP | 8.2 | 9.4 |
| The softening, on the RSP | 1.9 | 1.9 |
| The shade, the lantern, the glows and the lines | 3.4 | 5.0 |
| The CPU, beside all that | 10.3 | 12.1 |

The court has 1,128 triangles a picture on the average and 1,552 at most, the map 413 and 430.

The longest picture is the round's second, from the south walk with the court in view. A picture's triangles made 141,496 bytes of RDP
commands at most.

On a console the tour holds 20 pictures a second with none late. The whole picture takes 33 to 40 ms there: the court with the map
21 to 25 ms, the comparison 7.4 to 8.7 ms, the softening 1.9 ms.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python with Pillow and numpy, and PureMetal Forge with its `tools` folder. The cartridge is `ShadowMaps.z64` in the output
folder; the built one is in [`../cartridges`](../cartridges). It runs on 4 MB.

## Files

| File | |
|---|---|
| `shadow_maps.n64` | the program: the picture's passes, the load, the memory map, the result words |
| `sm_engine.n64` | the numbers for the RSP, the shade over the picture |
| `sm_tour.n64`, `sm_card.n64` | the tour and the controller; the title card |
| `sm_prog.n64rsp` | the RSP program: the library's 3D pipeline and the segments below |
| `sm_rsp.n64rsp` | the comparison and the softening (RSP assembly) |
| `sm_ids.pmi` | the numbers both processors use |
| `sm_assets.py` | the court and its textures |
| `sm_check.py` | lays out every text the program shows and stops the build when one does not fit |
| `build.ps1` | the build |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its license |

## Decisions

- **The shade is an overlay.** The court is drawn once, fully lit, and darkened where the light is missing. Drawing it twice, dark and
  lit, would take the RDP too long.
- **The ground and the outer walls are not in the map.** They only catch shadows: nothing that can be seen lies behind them. Without
  them the RDP has about a quarter of the map's pixels to fill (counted on the PC).
- **The court is drawn before the map.** The RDP fills the court more slowly than the RSP makes its triangles, and the RSP uses that
  time for the map's.
- **The meshes are in 256ths of a unit.** The library's vertex code takes the mesh's unit into its matrix, whose numbers end at
  65,536ths. With 2,048ths a direction keeps only nine bits and the drawn depths tilt. Worked out with the library's model on the PC, for
  the tour and for 400 places and directions taken at random, at the court's corners in view and in the lantern's light:

  | Largest error, units | 2,048ths | 256ths |
  |---|---|---|
  | The camera's depth | 0.63 | 0.08 |
  | The map's depth | 0.22 | 0.03 |
  | The two compared, a bias of 0.10 between them | 0.27 | 0.05 |

- **The picture has 216 lines and the text a bar of its own**, so that nothing lies over the shadows.
- **One load controller.** When a picture took more than 46 ms, the map is drawn for every second picture only, until 41 pictures have
  been under 41 ms.

## What is not done

The controller of the load never had to act in the tour, so its lower step has not been seen at work. Of the hand controller only A and
R were pressed, once and together, in the emulator: the view changed and the bias rose. The stick, C, L, Z, Start and the tour's return
after ten seconds have not been tried.

One lamp casts shadows. The lantern's shade lies over everything, so it dims the small lamp's light too. The lantern lights a round
cone below it; outside the cone, on the upper walls and the roof, it is dark.

The shade has half the picture's size, and the map 160 x 160 texels for the whole court. Thin things such as the wheel's spokes have
ragged shadows, and their own shading is coarse. Shadows are equally soft near and far from what throws them. With no bias the specks
show only on what is in the map, not on the ground and the walls. Along the edge of the roof against the sky there is a thin dashed
line, where the shade's half-size pixels miss the roof's last line.

A television may hide the lowest of the two lines of text.
