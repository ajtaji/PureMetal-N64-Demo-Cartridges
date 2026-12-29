# PureMetal tech demo: cloth

Verlet integration with relaxed constraints as in Thomas Jakobsen, "Advanced Character Physics", 2001. This program is an
independent implementation in PureMetal, made from the published method.

The font is Lato, under the SIL Open Font License (`OFL.txt`).

## Earlier work

Verlet cloth on the N64: Engine 64 by zoncabe, 2026, on the CPU. By its public description it has relaxed distance constraints
after Jakobsen, wind, and normals made anew so that the light follows the cloth. This demo uses the same published method, and
none of that project's code or text was used for it. What is different here:

- The constraints are solved on the RSP's vector unit, eight at a time, and so are the movement, the ball and the floor, the
  normals and the vertices. The CPU writes the wind and the camera.
- The sizes that go with it: 23 x 32 points with 6 passes in each of three steps a picture take the RSP 9.7 ms, 31 x 32
  points with 4 passes and the ball 8.2 ms (12.4 while its corners are held), as measured on a console.

## What it shows

Three scenes, at 20 pictures a second on a console with 4 MB:

| Scene | |
|---|---|
| The flag | on a tower, in wind with gusts; its shadow lies on the paving |
| The silk | held by four corners over a gilt ball, let go, it drapes over the ball, slides off it and falls to the floor; twice |
| The banners | three in a hall; the wind swings them, then their pins let go one by one and they fall |

A title card of two pages opens it; any button goes on. Then the camera makes a tour of about 50 seconds that begins again.
Take the controller and the scene is yours; after ten seconds without a hand on it the tour starts again.

| Control | |
|---|---|
| Stick | the wind, as the camera sees it; in its middle there is none |
| B | a pin lets go: a fifth of the flag's edge, a corner of the silk, one of six pins of every banner |
| A or Z | the view: the picture, or the strain in colours |
| L, R | fewer relaxation passes, more: 1 to 12 |
| C buttons | the camera: round, up, down |
| Cross left, cross right | the scene |
| Cross up, cross down | the fine grid, the coarse grid (the banners have one grid) |
| Start | the tour from its beginning |

In the strain view a cell is green where the cloth has its own length, red where it is stretched, blue where it is squeezed.

The lines on the screen: the scene, the view, pictures a second as measured, pictures that came late; the points, the
constraints, the passes and steps; the RSP's time for the steps and for the meshes, the CPU's time, the time from a picture's
start to the RDP's last pixel, and how far the edges of a measured row are off their length in the mean.

## How it works

`cl_step.n64rsp` and `cl_mesh.n64rsp` explain themselves at their heads; in short:

- **The step** is a 60th of a second, three a picture. A point keeps 99 % of its speed; the wind pushes it along its normal by
  the part of the wind that blows across the cloth, which is what makes a flag beat.
- **The constraints**: edges, both diagonals of every cell, and two longer ones against creases (over three columns, over two
  rows). They join a run of even columns to a run of odd ones, or two rows; so a vector of eight never moves a point twice.
  A pass goes along the rows from one end to the other, so the pins' pull reaches the whole cloth in one pass; the passes go two by two in
  turn from either end.
- **The arithmetic** is 16-bit: 8,192 to a unit, so a cloth lives in a box of 8 units. The correction needs no root and no
  division: a short series of Jakobsen's own.
- **The mesh** has strips of 16 columns. The RSP writes places, normals and the strain's colours into it, and the library's 3D pipeline draws
  it: the front with the scene's lights, the back with every light turned round, and on both a weaker light from behind.
- **The shadow** is the same mesh pressed flat on the floor. Where it lies on itself it is no darker. It falls on the floor only, not
  on the columns or the ball's foot.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>]

It needs Python with Pillow for the pictures, which `cl_assets.py` draws. The cartridge is `Cloth.z64` in the output folder;
the built one is in [`../cartridges`](../cartridges).

## Files

| File | |
|---|---|
| `cloth.n64` | the program: scenes, tour, controller, text, the memory map, the result words |
| `cl_prog.n64rsp` | the RSP program: the library's 3D pipeline and the two segments below |
| `cl_step.n64rsp` | one step of a cloth |
| `cl_mesh.n64rsp` | its normals, its strain, its mesh |
| `cl_ids.pmi` | the numbers both processors use |
| `cl_assets.py` | draws the flag, the silk, the banners, stone, marble, clouds, glass |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its licence |
| `build.ps1` | the build |

## Decisions

- **Three fields a picture**, 20 pictures a second. The flag's scene alone took up to 36 ms, more than two fields.
- **The far scenery is drawn first**, so that the RDP has work while the RSP moves the cloth.
- **One load controller** follows the whole picture's time. When a picture took more than 46 of the 50 ms the cloth gets a pass
  less, down to 2; if that is not enough the next scene starts with the coarse grid. The banners are the heaviest scene: they
  begin with 4 passes, and in the measured tour the controller went down to 2, so that their upper rows stretch more than they
  should, and the tour's next round began with the coarse flag. No picture of the round came late.
- **The flag is held along its whole edge**, as it is sewn to a rope. With a few pins the topmost carried the whole flag in a
  calm, and the edges beside it stretched to three times their length.

## What is not done

- A cloth does not meet itself: folds can pass through each other. On the floor this shows as a crumpled heap.
- The silk meets the ball and the floor, not the ball's foot. The banners meet nothing until a pin has let go, and then the floor.
- In a dead calm, which the stick can make, the edges at the flag's upper corner still stretch, to about twice their length.
- The strain is of the edges along the rows and the columns, not of the diagonals.
- The controller's functions have not been tried by a run.
