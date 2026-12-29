# PureMetal tech demo: ink in water

The method is Jos Stam's, "Stable Fluids", 1999: look back along the flow for what moves, then take the divergence out with a
pressure. The force that keeps the whirls alive is vorticity confinement, from Ronald Fedkiw, Jos Stam and Henrik Wann Jensen,
"Visual Simulation of Smoke", 2001. This program is an independent implementation in PureMetal. The font is Lato.

## Earlier work

Fluid on the N64's RSP was done before: [Plasma Pong 64](https://github.com/acheronfail/plasmapong64) by acheronfail, 2026, a game
for two to four players inside a live fluid that carries dye, on a grid of 64 x 44 cells, with the fluid's movement, the pressure
and the swirl on the RSP. James Lambert's water in [Spellcraft](https://github.com/lambertjamesd/spellcraft), 2026, is near
work: ripples of a surface, 32 x 32 heights and speeds solved on the RSP.

How this demo differs from Plasma Pong 64, by that project's public description; none of its code was read or used:

- the water is moved by Stam's backward trace, every cell looking up to 3.9 cells back along the flow, where Plasma Pong 64 is
  described as using a local "upwind" step;
- the pressure is solved by several steps a picture, 20, flat and in the basin, up to 40 by hand, where it is described as using one pass by default;
- the grid is 64 x 64, and the ink has a finer one of its own, 128 x 128 in three colours;
- there are fixed stones in the water, and the water is also shown as a surface in a 3D scene.

It is a demo to look at and stir, not a game.

## What it shows

Springs of ink in three pools of water, on the Nintendo 64. The ink rises, curls round the stones and mixes. Nothing of it was
made beforehand: thirty times a second the RSP solves the flow of the water on 64 x 64 cells and carries three colours of
128 x 128 cells along with it. The water is seen flat over the whole screen, and in a marble basin in a dark hall.

| Control | |
|---|---|
| Stick | the hand in the water: it stirs |
| C down | the hand also gives off ink |
| A or Z | the next view: the ink, the velocity, the pressure |
| B | flat, or in the basin |
| C left, C right | another pool: the old ink fades first |
| L, R | fewer pressure steps, more: 4 to 40 a picture |
| Cross | in the basin: the camera round it, up and down |
| Start | the tour from its start |

After ten seconds without a hand on it the tour goes on. The tour takes a minute: the three pools, flat and in the basin, and the
views on the way. In the pool of paper a hand of the tour's own stirs.

The views: the velocity (right is red, left blue-green, down green, up violet, still water grey) and the pressure (high is warm,
low is blue), each straight from the solver's own numbers.

The lines on the screen are measured: the pressure steps; pictures a second, the CPU's time a picture, the whole picture's time
(until the CPU and the RDP are both done), the pictures that came late: made in more than two fields, or shown for more; the RSP's time for the parts of the solver.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>]

It needs Python with numpy. The cartridge is `FluidSmoke.z64` in the output folder. It runs on 4 MB; the built
cartridge is in [`../cartridges`](../cartridges).

## Files

| File | |
|---|---|
| `fluid_smoke.n64` | the program: the solver's order, the picture, the tour, the controller, the memory map, the result words |
| `fs_scene.n64` | the basin, the stones, the floor, the lanterns |
| `fs_prog.n64rsp` | the RSP program: the library's 3D pipeline and the four segments below |
| `fs_advect.n64rsp` | what the water carries along: the velocity, the ink |
| `fs_force.n64rsp` | the springs and the hand, the forces |
| `fs_press.n64rsp` | the curl, the divergence, the pressure |
| `fs_paint.n64rsp` | the ink or a view as a texture |
| `fs_ids.pmi` | the numbers both processors use |
| `fs_assets.py` | the pools' masks, the marble, the floor, the stones, the glow |
| `build.ps1` | the build |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its licence |

## Decisions

- **The ink has finer cells than the water**, 128 x 128 for 64 x 64. The eye sees the ink, not the flow; the RSP has the time.
- **The numbers.** The velocity is in 4,096ths of a cell a picture, held within 3.9 cells, because the piece of the grid that the
  RSP fetches has a margin of four. The pressure is in 2,048ths. Everything is 16 bits and saturates, and the sums are rounded
  once, in the 48-bit accumulator.
- **The ink is a byte a colour.** What lies between two bytes is decided by a dither, so slow ink moves as far, on the average, as
  it should. A little ink fades with every picture; otherwise the pools would fill up.
- **The pressure starts from the picture before's**, so that a few steps a picture are enough. Two steps go down the grid
  together, which halves the traffic with the memory. What is left of the divergence after them is not seen, but it is there.
- **One load controller.** A picture stays for two fields. When one took more than 30.5 ms of the 33.4, two pressure steps a picture go;
  below 28.5 ms they come back. In the tour the
  water has its 20 steps flat and in the basin; by itself the controller never goes under 12. The grid keeps its size.
- **Light and paper.** In the dark pools the inks add up like lights; on paper they take their colour out of the white, so yellow
  over blue turns towards green.
- **The picture's last command goes behind the solver.** The RSP can hand the RDP a list of its own only when the RDP has read
  everything before it. The SYNC_FULL is such a list; in front of the solver it kept the RSP waiting until the picture was nearly
  drawn. For the same reason every picture's commands start in empty buffers: none fills up on the way.
- **The pressure's mean is taken out.** Only the pressure's slope moves the water, so its mean drifts. The CPU adds up 128 cells a
  picture and the RSP takes a quarter of their mean off every cell.
- **The CPU waits for every part of the solver**, to time it. It has nothing else to do then.

## What is not done

The basin's water is a flat surface: it does not rise where the pressure is high. The stones do not move. The pressure has no
multigrid; a wide pool needs more steps than there is time for, and the ink shows it as a slight give. The lanterns' mirror
images in the water are glows drawn where a mirror would show them, not a reflection of the hall. The controller's functions have
not been tried by a run.
