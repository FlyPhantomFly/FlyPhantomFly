# SETUP: deploying & maintaining the profile

A GitHub profile README only renders from a **special repository**:

> The repo must be **public** and **named exactly your username**, with a
> `README.md` at its root. This build targets `FlyPhantomFly` as the primary
> identity (→ repo `FlyPhantomFly/FlyPhantomFly`).

---

## 1. What's in this folder

| Path | What it is |
|---|---|
| `README.md` | The profile: one committed SVG + the repo links |
| `profile/profile.svg` | The rendered page (don't hand-edit; regenerate it) |
| `profile/phantom.txt` | The half-block ASCII art, 135 × 67 characters |
| `scripts/render_profile.py` | Queries GitHub, renders `profile/profile.svg` |
| `.github/workflows/stats-cards.yml` | Nightly render + commit (`profile render`) |
| `preview.html` | Local browser preview of the committed SVG |
| `SETUP.md` | This file |

The old `profile/stats.svg`, `profile/top-langs*.svg`, the snake and the
3D wall are still in the repo / workflows, but the README no longer
embeds them. The page is the one SVG now.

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

The committed `profile/profile.svg` is already in the repo, so the profile
works on the first push. To refresh it by hand:

```bash
GH_TOKEN=$(gh auth token) python3 scripts/render_profile.py
```

That prints the live numbers and rewrites `profile/profile.svg`. Open
`preview.html` to watch the hover, blink, matrix sweep and cursor animations.

The workflow does the same thing every night at 19:00 UTC:

1. Repo → **Actions** → **profile render** → **Run workflow**
2. It renders the SVG, commits `profile/` and pushes
3. GitHub's camo cache may serve the old image for a few minutes;
   hard-refresh or append a query string if you need to see it now

The first run also needs **Settings → Actions → General → Workflow
permissions → Read and write permissions** so the bot can push.

---

## 5. Change the art

`profile/phantom.txt` is the source. It is a 135 × 67 half-block trace of
the avatar: `█` is a full cell, `▀` / `▄` are half cells, spaces are empty.
The renderer puts it at 7px monospace, centered at x≈156, y=44.

To re-trace the avatar from scratch:

1. Download the profile photo as `avatar.png`
2. Grayscale + autocontrast, `FIND_EDGES`, autocontrast again
3. Crop `(20, 30, 440, 445)`, resize to 140 × 140
4. Threshold the edges, drop connected components smaller than 4 pixels
5. Encode each 2-row cell as `█` / `▀` / `▄` / space
6. Crop to columns 2–136, rows 2–68 → 135 × 67

The eye positions in `render_profile.py` (`(56, 18)` and `(78, 17)`) are
in that cropped grid. If you re-trace, re-check them or the glow will
float off the face.

---

## 6. Change the copy / palette

Everything is in `scripts/render_profile.py`:

- **Palette:** `#081831` night, `#1D5180` steel, `#2F789F` signal,
  `#FF8CE0` eyes. The `bg`, `art`, `bar` and `eye` gradients are at the
  top of the SVG `<defs>`.
- **Identity:** the `FlyPhantomFly` name, the tagline and the
  `KERNELSU / NEOZYGISK / VECTOR / SELINUX ENFORCING` line are the three
  `txt(cx, …)` calls after the scrim.
- **Currently:** the `cols` list holds the four cards. Each tuple is
  `(x, name, line 1, line 2, tag)`.
- **Numbers:** `TOOLS = 97` is the only hardcoded number. Contributions,
  active days, longest streak, public repos and languages come from the
  GraphQL query on every run.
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
  (`urllib`, `json`, `html`). No pip install on the runner.
- **Camo cache:** GitHub proxies images. If the old SVG sticks around,
  hard-refresh; the file on `main` is already correct.
- **Cron drift:** scheduled runs can be late under load. Manual
  **Run workflow** is always available.
- **Stats cards:** the workflow still renders the old cards after the
  profile. They are not embedded, but they cost ~30 seconds and give
  the PhantomThreads shadow a card. Delete those steps if you want a
  shorter run.

---

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| README doesn't appear on my profile | Repo must be public, named exactly `FlyPhantomFly`, README at root of the default branch |
| The image is blank / broken | Check `profile/profile.svg` exists on `main`; open it directly in a browser; validate the XML |
| Numbers are stale | Run **profile render** manually; check the run log for the printed totals |
| Workflow fails to push | Settings → Actions → General → Workflow permissions → **Read and write** |
| Glow is off the eyes | Re-check the two `(gx, gy)` eye coordinates in `render_profile.py` against the art grid |
| Text is misaligned | The SVG assumes a monospace font. Keep the `DejaVu Sans Mono, ui-monospace, …` family list |
