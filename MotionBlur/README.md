# PureMetal tech demo: motion blur along each pixel's own path

A camera's shutter stays open for a moment, and what moves in that moment is smeared along its way. This demo gives the Nintendo 64
such a shutter: for every pixel of a half-size picture the RSP works out where that point of the scene stood on the screen in the
picture before, and blurs the finished picture along that path, each pixel by its own direction and its own length.

The method is that of Gilberto Rosado, "Motion Blur as a Post-Processing Effect", GPU Gems 3, 2007; the pixels' different
starts between two fetches, and what a blur of this kind cannot do, are treated in Morgan McGuire, Padraic Hennessy, Michael
Bukowski and Brian Osman, "A Reconstruction Filter for Plausible Motion Blur", 2012. This program is an independent
implementation in PureMetal, written by Claude, Anthropic's AI model. The font is Lato.

## Earlier work

Motion blur on the N64 came before as whole pictures mixed over time; here each pixel is blurred along its own path. The older way
mixes the picture before into the new one, so what moved is seen twice or more, and pictures already shown go on being seen. Here
only one picture is used: nothing of the one before is mixed in, only the camera's place in it is known.

## What it shows

A racing sled on a closed course: a canyon at sunset, and a tunnel of lights. Near walls and lamps streak past, the far ridge
stays sharp, and when the camera swings round the sled the whole picture is smeared sideways. Once the time stands still: a
still picture has no blur.

It runs in 4 MB. It shows 20 pictures a second.

A title card of two pages opens it, six seconds a page; any button goes on. Then one round of the course takes 53 seconds, and
the next begins without a cut. Take the controller and the sled is yours.

| Control | |
|---|---|
| Stick | steer: aside, up and down |
| C up, C down | the speed |
| C left, C right | swing the camera round the sled |
| R, L | the shutter: open longer, shorter |
| B | stop the time, and let it go on |
| A or Z | the next view |
| Start | the tour from its start |

After ten seconds without a hand on it the tour goes on. The views, which the tour also goes through:

| View | |
|---|---|
| Motion blur | everything |
| Without it | the picture as the RDP drew it |
| The paths | each pixel's path as a color: to the right red, to the left blue, up or down green, the longer the brighter; black stands still |
| Without, with | the left half as drawn, the right half blurred |

The lines on the screen: the view, the speed, in kilometers an hour (a unit counts as about 13 feet), how much of a picture's time the shutter is open; the times
of the RSP's parts and of the whole picture; pictures a second as measured, the pictures that came late, the CPU's time, the
triangles sent. The times are those of the picture before; just after a change of view they are left out, because they would be the other
view's.

## How it works

When the RDP has finished the scene, the RSP takes three steps (`mb_blur.n64rsp` explains each) and the RDP a fourth:

1. **The paths.** For each of 160 x 96 small pixels the RSP reads a word of the Z buffer. Its place on the screen and its depth, together,
   go through one matrix: this picture's screen to the last one's. One reciprocal gives the place it had, and the difference is
   its path. Half the shutter's share of it is kept, in eighths of a small pixel; a path too long for step 3 is made shorter and
   keeps its direction (a second reciprocal).
2. **The small picture.** The picture at half its size, with its edges repeated round it.
3. **The blur.** For each small pixel the mean of 1, 4, 8 or 16 places along its path, by the longest path of its tile of 16 x 4.
   The RSP cannot load from eight addresses at once: the vector unit works out the next addresses while the scalar unit loads
   this fetch's texels one at a time. Beside the color it writes the blur's share, which grows with the path's length.
4. **The mix.** The RDP stretches the blurred picture to full size and blends it over the sharp one by its share, with an
   ordered dither. Where the share is nothing the pixel stays exactly what the RDP drew.

**How many fetches** is decided before a picture is made. The two cameras say how far a point moves on the screen once its
distance is known, and the course is roughly a floor and two walls: on that plain box the program works out the paths of 48 places
and from them the time the blur will take. If the picture would become too long, its pixels take at most 8 or 4 fetches. Behind the
plan stands a net: a picture that did take too long lowers the most for those after it.

The sled flies with the camera, so on the screen it stands still. The RDP draws it last, over the blurred picture, against the
scene's Z buffer: it is sharp, and the world behind it streaks.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python with Pillow and numpy, and PureMetal Forge with its `tools` folder. The cartridge is `MotionBlur.z64` in the output
folder; the built one is in [`../cartridges`](../cartridges). The course, its textures and the fonts are made on the way; nothing is
downloaded, and nothing of another demo is used.

## Files

| File | |
|---|---|
| `motion_blur.n64` | the program: the flight, the paths' matrix, the scene, controller, text, the memory map, the result words |
| `mb_blur.n64rsp` | the blur: the three steps on the RSP |
| `mb_prog.n64rsp` | the RSP program: the 3D pipeline of LibPureMetal64 and the blur |
| `mb_ids.pmi` | the numbers both processors use |
| `mb_assets.py` | the course, its meshes and textures |
| `Lato-Regular.ttf`, `OFL.txt` | the font Lato and its license, the SIL Open Font License |
| `build.ps1` | the build |

## Times

These are the emulator's: one round of the tour and the first 120 pictures of the next, 1,181 pictures.
The tour flew by itself; the times of a flight steered by hand are not measured.

| Milliseconds | average | most |
|---|---|---|
| The whole picture (three fields are 50.05) | 32.2 | 37.8 |
| The scene, until the RDP has drawn it | 15.6 | 18.7 |
| The paths | 3.0 | 3.1 |
| The small picture | 2.4 | 2.4 |
| The blur | 8.5 | 14.0 |
| The mix, and the sled | 3.5 | 3.7 |
| The CPU's own work, most of it beside the others' | 9.7 | 11.0 |

No picture was late. 93 of them took fewer than 16 fetches a pixel, 7 of those only four, all by the plan; the net behind it was not needed. A
picture sends 1,699 triangles on average, 2,693 at most, and fills at most 174,112 of its buffer's 229,376 bytes.

On a console the tour holds 20 pictures a second with none late. The whole picture takes 33 to 35 ms there with the blur and 15 ms
without it; the paths take 3 ms, the blur 11 to 13 ms.

## Decisions

- **The scene is 192 lines high, the text has 48 of its own below it.** The RDP writes the text while the RSP works on the lines
  above; what the text would cover is neither drawn nor blurred.
- **Every picture stays for three fields**, 20 pictures a second.
- **The path lies on both sides of the pixel**, half before it and half behind. So the edges the blur makes stay where the sharp
  picture has them, and a path may be twice as long as the window it is fetched from allows to one side: up to 46 pixels across.
- **The sky and the ridge have no depth**, so they count as infinitely far: only a turn moves them. They begin at the horizon; what lies
  under them is one filled rectangle.
- **Coarse meshes by distance.** A piece of the course 80 units away or more is drawn with a quarter of its rings.
- **A round begins as the last one began**: everything the tour carries from place to place is set again when it comes round.
- **What can be seen from where** on the course is worked out by `mb_assets.py`: a picture draws the pieces on its list.

## What is not done

Things that move by themselves get no blur of their own: only the camera's movement is blurred. The sled is therefore drawn after the
blur, and its bank and its small rise and fall are not blurred. Each pixel is blurred along its own path only, so a near thing's
streak ends at its edge and does not reach over the sharp ground behind it; McGuire and his co-authors solve that with the longest
path near each pixel, which is not done here. A path longer than 46 pixels across or 30 up and down is cut to that. The paths are
those of the half-size picture.

With the time stopped nothing blurs, not even when the camera is swung round the sled by hand: the picture before counts as this one.

**The controller** has been tried little: one press of four buttons together for a second, in the emulator. A changed the view, B
stopped the time, L closed the shutter from 100 to 60 percent, C right swung the camera round the sled and it came back; ten seconds
after the hand was off, the tour went on with its shutter open. Not tried: the stick, R, Z, Start, C up, C down, C left, a second press
of B, and a button that ends the title card. As the time stood still during that press, a blur made by the hand's own swing or with
the shutter as the hand set it has not been seen either.
