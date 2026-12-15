# Applying this toolkit to an Unreal project (for coding agents)

You are helping someone package their Unreal Engine 5.9 project for the web (WebGPU / Wasm) and make it smaller, faster to start and faster to draw. The checklist in [README.md](README.md) is what worked on our project, with our numbers. Their project is different: measure every step on theirs, and keep what their numbers support.

## Before you change anything

Ask the user, and write the answers down:

1. Engine version and changelist, and whether Epic's web platform files are installed (`Engine/Platforms/Wasm` with its web tools: `webrun.py`, `serve.py`, `prewarm_pack.py`).
2. Does the same project also ship to desktop or consoles? Several settings only work project-wide (README items 3, 7, 8). If it ships elsewhere, work in a web-only copy of the project, or set them for the web cook only and restore them after.
3. Which tiers matter (desktop, deferred, forward), and which devices they will test on (phones, laptops).
4. What may change how it looks: Lumen, shadows, decals, texture sizes, simplified or merged meshes, trees. These are their calls, not yours.
5. Free disk space. You will keep one packaged stage per step; we kept 30 GB free for packaging.

## Rules

- Back up every file before you edit it, and keep a list of every edit with its backup.
- One change per package. Measure the baseline and every change in the same session on the same machine; numbers drift between days.
- Look at a screenshot of every measured run before you trust its numbers.
- Report frame rates capped and uncapped (README, "Measure first"). Shipping pages drop link arguments and print no frame lines, so measure frames on Development and start-up on Shipping.
- Do not edit Epic's page, loader or service worker files in the stage; every fix in the README works without that.
- Do not delete content. Move or disable it, and ask first.
- Keep a log: what changed, the build folder, the numbers, the screenshot. Every number you report comes from a run in that log.

## Order of work

1. **Baseline.** Package Development and Shipping as they are. With `webrun.py` (see `webrun.py --help`), per tier:
   - READY cold and warm, locally;
   - first visit and repeat visit at 100 Mbit;
   - bytes before READY and the engine heap peak;
   - frames per second capped and uncapped, over a fixed camera path after the scene has loaded.

   If no tier runs on a Preview 1 build, start with README item 1.
2. **Make it run on every tier:** items 1 and 2.
3. **Make the download smaller:** list it first (item 5), then items 3, 4, 6, 7 and 8. Check the boot container's size after every package.
4. **Make the frame cheaper:** first switch things off one at a time (shadows, decals, groups of meshes, the user's own features) to find what the frame pays for, and which thread bounds it per tier (item 9). Then items 10, 11 and 12. Item 13 (Lumen) only if the user asks for it.
5. **Make the start faster:** items 15 and 16 on the Shipping stage you will ship. Item 14 is content work; propose it, don't do it unasked.
6. **Phones:** items 17 to 19 need the user's own devices on a hosted build. Give them links to test and what to look for.
7. **Report:**
   - a before and after table like the README's (build, camera path, machine, display rate, tier, capped and uncapped FPS, start-up at 100 Mbit, download, memory);
   - the list of edits with their backups;
   - the trade-offs the user decided;
   - what was not tested;
   - where the build can be hosted (README, "Hosting").

## Tools in this repo

Python 3.9 or later, standard library only, no install step: `tools/patch_glue.py`, `tools/utoc_by_folder.py`, `tools/boot_set.py`, `tools/open_order.py`. Each prints its usage with `--help` (or with no arguments, for `patch_glue.py`). Config snippets are in `config/`, each with a note on where it goes and what it did for us.
