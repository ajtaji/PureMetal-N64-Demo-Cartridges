# PureMetal tech demo: distance-field text

The technique is Chris Green's (Valve): "Improved Alpha-Tested Magnification for Vector Textures and Special Effects", 2007.
This program is an independent implementation in PureMetal for the Nintendo 64, made from the idea's description. It contains
none of his code.

The font is Lato (`OFL.txt` is its licence).

## What it shows

A letter is one picture of 32 x 32 bytes. An ordinary font's picture says how much of every texel the letter covers. This one
says how far every texel is from the letter's outline. The RDP's filter blends between texels, and a distance blended between two
places is still very nearly the distance there. The RDP's alpha compare then writes only the pixels that reach a threshold. So
the edge is as sharp as the screen allows, from letters of a few pixels to letters larger than the screen. Beside it stands the
same text from ordinary pictures of the same size in memory, which goes soft.

A title card of two pages opens the demo, four seconds a page; any button goes on. Then a tour of a minute goes through four
scenes and begins again:

| Scene | |
|---|---|
| The zoom | one line from 26 pixels wide to letters larger than the screen, beside the same line from ordinary pictures |
| The crawl | lines of text on a plane that goes away into the distance |
| The ring | three rings of words turning in space, their far sides seen from inside |
| The effects | outline, glow, shadow and weight, all from the one picture of a letter |

| Control | |
|---|---|
| A or Z | the next view |
| Cross left, cross right | the scene before, the next one |
| Stick | turns the text |
| C up, C down | nearer, farther |
| L, R | the most cuts an edge may have: 1 to 4 |
| B | stops the time, starts it again |
| Start | the tour from its start |

After ten seconds without a hand on the controller the tour goes on. The views, which the tour also goes through:

| View | |
|---|---|
| Distance text | the technique |
| Split | left distance text, right ordinary text |
| Ordinary text | the ordinary pictures alone; they have no outline, glow or weight |
| The distance as it is | the distance pictures drawn as if they were ordinary ones |
| Three edges | one cut, the combiner's ramp, three cuts |

The lines on the screen: scene, view and pictures a second as measured; the cuts an edge gets and the most it may have, the
glyphs whose triangles were made, the draws and the CPU's time to send them; the CPU's time, the time from the picture's start to
the RDP's last pixel, the longer of the two, and the pictures that came late. At the end of the effects, when the same letters
have been drawn with one, two and three cuts, the last line shows what each took.

## A smooth edge

One alpha compare writes a pixel or leaves it: the edge is a staircase. Four ways to soften it were looked at.

- **Several cuts: used here.** The text is drawn n times. The thresholds lie side by side over the distance that one pixel of the
  screen covers, and cut k is blended with the share 1 / (n - k + 1), so that a pixel inside k of the n cuts ends with k / n of
  the colour. It works at every size. The cost is n times the pixels; the triangles are worked out once and replayed. Three cuts
  are the usual number.
- **The combiner's ramp: only for small text.** The combiner can turn the distance into opacity directly, (texel - 128) x 1 +
  texel. Steeper than that leaves the range the RDP keeps, -128 to 383, and wraps round. This ramp is four texels wide. It is one
  pixel wide only when the text is drawn at a quarter of its size; larger text is soft. The view "Three edges" shows it.
- **Two combiner cycles.** A second cycle could double the ramp, but the distance would have to keep to half of its range first.
  This was worked out, not drawn.
- **Coverage.** The RDP's anti-aliasing smooths the edges of triangles, not of what alpha compare cuts out of them. Coverage
  multiplied by alpha has the ramp's own limit. This was worked out, not drawn.

## Measured

In the emulator, with its model of the console's times and 4 MB of memory, over the tour's 1,800 pictures:

| | average | most |
|---|---|---|
| The CPU's time a picture | 16.3 ms | 31.1 ms |
| The whole picture | 19.0 ms | 32.6 ms |
| Glyphs a picture | 80 | 181 |

Every picture stayed two fields, 30 pictures a second, and none was late. The edges had 2.72 cuts on average. The effects took
19.0 ms with one cut, 22.0 ms with two and 26.8 ms with three. The longest pictures are those of the crawl's and the ring's split
view, where both halves work out all the text; they have one cut, and little time is left.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>]

It needs Python with Pillow and numpy. The cartridge is `DistanceText.z64` in the output folder (without `-Out`, this folder);
the built one is in [`../cartridges`](../cartridges). It runs on 4 MB.

## Files

| File | |
|---|---|
| `distance_text.n64` | the program: scenes, tour, controller, load controller, small print, the memory map, the result words |
| `dt_draw.n64` | the technique: a text placed in space, its triangles (assembly), the cuts, the glow, the ramp |
| `dt_assets.py` | makes the letters' two sets of pictures, lays the texts out, paints the backgrounds |
| `build.ps1` | the build |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its licence |

## Decisions

- **The distance pictures** have 128 on the outline and 32 steps a texel, so they reach four texels to either side. That is far
  enough for the outline and the glow. A letter is 24 texels to the em; four of them fill the texture memory.
- **No program on the RSP.** The CPU works out a letter's two triangles once in assembly and a recorded block is replayed for
  every cut.
- **A run's glyphs are sorted by letter**, so that a letter used twice in a line is loaded once for each draw.
- **Only a part of a letter's picture is drawn**: what the outline and the glow need, or, for the letter itself, two texels round
  it. The RDP's time goes with the pixels it looks at, written or not.
- **One load controller** follows the whole picture's time and keeps its number of cuts for every scene and view apart. Over
  30 ms it takes a cut away, and at one cut it ends the crawl nearer.
- **Dim text has one cut** and a shadow at most two: there the staircase hardly shows.

## What is not done

The times above are the emulator's; on a console the demo has run through its title card and its tour, and they were not
measured there. The controller's functions have not been tried by a run.

The RDP blends three texels, not four, so very large letters show slight corners in their curves, and a corner of a letter is a
little rounded: one distance a texel cannot hold two edges. Text much smaller than its picture loses parts of its thin strokes,
distance text and ordinary text alike, because there are no smaller pictures for it.
