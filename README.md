# Pole Shaft Optimizer — Basic (starter version)

A simplified Streamlit front end over the pole-shaft-optimizer engine:
minimum-weight design and ASCE 48-19 strength verification of 12-sided
tapered polygonal steel transmission poles, from a PLS-POLE XML export.

This is the starter version. It keeps the full engine and shows the core
story — *this pole, checked like PLS-POLE does, and a lighter one that
still passes* — with a small set of controls a new user can follow.

## What it does

Upload a PLS-POLE XML export and the app will:

1. **Overview** — baseline shaft weight, max strength and deflection usage,
   governing load case, engine vs PLS-POLE usage by load case
2. **Geometry & Weight** — tube layout, weight per tube, diameter and w/t
   vs height
3. **Strength & Deflection** — ASCE 48-19 usage vs height and the P-delta
   deflected shape for the governing load case
4. **Optimizer** — lightest shaft that passes all load cases, top 5 designs,
   weight-vs-usage chart, tube table CSV for re-verification in PLS-POLE
5. **Pole View** — 2D elevation drawing and a tip-to-base location table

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
| Search time limit (min) | 15 |

Fixed: deflection target 100% of the XML limit, Fy 65 ksi, slip joints,
lap 1.65× female ID, extra segment or a 57–60 ft tube only if it saves
≥ 2%, bend radius 4.5t, resultant shear, midpoint lap stiffness.
Height, embedment and loads are fixed inputs from the XML — the optimizer
never changes them. Base plate is a feasibility note only in this version
(no sizing tab).

## Deferred to phase 2

Raw XML parser tab, 3D pole view, custom shaft-layout editor,
bracket/vang clearance editor, base-plate sizing, thickness-dependent
tube-length rules, fixed bottom tube, tolerance / fabrication-penalty
settings, sidebar analysis settings.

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
Only `app.py` is new/simplified here.

## Scope and assumptions

- 12-sided (dodecagonal) tapered poles only — round poles are not supported
- Slip joints and flange joints — both modelled; taper is single and continuous
- Embedment is a fixed input, not optimized; embedded poles are taken as
  fixed at the ground line (rigid foundation)
- Shaft wind and self-weight are recomputed for each candidate; wire and
  insulator loads are carried over unchanged from the baseline XML
- Base plate weight is not included in the optimizer objective
