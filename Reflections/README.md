# PureMetal tech demo: reflections

Screen-space reflections, after Tiago Sousa, Nickolay Kasyan and Nicolas Schulz, "Secrets of CryENGINE 3 Graphics Technology"
(Crytek), 2011. The march through the picture's own space is after Morgan McGuire and Michael Mara, "Efficient GPU Screen-Space
Ray Tracing", 2014. This program is an independent implementation in PureMetal, made from the published ideas and written
by Claude, Anthropic's AI model.

The font is Lato, under the SIL Open Font License (`OFL.txt`).

## Earlier work

Mirrors on the N64 have been made in other ways: by drawing the things a second time, turned over, behind the mirror, and by
pictures of the surroundings laid on shiny things. None of that work's code or text was used for this demo. What is done here is
the published method above: the finished picture and its depth are all the floor has to mirror.

## What it shows

A plaza at night after rain, at 20 pictures a second with 4 MB. Its stone floor mirrors the windows, the shops' signs, the
columns, a sign that turns, a lantern that swings and somebody who walks: sharp in the puddles, frayed and faint on the damp stone.

A title card of two pages opens it; any button goes on. Then the camera makes a tour of 50 seconds that begins again. Take
the controller and the camera is yours; after ten seconds without a hand on it the tour starts again.

| Control | |
|---|---|
| Stick | forward and back, turn |
| C left, C right | aside |
| C up, C down | look up, look down |
| A or Z | the view |
| L, R | less water on the floor, more |
| Start | the tour from its beginning |

| View | |
|---|---|
| Reflections | the picture |
| No reflections | the same picture without them; they are worked out all the same, so that its time can be compared |
| The reflections alone | what is laid over the floor |
| Rays | what became of each ray: green it met a thing, blue it went into the sky, red it was lost |
| Both | without them on the left, with them on the right |

The lines on the screen: the view and how much water lies on the floor; the steps of a ray, pictures a second as measured, pictures
that came late, the time from a picture's start until the CPU and the RDP are done with it; the RSP's time for the three parts of
the reflections and the CPU's time.

## How it works

`rf_ssr.n64rsp` explains itself at its head; in short:

1. **The wet floor** alone, 160 x 120, 32 bits: how high the ground lies there and how the stone's grain leans (RDP).
2. **The plaza**, 320 x 240, with its Z buffer (the library's 3D pipeline).
3. Side by side: the RDP makes the picture half as large, and a blurred copy of that; the RSP reads the Z buffer, finds the floor
   in it, and follows the rays: one for every second pixel of every second row, in at most 16 steps.
4. **What each ray met**: its color from the small picture, moved by the stone's grain, sharper or more blurred by the water, and how
   strong it is: more at a flat angle, less towards the picture's edge (RSP).
5. The RDP stretches that over the floor and blends it in.

- **A whole row marches together.** The floor is level and the camera does not roll, so for all the pixels of a row the mirrored ray
  climbs by the same number of rows a step, and its 1 / distance falls by the same amount. The CPU works out these numbers for each row,
  50 to 70 rows a picture; the RSP follows eight rays at a time.
- **The floor is known by its depth.** A pixel is floor when its depth is the one the row's number says, within 0.6 of a row. For that the
  drawn depth must be right; see "Decisions".

## Measured

These times are the emulator's. The tour's 1,000 pictures, three fields (50 ms) each:

| | average | longest |
|---|---|---|
| The whole picture, until the CPU and the RDP are done | 34.7 ms | 38.1 ms |
| The CPU, without its waits | 14.6 ms | 15.7 ms |
| The wet floor and the plaza (RSP and RDP) | 18.8 ms | 21.2 ms |
| The small pictures (RDP) | 5.8 ms | 6.2 ms |
| The depth read (RSP) | 1.7 ms | 1.7 ms |
| The march (RSP) | 3.6 ms | 4.0 ms |
| What the rays met (RSP) | 7.0 ms | 8.1 ms |
| The blending and the lines (RDP) | 2.7 ms | 3.0 ms |

None came late. The small pictures are drawn while the RSP reads the depth and follows the rays, so the parts overlap.

On a console the tour holds 20 pictures a second with none late. The whole picture takes 33 to 37 ms there; of the RSP's time
the depth read takes 1.7 ms, the march 3.5 to 4.1 ms and what the rays met 7 to 8 ms.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python with Pillow and numpy for the plaza and its pictures, which `rf_assets.py` makes, and PureMetal Forge with its
`tools` folder. The cartridge is `Reflections.z64` in the output folder; the built one is in [`../cartridges`](../cartridges).

## Files

| File | |
|---|---|
| `reflections.n64` | the program: the tour, the controller, the drawing, the text, the memory map, the result words |
| `rf_prog.n64rsp` | the RSP program: the library's 3D pipeline and the three segments below |
| `rf_ssr.n64rsp` | the depth and the floor in it; the march; what the rays met |
| `rf_ids.pmi` | the numbers both processors use |
| `rf_assets.py` | makes the plaza's meshes and draws its pictures |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its license |
| `build.ps1` | the build |

## Decisions

- **Three fields a picture**, 20 pictures a second.
- **The floor's corners lie on 16ths of a unit**, those of everything else on 1024ths (a unit is a little over 3 feet). The RSP multiplies the camera's matrix by the size of a
  mesh's unit and keeps 16 bits behind the point. With 1024ths of a unit a direction keeps 9 of them, and the floor's drawn depth
  was wrong by up to two rows: in some pictures whole parts of the near floor did not know themselves as floor and mirrored
  nothing. With 16ths the calculated error of the matrix is under a twentieth of a row over the tour.
- **One load controller** follows the whole picture's time: over 44 ms a ray gets a step less, down to 8. In the measured tour it
  never had to.

## What is not done

- What the picture does not show cannot be mirrored: what is behind the camera, beyond the picture's edge, or hidden behind
  something. Such rays are lost, and the reflection fades towards the edges. The view of the rays shows them in red.
- A thing is known only by the side the camera sees. Its underside, or its back, is not there to be mirrored.
- Only the level floor mirrors: not the fountain's water, not the columns, not the windows.
- The camera cannot roll: the march by whole rows needs a level horizon.
- The floor's test is worked out for the places and angles the controller allows, and was checked by calculation there, not by a run.
- In a run, A, R and C right have been tried, and the return to the tour after ten seconds; not the stick, nor the other buttons.
