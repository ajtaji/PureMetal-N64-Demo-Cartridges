# PureMetal tech demo: depth of field from the Z buffer

A camera's lens is sharp at one distance only. This demo gives the Nintendo 64 such a lens: the finished picture is blurred by
the depth that the Z buffer holds for each of its pixels.

The lens model is that of Michael Potmesil and Indranil Chakravarty, "A lens and aperture camera model for synthetic image
generation", 1981. The post-process form - blurring the finished picture by its depth - is common practice. This program is an
independent implementation in PureMetal.

## Earlier work

RSP frame-buffer blur on the N64: HailToDodongo (2025) and James Lambert (2026) came before; this demo drives the blur by each
pixel's depth. (The small picture is blurred alike everywhere; the depth decides how much of each blur a pixel gets.) Nothing of
those projects is used here.

## What it shows

A long table in a dark hall, with chess pieces and lanterns from the near end to the far one. The focus is pulled from the
nearest piece to the farthest and back. What is out of focus is soft, in front of the focus as well as behind it, and the blur of
a near thing reaches over its edge onto what is sharp behind it.

It runs in 4 MB. It shows 20 pictures a second.

A title card of two pages opens it, six seconds a page; any button goes on. Then the camera makes a tour of about a minute. Take
the controller and the camera and the lens are yours.

| Control | |
|---|---|
| Stick up, down | the focus: farther, nearer |
| Stick left, right | turn |
| C up, C down | go on, go back, the way one looks |
| C left, C right | step aside |
| Cross up, cross down | look up, look down |
| R, L | the aperture: wider, narrower |
| B | autofocus on what is in the picture's middle, on and off |
| A or Z | the next view |
| Start | the tour from its start |

After ten seconds without a hand on it the tour goes on. The views, which the tour also goes through once:

| View | |
|---|---|
| Depth of field | everything |
| Without it | the picture as the RDP drew it |
| Circles of confusion | how large the lens draws each point: black in focus, orange nearer, blue farther |
| Without, with | the left half as drawn, the right half through the lens |

The lines on the screen: the view, the distance in focus in squares of the board, the aperture; the times of the RSP's three
parts and of the whole picture; pictures a second as measured, the pictures that came late, the CPU's time, the triangles sent.
The times are those of the picture before.

## How it works

When the RDP has finished the scene, the RSP takes four steps:

1. **Read.** The Z buffer's words are floating numbers of 16 bits. The RSP takes them apart eight at a time. What they hold is
   linear in one over the distance, and so is a thin lens's circle of confusion: the circle is the difference of two numbers
   times the aperture, and nothing is divided. `dof_post.n64rsp` gives the exact form.
2. **Small.** The picture is made a quarter of its size each way, 80 x 48. Beside its colours it keeps how much nearer than the
   focus each place is.
3. **Blur.** The small picture is blurred once lightly and then once or twice more, more widely.
4. **Mix.** Each pixel is mixed from the sharp picture and the two blurred ones, straight into the picture, with an ordered dither.

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>]

It needs Python with Pillow and numpy. The cartridge is `DepthOfField.z64` in the output folder. Meshes, textures and fonts are
made on the way; nothing is downloaded, and nothing of another demo is used.

## Files

| File | |
|---|---|
| `depth_of_field.n64` | the program: scene, camera, controller, text, the memory map, the result words |
| `dof_post.n64rsp` | the lens: the four steps on the RSP |
| `dof_prog.n64rsp` | the RSP program: the library's 3D pipeline and the lens |
| `dof_ids.pmi` | the numbers both processors use |
| `dof_assets.py` | the meshes and the textures |
| `Lato-Regular.ttf`, `OFL.txt` | the font Lato and its licence, the SIL Open Font License |
| `build.ps1` | the build |

## Decisions

- **The scene is 192 lines high, the text has 48 of its own below it.** The RDP writes the text while the RSP works on the lines
  above; what the text would cover is neither drawn nor blurred.
- **Every picture stays for three fields**, 20 pictures a second.
- **One load controller** follows the whole picture's time. It gives up the wide blur's second round first, then its first. The
  pieces lose detail only after that, and only when the RSP or the CPU is what takes too long.
- **The hall has no depth of its own.** It is drawn first, without the Z buffer, and counts as infinitely far. The colour behind
  it is filled only when the wall does not cover the whole picture.
- **The shadows** are soft spots drawn over the table before anything stands on it.
- **The pieces have three meshes each**, for near, farther and far away.
- **The autofocus** looks at nine pixels round the middle and goes a fifth of the way to the nearest thing there each picture.

## What is not done

A bright thing in focus leaves some of its colour in the blur of what is behind it. Small bright lights fade when they are out of
focus; a real lens would draw them as clear discs. The tour stands still for a moment at each of its stops. A piece changes its
mesh at once. The controller's functions have not been tried by a run.
