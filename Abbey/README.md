# PureMetal tech demo: Abbey

A walk through an abbey at night on the Nintendo 64, in five acts: a wet court, a carved passage, a painted hall 105 feet long, the
court again with seven techniques in one picture, and a ruined moonlit sanctuary with five more. Across the demo it combines eleven
real-time techniques — shadow maps, screen-space reflections, Forward+ lighting, deferred normal maps, mega textures, Verlet cloth,
3D signed-distance-field text, volumetric light shafts, screen-space ambient occlusion, spherical environment reflections, and 3D
Z-buffered textured particles — at 320 x 240 and 20 pictures a second. The demo walks by itself, and whoever moves the stick walks on
from there. It needs the Expansion Pak (8 MB).

The demo is an AI-generated test of a compiler and a library, written by Claude, Anthropic's AI model.

<img src="../screenshots/abbey-court.png" width="480" alt="The court: shadows, lamps and reflections"> <img src="../screenshots/abbey-passage.png" width="480" alt="The passage: normal maps and the curtain">
<img src="../screenshots/abbey-hall.png" width="480" alt="The hall: mega textures in lamplight"> <img src="../screenshots/abbey-six.png" width="480" alt="The court from its other side: seven techniques in one picture">
<img src="../screenshots/abbey-sanctuary.png" width="480" alt="The ruined sanctuary: light shafts, SSAO, chrome Utah Teapot, particles and 3D SDF text">

## The ideas and whose they are

- **Shadow maps**: Lance Williams, "Casting Curved Shadows on Curved Surfaces", 1978. The softened comparison: William Reeves, David
  Salesin and Robert Cook, "Rendering Antialiased Shadows with Depth Maps", 1987.
- **Screen-space reflections**: Tiago Sousa, Nickolay Kasyan and Nicolas Schulz, "Secrets of CryENGINE 3 Graphics Technology" (Crytek),
  2011. The march in the picture's own space: Morgan McGuire and Michael Mara, "Efficient GPU Screen-Space Ray Tracing", 2014.
- **Forward+**: Takahiro Harada, Jay McKee and Jason C. Yang, "Forward+: Bringing Deferred Lighting to the Next Level", 2012. The lamps'
  spans of depth: Ola Olsson, Markus Billeter and Ulf Assarsson, "Clustered Deferred and Forward Shading", 2012.
- **Normal maps**: James Blinn, "Simulation of Wrinkled Surfaces", 1978; kept in a texture: Mark Peercy, John Airey and Brian Cabral,
  "Efficient Bump Mapping Hardware", 1997. A picture lit from its normals and depth: Takafumi Saito and Tokiichiro Takahashi,
  "Comprehensible Rendering of 3-D Shapes", 1990.
- **Cloth**: Thomas Jakobsen, "Advanced Character Physics", 2001.
- **3D signed-distance-field text**: Chris Green, "Improved Alpha-Tested Magnification for Vector Textures and Special Effects" (Valve),
  2007.
- **Volumetric light shafts**: Kenny Mitchell, "Volumetric Light Scattering as a Post-Process" (GPU Gems 3), 2007.
- **Screen-space ambient occlusion**: Martin Mittring, "Finding Next Gen: CryEngine 2" (Crytek), 2007.
- **Spherical environment reflections**: Paul Haeberli and Mark Segal, "Texture Mapping as a Fundamental Drawing Primitive", 1993. The
  reflective vessel on the altar is Martin Newell's Utah Teapot, 1975.

Mega textures on the Nintendo 64, a picture far larger than the 4 KB texture memory, kept as mipmap levels cut into pieces that fit it and loaded as the view needs them,
are James Lambert's idea. He demonstrated it on real hardware in "megatextures", his entry for the 2023 N64brew game jam (video: "How I implemented MegaTextures on real Nintendo 64
hardware"). The long hall is made from the public description of that idea; none of his code, tools, art or data is used.

This program is an independent implementation in PureMetal using LibPureMetal64. All stone, paint, carving, lettering and meshes are
drawn by the scripts in this folder; no picture is read. The font is Lato, under the SIL Open Font License (`OFL.txt`).

## What it shows

A title card of seven pages opens it, six and a half seconds a page; any button goes on. Then the tour goes through all five acts in 98
seconds and begins again, for ever.

1. **The court, after rain.** A lantern swings on its chain, and the shadows of the columns and the statue swing with it. Sixteen small
   colored lamps light the stone near them. The wet ground mirrors the court, its lights and those shadows.
2. **The passage.** Eight colored lamps light every pixel of its carved stone by a normal map, and a draft moves a curtain.
3. **The hall**, where no piece of paint comes twice: 8,353 tiles, 17 MB. Sixteen lamps light it, and a banner hangs across the way.
   Smooth tile streaming keeps a 736-tile cache ahead of the eye, holding each coarser tile until its full quad of finer children is in
   memory so tiles do not pop.
4. **The court from its other side — seven techniques in one picture.** The lantern lights a carved slab pixel by pixel, a banner hangs
   before it and throws its shadow on the carving, a stone lintel above bears chiseled 3D signed-distance-field gold lettering
   (`LUX IN TENEBRIS`), and the wall behind is one painting 63 feet long. The wet ground mirrors it all.
5. **The ruined sanctuary — five more techniques via a second RSP program.** Moonlight pours through a broken Gothic rose window in
   volumetric light shafts; screen-space ambient occlusion darkens the stonework crevices; a silver Utah Teapot and orbiting spheres carry
   live spherical environment reflections on the altar; 256 3D Z-buffered textured embers and incense sparks rise through the nave; and
   3D signed-distance-field gold lettering (`IN LUMINE TUO`) spans the chancel arch.

| Control | |
|---|---|
| Stick | walk, turn |
| C left, C right | step aside |
| A or Z | the next view: everything, then parts of it away, alone, or off and on side by side |
| Start | back to the tour |

The controller in port 1 takes over as soon as its stick is moved or a button is pressed. After 15 seconds without a touch, or at once by
Start, the demo finds its way back to its path and goes on with its tour. A visitor stays in the act where the walk was taken; only the
tour goes through the doors. Without a controller the tour goes on for ever. Nothing is written to a controller or a Controller Pak,
nothing rumbles, and there is no sound.

The lines at the bottom show what is on, the pictures a second, how many were late, the CPU's time and that of the whole step. Without
the Expansion Pak the demo says that it needs it, and stays there.

## How it works

1. **Two pictures are under way** in the court, the passage, the fourth act and the sanctuary. While the RDP draws the next one's scene,
   the RSP works on this one. Three picture buffers take them in turn.
2. **The shadows.** The lantern's map is drawn by the RDP into a depth buffer of 160 x 160. The RSP takes every fourth pixel of the
   scene to the map, compares, and softens the answers; the RDP lays them over the court as a dark layer.
3. **The lamps.** The RSP moves them, finds which lamps reach which tile of the picture, and lights the corners near them from those lists.
4. **The reflections.** The RSP follows a ray for every fourth pixel of the wet ground through the picture's own depth. What it hits has
   the color of the picture before, a twentieth of a second old.
5. **The normal maps.** The RDP draws normals, and the RSP lights the picture pixel by pixel. In the fourth act the slab has a small
   buffer of its own for that, which is then added to the court.
6. **The paint.** The CPU walks the quadtree level by level, splits a tile only when all visible children are resident, prefetches ahead
   of the view into a 736-tile cache while the RSP and RDP draw, and damps the level bias smoothly. Over the bright paint lies one
   painter's-order dark layer, thinner where a lamp's light falls.
7. **The cloth** is 16 rows or 24 of 16 points, moved three times a picture by the RSP.
8. **3D signed-distance-field text.** Twelve unique glyphs are packed four to a 64 x 64 I8 atlas in TMEM and drawn in two alpha-compared
   perspective-correct passes (carved groove and burnished gold) with depth testing against the scene.
9. **The second RSP program (the sanctuary).** Behind the dark door into the fifth act, the demo swaps in a second RSP program holding
   volumetric light shafts (occlusion mask and radial scatter blur), screen-space ambient occlusion (depth downsample, hemisphere
   occlusion and depth-aware blur), view-space spherical UV mapping, and 3D billboarded Z-buffered particles, then swaps back on exit.
10. **What gives way.** Before each picture of the fourth act the CPU counts what it will cost. Over 47 ms, the cloth gets a shorter step
    first, then the shadow map is drawn for every second picture, then the rays take fewer steps. In the other acts the time of the last
    pictures decides.
11. **Behind the doors** the picture is dark for eight pictures on either side, and there the acts change hands: the hall's tiles and the
    sanctuary's post-process buffers share memory with the passage's normals.

## On a console

One round through all five acts with a visitor in each, 2,922 pictures, none of them late. Three fields are 50.1 ms.

| The whole step, ms | average | most |
|---|---|---|
| The court | 40.1 | 46.3 |
| The passage | 32.0 | 42.1 |
| The hall | 31.6 | 43.8 |
| The fourth act (7 techniques) | 44.1 | 48.0 |
| The ruined sanctuary (5 techniques) | 36.3 | 49.1 |

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python with numpy and Pillow, and PureMetal Forge with its `tools` folder. The cartridge is `Abbey.z64` in the output folder,
21.6 MB; the built one is in [`../cartridges`](../cartridges).

## Files

| File | |
|---|---|
| `abbey.n64`, `ab_main.n64` | the program: the start, the title card, a picture's order, the doors, the memory map |
| `ab_engine.n64` | the lens, the lists, the shadow map, the march and its resolve, as they are sent to the RSP |
| `ab_court.n64`, `ab_lamps.n64` | the court's meshes and its camera; the small lamps |
| `ab_passage.n64`, `ab_curtain.n64` | the passage; the cloth of the curtain and the banners |
| `ab_hall.n64` | the hall: its smooth-streaming tiles, its dark layer, its banner |
| `ab_four.n64`, `ab_sdf.n64` | the fourth act: the slab's window and its light, the painted wall, the 3D SDF lettering, the count and what gives way |
| `ab_nave.n64` | the fifth act (ruined sanctuary): light shafts, SSAO, spherical reflections, 3D particles, arch SDF inscription |
| `ab_tour.n64`, `ab_walk.n64`, `ho_hand.n64` | the tour; a visitor's walk; the hand-over between the two |
| `mt_engine.n64`, `nm_lights.n64`, `ao_engine.n64`, `gh_physics.n64` | the mega textures' engine; the passage's lists of lamps; SSAO helpers; particle physics |
| `ab_prog.n64rsp`, `ab_ids.pmi` | the first RSP program (acts 1-4): the library's 3D pipeline and ten techniques; the shared command IDs |
| `ab_prog2.n64rsp`, `ab_ids2.pmi` | the second RSP program (act 5): light shafts, SSAO, spherical reflections and 3D particles; the shared command IDs |
| `ab_shadow.n64rsp`, `ab_mirror.n64rsp`, `ab_lists.n64rsp`, `ab_light.n64rsp`, `ab_tris.n64rsp`, `ab_cloth.n64rsp`, `ab_pixel.n64rsp` | the acts 1-4 techniques, in RSP assembly |
| `ls_shafts.n64rsp`, `ao_rsp.n64rsp`, `gh_sphere.n64rsp`, `gh_sparks.n64rsp` | the act 5 techniques, in RSP assembly |
| `ab_assets.py`, `ab_passage.py`, `ab_carve.py`, `ab_four.py`, `ab_sdf.py`, `ab_nave.py`, `nm_art.py`, `ls_assets.py`, `gh_assets.py` | the meshes, textures, carvings, SDF atlases and sanctuary assets |
| `ab_hall.py`, `ab_wall.py`, `ab_count.py`, `mt_gen.py` | the paint of the hall and of the long wall, in tiles |
| `ab_walk.py`, `ho_hand.py` | where a visitor may walk, and the way back to the tour |
| `build.ps1` | the build |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its license |

## What is not done

The ground mirrors only what the picture shows: what stands outside of it, or behind something, is missing from its reflection. The
lantern alone throws shadows, the small lamps none. The dark layer makes the paint darker and adds a little color; it cannot make the
paint brighter than it was drawn.
