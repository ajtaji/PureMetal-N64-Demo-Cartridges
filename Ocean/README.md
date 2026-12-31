# PureMetal tech demo: the ocean

Waves from a wind's spectrum by a Fourier transform, as in Jerry Tessendorf, "Simulating Ocean Water", 1999 to 2001. The fast
transform: James Cooley and John Tukey, 1965. This program is an independent implementation in PureMetal, made from the published
methods and written by Claude, Anthropic's AI model.

The font is Lato, under the SIL Open Font License (`OFL.txt`).

## Earlier work

- **A Fourier transform on the N64's RSP** was done before, for sound: libdragon's Opus audio decoder.
- **Water by summed sines** on the N64: Engine 64 by zoncabe, 2026, and Trino by vitorjordao, 2026.

None of those projects' code or text was used here. What is different: the transform makes the picture's waves. It adds up the
spectrum of a wind, 64 x 64 waves at a time, by Tessendorf's method, and the water's shape and color come from the result.

## What it shows

The open sea at sunset: swells and small chop, the sun's glitter on them, a sailing boat and a buoy riding the waves, a lighthouse
on a rock. 20 pictures a second on a machine with 4 MB.

A title card of two pages opens it; any button goes on. Then the camera makes a tour of 50 seconds that begins again. Take the
controller and the camera is yours; after ten seconds without a hand on it the tour starts again.

| Control | |
|---|---|
| Stick | turn; go on or back |
| C buttons | the camera: up, down, to either side |
| L, R | less wind, more: the waves' height |
| A or Z | the view |
| Start | the tour from its beginning |

| View | |
|---|---|
| The ocean | the picture |
| The grid | the surface's triangles over it, as the RSP raises them |
| The heights and the slopes | the long sea as two pictures of 64 x 64 |
| The waves | the two spectra: a dot is a wave, its place the direction and how short it is, its color goes round with its phase |

The lines on the screen: the view and the wind; pictures a second, the CPU's time, the time from a picture's start to the RDP's
last pixel, pictures that came late; the RSP's time for the waves, the textures, the grid, the drawing.

## How it works

The `.n64rsp` files explain themselves at their heads; in short, every picture:

- **The waves.** Two seas: a long one, about 260 feet square, and a short one of about 33 feet for the chop, each of 64 x 64 waves with
  heights from Phillips' spectrum. The RSP turns every wave's phase to the present moment, from the time itself, so nothing drifts.
- **The transform.** Three inverse transforms of 64 x 64 in 16-bit fixed point, eight columns at a time on the vector unit, three
  rounds of butterflies of four each way. Each carries two real fields: the height and a slope, the other slope and how sharp a
  crest is, the chop's two slopes.
- **The surface.** A grid round the camera in six rings, from cells of about 4 feet to cells of about 390. The RSP raises the vertices and
  gives them the sky's color in the direction the water mirrors.
- **The color.** From the slopes the RSP paints two textures of 32 x 32: how much each place mirrors, the sun's sparks, the foam
  on sharp crests. The two repeat at different sizes. One opaque layer: the RDP mixes from the deep water's color to the sky's.
  Farther off the texture gives way to its average, and that to one color; otherwise the horizon would be speckled.
- **What floats** takes its height and tilt from the same heights, read by the CPU at four places round it.

## Measured

The emulator's figures over one round of the tour, 999 pictures.

| Milliseconds a picture | Average | Most |
|---|---|---|
| The whole picture, of 50 | 28.1 | 34.7 |
| The CPU | 7.2 | 8.2 |
| RSP: the waves and three transforms (with a view's pictures) | 5.6 (5.4 without) | 7.5 |
| RSP: the textures (with a view's pictures) | 1.4 (1.3 without) | 2.3 |
| RSP: the vertices | 2.5 | 3.0 |
| RSP: the 3D pipeline, the last command's end | 8.3 | 9.9 |

No picture was late, and the load controller never had to act. The most a picture wrote for the RDP was 206,464 bytes; a buffer
holds 260,096 at least.

On a console the tour holds 20 pictures a second with none late. The whole picture takes 25 to 32 ms there; of the RSP's time
the waves and the transforms take 6 ms, the textures 1.3 ms, the vertices 2 to 3 ms.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python with numpy and Pillow, and PureMetal Forge with its `tools` folder. The cartridge is `Ocean.z64` in the output
folder; the built one is in [`../cartridges`](../cartridges).

## Files

| File | |
|---|---|
| `ocean.n64` | the program: tour, controller, views, text, the memory map, the result words |
| `oc_prog.n64rsp` | the RSP program: the library's 3D pipeline and the parts below |
| `oc_wave.n64rsp` | the waves' phases and the Fourier transform |
| `oc_paint.n64rsp`, `oc_soft.n64rsp` | the water's textures; their average for far away |
| `oc_mesh.n64rsp` | the surface's vertices |
| `oc_show.n64rsp` | the pictures of two views |
| `oc_ids.pmi` | the numbers both processors use |
| `oc_sea.py` | the spectra and the transform's tables |
| `oc_scene.py` | the rock, the boat, the buoy, the clouds |
| `oc_assets.py` | writes all of it for the cartridge |
| `oc_check.py` | stops the build when a text, a file or the memory map does not fit |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its license |
| `build.ps1` | the build |

## Decisions

- **Three fields a picture**, 20 pictures a second. The sea and the sky alone took up to 25.4 ms of the 33 that two fields have.
- **The sky is a dome 8 units round the eye**, drawn without depth and with the camera's turn alone. At 800 units the 3D pipeline's
  texture places were too coarse for its clouds. Its mesh has a coarse unit, 1/16: the pipeline works the unit into the matrix, and
  a fine one left so few bits there that the horizon lay aslant. The strip under the horizon has the far sea's color.
- **The two far rings have wide cells**, for the 3D buffers: there the water is flat and a few lines high.
- **One load controller** follows the whole picture's time. A picture over 44 of the 50 ms, and the finest ring goes; after thirty
  under 38 ms it comes back.
- **The transform was checked in numbers**: the 4,096 heights the emulated machine had after the tour's last picture were the same
  as those of a model of the RSP code, and at most 23 off the exact sum, whose greatest is 23,688.

## What is not done

- The waves only go up and down. Tessendorf's sideways shift, which makes crests sharper, is left out.
- The long sea repeats every 260 feet or so and the chop every 33. The two together, the distance and the camera's height hide it for the
  most part; from high up it can be found.
- The boat and the buoy ride on the sea but do not disturb it: no wake, no ring round the rock.
- The water mirrors the sky's colors and the sun, not the clouds, the boat or the rock.
- What floats follows the picture before, a twentieth of a second late.
- Where a high wave slopes away from the eye the chop's texture is pressed into dark streaks: it has no smaller copies.
- Between two rings of the grid single pixels can stay open. At the rock its foot shows through them as dark dots.
- The grid view's far lines are broken, and the boat's hull is a few plain blocks.
- The horizon can be a row aslant in a rare picture: by a model of the pipeline, one of the tour's 999.
- The stick, Start, C up and C down have not been tried by a run. L, Z and C left have; A, R and C right in an earlier build.
- With the camera steered by hand, the most bytes a picture writes are known from a model only: 213,024.
