# PureMetal tech demo: RayTrace64

Full-screen real-time multi-bounce Whitted ray tracing on the Nintendo 64, running on a dedicated 8-lane SIMD RSP microcode program at
320 x 240 and a locked 20 frames a second. Four animated reflective spheres — mirror chrome, bouncing 24-karat gold, polished ruby
crystal, and high orbiting sapphire — move over an infinite polished marble checkerboard floor with roughly 3.3-foot tiles, real-time
Fresnel mirror reflections, hard ray-traced shadows, true two-bounce sphere-in-sphere mirror recursion, procedural sunset and neon sky
domes, and a live direct-vs-raytrace split screen. Needs the Expansion Pak (8 MB).

<img src="../screenshots/raytrace-orbit.png" width="480" alt="Orbital showcase: four reflective spheres over a marble checkerboard floor"> <img src="../screenshots/raytrace-floor.png" width="480" alt="Low marble mirror view: Fresnel floor reflections and hard ray-traced shadows">
<img src="../screenshots/raytrace-chrome.png" width="480" alt="Mirror chrome close-up: recursive sphere-in-sphere reflections"> <img src="../screenshots/raytrace-cyber.png" width="480" alt="Cyber Obsidian neon palette: dynamic real-time ray shading">
<img src="../screenshots/raytrace-split.png" width="480" alt="Live split-screen: direct lighting on the left vs multi-bounce ray tracing on the right">

## The ideas and whose they are

- **Recursive Whitted ray tracing** (primary rays, hard shadow rays, and multi-bounce mirror reflections): Turner Whitted, "An Improved
  Illumination Model for Shaded Display", *Communications of the ACM*, 1980.
- **Blinn-Phong specular highlights**: James F. Blinn, "Models of Light Reflection for Computer Synthesized Pictures", SIGGRAPH 1977.
- **Grazing-angle Fresnel reflectance approximation**: Christophe Schlick, "An Inexpensive BRDF Model for Physically-Based Rendering",
  *Computer Graphics Forum*, 1994.

This program is an independent implementation in PureMetal using LibPureMetal64. All geometry, materials, checkerboard marble, sky
gradients, and ray-tracing lookup tables are generated procedurally at run time; no textures or meshes are stored on the cartridge.
The font is Lato, under the SIL Open Font License (`OFL.txt`).

## What it shows

A 4.5-second title card opens the demo (any button skips straight in), followed by a continuous 45-second tour cycling smoothly
through five showcase views:

1. **Orbital showcase.** A sweeping orbit around all four gleaming spheres, showing two-bounce mirror reflections, Fresnel floor
   reflections, and overlapping ray-traced shadows.
2. **Fresnel mirror floor.** A low-angle skim across the polished marble plane where grazing-angle reflections reach peak intensity
   alongside crisp hard shadows.
3. **Mirror chrome hero close-up.** A tight orbit around the central chrome sphere showcasing recursive sphere-in-sphere reflections
   of the orbiting gold, ruby, and sapphire spheres and warped floor tiles.
4. **Cyber Obsidian theme.** Live palette and sky-dome switch to an electric magenta-violet twilight sky with cyan and emerald metallic
   reflections over dark obsidian marble.
5. **Split-screen comparison.** Left half renders direct Blinn-Phong lighting and matte floor tiles; right half renders full two-bounce
   Whitted reflections and Fresnel mirror floor shading in real time.

| Control | |
|---|---|
| Analog Stick | orbit camera freely around the scene |
| A / B | next or previous view |
| R | toggle Sunset Twilight / Cyber Obsidian theme |
| Z | toggle reflections on or off |
| Start | reset and return to the automatic tour |

Without a controller the tour loops continuously. Moving the stick takes manual camera control and hands back to the tour after 12
seconds idle or immediately on Start. There is no audio.

## How it works

1. **Dedicated RSP ray-tracing microcode (`rt_prog.n64rsp`, `rt_rsp.n64rsp`).** Because the demo draws no triangle meshes, `lpm_t3d` is
   omitted entirely, freeing 3,144 bytes of RSP IMEM and 2,560 bytes of DMEM scratch solely for ray tracing.
2. **8-lane SIMD ray marching.** The RSP processes eight horizontal pixels per vector across 16 vectors by 90 rows (`128 x 90`
   progressive RGBA16, zero interlacing). Each primary ray is normalized using a 128-entry Q15 inverse-square-root lookup table in DMEM
   followed by a single Newton-Raphson vector polish step so sphere silhouettes stay smooth with no radial stepping.
3. **Two-bounce recursion and hard shadows.** Primary rays intersect all four spheres in Q11 fixed-point space (`2048 = 1` world unit)
   and the infinite ground plane. Sphere hits cast shadow rays against the remaining three spheres, trace bounce-1 mirror rays against
   both the other spheres and the floor (with bounce-2 floor/sky shading on sphere-in-sphere hits), and add Blinn-Phong `pow 16` solar
   glints. Floor hits cast shadow rays against all four spheres, compute a view-angle Fresnel mirror weight, and reflect all four
   spheres and sky.
4. **Seamless RDP hardware bilinear upscaling.** The completed `128 x 90` RGBA16 frame is streamed into TMEM and upscaled smoothly to
   `320 x 216` via nine overlapping `64 x 32` textured rectangles with zero tile seams, leaving a 24-line status HUD along the bottom.

## On a console

Measured on real Nintendo 64 hardware with an 8 MB Expansion Pak (102 benchmarked frames across all five views, plus a full
990-frame / 49.52-second console recording):

- **Average full frame time:** 40.3 ms (locked 20.0 fps; 3 VI fields = 50.1 ms)
- **Peak full frame time:** 48.8 ms
- **Late frames:** 0 (0 across the 102-frame benchmark and 0 across the 990-frame console recording)
- **Errors:** 0 draw errors, 0 phase errors

## Building

    .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]

It needs Python and PureMetal Forge with its `tools` folder. The cartridge is `RayTrace.z64` in the output folder (~1 MB); the built
and signed cartridge is in [`../cartridges`](../cartridges).

## Files

| File | |
|---|---|
| `raytrace.n64`, `rt_main.n64` | the program: startup, title card, camera tour, controller handling, UBO packing, LUT setup, and 9-tile RDP upscale |
| `rt_prog.n64rsp`, `rt_ids.pmi` | the dedicated RSP queue program (without `lpm_t3d`) and shared command IDs |
| `rt_rsp.n64rsp` | the full-screen 8-lane SIMD Whitted ray tracer in RSP vector assembly |
| `build.ps1`, `README.md` | headless build script and documentation |
| `Lato-Regular.ttf`, `OFL.txt` | the font and its license |

## What is not done

Primary rays trace at `128 x 90` and upscale bilinearly to `320 x 216` so the full two-bounce scene holds a locked 20 fps with zero
interlacing. Secondary rays bounced from a curved sphere onto the checkerboard floor skip the nested shadow ray to stay within the
50.1 ms budget; full hard shadows remain active on the primary floor and across all primary spheres.
