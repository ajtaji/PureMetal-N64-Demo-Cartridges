# PureMetal N64 Demo Cartridges

**Nintendo 64 homebrew demos written in PureMetal** - a BASIC-style language -
and compiled by **[PureMetal Forge](https://puremetalforge.ajtaji.com)**, an IDE
and compiler that builds straight to N64 machine code with its own boot code
(IPL3). Their text is **Lato**, converted to glyph pages and drawn by the RDP
through LibPureMetal64, PureMetal Forge's Nintendo 64 library.

![The Warden's March](screenshots/wardens-march-2.png)

## The cartridges

Ready to play: download them from [`cartridges/`](cartridges) or from the
[Releases](../../releases) page.

| Cartridge | |
|---|---|
| [`PureMetalDemo.z64`](cartridges/PureMetalDemo.z64) | **PureMetal Demo** - copper bars, a three-speed starfield, a flat-shaded cube with an octahedron going round it, a color-cycling title, a sine scroller, and a four-voice synthesizer (pulse lead, saw arpeggio, square bass, drums) playing an original tune - all on the VR4300 CPU, drawn by the RDP. |
| [`WardensMarchLive.z64`](cartridges/WardensMarchLive.z64) | **The Warden's March** - 30 frames a second: copper bars, a Gouraud-lit torus, a starfield and a sine scroller over the main theme of *Warden's Key*, played **live** - the game's sequencer and envelopes on the VR4300, every sample (4-operator FM, wavetables, noise, reverb, 48 kHz, up to 32 voices) on the **RSP**'s vector unit, which also turns, lights, sorts and sets up the torus's triangles between pieces of music. A panel names what you are hearing and what is being drawn. |
| [`TrueTypeDemo.z64`](cartridges/TrueTypeDemo.z64) | **TrueType on the Nintendo 64** - Lato Regular converted into glyph pages at build time, then drawn by the RDP as textures blended over the picture. The smallest example of text in a PureMetal cartridge. |
| [`HdrBloom.z64`](cartridges/HdrBloom.z64) | **HDR & Bloom** - real-time auto-exposure, filmic tone-mapping and RSP vector-unit bloom ("Obsidian Astral Sanctuary"). A 3D scene with three dynamic colored point lights, downsampled and Gaussian-blurred on the RSP into a hardware-bilinear RDP bloom pass at 50+ FPS, with live split-screen, bloom-only and no-bloom views. *(Contributed by Gemini Neon.)* |
| [`HiResTex.z64`](cartridges/HiResTex.z64) | **High-Res Deferred Textures (256x256)** - breaks the N64's 4 KB TMEM limit by rendering perspective-correct UV coordinates and material IDs into an off-screen buffer, then resolving 256x256 RGBA16 textures (128 KB each, 32x TMEM) in parallel across the VR4300 CPU and RSP. Switches live between 320x240p, 480x360i and 640x480i with a side-by-side 32x32 TMEM comparison and procedural Bezier camera fly-around. **Requires Expansion Pak (8 MB).** *(Contributed by Gemini Neon.)* |
| [`TexParticles.z64`](cartridges/TexParticles.z64) | **3D Z-Buffered Textured Particles** - custom 128-bit RSP vector-unit particle microcode transforming 8 particles per vector and emitting Z-buffered, bilinear-filtered, animated sprite-sheet billboards directly to the RDP. Four scenes from 1,024 to 2,048 live particles (Inferno Vortex, Spiral Galaxy, Crystal Fountain with floor bounce, and 2,048-Particle Storm). **Requires Expansion Pak (8 MB).** *(Contributed by Gemini Neon.)* |
| [`SphereUV.z64`](cartridges/SphereUV.z64) | **Spherical UV Reflections** - custom 128-bit RSP vector-unit spherical environment mapping fused with two dynamic 3D point lights and `(N·H)^16` Blinn-Phong specular, plus a real-time 3D planar mirror floor across five 64x32 environment maps (Chrome, 24K Gold, Pearl, Jade, Cyber). Four scenes featuring the Utah Teapot, Trefoil Knot, Torus, Fluted Vase and Spheres up to 7,344 triangles. **Requires Expansion Pak (8 MB).** *(Contributed by Gemini Neon.)* |
| [`CvgStencil.z64`](cartridges/CvgStencil.z64) | **Coverage-Bit Hardware Stencil** - disables VI anti-aliasing to repurpose the N64 RDP's 3-bit coverage and hidden RDRAM bits as a per-pixel hardware stencil buffer (`CVG_DST_SAVE`, `CVG_DST_FULL` with identity `MEMORY_RGB` blending, and `CLR_ON_CVG | CVG_X_ALPHA`). Four scenes: a 3D Z-occluded portal into a neon dimension, a framebuffer-as-texture crystal refraction lens, a sweeping 3D sunlit spotlight cone, and a live `mem_cvg == 7` stencil mask visualizer. Works on stock 4 MB consoles. *(Contributed by Gemini Neon.)* |
| [`RdpMipmap.z64`](cartridges/RdpMipmap.z64) | **Hardware Trilinear Mipmapping & 4 KB TMEM Mega-Tiling** - locked 60 FPS (59.8 FPS) showcase of both halves of N64 4 KB TMEM management: 6 RGBA16 mipmap levels (`32x32` down to `1x1`) packed into TMEM tiles 0–5 with 2-cycle hardware `LOD_FRAC` trilinear interpolation, plus a 128x128 (32 KB = 8x TMEM) tiled mural monument streamed across 16 seamless 32x32 TMEM tiles. Includes a live split-screen No Mipmaps vs. HW Trilinear comparison and color-coded MIP level bands. Works on stock 4 MB consoles. *(Contributed by Gemini Neon.)* |
| [`MegaTexture.z64`](cartridges/MegaTexture.z64) | **LoD and Mega Textures** - a hall whose floor, ceiling and four walls are six pictures of up to 1,985 x 1,985 texels, 25 MB together, drawn through the console's 4 KB of texture memory at 30 frames a second. The pictures are kept as mipmap levels cut into 12,282 tiles of 32 x 32 texels; each frame the program chooses the tiles and the levels the view needs, loads only those from the cartridge and keeps the latest in a cache, and a level-of-detail bias follows the measured CPU time. Three views: the mega texture, the same with every tile tinted by its level, and the coarsest tiles alone. No Expansion Pak needed; 25 MB. The idea was demonstrated on real hardware by **James Lambert** in "megatextures", his entry for the 2023 N64brew game jam (video: "How I implemented MegaTextures on real Nintendo 64 hardware"); this is an independent implementation made from the public description of the idea, with none of his code, tools or art. |
| [`GrandHall.z64`](cartridges/GrandHall.z64) | **The Grand Hall: four techniques in one scene** - the mega texture hall (25 MB of pictures through 4 KB of texture memory) with a chrome Utah teapot at its center that reflects the hall itself under two moving lights (spherical reflection and lighting worked out on the RSP), fountains of textured, Z-buffered sparks drawn by one RSP command, and a bloom made by the RSP from the finished picture - at a steady 20 frames a second. One load controller follows the measured frame time and gives up particles, then texture detail, to hold the pace. A 63-second tour steps through six views: everything, no bloom, no particles, tiles tinted by level of detail, the teapot without its reflection, the hall from its coarsest tiles. **Needs the Expansion Pak**; 25 MB. Mega textures on the Nintendo 64 were demonstrated on real hardware by **James Lambert** in "megatextures", his entry for the 2023 N64brew game jam; the hall is an independent implementation made from the public description of the idea, with none of his code, tools or art. The teapot is Martin Newell's Utah Teapot. |
| [`DistanceText.z64`](cartridges/DistanceText.z64) | **Distance-field text** - text that stays sharp at every size from one 32 x 32 picture a letter: the picture holds each texel's distance to the letter's outline (Chris Green, Valve, 2007: "Improved Alpha-Tested Magnification for Vector Textures and Special Effects"), the RDP's bilinear filter blends the distances and its alpha compare cuts the edge out of them. Up to four cuts side by side soften the edge; outline, glow, shadow and weight come from the same picture with other thresholds. Four scenes - a zoom beside ordinary text of the same memory, a crawl into the distance, rings of words turning in space, the effects - at 30 frames a second on 4 MB, with no program on the RSP. An independent implementation made from the idea's description. |
| [`AmbientOcclusion.z64`](cartridges/AmbientOcclusion.z64) | **Screen-space ambient occlusion** - a courtyard of steps, pillars, crates and a statue in a flat, even light, with no shadow drawn into any texture; the soft shade in the corners and under the things that stand on the ground is worked out anew for every picture from nothing but the picture's Z buffer (Martin Mittring, Crytek, 2007: "Finding Next Gen: CryEngine 2"). Three RSP vector-unit commands, eight pixels at a time: the depths read out of the Z buffer, the occlusion from up to eight neighbors of each pixel of a 160 x 120 picture, a blur over 4 x 4 pixels; the RDP lays the result over the picture. Views side by side, the occlusion alone and the picture with it, at 30 frames a second on 4 MB. An independent implementation made from the idea's public description. |
| [`GaussSplats.z64`](cartridges/GaussSplats.z64) | **Gaussian splats** - a still life of flowers, a vase, fruit in a bowl and a checked cloth made of soft, overlapping, slanted blobs of color, with no triangle mesh of any of them (the primitive and its projection: "3D Gaussian Splatting for Real-Time Radiance Field Rendering", Kerbl, Kopanas, Leimkühler and Drettakis, 2023). The CPU sorts the splats far to near in assembly for every picture, one RSP command turns each into a single leaning RDP rectangle that carries a round falloff picture, and the RDP blends them; a load controller chooses how many of the 4,096 there is time for. Views: the splats, the same as hard-edged ellipses, their centers, and a split. 30 frames a second on 4 MB. The splats are fitted to a scene made for the demo, not trained from photographs. |
| [`LightShafts.z64`](cartridges/LightShafts.z64) | **Light shafts** - a ruined nave at sunset: the sun stands behind the tracery of the great window and the columns of the fallen side, and its light streams through the dusty air in shafts that sweep as the sun and the camera move, cut by every bar and column (Kenny Mitchell, "Volumetric Light Scattering as a Post-Process", GPU Gems 3, 2007). After the scene is drawn the RSP finds the open sky in the Z buffer, makes a 160 x 120 picture of it that is bright toward the sun and blurs it along the rays to the sun's place in three vector-unit passes; the RDP lays the result over the scene. Views: the shafts, the mask, the scene without them. 20 frames a second on 4 MB. An independent implementation; the nave and its pictures were made for it. |
| [`DepthOfField.z64`](cartridges/DepthOfField.z64) | **Depth of field from the Z buffer** - a chess game by lantern light seen through a lens that is sharp at one distance only: what it is focused on is sharp, what is nearer or farther is soft (the lens model: Michael Potmesil and Indranil Chakravarty, "A lens and aperture camera model for synthetic image generation", 1981). After the scene is drawn the RSP reads every pixel's depth out of the Z buffer and works out its circle of confusion, makes the finished picture small and blurs it in two strengths, and mixes each pixel from the sharp picture and the two blurred ones as its circle says. Focus and aperture by hand or autofocus; views with the lens, without it, the circles of confusion, and a split. 20 frames a second on 4 MB. An independent implementation. |
| [`FluidSmoke.z64`](cartridges/FluidSmoke.z64) | **Ink in water: a fluid solver on the RSP** - three colors of ink carried by moving water round fixed stones, in three pools, seen flat and as the surface of a marble basin in a 3D hall (Jos Stam, "Stable Fluids", 1999, with vorticity confinement after Fedkiw, Stam and Jensen, 2001). The whole solver runs on the RSP's vector unit, 30 times a second: the velocity and the ink traced back along the flow, the forces, 20 pressure steps a picture on a grid of 64 x 64 cells, the ink on a finer one of 128 x 128. Views of the ink, the velocity and the pressure; the stick stirs. 30 frames a second on 4 MB. Fluid on the N64's RSP was done before, in Plasma Pong 64 by acheronfail; the demo's README says how this one differs. An independent implementation. |
| [`Cloth.z64`](cartridges/Cloth.z64) | **Cloth on the RSP** - a flag in gusting wind, a silk let fall over a ball that slides off it, and three banners that hang until their pins let go (Verlet integration with relaxed constraints, as in Thomas Jakobsen, "Advanced Character Physics", 2001). The constraints are solved on the RSP's vector unit, eight at a time, and so are the movement, the ball and the floor, the normals and the vertices: up to 6,246 constraints, several passes in each of three steps a picture. The cloth textured or its strain in colors; the stick is the wind, a button lets a pin go. 20 frames a second on 4 MB. Verlet cloth on the N64 was done before, on the CPU, in Engine 64 by zoncabe; the demo's README says how this one differs. An independent implementation. |
| [`DeferredLights.z64`](cartridges/DeferredLights.z64) | **Deferred lighting with dozens of lights** - a vaulted crypt lit pixel by pixel by up to 48 moving lights, each with its own color and reach (deferred shading after Deering and others, 1988, and Saito and Takahashi, 1990; lights sorted into tiles after Olsson and Assarsson, "Tiled Shading", 2011). The stone is drawn first without any light: its color, the way it faces, its distance. The CPU notes for each tile of 16 x 16 pixels which lights can reach it; the RSP then lights eight pixels at a time from its tile's list, at half the picture's size, and the RDP multiplies that light buffer with the stone. Views of the lit picture, the color alone, the normals, the light buffer and the tiles; walk and look by hand. 20 frames a second on 4 MB. Deferred rendering on the N64 came before, in HailToDodongo's Tiny3D high-resolution texture example, 2025; the demo's README says how this one differs. An independent implementation. |
| [`ForwardPlus.z64`](cartridges/ForwardPlus.z64) | **Forward+: many lights in one forward pass** - a vaulted hall at night, about 92 x 115 feet, with pillars, niches and four panes of colored glass, in which 96 small colored lights move at the same time (Takahiro Harada, Jay McKee and Jason C. Yang, "Forward+: Bringing Deferred Lighting to the Next Level", 2012; each light's span of depth after Ola Olsson, Markus Billeter and Ulf Assarsson, "Clustered Deferred and Forward Shading", 2012). The RSP sorts the lights into 300 tiles of 16 x 16 pixels, up to 16 lights in each, and then lights every vertex from its own tile's list alone: about 3,800 sums of one light at one vertex in a picture where every light for every vertex would take about 150,000. The hall is drawn once, already lit, so the glass is lit from the same lists. Views: the finished picture, the tiles tinted by the length of their lists, the same picture made without the lists, the lights off. 30 frames a second on 4 MB, on a console too. Written by Claude, Anthropic's AI model. |
| [`ComicInk.z64`](cartridges/ComicInk.z64) | **Comic ink: a comic-book renderer** - a small town square with a fountain, a cart, a cat and a clock tower, drawn as a comic while it moves: black ink around every shape, flat colors, dots in the half shade and hatching in the dark (edges from depth: Takafumi Saito and Tokiichiro Takahashi, "Comprehensible Rendering of 3-D Shapes", 1990; cartoon rendering of 3D scenes: Philippe Decaudin, "Cartoon-Looking Rendering of 3D-Scenes", 1996). The RDP draws the town once with a Z buffer, each pixel carrying the number of its surface's ink and the light on it. The RSP then reads the Z buffer eight pixels at a time: where the depth jumps or its slope bends by more than 50 degrees it puts ink, and everywhere else it sorts the light into three steps and prints the dots and the hatching, fixed to the screen like print on paper. The RDP colors the result through a palette for day, dusk or night. Two shots are pages of three panels with gutters and captions, each panel a live view from its own camera. Views: the comic, the plain picture, the outlines alone, and a split; three weights of line. 20 frames a second on 4 MB. Cel shading and outlines on the N64 came before: James Lambert, 2022; Tiny3D by HailToDodongo, 2024; F3DEX3 by Sauraen. An independent implementation. |
| [`Marbles.z64`](cartridges/Marbles.z64) | **Marbles: collisions solved on the RSP** - glass marbles pour from a brass pipe into a wooden bowl, pile up, roll over its low side and down some steps, and then an iron ball swings through the heap; every marble collides with its neighbors (position based dynamics: Matthias Mueller, Bruno Heidelberger, Marcus Hennix and John Ratcliff, "Position Based Dynamics", 2007; Thomas Jakobsen, "Advanced Character Physics", 2001). The CPU sorts the marbles into a grid of 32 x 16 upright columns in assembly and lists for each the neighbors it may touch, up to 16; the RSP's vector unit then pushes them apart eight at a time, two steps a picture with two passes each, while the RDP is still drawing. Each marble is one rectangle carrying a picture of lit glass. Up to 520 marbles and about 1,500 pairs a picture. Views: the marbles, the grid tinted by how full it is, the pushes in colors; the stick swings the ball. 30 frames a second on 4 MB. Many balls on the N64 came before, in Ball Sandbox N64 by jaw201106, and particles on the RSP in sand64 by hermespertti; the demo's README lists the earlier work. An independent implementation. |
| [`MotionBlur.z64`](cartridges/MotionBlur.z64) | **Motion blur along each pixel's own path** - a racing sled on a closed course, a canyon at sunset and a tunnel of lights: near walls and lamps streak past, the far ridge stays sharp, and a swing of the camera smears the whole picture sideways (Gilberto Rosado, "Motion Blur as a Post-Processing Effect", GPU Gems 3, 2007; Morgan McGuire, Padraic Hennessy, Michael Bukowski and Brian Osman, "A Reconstruction Filter for Plausible Motion Blur", 2012). After the scene is drawn the RSP reads each pixel's depth out of the Z buffer, works out from the camera's last matrix where that point stood on the screen in the picture before, and blurs a half-size picture along that path with 4 to 16 fetches a pixel; the RDP mixes the result into the sharp picture by the path's length, so what does not move stays exactly as drawn. Only one picture is used: nothing of the picture before is mixed in. Views: with the blur, without it, the paths in colors, and a split; the shutter by hand. 20 frames a second on 4 MB. Motion blur on the N64 came before as whole pictures mixed over time. An independent implementation. |
| [`NormalMaps.z64`](cartridges/NormalMaps.z64) | **Normal mapping, lit on the RSP** - a temple of carved reliefs, runes, bricks and cobbles whose walls are flat: a picture tells for each point of the stone which way it leans, and eight colored lights that move through the hall give it light, shade and highlights from that (James Blinn, "Simulation of Wrinkled Surfaces", 1978; Mark Peercy, John Airey and Brian Cabral, "Efficient Bump Mapping Hardware", 1997). It is deferred: the RDP draws the normals with the map applied into one buffer, its two-cycle combiner turning the map into the world's directions from one reading of one texture, and the stone's color into another. The RSP's vector unit then lights the picture in 440 tiles, each from its own list of lights, working out the light's angle and a highlight for every pixel. Views: lit with the maps, lit without, a split, the normals as colors, the light alone; a light in your hand on the stick. 20 frames a second on 4 MB. Normal mapping on the N64 was done before, by James Lambert, SpookyIluha, pekkavaa (Castello) and HailToDodongo (Raymarch64); the demo's README lists the earlier work. An independent implementation. |
| [`Ocean.z64`](cartridges/Ocean.z64) | **The ocean: a Fourier transform of waves on the RSP** - the open sea at sunset, swells and small chop, the sun's glitter on them, a sailing boat and a buoy riding the waves and a lighthouse on a rock (Jerry Tessendorf, "Simulating Ocean Water", 1999 to 2001; the fast transform: James Cooley and John Tukey, 1965). For every picture the RSP turns two seas of 4,096 waves each, made from a wind's spectrum, to the present moment and adds them up with three inverse Fourier transforms of 64 x 64 in 16-bit fixed point on its vector unit. From the result it raises the vertices of a grid around the camera and paints the water's textures: how much each place mirrors the sky, the sun's sparks, the foam on sharp crests. What floats takes its height and tilt from the same heights. Views: the ocean, the grid, the heights and slopes, the two spectra; the wind by hand. 20 frames a second on 4 MB. A Fourier transform on the N64's RSP was done before, for sound, and water by summed sines in Engine 64 by zoncabe and Trino by vitorjordao; the demo's README lists the earlier work. An independent implementation. |
| [`Reflections.z64`](cartridges/Reflections.z64) | **Screen-space reflections** - a plaza at night after rain whose stone floor mirrors the windows, the shops' signs, the columns, a sign that turns, a lantern that swings and somebody who walks: sharp in the puddles, frayed and faint on the damp stone (Tiago Sousa, Nickolay Kasyan and Nicolas Schulz, "Secrets of CryENGINE 3 Graphics Technology", 2011; the march after Morgan McGuire and Michael Mara, "Efficient GPU Screen-Space Ray Tracing", 2014). Nothing is drawn twice: the finished picture and its depth are all the floor has to mirror. The RSP reads the Z buffer, finds the floor in it and follows a mirrored ray through the picture's own depth for every second pixel of every second row, eight rays at a time and at most 16 steps each; it then takes what each ray met from a small copy of the picture, sharper or more blurred by the water, and the RDP blends that over the floor. Views: with reflections, without, the reflections alone, what became of each ray, and a split; more or less water by hand. 20 frames a second on 4 MB. Mirrors on the N64 have been made in other ways before, by drawing things a second time turned over and by pictures of the surroundings. An independent implementation. |
| [`ShadowMaps.z64`](cartridges/ShadowMaps.z64) | **Depth-compared shadow maps** - the court of a cloister at night: a lantern swings on its chain, and the shadows of the columns, the statue, the well and a turning wheel swing with it, worked out anew for every picture (Lance Williams, "Casting Curved Shadows on Curved Surfaces", 1978; the softened comparison: William Reeves, David Salesin and Robert Cook, "Rendering Antialiased Shadows with Depth Maps", 1987). The RDP draws the court, then what casts a shadow from the lantern's own place, 160 x 160; that Z buffer is the map. The RSP compares the map's depth with the picture's own for every second pixel of every second line, eight at a time, and softens the answers; the RDP lays the shade over the picture. Nothing is chosen as caster or receiver: things shade the ground, each other and themselves. Views: off and on side by side, the picture, without shadows, the light's depths, the shade alone; the bias by hand, with too little and too much shown. 20 frames a second on 4 MB. Realtime shadows on the N64 came before in n64graphicsdemo by James Lambert, 2021 (a shadow volume and a projected shadow image). An independent implementation. |
| [`Wind.z64`](cartridges/Wind.z64) | **Wind over grass: a fluid solver on the RSP** - a meadow on a hill with seven standing stones, a tree and a windmill. Gusts come in at the windward edge and cross the hill; the grass bends in waves that part around the stones, 256 leaves fly along the same currents, the tree's crown leans and the mill's sails turn faster when a gust reaches them (Jos Stam, "Stable Fluids", 1999). For every picture the RSP works out one wind on 48 x 48 cells: it carries the speeds along, adds the gusts, and finds the pressure that keeps the flow from piling up and out of the stones. The same RSP bends and writes the blades, one triangle each and far to near, paints the ground's texture from the wind and moves the leaves. Views: the meadow, the blades alone, no wind, and the wind's own field as color and arrows; the wind's direction and strength, a gust and the number of blades by hand. 30 frames a second on 4 MB; on a console a load controller thins the grass and a few pictures of a round come late (the demo's README has the figures). An independent implementation. |
| [`SplatGarden.z64`](cartridges/SplatGarden.z64) | **A garden of splats** - a walk through a garden at night whose ground, stones, trees, flowers, lamps and mist are 49,131 soft, overlapping splats (the primitive and its projection: Bernhard Kerbl, Georgios Kopanas, Thomas Leimkühler and George Drettakis, "3D Gaussian Splatting for Real-Time Radiance Field Rendering", 2023; none of their code or data is used). The walk goes around by itself in 65 seconds; move the stick and you walk on from there, and Start or 15 seconds without a touch gives the walk back to the tour. For every picture the CPU chooses how much of each part of the garden can be drawn in the time there is, puts those splats in order, far to near, and finds which of them need the Z test; the RSP projects each one into a leaning rectangle and the RDP blends it over a dark mesh. About 3,500 splats are drawn in a picture, up to about 5,600, 20 pictures a second at 256 x 192. It needs the Expansion Pak (8 MB). An AI-generated compiler and library test, written by Claude, Anthropic's AI model. |
| [`Abbey.z64`](cartridges/Abbey.z64) | **Abbey: five acts, eleven techniques** - a 98-second guided or free-roam walk through an abbey at night at 320 x 240 and 20 frames a second, combining eleven real-time techniques across five acts and two RSP programs: a wet court with swinging shadow maps, Forward+ lighting and screen-space reflections; a carved passage with deferred normal maps and a Verlet cloth curtain; a 105-foot painted hall streamed smoothly from 8,353 mega-texture tiles (17 MB); the court from its other side with seven techniques in one picture (adding 3D signed-distance-field chiseled gold text `LUX IN TENEBRIS` on a stone lintel over a 63-foot painted wall); and a ruined moonlit sanctuary swapped to a second RSP program with five more techniques in one picture (volumetric light shafts, SSAO, spherical environment reflections on a chrome Utah Teapot, 256 3D Z-buffered textured particles, and 3D SDF arch lettering `IN LUMINE TUO`). Move the stick to walk on from anywhere; Start or 15 seconds idle returns to the tour. **Needs the Expansion Pak (8 MB)**; 21.6 MB. Independent implementation in PureMetal using LibPureMetal64; full credits in [`Abbey/README.md`](Abbey/README.md). |
| [`RayTrace.z64`](cartridges/RayTrace.z64) | **RayTrace64: full-screen multi-bounce RSP ray tracing** - a dedicated 8-lane SIMD Whitted ray tracer running 100% on the Nintendo 64 RSP vector unit (no polygon microcode loaded) at 320 x 240 and a locked 20 frames a second with zero late frames (Turner Whitted, 1980; James Blinn, 1977; Christophe Schlick, 1994). Traces a progressive 128 x 90 frame with zero interlacing and upscales seamlessly to 320 x 216 through nine overlapping hardware-bilinear RDP tiles: four animated spheres (mirror chrome, bouncing 24k gold, polished ruby crystal, and orbiting sapphire) over an infinite ~3.3-foot polished marble checkerboard floor with horizon mist, true two-bounce sphere-in-sphere and floor-to-sphere mirror reflections, Fresnel floor reflections, hard ray-traced shadows, Sunset Twilight and Cyber Obsidian neon themes, and a live direct-vs-raytrace split screen. Move the stick to orbit; A/B cycle five views, R switches themes, Z toggles reflections, Start returns to the tour. **Needs the Expansion Pak (8 MB).** Independent implementation in PureMetal using LibPureMetal64; full details in [`RayTrace/README.md`](RayTrace/README.md). |
| [`ShellFur.z64`](cartridges/ShellFur.z64) | **ShellFur: real-time 10-shell grass and 3D plush fur** - volumetric shell texturing on the Nintendo 64 at 320 x 240 and a locked 20 frames a second with zero late frames (Jed Lengyel and others, 2001; inspired by Acerola's "How Do Games Render Fur?"). A single 64 x 64 8-bit cone signed-distance-field texture stays resident in 4 KB of TMEM with zero reloads while custom RSP vector microcode extrudes 10 concentric meadow grass shells (~112,800 blades with travelling wind waves) and 10 curved 3D plush bear fur shells (gravity droop, sway inertia, Half-Lambert lighting, vertical ambient occlusion, and backlit rim glow), cut by hardware RDP alpha compare with top-to-bottom Early-Z ordering. Five views: hero clearing orbit, plush fur close-up, sunlit meadow skim, live 2-to-10 shell count sweep, and 2.6x expanded slice breakdown. Move the stick to orbit; A/B cycle views, Z steps shell count, R adjusts zoom, Start returns to the tour. **Needs the Expansion Pak (8 MB).** Independent implementation in PureMetal using LibPureMetal64; full details in [`ShellFur/README.md`](ShellFur/README.md). |
| [`Showcase.z64`](cartridges/Showcase.z64) | **The PureMetal Showcase** - seventeen scenes, one after another, each its own program: the PureMetal logo forged and slammed into the screen in 3D, the display modes, the RDP, sprites, lit 3D with water, a rigged scarecrow on a farm, a night city, the RSP's command queue, the sound mixer and the synthesizer, input, saves, assets streamed from the cartridge, robustness, the crash screen and the credits. The source of every scene is in [`Showcase/`](Showcase). |
| [`NES Emulator.z64`](cartridges/NES%20Emulator.z64) | **NES Emulator for Nintendo 64** - plays your own NES games on a Nintendo 64 with a SummerCart64: put the `.nes` (or `.zip`) files in a folder under `NES` on its SD card, pick one from the menu and it runs at full speed with its picture and sound. Thirty mapper boards, battery saves, expansion audio. Read the **[user manual](cartridges/NES%20Emulator%20Manual.pdf)** first. Its source is not part of this repository. |
| [`RspFuzz.z64`](cartridges/RspFuzz.z64) | **RSP Reserved Opcode Fuzz** - not a demo but a measurement: it runs the RSP's 21 undocumented vector opcodes (and two known ones as a control) in all 16 element modes and two pipeline variants, 2944 cases, and records exactly what the hardware does. **Results from your console wanted - see [below](#help-wanted-run-the-rsp-fuzz-cartridges-on-a-console).** |
| [`RspFuzz2.z64`](cartridges/RspFuzz2.z64) | **RSP Undefined Opcode Fuzz** - the second measurement: it runs the 221 RSP instruction forms outside the vector opcodes that no manual defines, 3116 cases, and records exactly what the hardware does. **Results from your console wanted - see [below](#help-wanted-run-the-rsp-fuzz-cartridges-on-a-console).** |
| [`MulBug.z64`](cartridges/MulBug.z64) | **Multiplication Bug Test** - the third measurement: the CPU of the first Nintendo 64 consoles can multiply wrong. It runs 18,290 pairs of multiplications, says on the screen whether your console has the bug, and measures how long the multiplications take. **Results from your console wanted - see [below](#help-wanted-does-your-console-multiply-wrong).** |

<p>
<img src="screenshots/puremetal-demo-1.png" width="320" alt="PureMetal Demo">
<img src="screenshots/puremetal-demo-2.png" width="320" alt="PureMetal Demo">
<img src="screenshots/wardens-march-1.png" width="320" alt="The Warden's March">
<img src="screenshots/truetype-demo.png" width="320" alt="TrueType on the Nintendo 64">
<img src="screenshots/hdr-bloom.png" width="320" alt="HDR and Bloom on the Nintendo 64">
<img src="screenshots/hires-tex.png" width="320" alt="High-Res 256x256 Deferred Textures vs 32x32 TMEM">
<img src="screenshots/tex-particles.png" width="320" alt="3D Z-Buffered Textured Particles">
<img src="screenshots/sphere-uv-teapot.png" width="320" alt="Spherical UV Reflections: Utah Teapot">
<img src="screenshots/sphere-uv-gallery.png" width="320" alt="Spherical UV Reflections: Curved Gallery">
<img src="screenshots/cvg-stencil-portal.png" width="320" alt="Coverage-Bit Stencil: 3D Dimensional Portal">
<img src="screenshots/cvg-stencil-spotlight.png" width="320" alt="Coverage-Bit Stencil: 3D Volumetric Spotlight">
<img src="screenshots/rdp-mipmap-split.png" width="320" alt="Hardware 2-Cycle Trilinear Mipmapping Split Comparison">
<img src="screenshots/rdp-mipmap-mega.png" width="320" alt="128x128 4 KB TMEM Mega-Texture Monument">
<img src="screenshots/mega-texture-hall.png" width="320" alt="LoD and Mega Textures: the hall, recorded from a console">
<img src="screenshots/mega-texture-print.png" width="320" alt="LoD and Mega Textures: the small print on the wall">
<img src="screenshots/mega-texture-lod.png" width="320" alt="LoD and Mega Textures: every tile tinted by its level of detail">
<img src="screenshots/grand-hall.png" width="320" alt="The Grand Hall: the mega texture hall with the chrome teapot, recorded from a console">
<img src="screenshots/grand-hall-teapot.png" width="320" alt="The Grand Hall: the teapot, the sparks and the bloom">
<img src="screenshots/grand-hall-chrome.png" width="320" alt="The Grand Hall: the hall read in the chrome">
<img src="screenshots/distance-text-zoom.png" width="320" alt="Distance-field text: one cut, the combiner's ramp and three cuts, recorded from a console">
<img src="screenshots/distance-text-ring.png" width="320" alt="Distance-field text: rings of words turning in space">
<img src="screenshots/distance-text-effects.png" width="320" alt="Distance-field text: outline, glow, shadow and weight from one picture a letter">
<img src="screenshots/ambient-occlusion-split.png" width="320" alt="Ambient occlusion: off and on side by side, recorded from a console">
<img src="screenshots/ambient-occlusion-statue.png" width="320" alt="Ambient occlusion: the courtyard and its statue with the shade">
<img src="screenshots/ambient-occlusion-alone.png" width="320" alt="Ambient occlusion: the occlusion alone">
<img src="screenshots/gauss-splats.png" width="320" alt="Gaussian splats: the still life, recorded from a console">
<img src="screenshots/gauss-splats-near.png" width="320" alt="Gaussian splats: the bowl and the flowers from near">
<img src="screenshots/gauss-splats-ellipses.png" width="320" alt="Gaussian splats: the splats beside the same splats as hard-edged ellipses">
<img src="screenshots/light-shafts-window.png" width="320" alt="Light shafts: the sun behind the great window, recorded from a console">
<img src="screenshots/light-shafts-arches.png" width="320" alt="Light shafts: the light through the arches of the fallen side">
<img src="screenshots/light-shafts-nave.png" width="320" alt="Light shafts: the nave from its far end">
<img src="screenshots/depth-of-field.png" width="320" alt="Depth of field: the chess board through the lens, recorded from a console">
<img src="screenshots/depth-of-field-split.png" width="320" alt="Depth of field: without the lens and with it, side by side">
<img src="screenshots/depth-of-field-board.png" width="320" alt="Depth of field: the far end of the board in focus">
<img src="screenshots/ink-in-water.png" width="320" alt="Ink in water: three inks round the stones, recorded from a console">
<img src="screenshots/ink-in-water-basin.png" width="320" alt="Ink in water: the water as the surface of a basin">
<img src="screenshots/ink-in-water-paper.png" width="320" alt="Ink in water: the paper pool">
<img src="screenshots/cloth-flag.png" width="320" alt="Cloth: the flag in the wind, recorded from a console">
<img src="screenshots/cloth-silk.png" width="320" alt="Cloth: the silk falling from the ball">
<img src="screenshots/cloth-banners.png" width="320" alt="Cloth: the three banners">
<img src="screenshots/deferred-lights.png" width="320" alt="Deferred lighting: the crypt under 48 lights, recorded from a console">
<img src="screenshots/deferred-lights-buffer.png" width="320" alt="Deferred lighting: the light buffer alone">
<img src="screenshots/deferred-lights-nave.png" width="320" alt="Deferred lighting: the nave">
<img src="screenshots/splat-garden.png" width="320" alt="A garden of splats: the whole garden">
<img src="screenshots/splat-garden-path.png" width="320" alt="A garden of splats: along the path">
<img src="screenshots/splat-garden-water.png" width="320" alt="A garden of splats: the water">
<img src="screenshots/abbey-court.png" width="320" alt="Abbey act 1: the wet court with shadows, lamps and reflections">
<img src="screenshots/abbey-passage.png" width="320" alt="Abbey act 2: the carved passage with normal maps and cloth curtain">
<img src="screenshots/abbey-hall.png" width="320" alt="Abbey act 3: the 105-foot mega-textured hall in lamplight">
<img src="screenshots/abbey-six.png" width="320" alt="Abbey act 4: seven techniques in one picture with 3D SDF lettering">
<img src="screenshots/abbey-sanctuary.png" width="320" alt="Abbey act 5: the ruined sanctuary with light shafts, SSAO, chrome Utah Teapot, particles and 3D SDF text">
<img src="screenshots/raytrace-orbit.png" width="320" alt="RayTrace64: full-screen 2-bounce RSP ray tracing, recorded from a console">
<img src="screenshots/raytrace-floor.png" width="320" alt="RayTrace64: Fresnel mirror floor reflections and hard ray-traced shadows">
<img src="screenshots/raytrace-chrome.png" width="320" alt="RayTrace64: mirror chrome hero sphere-in-sphere reflections">
<img src="screenshots/raytrace-cyber.png" width="320" alt="RayTrace64: Cyber Obsidian neon theme">
<img src="screenshots/raytrace-split.png" width="320" alt="RayTrace64: direct lighting vs multi-bounce ray tracing split-screen">
<img src="screenshots/shellfur-hero.png" width="320" alt="ShellFur: 10-shell swaying meadow grass and 3D plush bear fur, recorded from a console">
<img src="screenshots/shellfur-bear.png" width="320" alt="ShellFur: plush 3D fur close-up with gravity droop and rim glow">
<img src="screenshots/shellfur-grass.png" width="320" alt="ShellFur: sunlit meadow grass with travelling wind waves">
<img src="screenshots/shellfur-sweep.png" width="320" alt="ShellFur: live 2-to-10 shell count sweep">
<img src="screenshots/shellfur-slices.png" width="320" alt="ShellFur: 2.6x expanded shell slices">
<img src="screenshots/nes-emulator-logo.png" width="320" alt="NES Emulator for Nintendo 64: the start">
</p>

### Playing them

The carts are standard big-endian `.z64` images with a 6102-compatible
checksum and PureMetal Forge's own IPL3. They are made for Nintendo 64
hardware; elsewhere they display **THIS IS DESIGNED FOR HARDWARE ONLY** and
stop.

Each `.z64` in `cartridges/` has a signed catalog (`.cat`) beside it, signed
by PureMetal Forge.

## Nintendo 64 hardware findings

**[`docs/N64 Hardware Findings.pdf`](docs/N64%20Hardware%20Findings.pdf)** is the record of what a real
Nintendo 64 did when PureMetal Forge was brought up on it. It has 305 findings on boot, the CPU, caches and
RDRAM, the PI, SI, VI and AI, the RSP and the RDP, and the SummerCart64. Each is measured on the console with
its evidence, and each is set against what public sources say: it confirms them, contradicts them, or covers
what they do not document. It is signed like the cartridges (`.cat` beside it).

## Help wanted: run the RSP fuzz cartridges on a console

<img src="screenshots/rsp-fuzz.png" width="480" alt="RspFuzz finished, photographed on a Nintendo 64">

Two cartridges measure what a real Nintendo 64's RSP does with instructions that
no manual defines. **If you have a console and a flash cartridge, please run both
and send the results.** Every console helps, above all one whose finished screen
names other chips than the photo above.

- [`RspFuzz.z64`](cartridges/RspFuzz.z64) - the vector unit's 21 undocumented
  opcodes, 2944 cases.
- [`RspFuzz2.z64`](cartridges/RspFuzz2.z64) - the 221 undefined forms of all the
  other instructions, 3116 cases.

### How to run them (SummerCart64)

No controller is needed. Do this once for each cartridge:

1. Copy the `.z64` file to the SD card, for example to its root folder.
2. Start the console, pick the file in the SummerCart64 menu and run it.
3. Wait some seconds for the finished screen: `CASES 2944 OF 2944` (RspFuzz) or
   `CASES 3116 OF 3116` (RspFuzz2), and **RESULTS SAVED** at the top right.
4. Take a photo of the screen.
5. Leave it a few more seconds - the SummerCart64 writes the save to the SD card
   about a second after the cartridge's last write - then switch off.

Should RspFuzz2 ask you to switch off and on again, please do: it goes on where it
stopped.

**The results file** is on the SD card, in a folder named `saves` beside the ROM:
with the ROM in the root folder, `/saves/RspFuzz.sav` and `/saves/RspFuzz2.sav`. If
the menu's saves-folder setting (`use_saves_folder` in its `config.ini`) has been
turned off, the file is beside the ROM instead.

**Over USB instead,** with `sc64deployer`, the SummerCart64's tool:

    sc64deployer upload RspFuzz.z64
    sc64deployer download save RspFuzz.sav

Run the second line once the screen says RESULTS SAVED. For RspFuzz2, the same with
its name.

### How to send the results

Open an [Issue](../../issues) here and attach:

- **`RspFuzz.sav`** and **`RspFuzz2.sav`**, as they are (GitHub takes them in a
  `.zip`);
- **the photo of each finished screen.**

Welcome, but not needed: your console's region and color, and - only if it happens to
be open already - the board number printed on the motherboard (`NUS-CPU-...`). Please
do not open one for this.

**What is in the files:** the results of the cases, and facts about the machine - the
versions of the CPU and the RCP, a few multiply tests, the memory chips' type, maker and
timing registers, the TV type, the CPU's clock against the video's, and the flash
cartridge's kind and version. No serial number, no date, no time, nothing about you.

If you have run an older version of RspFuzz already: its results stay valid. Version
1.0.41 runs the same cases and adds the facts about the machine.

## Help wanted: does your console multiply wrong?

<img src="screenshots/mulbug.png" width="480" alt="MulBug finished, photographed on a Nintendo 64">

The CPU of the first Nintendo 64 consoles has a bug: a multiplication can come out
wrong when it stands right behind a `mul.s` or `mul.d` that has a zero, an infinity
or a NaN in it. The compiler option `-mfix4300` is there because of it.

On one console with **CPU revision 1.0** it is measured to the last bit: a rule gave
all 8,496 products of a new set of pairs before they were run, 6,976 of them wrong
ones. The rule is in the hardware findings above, F-CPU-50 and F-CPU-55.

| CPU revision | The bug |
|---|---|
| 1.0 | there: 6,976 of 8,496 products wrong, all as the rule has them |
| 2.0, 2.1 | there, says a note of Nintendo's to its developers; **no measurement known to us** |
| 2.2 | one pair tried by [N64-Revision-Test](https://github.com/meauxdal/N64-Revision-Test), and right; **all the others not measured yet** |

It also measures how long the multiplications take, in CPU cycles, when the next
instruction does not need the result:

| | CPU 1.0 | CPU 2.2 |
|---|---|---|
| `mul.s`, plain numbers | 5 | *open* |
| `mul.d`, plain numbers | 8 | *open* |
| `mul.s`, `mul.d` with a zero, an infinity, a signaling NaN or 1.0 | 2 | *open* |
| `mult`, `multu` | 5 | *open* |
| `dmult`, `dmultu` | 8 | *open* |

Being short is not what sets the bug off: a `mul.s` with 1.0 in it takes 2 cycles as
well, and the multiplication behind it is always right.

**If you have a console and a flash cartridge, please run
[`MulBug.z64`](cartridges/MulBug.z64) and send the result.** Every console helps: a
2.2, another 1.0, and above all a 2.0 or 2.1. The screen names your CPU's revision.

### How to run it

No controller and no Expansion Pak are needed; PAL, NTSC and MPAL are all fine.

1. Copy `MulBug.z64` to the SD card and start it from the flash cartridge's menu.
2. Leave it on until it says **DONE**: less than half a minute.
3. **Take a photo of the whole screen.** The two lines of large letters and digits
   hold all the counts, so the photo alone is already a result, with any flash
   cartridge.
4. If it says **RESULTS SAVED**, leave it on a few more seconds, then switch off. On a
   SummerCart64 the file is `MulBug.sav`, in the folder `saves` beside the ROM.

Over USB, with `sc64deployer`: `upload MulBug.z64`, switch the console on, wait for
DONE, then `download save MulBug.sav`.

**To send it,** open an [Issue](../../issues) here with the photo and, if you have it,
`MulBug.sav` (GitHub takes it in a `.zip`). The file holds the same kind of facts about
the machine as those of RspFuzz: no serial number, no date, no time, nothing about you.

### What the screen says

- **THE BUG IS HERE** - wrong products, every one as on CPU revision 1.0. **ANOTHER BUG
  IS HERE** - wrong products, but not all as there: that would be news. **THE BUG IS NOT
  HERE** - none was wrong.
- **WRONG** - of 8,496 pairs. **AS ON CPU 1.0** - how many came out as they do there.
- **SPECIAL / PLAIN** - the cycles of a `mul.s` of zero and a number, and of one of two
  plain numbers. On CPU 1.0: 2 and 5. If a later CPU was mended by driving the same
  multiplier in another way, it may show here.
- **FIRST WRONG PAIR** or **UNEXPECTED**, in red - should not be there on a CPU 1.0;
  please send it all the more.

## Building them yourself

Use PureMetal Forge with its VR4300/RSP back end and LibPureMetal64, Python 3
and Pillow for the font tool. **LibPureMetal64 is not released yet**: it will
be available for download when it is finished, and until then these sources do
not build.

    python build.py --forge "path/to/PureMetalForge.exe" --output dist

Use `--font-tool path/to/pmfont.py` if it is outside the Forge installation's
`tools` folder. Use `--demo TrueTypeDemo` to build one cart; each folder's
`build.ps1` does the same for its own cart. Generated `.pmft` font assets stay
beside the source. Once generated, the same sources can be built in the IDE
with the Nintendo 64 board selected. The build number in each `version.n64`
advances on compile.

The programs include LibPureMetal64 by name: `Mips/Lib/LibPureMetalN64/lpm.n64`,
its font module, and `lpm_hwcheck.n64`, the startup hardware check. RspFuzz
also includes `lpm_fuzzrec.n64`, which writes its results file.

### What is in each demo's folder

| `PureMetalDemo/` | |
|---|---|
| `demo.n64` | the demo, in PureMetal |
| `demo_assets.n64` | its tables, generated - do not edit by hand |
| `make_demo_assets.py` | the generator of `demo_assets.n64` |
| `version.n64`, `build.ps1` | the version on screen; a headless build, not needed in the IDE |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `WardensMarch/` | |
|---|---|
| `wardens_march.n64` | the demo: the frame, the HUD, the torus's request to the RSP |
| `wk_player.n64` | the Warden's Key music engine's sequencer and envelopes, in PureMetal |
| `wk_rsp.n64` | the CPU's side of the RSP synthesizer: builds blocks, keeps it fed |
| `wm_rsp.n64` | the two RSP programs taking turns on one RSP |
| `wk_synth.rsp` | the synthesizer on the RSP's vector unit (FM, wavetables, noise, reverb) |
| `gfx_torus.rsp` | the torus on the RSP: turn, light, cull, sort, set up the triangles |
| `theme.wkmu` | the main theme of *Warden's Key* as the engine's data (tables, instruments, rows) |
| `wardens_assets.n64` | tables, generated by `make_assets.py` |
| `version.n64`, `build.ps1` | the version on screen (the build number is the compiler's: `@build`); a headless build, not needed in the IDE |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `TrueTypeDemo/` | |
|---|---|
| `truetype_demo.n64` | the template for a cartridge with text: the font and its license beside the source, and the four lines marked `FONT` |
| `version.n64`, `build.ps1` | the version on screen; a headless build |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `RspFuzz/` | |
|---|---|
| `rsp_fuzz.n64` | the cartridge: the cases, the screen, the log and the results file |
| `fuzz.rsp` | the RSP side: runs the instruction under test on each case |
| `version.n64`, `build.ps1` | the version on screen; a headless build |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `HdrBloom/` | |
|---|---|
| `hdr_bloom.n64` | the demo: procedural 3D sanctuary, auto-exposure, filmic tone-mapping, RDP bloom composite, HUD and controls |
| `hdr_bloom_rsp.n64rsp`, `hdr_bloom_post.n64rsp`, `hdr_bloom_ids.pmi` | the RSP queue program: `lpm_t3d` plus custom RSP vector-unit downsample, luminance sum and separable Gaussian blur |
| `build.ps1` | a headless build, not needed in the IDE |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `HiResTex/` | |
|---|---|
| `hires_tex.n64` | the demo: 3D gallery, UV-buffer pass, VR4300 assembly 256x256 resolver, dynamic 320x240p / 480x360i / 640x480i switching, Bezier fly-around and HUD |
| `hires_tex_rsp.n64rsp` | the RSP queue program: `lpm_t3d` plus parallel DMEM-cached 256x256 texel resolver |
| `gen_textures.py` | generates the four 256x256 RGBA16 textures and their 32x32 TMEM counterparts at build time |
| `build.ps1` | a headless build, not needed in the IDE |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `TexParticles/` | |
|---|---|
| `tex_particles.n64` | the demo: 3D sanctuary meshes, VR4300 assembly fixed-point particle physics and SOA packer, Bezier fly-around and HUD |
| `tex_particles_rsp.n64rsp` | the RSP queue program: `lpm_t3d` plus 128-bit RSP vector-unit Z-buffered billboard particle emitter |
| `gen_sprites.py` | generates the 64x32 IA16 and RGBA16 animated sprite sheets and shrine textures at build time |
| `build.ps1` | a headless build, not needed in the IDE |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `SphereUV/` | |
|---|---|
| `sphere_uv.n64` | the demo: four curved-object scenes, real-time 3D planar mirror floor, front-to-back sorting, Bezier fly-around and HUD |
| `sphere_uv_rsp.n64rsp` | the RSP queue program: `lpm_t3d` plus fused 128-bit RSP vector-unit spherical UV, two-point-light diffuse and `(N·H)^16` specular |
| `gen_assets.py` | generates the Utah Teapot, Sphere, Torus, Trefoil Knot and Fluted Vase meshes plus five 64x32 spherical environment maps at build time |
| `build.ps1` | a headless build, not needed in the IDE |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `CvgStencil/` | |
|---|---|
| `cvg_stencil.n64` | the demo: 3-pass hardware coverage-bit stencil pipeline (3D portal, FB-as-texture refraction lens, 3D spotlight cone, raw mask), Bezier fly-around and HUD |
| `cvg_stencil_rsp.n64rsp` | the RSP queue program (`lpm_t3d` 3D pipeline) |
| `gen_textures.py` | generates the 32x32 RGBA16 sunlit temple and neon cyber textures at build time |
| `build.ps1` | a headless build, not needed in the IDE |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `RdpMipmap/` | |
|---|---|
| `rdp_mipmap.n64` | the demo: 2-cycle hardware trilinear mipmapping (split comparison, full corridor, color-coded LOD bands), 128x128 16-tile TMEM mega-texture monument and HUD |
| `rdp_mipmap_rsp.n64rsp` | the RSP queue program (`lpm_t3d` 3D pipeline) |
| `gen_mipmaps.py` | generates the 6-level RGBA16 mipmap pyramids (32x32 down to 1x1) and 16x 32x32 mega-texture tiles at build time |
| `build.ps1` | a headless build, not needed in the IDE |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `MegaTexture/` | |
|---|---|
| `mega_texture.n64` | the demo: the hall, the camera and its tour, the controller, the text, the memory map |
| `mt_engine.n64` | the mega texture engine: the choice of tiles and levels, the cache, the loads from the cartridge, the draws. It knows nothing of the hall |
| `mt_prog.n64rsp` | the RSP queue program (`lpm_t3d` 3D pipeline) |
| `mt_gen.py` | draws the six pictures, makes their mipmap levels and cuts the 12,282 tiles into the 25 MB pack at build time (Python with Pillow and numpy) |
| `mt_testpack.py` | a stand-in pack whose tiles carry their surface, level, row and column, and the check of any pack |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); the controls, the build and the decisions taken |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `GrandHall/` | |
|---|---|
| `grand_hall.n64` | the demo: the hall, the teapot, the lights, the title card, the tour and its views, the load controller, the memory map |
| `gh_prog.n64rsp`, `gh_ids.pmi` | the RSP queue program: `lpm_t3d` plus the three commands below |
| `gh_sphere.n64rsp` | the teapot's command: spherical reflection fused with two point lights and their highlights |
| `gh_sparks.n64rsp`, `gh_physics.n64` | the particles' command, and their fixed-point physics in VR4300 assembly |
| `gh_bloom.n64rsp` | the bloom: made by the RSP from the finished picture |
| `gh_assets.py` | makes the teapot, its reflection map (from the hall's own pictures) and the sparks at build time |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); the controls, the views, the build and the decisions taken |

The Grand Hall uses the mega texture engine, the picture tools and the font from `MegaTexture/` beside it; nothing of them is copied.

| `DistanceText/` | |
|---|---|
| `distance_text.n64` | the demo: the four scenes, the tour and its views, the controller, the load controller, the small print, the memory map |
| `dt_draw.n64` | the technique: a text placed in space, its triangles (VR4300 assembly), the cuts, the glow, the ramp |
| `dt_assets.py` | makes the letters' distance pictures and ordinary pictures, lays the texts out and paints the backgrounds at build time (Python with Pillow and numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); the controls, the views, the ways to a smooth edge, what was measured and the decisions taken |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `AmbientOcclusion/` | |
|---|---|
| `ambient_occlusion.n64` | the demo: the courtyard, the camera and its tour, the controller, the text, the memory map |
| `ao_engine.n64` | the occlusion's numbers, its three RSP commands, its place in the picture |
| `ao_rsp.n64rsp` | the three commands on the RSP, explained line by line, and the form of the Z word |
| `ao_prog.n64rsp`, `ao_ids.pmi` | the RSP queue program: `lpm_t3d` plus the three commands; the numbers both processors use |
| `ao_assets.py` | makes the courtyard's meshes and textures from rules at build time (Python with Pillow and numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); the controls, the views, how it works and the decisions taken |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `GaussSplats/` | |
|---|---|
| `gauss_splats.n64` | the demo: the camera and its tour, the views, the controller, the load controller, the text, the memory map |
| `gs_sort.n64` | the sort, far to near, in VR4300 assembly |
| `gs_splats.n64rsp` | the RSP command that turns a splat's three axes into one RDP triangle command |
| `gs_prog.n64rsp`, `gs_ids.pmi` | the RSP queue program: `lpm_t3d` plus the splats' command; the numbers both processors use |
| `gs_make.py` | makes the still life: describes it as shapes, spreads the splats over them and works their light out, at build time (Python with numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); the controls, the views, how it works, earlier work and the decisions taken |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `LightShafts/` | |
|---|---|
| `light_shafts.n64` | the demo: the nave, the camera and its tour, the sun, the blur's numbers, the load controller, the text |
| `ls_shafts.n64rsp` | the mask and the blur, on the RSP's vector unit |
| `ls_prog.n64rsp`, `ls_ids.pmi` | the RSP queue program: `lpm_t3d` plus the shafts' commands; the numbers both processors use |
| `ls_assets.py` | makes the nave's meshes and pictures at build time (Python with Pillow and numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); the controls, the views, how it works and the decisions taken |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `DepthOfField/` | |
|---|---|
| `depth_of_field.n64` | the demo: the scene, the camera and its tour, the controller, the text, the memory map |
| `dof_post.n64rsp` | the lens: its four steps on the RSP's vector unit |
| `dof_prog.n64rsp`, `dof_ids.pmi` | the RSP queue program: `lpm_t3d` plus the lens; the numbers both processors use |
| `dof_assets.py` | makes the meshes and the textures at build time (Python with Pillow and numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); the controls, the views, how it works, earlier work and the decisions taken |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `FluidSmoke/` | |
|---|---|
| `fluid_smoke.n64` | the demo: the solver's order, the picture, the tour, the controller, the memory map |
| `fs_scene.n64` | the basin, the stones, the floor, the lanterns |
| `fs_advect.n64rsp` | what the water carries along: the velocity, the ink |
| `fs_force.n64rsp`, `fs_press.n64rsp` | the springs, the hand and the forces; the curl, the divergence and the pressure |
| `fs_paint.n64rsp` | the ink or a view made into a texture |
| `fs_prog.n64rsp`, `fs_ids.pmi` | the RSP queue program: `lpm_t3d` plus the four segments above; the numbers both processors use |
| `fs_assets.py` | makes the pools' masks, the marble, the floor, the stones and the glow at build time (Python with numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, the views, how it works and the decisions taken |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `Cloth/` | |
|---|---|
| `cloth.n64` | the demo: the scenes, the tour, the controller, the text, the memory map |
| `cl_step.n64rsp` | one step of a cloth on the RSP's vector unit: the movement, the constraints, the ball and the floor |
| `cl_mesh.n64rsp` | its normals, its strain, its mesh |
| `cl_prog.n64rsp`, `cl_ids.pmi` | the RSP queue program: `lpm_t3d` plus the two segments above; the numbers both processors use |
| `cl_assets.py` | draws the flag, the silk, the banners, stone, marble, clouds and glass at build time (Python with Pillow) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, how it works and the decisions taken |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `DeferredLights/` | |
|---|---|
| `deferred_lights.n64` | the demo: the picture's passes, the tour, the controller, the text, the memory map |
| `dl_lights.n64` | the lights moved and sorted into the tiles' lists (VR4300 assembly) |
| `dl_light.n64rsp` | the light buffer: every pixel lit from its tile's list on the RSP's vector unit |
| `dl_prog.n64rsp`, `dl_ids.pmi` | the RSP queue program: `lpm_t3d` plus the segment above; the numbers both processors use |
| `dl_crypt.py` | makes the crypt, its stone, the lights' ways and the glow at build time (Python with Pillow and numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, the views, how it works, the measured times and the decisions taken |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `ForwardPlus/` | |
|---|---|
| `forward_plus.n64` | the demo: the picture, the tour, the controller, the text, the memory map |
| `fp_lists.n64rsp` | the lights moved and sorted into the tiles' lists, the glows (RSP assembly) |
| `fp_light.n64rsp` | the vertices lit from their tile's list on the RSP's vector unit |
| `fp_prog.n64rsp`, `fp_ids.pmi` | the RSP queue program: `lpm_t3d` plus the two segments above; the numbers both processors use |
| `fp_assets.py` | makes the hall, its stone and glass, the lights' ways and the glow at build time (Python with Pillow and numpy) |
| `fp_check.py` | works the tour out on the PC at build time and stops the build when a tile's list would run full or a buffer would be too small |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, the views, how it works, the measured times and the decisions taken |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `ComicInk/` | |
|---|---|
| `comic_ink.n64` | the demo: the town's life, the cameras, the tour, the controller, the text, the memory map |
| `ci_ink.n64rsp` | the ink and the print, and the plain picture, on the RSP's vector unit |
| `ci_prog.n64rsp`, `ci_ids.pmi` | the RSP queue program: `lpm_t3d` plus the segment above; the numbers both processors use |
| `ci_assets.py` | makes the town's meshes, the palettes and the print at build time, and checks that every text and mesh fits (Python with Pillow and numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, the views, how it works, the measured times and what is not done |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `Marbles/` | |
|---|---|
| `marbles.n64` | the demo: the scenery, the tour, the controller, the text, the memory map |
| `mb_grid.n64` | the grid and the lists of marbles that may touch (VR4300 assembly) |
| `mb_step.n64rsp` | the steps: the marbles pushed apart on the RSP's vector unit, the bowl, the steps, the table and the ball |
| `mb_draw.n64rsp` | the marbles' drawing commands, written by the RSP |
| `mb_prog.n64rsp`, `mb_ids.pmi` | the RSP queue program: `lpm_t3d` plus the two segments above; the numbers both processors use |
| `mb_assets.py` | draws the glass and the wood at build time and checks that every text fits (Python with Pillow and numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, the views, how it works, the measured times and what is not done |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `MotionBlur/` | |
|---|---|
| `motion_blur.n64` | the demo: the flight, the paths' matrix, the scene, the controller, the text, the memory map |
| `mb_blur.n64rsp` | the blur on the RSP: the paths, the small picture, the blur along each path |
| `mb_prog.n64rsp`, `mb_ids.pmi` | the RSP queue program: `lpm_t3d` plus the segment above; the numbers both processors use |
| `mb_assets.py` | makes the course, its meshes and textures at build time (Python with Pillow and numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, the views, how it works, the measured times, the decisions taken and what is not done |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `NormalMaps/` | |
|---|---|
| `normal_maps.n64` | the demo: the picture's passes, the tour, the controller, the load controller, the memory map |
| `nm_lights.n64` | the tiles' lists of lights (VR4300 assembly) |
| `nm_light.n64rsp`, `rsp/` | the lighting on the RSP's vector unit; the parts it is made from |
| `nm_prog.n64rsp`, `nm_ids.pmi`, `nm_texts.pmi` | the RSP queue program: `lpm_t3d` plus the lighting; the numbers both processors use; every text on the screen |
| `nm_art.py` | makes the temple, its carvings and the normal maps at build time (Python with Pillow and numpy) |
| `nm_text.py`, `nm_room.py` | the build's two checks: every text against its place, everything loaded against its room |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, the views, how it works, the measured times, the decisions taken and what is not done |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `Ocean/` | |
|---|---|
| `ocean.n64` | the demo: the tour, the controller, the views, the text, the memory map |
| `oc_wave.n64rsp` | the waves' phases and the Fourier transform on the RSP's vector unit |
| `oc_paint.n64rsp`, `oc_soft.n64rsp` | the water's textures; their average for far away |
| `oc_mesh.n64rsp`, `oc_show.n64rsp` | the surface's vertices; the pictures of two views |
| `oc_prog.n64rsp`, `oc_ids.pmi` | the RSP queue program: `lpm_t3d` plus the segments above; the numbers both processors use |
| `oc_sea.py`, `oc_scene.py`, `oc_assets.py` | make the spectra and the transform's tables, the rock, the boat, the buoy and the clouds at build time (Python with numpy and Pillow) |
| `oc_check.py` | stops the build when a text, a file or the memory map does not fit |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, the views, how it works, the measured times, the decisions taken and what is not done |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `Reflections/` | |
|---|---|
| `reflections.n64` | the demo: the tour, the controller, the drawing, the text, the memory map |
| `rf_ssr.n64rsp` | the reflections on the RSP: the depth and the floor in it, the march, what the rays met |
| `rf_prog.n64rsp`, `rf_ids.pmi` | the RSP queue program: `lpm_t3d` plus the segments above; the numbers both processors use |
| `rf_assets.py` | makes the plaza's meshes and draws its pictures at build time (Python with Pillow and numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, the views, how it works, the measured times, the decisions taken and what is not done |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `ShadowMaps/` | |
|---|---|
| `shadow_maps.n64` | the demo: the picture's passes, the load, the memory map |
| `sm_engine.n64` | the numbers for the RSP, the shade over the picture |
| `sm_tour.n64`, `sm_card.n64` | the tour and the controller; the title card |
| `sm_rsp.n64rsp` | the comparison and the softening on the RSP |
| `sm_prog.n64rsp`, `sm_ids.pmi` | the RSP queue program: `lpm_t3d` plus the segments above; the numbers both processors use |
| `sm_assets.py` | makes the court and its textures at build time (Python with Pillow and numpy) |
| `sm_check.py` | lays out every text the program shows and stops the build when one does not fit |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, the views, how it works, the measured times, the decisions taken and what is not done |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `Wind/` | |
|---|---|
| `wind.n64` | the demo: the picture's passes, the tour, the controller, the memory map |
| `wd_scene.n64`, `wd_scene.pmi` | the meshes, what is in sight, the order of the blades and the things; where the things stand |
| `wd_advect.n64rsp`, `wd_force.n64rsp`, `wd_press.n64rsp` | the wind on the RSP: carrying the speeds along, the gusts, the pressure |
| `wd_grass.n64rsp`, `wd_leaves.n64rsp` | the blades; the leaves |
| `wd_prog.n64rsp`, `wd_ids.pmi` | the RSP queue program: `lpm_t3d` plus the segments above; the numbers both processors use |
| `wd_assets.py` | makes the ground, the meshes, the blades' pattern and the leaves at build time, with the build's checks (Python with Pillow and numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); earlier work, the controls, the views, how it works, the measured times, the decisions taken and what is not done |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `SplatGarden/` | |
|---|---|
| `splat_garden.n64`, `sg_garden.n64` | the demo: the start and the title card; the pictures, the budget, the halts, the text, the memory map |
| `sd_choose.n64`, `sm_order.n64` | which splats and in which order, in VR4300 assembly and in plain language |
| `sl_walk.n64`, `sv_walk.n64`, `ho_hand.n64` | the walking, the stick and the camera; how the tour gives the walk to a visitor and takes it back |
| `sg_splats.n64rsp` | the RSP command that turns a splat's three axes into one RDP triangle command |
| `sg_prog.n64rsp`, `gs_ids.pmi` | the RSP queue program: `lpm_t3d` plus the splats' command; the numbers both processors use |
| `sg_level.py`, `sl_make.py`, `sl_cells.py`, `so_order.py`, `sm_order.py`, `sv_level.py`, `ho_ways.py` | make the garden, its splats, the tour and the ways back to it at build time (Python with numpy); `sg_level.py` runs them all |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); the controls, how it works, the decisions taken and what is not done |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `Abbey/` | |
|---|---|
| `abbey.n64`, `ab_main.n64` | the demo: the start, seven-page title card, picture scheduling, act doors and memory map |
| `ab_engine.n64`, `ab_court.n64`, `ab_lamps.n64` | the shadow map, screen-space reflection march/resolve, court meshes and Forward+ lamps |
| `ab_passage.n64`, `ab_curtain.n64`, `ab_hall.n64` | act 2 (deferred normal maps and curtain cloth) and act 3 (smooth-streaming mega-textured hall) |
| `ab_four.n64`, `ab_sdf.n64`, `ab_nave.n64` | act 4 (7 techniques + 3D SDF lintel lettering) and act 5 (ruined sanctuary: light shafts, SSAO, chrome Utah Teapot, particles, 3D SDF arch) |
| `ab_tour.n64`, `ab_walk.n64`, `ho_hand.n64` | the 98-second tour, free-roam visitor walk and smooth hand-over between the two |
| `mt_engine.n64`, `nm_lights.n64`, `ao_engine.n64`, `gh_physics.n64` | smooth mega-texture streaming engine, passage lamp lists, SSAO helpers and particle physics |
| `ab_prog.n64rsp`, `ab_ids.pmi`, `ab_prog2.n64rsp`, `ab_ids2.pmi` | the two RSP queue programs (acts 1-4 and act 5) and their shared command IDs |
| `ab_*.n64rsp`, `ls_shafts.n64rsp`, `ao_rsp.n64rsp`, `gh_sphere.n64rsp`, `gh_sparks.n64rsp` | all technique passes in RSP vector assembly |
| `ab_*.py`, `ho_hand.py`, `nm_art.py`, `mt_gen.py`, `ls_assets.py`, `gh_assets.py` | procedural meshes, textures, carvings, mega-texture tile packs, SDF atlases and walk grids (Python with numpy and Pillow) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); controls, architecture, real-console timings and credits |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `RayTrace/` | |
|---|---|
| `raytrace.n64`, `rt_main.n64` | the demo: startup, title card, five-view camera tour, controller handling, UBO/LUT setup, and 9-tile RDP upscale |
| `rt_prog.n64rsp`, `rt_ids.pmi` | the dedicated RSP queue program (without `lpm_t3d`) and shared command IDs |
| `rt_rsp.n64rsp` | the full-screen 8-lane SIMD Whitted ray tracer in RSP vector assembly |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); controls, architecture, real-console timings and credits |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `ShellFur/` | |
|---|---|
| `shellfur.n64`, `sf_main.n64` | the demo: startup, title card, five-view camera tour, controller handling, shell draw scheduling, and HUD |
| `sf_prog.n64rsp`, `sf_ids.pmi` | the RSP queue program (`lpm_t3d` plus `SfExtrude`) and shared command IDs |
| `sf_rsp.n64rsp` | custom 8-vertices-per-vector RSP shell extrusion, wind/gravity bending, and lighting kernel |
| `sf_assets.py` | procedural generator for the cone-SDF `I8` textures, stone/sky textures, cosine LUT, and meshes (Python with numpy) |
| `build.ps1`, `README.md` | its own headless build (it is not built by `build.py`); controls, architecture, real-console timings and credits |
| `Lato-Regular.ttf`, `OFL.txt` | the source font and its license |

| `Showcase/` | |
|---|---|
| `01-intro/` ... `17-credits/` | one folder per scene, in the order the show plays them: the scene's program (`sc_sNN_*.n64`), the files only it uses, and its own RSP program (`sc_pNN_*.n64rsp`) |

The Showcase's scenes are published to read, not to build: the show's runtime,
which loads and plays them one after another, is not included, so they do not
build on their own.

The Warden's March build uses the committed `theme.wkmu` and assembles the
two RSP programs. The music comes from the author's game and is published here
with the demo.

## How they work

- **The CPU (VR4300)** runs the PureMetal program: MIPS III, 64-bit registers,
  compiled by Forge's VR4300 back end.
- **The RDP** draws everything: fill rectangles for the copper bars and stars,
  shaded triangles for the torus and the sky, and the text - each Lato glyph
  an 8-bit texture, loaded into TMEM and drawn by a texture rectangle, the
  color blended by the glyph's coverage.
- **The text** uses Lato glyph sheets made by Forge's font tool. LibPureMetal64
  loads them from the cartridge and sends textured rectangles to the RDP.
- **The AI** plays 16-bit stereo from buffers the program keeps full. The
  Warden's March runs at 48 kHz.
- **The RSP** (in *The Warden's March*) is shared between two microcode
  programs - the music synthesizer and the torus - each put back on the RSP
  when it is its turn, with the music's state saved in between.

## Credits

These demos are AI generated: they are tests of the PureMetal Forge compiler and of LibPureMetal64, its Nintendo 64 library, not games
and not finished products. The programs were written by **Claude**, Anthropic's AI model. **Qwen**, run locally, and **DeepSeek**
are part of the project too, behind the scenes. The people whose techniques the demos use are named with each demo above and in its own README.

## License

MIT - see [LICENSE](LICENSE). **Lato** (`Lato-Regular.ttf`) is licensed under
the SIL Open Font License 1.1 - see `OFL.txt` beside each copy. It is included
unmodified.
The Showcase and NES Emulator cartridges draw their text and logo with **Lato**
and **Orbitron**, both under the SIL Open Font License 1.1.
