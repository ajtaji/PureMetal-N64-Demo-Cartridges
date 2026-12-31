# PureMetal tech demo: marbles

Glass marbles that collide with each other, for the Nintendo 64. The method is position based dynamics as in Matthias Mueller, Bruno
Heidelberger, Marcus Hennix and John Ratcliff, "Position Based Dynamics", 2007, and Thomas Jakobsen, "Advanced Character
Physics", 2001. This program is an independent implementation in PureMetal, made from the published method and written by
Claude, Anthropic's AI model.

The font is Lato, under the SIL Open Font License (`OFL.txt`).

## Earlier work

- Ball Sandbox N64 by jaw201106, 2026: by its page up to 900 balls. Whether they collide with each other and whether the RSP is
  used is not known here.
- sand64 by hermespertti, 2026: falling sand on the RSP.
- n64_bullet_demo by alexvnesta, 2023: about ten rigid bodies with a physics library.
- Engine 64 by zoncabe, 2026: rigid bodies.

None of those projects' code or text was used, and how this demo differs from them is not claimed. What it is: every marble
collides with its neighbors; the pairs are found by the CPU and solved on the RSP's vector unit.

## What it shows

Marbles pour from a brass pipe into a wooden bowl, pile up, roll over its low side and down some steps. Then an iron ball swings
through the heap. Those that leave the table are poured again. It asks for 520 marbles at once, at 30 pictures a second, on 4 MB.

A title card of two pages opens it; any button goes on. The camera makes a tour of 54 seconds that begins again. Take the
controller and the scene is yours; after ten seconds without a hand on it the tour starts again.

| Control | |
|---|---|
| Stick | swings the ball |
| B | pours again, from an empty bowl |
| A or Z | the view: the marbles; the grid, tinted by how many share a column, with a map; the pushes, from blue to red |
| L, R | 40 marbles fewer, more: 200 to 800, as far as there is time for them |
| C buttons | the camera: round, up, down |
| Start | the tour from its beginning |

The lines on the screen: the view, pictures a second as measured, pictures that came late; the marbles, the pairs that may touch;
the CPU's time for the grid and the lists, the RSP's for the steps, and the time of the whole picture before.

## How it works

- **The grid** (`mb_grid.n64`, CPU assembly): marbles are sorted into 32 x 16 upright columns and by height in each. Pairs nearer than
  1.2 diameters go into both marbles' lists, up to 16 (15 for one in eight). The lists serve a picture's two steps.
- **The steps** (`mb_step.n64rsp`): two a picture with two passes each. Eight marbles at a time look at one neighbor each; what
  the neighbors push is added up and applied before the next eight. The bowl, the steps, the table and the ball are worked out directly.
- **The pictures** (`mb_draw.n64rsp`): each marble is one rectangle with a picture of lit glass, cut out by alpha compare, with one depth
  for all of it. The RSP writes the commands.
- **The order**: room, metal, marbles, then the steps, then the wood. The RSP cannot go on with the triangles until the RDP has read the
  marbles' commands, so it makes the steps in that time.

## Measured

One round of the tour, 1,620 pictures, in the emulator:

| | average | most |
|---|---|---|
| Whole picture | 23.5 ms | 27.0 ms |
| CPU, all | 10.7 ms | 13.1 ms |
| of it the grid and the lists | 5.2 ms | 6.2 ms |
| RSP, the steps | 4.7 ms | 5.4 ms |
| RSP, the marbles' commands | 0.5 ms | 0.6 ms |
| Marbles | 467 | 520 |
| Pairs in the lists | 1,469 | 1,857 |

No picture was late, and the load controller allowed 520 marbles in every one. The parts run beside each other and do not add up. The
most a picture wrote into the 3D pipeline's buffer was 132,400 of 253,952 bytes.

On a console the tour holds 30 pictures a second with none late. The whole picture takes 24 to 28 ms there, the grid and the lists 3 to
6 ms, the steps on the RSP 3 to 5 ms.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python with Pillow and numpy for the pictures, which `mb_assets.py` draws, and PureMetal Forge with its `tools` folder. That
script also stops the build when a text does not fit. The cartridge is `Marbles.z64` in the output folder; the built one is in
[`../cartridges`](../cartridges).

## Files

| File | |
|---|---|
| `marbles.n64` | the program: scenery, tour, controller, text, the memory map, the result words |
| `mb_grid.n64` | the grid and the lists |
| `mb_prog.n64rsp` | the RSP program: the library's 3D pipeline and the two segments below |
| `mb_step.n64rsp`, `mb_draw.n64rsp` | the steps; the marbles' commands |
| `mb_ids.pmi` | the numbers both processors use |
| `mb_assets.py` | draws the glass and the wood; checks the texts |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its license |
| `build.ps1` | the build |

## What is not done

- The marbles do not turn: the thread in the glass is looked up by place, so it changes as a marble moves. There is no friction
  between them and no spin.
- They pass through the bowl's foot, the pipe and the ball's post, which are drawn but are no shapes of the steps.
- A marble has one depth for its whole picture, so slivers of it can show through the bowl's rim.
- Two marbles that fly at each other fast can begin a picture too far apart for the lists, and overlap until the next one.
- No shadows or blobs under the marbles.
- Of the controller only A and R were tried by a run, pressed together. The stick, B, Z, L, the C buttons and Start were not.
