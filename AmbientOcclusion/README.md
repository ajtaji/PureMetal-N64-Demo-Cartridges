# PureMetal tech demo: ambient occlusion

Screen-space ambient occlusion: Martin Mittring, "Finding Next Gen: CryEngine 2" (Crytek), 2007. This program is an independent implementation in PureMetal for the Nintendo 64, made from the public description of the idea.

## What it shows

A courtyard of steps, pillars, crates, barrels, pots and a statue in a flat, even light. No shadow is drawn into any texture or
colour. With the technique on, soft shade gathers in the corners and under the things that stand on the ground. It is worked
out anew for every picture, from nothing but the picture's Z buffer.

It runs on a console with 4 MB and shows 30 pictures a second.

A title card opens it, ten seconds; any button goes on. Then the camera makes a tour of 50 seconds: over the courtyard to the
statue, past the crates to the steps and the niche, through the arcade and back to the statue's foot. Take the controller and
the camera is yours.

| Control | |
|---|---|
| Stick | walk, turn |
| C up, C down | look up, look down |
| C left, C right | step aside |
| L, R | a smaller radius, a larger one: 6 to 14 pixels |
| A or Z | the next view |
| Start | the tour from its start |

After ten seconds without a hand on it the tour goes on. The views, which the tour also goes through:

| View | |
|---|---|
| Off and on | the picture without the occlusion on the left, with it on the right |
| Occlusion alone | white where there is none |
| Ambient occlusion | the picture with it |

The lines on the screen: the view, how many neighbours a pixel looks at, the radius in pixels, pictures a second as measured;
the RSP's time for the depth, the occlusion and the blur, the triangles handed to it; the CPU's time a picture, the whole
picture's time, the longest yet, the pictures that came late.

## How it works

1. The library's 3D pipeline draws the courtyard, with its Z buffer.
2. The RSP reads every second pixel of every second line of the Z buffer and makes the RDP's 16-bit depth word, a small
   floating form, into an even number.
3. The RSP looks at 8 neighbours of each of the 160 x 120 pixels, in four pairs that lie opposite each other, and counts the
   pairs that stand out in front of the face the pixel lies on. The pattern turns from pixel to pixel in a 4 x 4 tile.
4. The RSP blurs the counts over 4 x 4 pixels, exactly one such tile, and the pattern is gone.
5. The RDP stretches the result over the picture and darkens it.

All arithmetic on pixels is done by the RSP's vector unit, eight at a time. `ao_rsp.n64rsp` explains it line by line.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>]

needs Python with Pillow and numpy. The cartridge is `AmbientOcclusion.z64` in the output folder (without `-Out`, this
folder); the built one is in [`../cartridges`](../cartridges).

## Files

| File | |
|---|---|
| `ambient_occlusion.n64` | the program: courtyard, camera, controller, text, the memory map, the result words |
| `ao_engine.n64` | the occlusion's numbers, its three RSP commands, its place in the picture |
| `ao_rsp.n64rsp` | the three commands on the RSP, and the form of the Z word |
| `ao_prog.n64rsp`, `ao_ids.pmi` | the RSP program: the library's 3D pipeline and the three; the numbers both processors use |
| `ao_assets.py` | the courtyard's meshes and textures, all made from rules |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its licence |
| `build.ps1` | the build |

## Decisions

- **The depth is linear in 1 / distance, not in the distance.** Across a flat face 1 / distance changes evenly from pixel to
  pixel. So a pixel and two neighbours on opposite sides of it lie on one face when the two add up to twice the pixel, at any
  slope: no normal, no division, and a floor seen at a flat angle does not shade itself. A length in the courtyard comes back by
  one multiplication.
- **Neighbours are looked at in opposite pairs**, 4 pairs for 8 neighbours. A pair counts when it stands out of the face by
  0.08 to 1.5 units.
- **The upper limit is against haloes.** Without it a far wall gets a dark band beside everything that stands in front of it.
  A thing that stands less than 1.5 units in front of a wall or the ground still leaves some of that band: the Z buffer does not
  tell whether the two touch.
- **The radius is the same on the screen everywhere**, 14 pixels at most, so the shade is wider in the distance than near by. The
  RSP then needs 15 lines at a time and no more.
- **Nothing nearer than 2 units is darkened.** The depth number is full there. The tour keeps its distance.
- **What lies outside the picture counts as far away**, so a narrow band along the picture's edge is a little lighter.
- **The RDP puts the shade over the picture**, as a black rectangle whose alpha is the occlusion. It stretches 160 x 120 to
  320 x 240 smoothly at no cost. The RSP would have to fetch the picture and send it back, 300 KB.
- **One load controller.** It follows the whole picture's time, CPU and RDP together. Over 30 ms of the 33 a pixel looks at
  fewer neighbours, 6, then 4; when there is time again, more.
- **The next picture is prepared inside the present one**, while the RSP and the RDP draw: camera, blocks, choice of meshes.

## Earlier work

Ambient occlusion on the N64 was seen earlier, per vertex, in F3DEX3 (Sauraen, 2023); this demo works it out from the Z buffer.

## What is not done

The camera does not bump into the things in the courtyard when it is led by hand. The shade darkens the finished picture, so it
would darken direct light too, if there were any. The controller's functions have not been tried by a run.
