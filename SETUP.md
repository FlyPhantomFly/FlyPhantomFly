# SETUP: deploying & maintaining the profile

A GitHub profile README only renders from a **special repository**:

> The repo must be **public** and **named exactly your username**, with a
> `README.md` at its root. This build targets `FlyPhantomFly` as the primary
> identity (→ repo `FlyPhantomFly/FlyPhantomFly`).

---

## 1. What's in this folder

| Path | What it is |
|---|---|
| `README.md` | The profile: dashboard, grouped repo links, badge, activity, snake |
| `profile/profile.svg` | The rendered dashboard (don't hand-edit; regenerate it) |
| `profile/activity.svg` | The contribution line graph (also generated) |
| `profile/phantom.txt` | The half-block ASCII art, 133 × 67 characters |
| `scripts/render_profile.py` | Queries GitHub, renders both SVGs |
| `scripts/trace_art.py` | Rebuilds `phantom.txt` from the avatar (rembg + SAM) |
| `.github/workflows/stats-cards.yml` | Nightly render + commit (`profile render`) |
| `.github/workflows/snake.yml` | Builds the purple snake into the `output` branch |
| `preview.html` | Local browser preview of the committed SVGs |
| `SETUP.md` | This file |

The page is the dashboard, the grouped repo links, the visitor badge and
the activity graph and the snake. The old stats / top-langs cards and
the 3D contribution wall were removed.

---

## 2. Create the special repo (web, ~30 seconds)

1. Go to **github.com/new** while signed in as **FlyPhantomFly**
2. Repository name: **`FlyPhantomFly`**, GitHub will show a
   "FlyPhantomFly/FlyPhantomFly is a special repository" hint
3. Visibility: **Public**
4. **Do not** initialize with a README/license/.gitignore (we have files)
5. Create it

---

## 3. Push this folder

The local repo is already git-initialized on branch `main`.

```bash
cd ~/github/github-profile-readme
git remote add origin https://github.com/FlyPhantomFly/FlyPhantomFly.git
git push -u origin main
```

---

## 4. Render the page

The committed SVGs are already in the repo, so the profile works on the
first push. To refresh them by hand:

```bash
GH_TOKEN=$(gh auth token) python3 scripts/render_profile.py
```

That prints the live numbers and rewrites `profile/profile.svg` and
`profile/activity.svg`. Open `preview.html` to watch the hover, blink,
matrix sweep, line draw and cursor animations.

The workflow does the same thing every night at 19:00 UTC:

1. Repo → **Actions** → **profile render** → **Run workflow**
2. It renders the SVGs, commits `profile/` and pushes
3. GitHub's camo cache may serve the old image for a few minutes;
   hard-refresh or append a query string if you need to see it now

The first run also needs **Settings → Actions → General → Workflow
permissions → Read and write permissions** so the bot can push.

---

## 5. Change the art

`profile/phantom.txt` is the source: a 133 × 67 half-block grid. `█` fills
a cell, `▀` / `▄` fill half, `▓` is the head, `░` is the rest of the body,
spaces are empty. The renderer draws the `▓` / `░` layer dark and the
block edges bright, then puts the eye glow on top.

The committed art is hand-edited after tracing (round eyes, one collar
band, the right arm). Rerunning `trace_art.py` overwrites those edits.

`scripts/trace_art.py` rebuilds it from the avatar with two models:

1. **rembg (`u2net`)** mattes the subject, so the mountains are gone
2. **SAM (`vit_b`)** segments head, wings and body; the seams between
   those parts that fall inside the subject become bright lines, which is
   what separates the head from the cape
3. the avatar's pink eye pixels are punched out, and their centres are
   printed in character coordinates
4. `--folds` adds the avatar's own edge map inside the body. It is off by
   default; the committed art has no folds

```bash
pip install rembg onnxruntime segment-anything
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
SAM_CKPT=~/sam_vit_b_01ec64.pth \
  python3 scripts/trace_art.py avatar.png profile/phantom.txt
```

The SAM prompts (points plus the head box) are the `PARTS` dict at the top
of the script, tuned to this 460 × 460 avatar. A different photo needs new
prompts, and the script prints the eye coordinates to paste into
`render_profile.py` (`(50.8, 16.3)` and `(72.9, 15.2)` today). If the
glow floats off the face, those two numbers are what to fix.

---

## 6. Change the copy / palette

Everything is in `scripts/render_profile.py`:

- **Palette:** `#081831` night, `#1D5180` steel, `#2F789F` signal,
  `#A855F7` purple eyes. The `bg`, `art`, `bar`, `eye`, `aline`, `bolt`
  and `flash` gradients are in the SVG `<defs>`.
- **Lightning:** `CYCLE` is 28s with seven strikes at `STRIKE_TIMES`
  (2, 6, 10, 14, 18, 22, 26), so one lands every 4s. `strike_bolts` holds
  the seven paths (center, far left, mid right, left, far right, mid left,
  right); the lone `strike-far` bolt runs on its own 9.7s clock.
  `BOLT_PULSE`, `FLASH_PULSE` and `WORD_PULSE` shape each hit.
  `word_placements` holds five non-vertical `(x, y, angle, size,
  spacing)` spots for the `PhantomThreads` mark, cycled across the seven
  strikes. All strike groups carry `class="strike"`, which the `<style>`
  block hides under `prefers-reduced-motion`.
- **Identity:** the `FlyPhantomFly` name, the tagline and the
  `KERNELSU / NEOZYGISK / VECTOR / SELINUX ENFORCING` line are the three
  `txt(cx, …)` calls after the scrim.
- **Currently:** the `cols` list holds the four cards. Each tuple is
  `(x, name, line 1, line 2, tag)`.
- **Numbers:** nothing is hardcoded. The MCP tool count is read from the
  `android-re-mcp` description ("… 152 tools …"; `TOOLS_FALLBACK` if that
  phrase disappears). Source repos counts public non-fork repos only.
  Contributions, active days, longest streak and languages come from the
  same GraphQL query on every run.
- **Activity graph:** `render_activity()` uses the same daily counts as
  the matrix. The `top` rounding, the plot box and the footer copy are
  all local to that function.
- **Footer:** the rebuild-script line, `$ exit`, the two mottos.

The language bars use the top six languages by bytes across public,
non-fork repos, scaled to the largest one. The matrix is the last 12
months from the contribution calendar, 53 or 54 weeks depending on the
date.

---

## 7. Maintenance notes

- **Token:** the workflow uses `secrets.GITHUB_TOKEN`; locally use
  `GH_TOKEN=$(gh auth token)`. The query only reads public data.
- **No dependencies:** the renderer is Python 3 stdlib only
  (`urllib`, `json`, `html`, `math`). No pip install on the runner.
  `trace_art.py` is the exception: it needs rembg, onnxruntime,
  segment-anything and CPU torch, plus the 375 MB `vit_b` checkpoint. It
  is never run by the workflow.
- **Camo cache:** GitHub proxies images. If the old SVG sticks around,
  hard-refresh; the file on `main` is already correct.
- **Cron drift:** scheduled runs can be late under load. Manual
  **Run workflow** is always available.
- **Revert:** `v1-ascii-dashboard` is the first dashboard (pink eyes,
  edge-only trace). Check it out with `git checkout v1-ascii-dashboard`,
  or revert the current commit to roll the files back.
  `v3-before-art-cleanup` is the last art before the hand edits; restore
  just that with `git checkout v3-before-art-cleanup -- profile/phantom.txt`,
  then commit and push.
- **Snake colors:** the dots and snake color live in the `outputs:`
  query in `snake.yml`. `%23` is the URL-encoded `#`; the action decodes
  it. Change both the workflow and the README if you point at a
  different file.
- **Repo links:** the grouped strip (mcp / jadx-emu / tools) is plain
  HTML in `README.md` and mirrored in `preview.html`; add a repo to both.
- **Telegram buttons:** the two centered badges under the grouped strip
  (Reverse Engineering Discussion and @Fly_Phantom_Fly) are plain HTML in
  `README.md` and mirrored in `preview.html`; edit the href and badge URL
  in both.
- **Visitor badge:** the komarev counter is external and counts page
  hits, not unique people. GitHub's camo proxy fetches it, so it moves
  whenever the profile is loaded.

---

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| README doesn't appear on my profile | Repo must be public, named exactly `FlyPhantomFly`, README at root of the default branch |
| The image is blank / broken | Check `profile/profile.svg` and `profile/activity.svg` exist on `main`; open them directly in a browser; validate the XML |
| Numbers are stale | Run **profile render** manually; check the run log for the printed totals |
| Workflow fails to push | Settings → Actions → General → Workflow permissions → **Read and write** |
| Glow is off the eyes | Re-check the two `(gx, gy)` eye coordinates in `render_profile.py` against the art grid |
| Lightning fires too often / too bright | `CYCLE` is the loop (28s) and `STRIKE_TIMES` is the hit list; the peak of the white flash is the `1` in `FLASH_PULSE` |
| PhantomThreads crowds the title or an edge | Edit the matching `(x, y, angle, size, spacing)` row in `word_placements`; keep the text centre at least half its width from the frame edge |
| Art is a shapeless blob | The SAM prompts no longer match the photo. Re-tune the `PARTS` points/box in `trace_art.py`, or check that rembg got the whole subject |
| Snake is stale or missing | Run **contribution snake** manually and hard-refresh; it lives on the `output` branch |
| Text is misaligned | The SVG assumes a monospace font. Keep the `DejaVu Sans Mono, ui-monospace, …` family list |
