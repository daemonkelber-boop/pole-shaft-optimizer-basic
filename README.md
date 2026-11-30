# Pole Shaft Optimizer — Basic (starter version)

A simplified Streamlit front end over the pole-shaft-optimizer engine:
minimum-weight design and ASCE 48-19 strength verification of 12-sided
tapered polygonal steel transmission poles, from a PLS-POLE XML export.

This is the starter version. It keeps the full engine and shows the core
story — *this pole, checked like PLS-POLE does, and a lighter one that
still passes* — with a small set of controls a new user can follow.

---

## Why a new repo instead of editing the existing one?

The working code lives in `pole-shaft-optimizer-11-23` (and before it,
`pole-shaft-optimizer-9-21` and the private `pole-shaft-optimizer-llm`).
That app is the full, expert version: 8 tabs and 30+ optimizer settings
— bend-radius and shear choices, lap-stiffness modes, thickness-dependent
tube-length rules, fixed bottom tube, custom shaft layouts, bracket/vang
clearance tables, base-plate sizing, tolerance and fabrication-penalty
rules, a 3D viewer, and a raw XML browser.

That is exactly what makes it hard to show to someone new. A first-time
user cannot tell which settings matter, which are expert-only, and what
the app is actually for. Editing it down in place would also risk the
validated engine and the work still going on there: the strength,
deflection and optimizer code in 11-23 is verified against real PLS-POLE
exports (per-tube weights to ~0.15%, tip deflection to <2%, ASCE 48-19
usage matching PLS-POLE), and it should not be disturbed by a UI
experiment.

So this repo is a clean fork for evaluation, not a replacement:

- **The engine is unchanged.** `geometry.py`, `loads.py`, `strength.py`,
  `deflection.py`, `mechanics_engine.py`, `weight.py`, `optimizer.py`,
  `baseplate.py`, `pole_layout.py` and `pls_pole_xml_parser.py` are copied
  verbatim from `pole-shaft-optimizer-11-23` (main `1b86c6b`, 2026-11-24).
  Only `app.py` and `pole_view_3d.py` are new, plus the vendored
  three.js viewer in `pole_viewer/` (copied verbatim from 11-23).
  The same XML
  therefore gives the same baseline weight, usage and optimized design
  here as in the full app — the basic version is a simpler window onto
  the same calculation, not a different calculation.
- **The full app stays the source of truth.** Bug fixes and engine
  improvements continue in 11-23 (and `-llm`) and are copied here when
  they are ready. Nothing here is pushed back into 11-23 automatically.
- **It is safe to throw away.** If the starter direction is wrong, delete
  this repo and the full app is untouched. If it is right, features are
  added back one at a time, in the order below, instead of all at once.
- **It is public for now** (your decision, Nov 30 — it was created
  private, like the 9-21 repo, then made public). No sample or customer
  XML is kept in it, and the starter has no password gate, so anyone
  with the Streamlit Cloud link can open the app. It can be made
  private again at any time.

## What it does

Upload a PLS-POLE XML export and the app will:

1. **Overview** — baseline shaft weight, max strength and deflection usage,
   governing load case, engine vs PLS-POLE usage by load case. The governing
   case is whichever usage is higher overall (strength or deflection), and
   the PLS-POLE weight shown is shaft-only — its total includes the base
   plate, which is subtracted for the comparison.
2. **Geometry & Weight** — tube layout, weight per tube, diameter and w/t
   vs height
3. **Strength & Deflection** — ASCE 48-19 usage vs height and the P-delta
   deflected shape for the governing load case
4. **Optimizer** — lightest shaft that passes all load cases, top 6 designs
   (recommended + 5 alternates), weight-vs-usage chart, tube table CSV for
   re-verification in PLS-POLE. The saving shown is the shaft saving, with
   the net saving after the (usually heavier) base plate and bolts next to
   it. A warning names the slip-joint positions to check, because this
   version does not check bracket/vang clearance to slip joints.
5. **Pole View** — interactive 3D model (three.js, see below) and a
   tip-to-base location table (arm lengths included). After an optimizer
   run it shows the recommended design, not the baseline XML pole.

## Optimizer controls (basic version)

Only these are exposed. Everything else uses the defaults noted:

| Control | Default |
|---|---|
| Tip diameter range (in) | 10 to XML tip + 7, 0.5 in steps |
| Base diameter range (in) | XML base − 15 to XML base + 10, 0.5 in steps |
| Thickness range (in) | 0.1875 to 1.0 (standard gauges, 1/16 in steps) |
| Taper range (in/ft) | 0.15 to 0.50 |
| Max w/t | 38 |
| Max segments | 6 |
| Preferred / normal max tube length (ft) | 53 / 57 (long-tube max 60) |
| Strength usage target (%) | 100 |
| Search time limit (min) | 5 (quick run) |

Fixed: deflection target 100% of the XML limit, Fy 65 ksi, slip joints,
lap 1.65× female ID, extra segment or a 57–60 ft tube only if it saves
≥ 2%, bend radius 4.5t, resultant shear, midpoint lap stiffness.
Height, embedment and loads are fixed inputs from the XML — the optimizer
never changes them. Base plate is a feasibility note only in this version
(no sizing tab).

The 5-minute default is a quick preliminary run: about 5–6 minutes wall
time including the final verification on all load cases (verification is
never cut short, so the total can run a few minutes past the limit). The
result is the best fully-verified design found so far, and the app says
plainly that the search stopped at the limit and a lighter design may
exist. Raise the limit for a fuller search. Results appear only when the
whole run finishes — keep the tab open until then.

To fit in 5 minutes, the coarse search runs on a 2.0 in diameter grid
instead of the full app's 1.0 in — building the candidate list is the
slow part of a wide search (~250 s on a 160 ft pole at 1.0 in, and it is
not cut short by the time limit), so at 1.0 in a 5-minute run would spend
its whole budget before searching a single new design. The refine stage
still walks ±0.5 in around the best coarse designs. The progress bar now
moves while the candidate list is built.

## Pole View — interactive 3D model (three.js)

The old 2D drawing was a static matplotlib image: you could look at it,
but not zoom, pan, or inspect a tube. The basic version replaces it with
the three.js viewer from 11-23 (`pole_viewer/`, vendored three.js r160 —
no CDN, nothing extra to install on Streamlit Cloud), driven by a small
scene builder in `pole_view_3d.py` that needs no keepout data.

**What you can do in the view:**

- **Rotate** — left-drag orbits the pole. The axis triad at bottom-left
  follows the camera (Z up, X longitudinal, Y transverse, PLS-POLE
  convention).
- **Pan** — right-drag moves the view left, right, up or down.
- **Zoom** — mouse wheel zooms in/out toward the cursor; the toolbar's
  + / − buttons do the same. The wheel-speed slider sets how fast.
- **Views** — Iso, Transverse, Longitudinal and Top buttons, plus Fit
  to show the whole pole again.
- **Focus** — the dropdown glides to an attachment, a slip joint, or the
  base / ground line. Double-clicking any part focuses on it.
- **Hover / inspect** — hovering a tube shows its length, wall thickness
  and top/bottom diameters; hovering a slip joint shows its lap;
  hovering an attachment or arm shows its height and reach. Labels can
  be toggled on/off.
- **Slip laps** are amber sleeves over the joints; the dashed square at
  the ground line is the ground plane, with an azimuth ring (0° =
  transverse, 90° = longitudinal).

**Galvanized vs weathering steel.** The Finish control colours the pole
silver-grey (galvanized) or rust-brown (weathering steel, Corten-style)
so the two are easy to tell apart. This is a display choice only:
PLS-POLE does not export a finish/coating field, and the engine does not
use one — finish changes no strength, weight or optimization result.
If a finish field is ever added to the input, this is the place to wire
it in.

## Future steps

Proposed order — each step is a small, testable addition to this repo,
not a rewrite. Nothing here is decided until it is tried in the basic
version and kept only if it helps a new user.

**Phase 2 — bring back the most useful full-app features, one at a time:**
1. Base-plate sizing tab (plate + anchor-bolt options, as in 11-23 Tab 7)
   — currently only a feasible yes/no note after an optimizer run.
2. Custom shaft layout — fix the shaft count, tube lengths and joint
   types, then optimize diameters and thicknesses around them.
3. Bracket/vang clearance to slip joints, including the same-shaft rule.
4. Thickness-dependent tube-length (press-brake) rules and the fixed
   bottom-tube option.
5. Raw XML parser view, for debugging a file that will not load.
(The 3D pole view is already in — the three.js viewer above, taken from
11-23 — so it is no longer a phase-2 item.)

**Phase 3 — stop needing an XML at all (forward design):**
6. A shaft builder: enter height, tip/base diameter, taper, tube lengths
   and thicknesses directly, with no PLS-POLE file.
7. A conductor/arm load builder: spans, conductors and arms in, NESC /
   ASCE 74 load cases out — the piece that turns this from a
   re-checking tool into a design tool.
8. Report export: PDF and JSON of the design, inputs and checks, in the
   style of SutranetPole's report tabs.

**Phase 4 — if it becomes a product:**
9. Sign-in, saved runs and usage quotas (the SutranetPole pattern:
    Firebase Auth + Firestore on Google Cloud, or equivalent).
10. A public front end (Vercel for the web UI, with the Python engine as
    a separate API on Cloud Run / Render / Railway — Streamlit itself
    cannot run on Vercel, and the optimizer's long runs do not fit
    serverless time limits).

## End goal

A pole design tool a new engineer can pick up in minutes: upload a
PLS-POLE file (or, later, describe a pole directly), see in plain terms
whether it passes and by how much, get the lightest shaft that still
passes, and take the tube table back to PLS-POLE to re-verify. The same
ASCE 48-19 engine throughout, the same answers as PLS-POLE on the
baseline, and a UI that shows only what the user needs at each step —
with the expert controls available in the full app, not in the way.

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py
```

Then open the URL shown in the terminal (usually `http://localhost:8501`).

### Input file

Export your model from PLS-POLE via **File → Export XML**.
The parser expects the standard PLS-POLE XML format
(PLS-POLE Version 21.01+, windows-1252 encoding).
No sample/customer XML is kept in this repo.

## Deploy on Streamlit Cloud (for checking)

1. Open https://share.streamlit.io → **Create app**
2. Repository: `daemonkelber-boop/pole-shaft-optimizer-basic`
3. Branch: `main` · Main file path: `app.py`
4. Click **Deploy**. No secrets are needed; the app has no password gate
   in this starter version, so treat the link as private and share it
   only with the people who should see it.

## Engine

`geometry.py`, `loads.py`, `strength.py`, `deflection.py`,
`mechanics_engine.py`, `weight.py`, `optimizer.py`, `baseplate.py`,
`pole_layout.py`, `pls_pole_xml_parser.py` are unchanged from
`pole-shaft-optimizer-11-23` (main `1b86c6b`, 2026-11-24).
Only `app.py` and `pole_view_3d.py` are new/simplified here, plus the
vendored `pole_viewer/` three.js component copied verbatim from 11-23.

## Scope and assumptions

- 12-sided (dodecagonal) tapered poles only — round poles are not supported
- Slip joints and flange joints — both modelled; taper is single and continuous
- Embedment is a fixed input, not optimized; embedded poles are taken as
  fixed at the ground line (rigid foundation)
- Shaft wind and self-weight are recomputed for each candidate; wire and
  insulator loads are carried over unchanged from the baseline XML
- Base plate weight is not included in the optimizer objective
