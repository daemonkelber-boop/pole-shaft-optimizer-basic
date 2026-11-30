"""pole_view_3d.py -- three.js pole viewer for the basic app.

Replaces the Plotly 2D elevation. The viewer itself is the vendored
three.js (r160, no CDN) component copied verbatim from
pole-shaft-optimizer-11-23 (`pole_viewer/`): OrbitControls, smooth
wheel zoom, double-click to focus, Iso / Transverse / Longitudinal /
Top views, a focus dropdown, and hover tooltips. It runs entirely in
the browser -- camera moves need no server round trip -- and works on
Streamlit Cloud with nothing extra to install.

This module only builds the scene JSON the viewer expects, from a
`PoleLayout`. It does NOT depend on `keepout.py` (deferred to phase 2):
stations are the pole's attachments with no clear-zone bands, and
slip joints are shown without a keepout pass/fail.

Finish (galvanized vs weathering steel) is a DISPLAY choice, not data
from the XML -- PLS-POLE does not export a finish/coating field, and
the engine does not use one. It only changes the pole's steel colour:
  * Galvanized -- silver-grey.
  * Weathering -- rust-brown.
"""
from __future__ import annotations


FINISHES = {
    "galvanized": dict(
        label="Galvanized",
        steel="#c9ced4", edge="#5a646e", lap="#e8b64c",
        note="Hot-dip galvanized — silver-grey",
    ),
    "weathering": dict(
        label="Weathering steel",
        steel="#9c5a33", edge="#4a2410", lap="#d98a4a",
        note="Weathering steel — rust-brown",
    ),
}


def _d_at(L, from_top: float) -> float:
    """Outside flat-to-flat D (in) at a height (ft from top)."""
    from_top = min(max(from_top, 0.0), L.total_length)
    for t in L.tubes:
        if t.top_from_top - 1e-9 <= from_top <= t.bot_from_top + 1e-9:
            f = (from_top - t.top_from_top) / max(t.length, 1e-9)
            return t.d_top + f * (t.d_bot - t.d_top)
    return L.tubes[-1].d_bot


def build_scene(L, T: dict, finish: str = "galvanized", token: str = "") -> dict:
    """Scene JSON for pole_viewer, from a PoleLayout and style_b tokens."""
    fin = FINISHES.get(finish, FINISHES["galvanized"])
    is_light = str(T.get("text", "#041e2b")).startswith("#0")
    colors = dict(
        bg=T.get("bg_surface", "#ffffff"), surface=T.get("bg_surface", "#ffffff"),
        border=T.get("border", "#cdd6da"), text=T.get("text", "#041e2b"),
        muted=T.get("text_muted", "#8399a3"), primary=T.get("primary", "#3d98d3"),
        steel=fin["steel"], edge=fin["edge"], lap=fin["lap"],
        bad=T.get("danger", "#ed352c"), zone=T.get("info", "#3d98d3"),
        bracket=T.get("text_secondary", "#2e4a57"), plate=T.get("text_secondary", "#2e4a57"),
        arm="#b7c2c7" if is_light else "#9aa7ad",
        label_bg="rgba(255,255,255,0.78)" if is_light else "rgba(16,35,46,0.8)",
    )
    agl = L.agl_of

    tubes = [dict(no=t.no, y0=agl(t.top_from_top), y1=agl(t.bot_from_top),
                  d0=t.d_top, d1=t.d_bot,
                  info=(f"<b>Tube {t.no}</b><br>L = {t.length:.2f} ft · t = {t.thickness:.4g} in"
                        f"<br>D top {t.d_top:.2f} in · D bot {t.d_bot:.2f} in"))
             for t in L.tubes]
    laps = [dict(no=s.no, y0=s.top_agl, y1=s.bot_agl,
                 d0=_d_at(L, s.top_from_top), d1=_d_at(L, s.bot_from_top), bad=False,
                 info=(f"<b>Slip joint {s.no}</b> (tube {s.upper_tube} over {s.lower_tube})"
                       f"<br>lap {s.lap:.2f} ft<br>{s.top_from_top:.2f}–{s.bot_from_top:.2f} ft from top"
                       f"<br>{s.top_agl:.2f}–{s.bot_agl:.2f} ft AGL"))
            for s in L.slip_joints]

    stations = []
    for a in L.attachments:
        y = agl(a.from_top)
        stations.append(dict(
            label=a.label, y=y, r=_d_at(L, a.from_top) / 24.0, bad=False,
            info=f"<b>{a.label}</b><br>{a.from_top:.2f} ft from top · {y:.2f} ft AGL",
            tag=f"{a.label} · {a.from_top:.2f} ft",
            band=None, zone=None, group=False))

    arms, vangs = [], []
    for a in L.arms:
        sides = 4 if a.shape.upper().startswith("4") else 8 if a.shape.upper().startswith("8") else 12
        tipd = a.points[-1].d if a.points else 0
        info = (f"<b>{a.label}</b> ({a.prop})<br>on {a.attach} · length {a.length:.2f} ft"
                f"<br>{a.shape} · {a.points[0].d:.1f} → {tipd:.1f} in" if a.points else a.label)
        if a.points:
            tp = a.points[-1]
            info += f"<br>tip {tp.h:.2f} ft from pole axis · {tp.agl:.2f} ft AGL"
        arms.append(dict(label=a.label, az=a.azimuth, bracket=a.is_bracket, sides=sides,
                         pts=[[p.h, p.agl, p.d] for p in a.points], info=info,
                         tag=f"{a.attach} arm {a.length:.2f} ft"))
        for v, p in a.vangs:
            vangs.append(dict(label=v, h=p.h, y=p.agl, az=a.azimuth,
                              info=f"<b>Vang {v}</b><br>{p.h:.2f} ft from pole axis · {p.agl:.2f} ft AGL"))

    plate = None
    if L.base_plate and L.base_plate.diameter > 0:
        bp = L.base_plate
        plate = dict(d=bp.diameter, t=bp.thickness,
                     info=(f"<b>Base plate</b> Ø{bp.diameter:.2f} × {bp.thickness:.3f} in"
                           f"<br>{bp.n_bolts} bolts Ø{bp.bolt_diam:.3f} in on {bp.bolt_circle:.2f} in BC"))

    focus = [dict(label="Full pole", y=None, span=0)]
    reach_at = {}
    for a in L.arms:
        reach_at[a.attach] = max([reach_at.get(a.attach, 0.0)] + [p.h for p in a.points])
    focus += [dict(label=f"{a.label} · {a.from_top:.2f} ft from top", y=a.agl,
                   span=max(16.0, (reach_at.get(a.label, 0.0) + 4.0) * 1.8))
              for a in L.attachments]
    focus += [dict(label=f"Slip joint {j.no} · {j.top_from_top:.2f}–{j.bot_from_top:.2f} ft",
                   y=(j.top_agl + j.bot_agl) / 2, span=j.lap * 2.2) for j in L.slip_joints]
    focus += [dict(label="Base / ground line", y=1.5, span=14)]

    reach = max([L.base_diameter / 24.0 * 1.6] + [p.h for a in L.arms for p in a.points]
                + ([L.base_plate.diameter / 24.0] if L.base_plate else []))
    y_lo = -L.embedment - (L.base_plate.thickness / 12.0 if L.base_plate else 0.0)
    pole = dict(agl=L.agl_height, emb=L.embedment, total=L.total_length,
                fit_h=(L.agl_height - y_lo) * 1.1 + 2.0, mid_y=(L.agl_height + y_lo) / 2,
                ground=max(L.base_diameter / 12.0,
                           (L.base_plate.diameter / 12.0) if L.base_plate else 0) * 0.75,
                reach=reach)

    if not token:
        token = (f"{L.total_length:.2f}-{L.tip_diameter:.2f}-{L.base_diameter:.2f}-"
                 f"{len(L.tubes)}-{finish}")
    return dict(token=token, colors=colors, pole=pole, tubes=tubes, laps=laps,
                stations=stations, arms=arms, vangs=vangs, plate=plate, focus=focus)


def show_pole_viewer(scene: dict, height: int = 820):
    """Render the scene with the vendored three.js component (lazy import)."""
    from pole_viewer import pole_viewer
    return pole_viewer(scene, height=height)
