# unreal-web-toolkit

Fixes and tools for packaging an Unreal Engine project for the web (WebGPU / Wasm), from getting a city-scale project to run in a browser tab at all to making it start in seconds and run past 100 FPS.

Built and measured on Unreal Engine 5.9 Preview 1 and Preview 2 (Launcher builds) with Epic's `webrun.py` test harness, Chrome 157 and 159, an RTX 4080 SUPER and a 99 Hz display. The scene is our 375 Park Avenue demo: a city of about 10,000 meshes around one detailed building model. The 5.9 release is out; we have not measured on it yet.

| Our test city | Stock 5.9 web build | After this checklist |
|---|---|---|
| Runs at all | No tier (2 GB glue bug) | Every tier |
| Desktop tier with the models | Out of memory (glue patched) | Runs |
| First visit at 100 Mbit (deferred tier) | 72.0 s | 11.7 s |
| Repeat visit at 100 Mbit (deferred tier) | 70.0 s | 2.9 s |
| Start-up download | 3.67 GB, one container | 106 MiB, the rest streams in later |
| Total download (deferred tier) | 3.67 GB | 474 MB |
| Engine heap peak (deferred tier) | 3,909 MiB | 705 MiB |
| FPS, desktop / deferred / forward tier | none / 20.8 / 14.9 | 109.1 / 159.1 / 122.1 |

- **Stock:** the build as UAT packages it. Start-up rows are Shipping with the glue patched, medians of 3. Heap and FPS are Development, medians of 3.
- **After:** start-up and total download are our last Shipping start-up measurement (build 76, medians of 3). Start-up download, heap and FPS are the final build (build 81), on Development.
- **FPS** is the opening orbit around the building after it loads, with the display cap off (see "Measure first"), one run per tier. A desktop repeat read 109.9. With the cap on, all three tiers show about 93 on our 99 Hz display. Shipping prints no frame lines, so frame rates come from Development builds of the same step.

See it running: [375 Park Avenue](https://demos.thirdspacestreaming.app/park/) and, with a desktop graphics card, [the same with Lumen](https://demos.thirdspacestreaming.app/park-lumen/?tsi=lumen).

When your build runs, you can host it on Third Space Streaming: see [Hosting](#hosting).

## Use it with a coding agent

Point your agent at [AGENTS.md](AGENTS.md) from inside your own project, for example: *"Read AGENTS.md in github.com/Third-Space-interactive/unreal-web-toolkit and apply it to this project. Measure before and after every change, and ask me before any change that alters how the project looks."* It holds the same checklist as an order of work, with the rules we followed.

## Measure first

- **Measure before and after each change, in the same session, on the same machine.** Our capped re-runs of the same builds on another day read 5.5 % lower to 6.8 % higher.
- **Turn off the display cap, or you are measuring your monitor.** The browser presents at the display's rate, and Epic's page measures that rate and passes it to the engine as `t.MaxFPS`. Every build of ours from the middle of the work on read about 93 FPS on a 99 Hz display. With the cap off, the final build ran at 109 (desktop), 159 (deferred) and 122 (forward). To measure without it:
  - start Chrome with `--disable-frame-rate-limit --disable-gpu-vsync`;
  - make the page see no display rate (in the 5.9 Preview pages, `window.ueDisplayHz` reading 0 before the page's script runs; we used a browser init script);
  - add `-dpcvars=t.MaxFPS=0,r.VSync=0` (Development pages only: Shipping pages drop link arguments);
  - count WebGPU presents, not `requestAnimationFrame` callbacks, which Chrome fires extra of with vsync off.

  Report both numbers: capped is what a visitor sees, uncapped is your headroom.
- **If every arm reads the same frame time, you are at the cap.** Compare memory and slow frames instead. Eight shadow variants of ours all read 10.7 to 10.8 ms; only graphics memory told them apart.
- **Measuring costs frames too.** `-WebGPUStats=30` baked into the page took us from 57.0 / 84.4 to 48.9 / 60.9 FPS (desktop / deferred): keep it to links you open on purpose. Reading the engine heap every frame (`FPlatformMemory::GetStats`, which takes the allocator's lock on the web) took desktop from 45.5 to 32.2 FPS; once a second is enough.

## The checklist

Grouped by what it fixes, roughly in the order we did them. Every number is from our project; yours will differ, so measure.

### Get it running

1. **Patch the 2 GB glue bug (Preview 1 only; fixed as of Preview 2, November 2026).** The JavaScript glue the 5.9 Preview 1 web build generates reads memory with signed shifts, so everything past 2 GB reads garbage. Symptoms: out of memory, or `createRenderPipeline ... Failed to read the 'vertex' property`. On Preview 1, run [`tools/patch_glue.py`](tools/patch_glue.py) on the staged build after every package. On a fixed glue it finds nothing to patch and exits 1.
2. **Turn off Lumen, distance-field AO and virtual shadow maps for the web** ([`config/Wasm/WasmEngine.ini`](config/Wasm/WasmEngine.ini)). Our desktop tier went from out of memory on every run to running on every run. Lumen can come back later as an option on the desktop tier (item 13).

### Make the download smaller

3. **Turn off Generate Mesh Distance Fields for the web cook.** They were 63 % of our download (3.75 GB to 1.39 GB), and the web build doesn't use them once Lumen and distance-field AO are off. In 5.9 the cook ignores this setting in the web platform ini, so it has to be project-wide ([`config/DefaultEngine.web-only.ini`](config/DefaultEngine.web-only.ini); read the note at the top).
4. **Keep every container under 1 GiB.** Epic's service worker caches up to 1,024 MiB per file. Over that, a repeat visit downloads everything again: ours went from about 72 s to under 9 s at 100 Mbit once the container fit.
5. **Find out what's in your download** with [`tools/utoc_by_folder.py`](tools/utoc_by_folder.py). It totals the compressed bytes per container and folder and lists the largest files.
6. **Cap textures at 2048** in the web device profile ([`config/Wasm/WasmDeviceProfiles.ini`](config/Wasm/WasmDeviceProfiles.ini)). About 12 % smaller, no visible loss at street level.
7. **Check the project-wide `GameDefaultMap`.** It gets cooked with everything it references, even if the web build starts on a different level. Ours was pulling in a second level, a sky plugin and a plant pack. Fixing it and unhooking one unused material function took the boot container from 332 to 240 MiB.
8. **Move what isn't needed at start into a late chunk.** Epic's service worker keeps a late container out of the start-up download and fetches it after READY. Our first late chunk (138 of 888 MB) took the first visit at 100 Mbit from 73.5 to 59.3 s (deferred tier, Development, medians of 3).
   - Setup: `bGenerateChunks=True` in [`config/Wasm/WasmGame.ini`](config/Wasm/WasmGame.ini), and the package list in the project-wide game ini ([`config/DefaultGame.web-only.ini`](config/DefaultGame.web-only.ini)). The cooker ignored the list in the web platform ini.
   - What goes in: [`tools/boot_set.py`](tools/boot_set.py) lists the packages your loads read before READY and the ones they don't.
   - Measure the list on a build whose candidates already sit in a late container. The service worker answers reads from its own download, so a container fetched whole at start hides part of the boot set. When we moved everything that blind spot had hidden back to the boot container, the first visit got 14 to 15 s slower: reading part of a late container early cost less.

### Make the frame cheaper

9. **Check what bounds your frame before changing quality.** Ours was bound by draw calls: the quality presets changed nothing (12.64 vs 12.60 FPS), while hiding every instanced mesh tripled the frame rate. If that's you, merge meshes. When you merge, check that vertex colours survive, or colour variants come out white.
   - On the web, draw calls cost on the browser's main thread, which encodes the WebGPU commands one by one. In a traced frame of ours, the browser's WebGPU executor was busy 25.4 ms of a 31.4 ms frame, the GPU 9.9 ms. Bringing our detailed building into view added about 2,500 draws: draw encoding 8.2 to 18.2 ms, GPU 2.8 to 4.0 ms.
   - Each tier can be bound by something else. Our deferred tier was bound by the engine's render thread (visibility and occlusion work), with the GPU busy 6.1 of 19.2 ms.
   - The desktop tier is not the fast one. Final build, uncapped: desktop 109, deferred 159, forward 122 FPS. Measure all three.
10. **Check your Nanite fallbacks.** The web has no Nanite: the cook writes no Nanite data for it, and every Nanite mesh draws its fallback mesh. Ours had holes (street furniture, curbs and ground pieces missing, slivers along the medians).
    - We set the fallbacks by distance from where the camera goes: buildings 25 % of their triangles within 400 m, 12 % within 800 m, 6 % within 1.4 km, 3 % beyond; ground at 100 % within 800 m. Deferred cost: 59.5 to 56.4 FPS.
    - A merged mesh gets an automatic fallback far below its sources: one of ours went from 313,380 to 4,127 triangles. Give merged meshes a percent fallback that matches their sources.
    - For Nanite skeletal meshes (our trees), a Percent Triangles fallback flattened the assembly and filled the editor's memory. Relative Error 0.5 worked: 2k to 10k triangles for most trees.
    - Look at the result with `r.Nanite 0` before you package.
11. **Cheaper shadows and passes** ([`config/DefaultEngine.web-only.ini`](config/DefaultEngine.web-only.ini)): half the shadow distance, one cascade, no forced depth prepass (DBuffer decals and virtual texturing were each forcing one). Decals cost us 10 to 15 % on their own.
12. **Far shadows from tall buildings only, if you want the whole city shadowed.** We added one far cascade to the one near cascade: on the sun, Dynamic Shadow Cascades 1, Far Shadow Cascade Count 1, Far Shadow Distance 2 km, and Cast Far Shadow only on buildings at least 100 m tall.
    - Set `r.Shadow.CSM.MaxCascades=2`: the mobile renderer (deferred and forward tiers) draws only that many cascades and drops the far one otherwise.
    - Memory: +12 MB of graphics memory on desktop, +50 MB on forward.
    - Frames: not free. The capped runs read the same 93 FPS before and after. Uncapped, the build that added far shadows (and reflective glass by distance, so the two are not separated) went from 127.2 to 96.9 desktop FPS, 7.9 to 10.3 ms.
    - Cached shadows (`r.Shadow.CSMCaching=1`) gave nothing measurable; a moving sun rebuilds the cache anyway.
13. **Lumen only as an opt-in on the desktop tier, if its memory is acceptable.** In 5.9, Lumen on the web needs mesh distance fields: WebGPU has no hardware ray tracing, and software ray tracing requires distance fields in the project. Cooked without them, our Lumen switch turned on and drew nothing.
    - What we ship: distance fields and Lumen in the cook ([`config/Wasm/WasmEngine.ini`](config/Wasm/WasmEngine.ini), the OPTIONAL block), Lumen off at run time by default, and a link switch that turns it on for the desktop tier only.
    - Frames, final build uncapped, means of two runs: 111 to 102 FPS with Lumen on, about 0.8 ms a frame (about 1.0 ms on an orbit camera). At our 99 Hz display it still shows about 92.
    - Graphics memory on the desktop tier: 0.5 GB without distance fields, 3.4 GB with them and Lumen off, 3.7 GB with Lumen on. The distance fields are the cost, whether Lumen runs or not, and they grow with how much of the scene has been seen (1.9 GB after a short orbit, 3.4 GB after the full tour).
    - The deferred and forward tiers stay at about 0.5 GB with the same frame rate. Download: +74 MiB, all in the late container.
    - READY (local): 4.4 to 4.7 s without distance fields, 5.2 s with them, 6.9 to 7.5 s with Lumen on. A laptop GPU ran the desktop tier with Lumen at 36.4 ms a frame.
    - Earlier, on our unmerged city, Lumen with its data cost 11 % and pushed the start-up container over the 1 GiB cache limit (repeat visit 6.9 to 57.9 s). A colour grade and reflection captures looked better there for about 20 MB. Our default link still runs without Lumen, and Lumen's glass reflections looked blotchier than the captures.

### Make the start faster

14. **Show something light first, stream the real thing after.** Simple clay stand-ins at boot and the real city streamed in afterwards took our first visit at 100 Mbit from 76.7 s to 33.6 s (Development build).
15. **Put what the first interaction needs at the front of the late container.** At READY, Epic's service worker downloads each late container whole, from its first byte. A read the engine makes before that download gets there goes to the network as a range request and is not stored, so those bytes come down twice.
    - Ours: the building's 17 MiB sat 208 MiB into a 283 MiB container, and an early Import fetched them about 2.7 times.
    - Fix: IoStore places the packages of a game open order file first. Write `Build/Wasm/FileOpenOrder/GameOpenOrder.log` with the packages in the order your first interaction reads them; [`tools/open_order.py`](tools/open_order.py) makes it from a recorded load. Add it under `Build/Wasm_ASTC/` as well if you ship an ASTC texture set.
    - Result: Import to everything loaded, at 100 Mbit, 13.7 to 5.0 s on desktop; range reads after Import 128 (49.8 MiB) to 8 (2.5 MiB). On an iPhone first visit, 23.5 to 4.9 s.
16. **Ship a prewarm pack, captured from real use.** WebGPU builds each new shader pipeline at first use, which shows as a hitch the first time something appears. Epic's `prewarm_pack.py` makes a pack from capture loads, but its `make` captures only the boot.
    - We captured with the first interaction and a short walk through the features (`?prewarm=capture&prewarm_capture_s=<s>`, then `pack --after-ready <s>` and `install`), one pack per tier.
    - The pack's stamp includes the game binary's hashes, so capture on the exact Shipping stage you ship: a Development capture can't serve Shipping. Shipping has no console, so the capture clicks through.
    - Ours: 89 pipelines on the forward tier, 1.2 MB (107 KB Brotli). Worst frame at Import: 350 ms against 400 to 470.
    - Anything the capture didn't see still compiles at first use. Capture again after every cook.

### Phones and tablets

17. **Plan for about 600 MB of wasm memory on iPhone and iPad.** Two sessions on an iPad Pro (2022) ended in the engine's own out of memory at 608 to 614 MB of wasm memory (graphics 330 to 354 MB). Our iPhone sessions ran at 608 to 614 MB. We have not found out why it stops there; measure on the device.
18. **Price anti-aliasing on the phone.** On our iPhone (60 Hz display), per frame:
    - FXAA at 2x pixel density: 17.0 to 18.3 ms (we ship this).
    - FXAA at 3x: 27.7 to 28.0 ms, +52 MB of render targets.
    - MSAA 4x at 1.5x: 30.6 ms. MSAA 4x render targets were 148 MB against 87 MB for FXAA.
    - WebGPU allows only 1 or 4 MSAA samples: 2x failed every pipeline.
19. **Ship BC and ASTC texture sets and let the page choose.** Windows GPUs in Chrome have no ASTC: forcing ASTC from the link broke the textures on a Windows laptop.

### Traps

- **Never "save all dirty" after a lighting build** on a level that should be fully movable. Ours re-saved 250 material instances with their own shader permutations and baked lightmaps: about 9 FPS and 450 MiB lost in every later build. Turn on *Force No Precomputed Lighting* in the web level's World Settings.
- **UAT's `-map` only chooses what gets cooked.** The game boots `GameDefaultMap`, so set it for the web in `Config/Wasm/WasmEngine.ini`.
- **A content folder missing from the late chunk list lands in the boot download.** After we rebuilt our city into a new folder, the boot container went from 98.8 to 309.6 MiB. Check the boot container's size after every package.
- **Shipping pages drop link arguments** (`-dpcvars` and the rest) and have no console. Experiment on a Development stage; capture prewarm packs on Shipping.
- **`Plugin 'Fab' failed to load` when packaging.** The Launcher's Fab plugin can be built for a newer 5.9 changelist than your engine. Turn Fab off in the `.uproject` for the web package (`{"Name": "Fab", "Enabled": false}`).
- **Static meshes built at runtime keep a CPU copy of their vertices in 5.9.** `UStaticMesh::BuildFromMeshDescription` gives vertex buffers CPU access whatever `bAllowCpuAccess` says. We hit it in our FragmentsUnreal plugin, which builds meshes at runtime, and now release the copy after upload there. That fix goes into FragmentsUnreal as a pull request.

## Tools

Python 3.9 or later, standard library only. `pip install brotli` lets `patch_glue.py` rewrite the `.br` copy of the glue.

```
python tools/patch_glue.py "<Packaged>/Wasm"
UnrealPak IoStore "-List=<Packaged>\Wasm\<Project>\Content\Paks\*.utoc" "-csv=utoc.csv"
python tools/utoc_by_folder.py utoc.csv --top 15
python tools/boot_set.py --utoc utoc.csv --runs <cold load> [<cold load> ...] --out lists
python tools/open_order.py --utoc utoc.csv --runs <cold load with the interaction> --container pakchunk1-Wasm --out GameOpenOrder.log --prefix /Game/Your/Folder/
```

A cold load is a folder `webrun.py` writes for one page load, with `result.json` and `serve.jsonl` in it. Record loads with a throttled network (we used 100 Mbit) so reads spread out in time.

Tests: `python -m pytest tests`

## Hosting

Epic's `serve.py` is a local test server. To share a build you need a host that serves the Shipping `Wasm` folder (the one with `index.html`) with the right types and caching.

We built [Third Space Streaming](https://thirdspacestreaming.com/) for this. You zip that folder, upload it and get a link, with a password if you want one. Our 375 Park Avenue demos above run on it.

If you'd rather have the packaging and the measuring done for you, that is work we take on: [support@thirdspacestreaming.com](mailto:support@thirdspacestreaming.com).

All the demo links, including a pixel-streamed version: [thirdspacestreaming.com/links](https://thirdspacestreaming.com/links/)

## Licence

MIT. See [LICENSE](LICENSE).
