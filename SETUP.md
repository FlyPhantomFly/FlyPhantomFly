# SETUP: deploying & maintaining the profile

A GitHub profile README only renders from a **special repository**:

> The repo must be **public** and **named exactly your username**, with a
> `README.md` at its root. This build targets `FlyPhantomFly` as the primary
> identity (→ repo `FlyPhantomFly/FlyPhantomFly`).

---

## 1. What's in this folder

| Path | What it is |
|---|---|
| `README.md` | The profile: dashboard, links, badge, activity, snake |
| `profile/profile.svg` | The rendered dashboard (don't hand-edit; regenerate it) |
| `profile/activity.svg` | The contribution line graph (also generated) |
| `profile/phantom.txt` | The half-block ASCII art, 135 × 67 characters |
| `scripts/render_profile.py` | Queries GitHub, renders both SVGs |
| `.github/workflows/stats-cards.yml` | Nightly render + commit (`profile render`) |
| `.github/workflows/snake.yml` | Builds the purple snake into the `output` branch |
| `preview.html` | Local browser preview of the committed SVGs |
| `SETUP.md` | This file |

The old `profile/stats.svg`, `profile/top-langs*.svg` and the 3D wall are
still in the repo / workflows, but the README no longer embeds them. The
page is the dashboard, two strips, and the links.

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

The snake is separate: `snake.yml` runs on the same cadence, rebuilds
`github-contribution-grid-snake-dark.svg` into the `output` branch, and
the README embeds it from `raw.githubusercontent.com`.

---

## 5. Change the art

`profile/phantom.txt` is the source. It is a 135 × 67 half-block trace:
`█` fills a cell, `▀` / `▄` fill half, `░` is the dim body texture, and
spaces are empty. The renderer draws the `░` layer dark and the block
edges bright, then puts the eye glow on top.

The trace is built from the avatar, not from the old edge-only pass:

1. Download the profile photo as `avatar.png`
2. Mask the robot with the green/blue channels, not luminance:
   `G < 85 and B < 120`. The robot is near-black; the mountains are cyan,
   so this keeps the wings and drops the background
3. Keep the largest connected component, crop its bbox with a 3 px pad
4. Resize the mask to 135 × 134 pixels → 135 × 67 half-block cells
5. Boundary = mask minus its erosion, dilated one pixel; internal folds
   come from `FIND_EDGES` at a low threshold, restricted to the mask
6. Encode each 2-pixel cell as `█` / `▀` / `▄`; fill the interior with
   `░`; drop any disconnected island smaller than the body

The eye positions in `render_profile.py` (`(51.7, 15.8)` and
`(74.2, 14.7)`) are in that 135 × 67 grid. If you re-trace, re-check them
or the glow will float off the face.

---

## 6. Change the copy / palette

Everything is in `scripts/render_profile.py`:

- **Palette:** `#081831` night, `#1D5180` steel, `#2F789F` signal,
  `#A855F7` purple eyes. The `bg`, `art`, `bar`, `eye` and `aline`
  gradients are in the SVG `<defs>`.
- **Identity:** the `FlyPhantomFly` name, the tagline and the
  `KERNELSU / NEOZYGISK / VECTOR / SELINUX ENFORCING` line are the three
  `txt(cx, …)` calls after the scrim.
- **Currently:** the `cols` list holds the four cards. Each tuple is
  `(x, name, line 1, line 2, tag)`.
- **Numbers:** `TOOLS = 97` is the only hardcoded number. Contributions,
  active days, longest streak, public repos and languages come from the
  GraphQL query on every run.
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
- **Camo cache:** GitHub proxies images. If the old SVG sticks around,
  hard-refresh; the file on `main` is already correct.
- **Cron drift:** scheduled runs can be late under load. Manual
  **Run workflow** is always available.
- **Revert:** `v1-ascii-dashboard` is the first dashboard (pink eyes,
  edge-only trace). Check it out with `git checkout v1-ascii-dashboard`,
  or revert the current commit to roll the files back.
- **Snake colors:** the dots and snake color live in the `outputs:`
  query in `snake.yml`. `%23` is the URL-encoded `#`; the action decodes
  it. Change both the workflow and the README if you point at a
  different file.
- **Visitor badge:** the komarev counter is external and counts page
  hits, not unique people. GitHub's camo proxy fetches it, so it moves
  whenever the profile is loaded.
- **Stats cards:** the workflow still renders the old cards after the
  profile. They are not embedded, but they cost ~30 seconds and give
  the PhantomThreads shadow a card. Delete those steps if you want a
  shorter run.

---

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| README doesn't appear on my profile | Repo must be public, named exactly `FlyPhantomFly`, README at root of the default branch |
| The image is blank / broken | Check `profile/profile.svg` and `profile/activity.svg` exist on `main`; open them directly in a browser; validate the XML |
| Numbers are stale | Run **profile render** manually; check the run log for the printed totals |
| Workflow fails to push | Settings → Actions → General → Workflow permissions → **Read and write** |
| Glow is off the eyes | Re-check the two `(gx, gy)` eye coordinates in `render_profile.py` against the art grid |
| Art is a shapeless blob | The mask picked up a mountain. Re-check the `G < 85 and B < 120` cut and keep only the largest component |
| Snake is still the old blue | The snake workflow has not run since the color change; run **contribution snake** manually and hard-refresh |
| Text is misaligned | The SVG assumes a monospace font. Keep the `DejaVu Sans Mono, ui-monospace, …` family list |
