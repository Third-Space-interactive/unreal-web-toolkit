# unreal-web-toolkit

Fixes and tools for packaging an Unreal Engine project for the web (WebGPU / Wasm), from getting a city-scale project to run in a browser tab at all to making it start in seconds.

Built and measured on Unreal Engine 5.9 (Launcher build) with Epic's `webrun.py` test harness, a city of about 10,000 meshes plus a detailed building model, Chrome 157 and an RTX 4080 SUPER.

| Our test city, Shipping, medians of 3 | Stock 5.9 web build | After this checklist |
|---|---|---|
| Runs at all | No tier (2 GB glue bug) | Every tier |
| Desktop tier with the models | Out of memory (glue patched) | Runs |
| First visit at 100 Mbit (deferred tier) | 72.0 s | 12.1 s |
| Repeat visit at 100 Mbit (deferred tier) | 70.0 s | 2.7 s |
| Start-up download | 3.67 GB, one container | 93 MiB, the rest streams in later |

<!-- TODO: FPS row after the Nanite fallback re-measure. -->

## The checklist

In the order we did them. Every number is from our project; yours will differ, so measure.

### Get it running

1. **Patch the 2 GB glue bug.** The JavaScript glue the 5.9 web build generates reads memory with signed shifts, so everything past 2 GB reads garbage. Symptoms: out of memory, or `createRenderPipeline ... Failed to read the 'vertex' property`. Run [`tools/patch_glue.py`](tools/patch_glue.py) on the staged build after every package.
2. **Turn off Lumen, distance-field AO and virtual shadow maps for the web** ([`config/Wasm/WasmEngine.ini`](config/Wasm/WasmEngine.ini)). Our desktop tier went from out of memory on every run to running on every run.

### Make the download smaller

3. **Turn off Generate Mesh Distance Fields for the web cook.** They were 63 % of our download (3.75 GB to 1.39 GB), and the web build doesn't use them once Lumen and distance-field AO are off. In 5.9 the cook ignores this setting in the web platform ini, so it has to be project-wide ([`config/DefaultEngine.web-only.ini`](config/DefaultEngine.web-only.ini); read the note at the top).
4. **Keep every container under 1 GiB.** Epic's service worker caches up to 1,024 MiB per file. Over that, a repeat visit downloads everything again: ours went from about 72 s to under 9 s at 100 Mbit once the container fit.
5. **Find out what's in your download** with [`tools/utoc_by_folder.py`](tools/utoc_by_folder.py). It totals the compressed bytes per container and folder and lists the largest files.
6. **Cap textures at 2048** in the web device profile ([`config/Wasm/WasmDeviceProfiles.ini`](config/Wasm/WasmDeviceProfiles.ini)). About 12 % smaller, no visible loss at street level.
7. **Check the project-wide `GameDefaultMap`.** It gets cooked with everything it references, even if the web build starts on a different level. Ours was pulling in a second level, a sky plugin and a plant pack. Fixing it and unhooking one unused material function took the boot container from 332 to 240 MiB.

### Make the frame cheaper

8. **Check what bounds your frame before changing quality.** Ours was bound by draw calls: the quality presets changed nothing (12.64 vs 12.60 FPS), while hiding every instanced mesh tripled the frame rate. If that's you, merge meshes. When you merge, check that vertex colours survive, or colour variants come out white.
9. **Cheaper shadows and passes** ([`config/DefaultEngine.web-only.ini`](config/DefaultEngine.web-only.ini)): half the shadow distance, one cascade, no forced depth prepass (DBuffer decals and virtual texturing were each forcing one). Decals cost us 10 to 15 % on their own.
10. **Skip Lumen on the web.** We tested software Lumen on the desktop tier: 11 % slower, and its data pushed the start-up container over the 1 GiB cache limit (repeat visit 6.9 s to 57.9 s). A colour grade and reflection captures looked better for about 20 MB.

### Make the start faster

11. **Show something light first, stream the real thing after.** Simple clay stand-ins at boot and the real city streamed in afterwards took our first visit at 100 Mbit from 76.7 s to 33.6 s (Development build).

### Two traps

- **Never "save all dirty" after a lighting build** on a level that should be fully movable. Ours re-saved 250 material instances with their own shader permutations and baked lightmaps: about 9 FPS and 450 MiB lost in every later build. Turn on *Force No Precomputed Lighting* in the web level's World Settings.
- **UAT's `-map` only chooses what gets cooked.** The game boots `GameDefaultMap`, so set it for the web in `Config/Wasm/WasmEngine.ini`.

## Tools

Python 3.9 or later, standard library only. `pip install brotli` lets `patch_glue.py` rewrite the `.br` copy of the glue.

```
python tools/patch_glue.py "<Packaged>/Wasm"
UnrealPak IoStore "-List=<Packaged>\Wasm\<Project>\Content\Paks\*.utoc" "-csv=utoc.csv"
python tools/utoc_by_folder.py utoc.csv --top 15
```

Tests: `python -m pytest tests`

## Licence

MIT. See [LICENSE](LICENSE).
