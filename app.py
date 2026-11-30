"""Pole Shaft Optimizer — Basic (starter version).

A simplified Streamlit front end over the pole-shaft-optimizer engine
(ASCE 48-19, 12-sided tapered steel poles, PLS-POLE XML in only).

Flow for a new user: upload an XML -> see the baseline -> run the
optimizer with a few controls -> get the lightest passing pole.

What is deliberately NOT in this version (phase 2):
  * raw XML parser tab, 3D pole view, custom shaft-layout editor,
    bracket/vang clearance editor, base-plate sizing tab,
    thickness-dependent tube-length rules, fixed bottom tube,
    tolerance / fabrication-penalty settings.
Fixed analysis settings (defaults from the full app):
  inside bend radius 4.5t (matches PLS-POLE), shear = resultant,
  slip-joint lap stiffness = midpoint.
The engine modules (geometry, loads, strength, deflection,
mechanics_engine, weight, optimizer, baseplate, pole_layout,
pls_pole_xml_parser) are unchanged from pole-shaft-optimizer-11-23.
"""
import hashlib
import math
import os
import tempfile
import traceback

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Pole Shaft Optimizer — Basic", layout="wide")
import style_b
style_b.apply("Pole Shaft Optimizer — Basic",
              "ASCE 48-19 · 12-sided tapered steel poles · starter version")
SB = style_b.tokens()

# Fixed analysis settings for the basic version.
BR, SHEAR, LAP = 4.5, "resultant", "midpoint"


# ── XML loading ────────────────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def save_xml(data: bytes) -> str:
    h = hashlib.md5(data).hexdigest()
    path = os.path.join(tempfile.gettempdir(), f"pls_{h}.xml")
    if not os.path.exists(path):
        with open(path, "wb") as f:
            f.write(data)
    return path


@st.cache_resource(show_spinner=False)
def load_parsed(path):
    from pls_pole_xml_parser import parse_pls_pole_xml
    return parse_pls_pole_xml(path)


@st.cache_resource(show_spinner=False)
def load_baseline(path):
    from loads import Baseline
    return Baseline.from_xml(path)


def xml_lap_gap(tubes) -> float:
    """PLS-POLE 'Lap Gap or Butt Offset' (in) — gap on ONE side between the
    male outside face and the female inside face."""
    from pls_pole_xml_parser import get_field as gf
    vals = [gf(t, 'lap_gap_or_butt_offset') or 0.0 for t in tubes
            if (gf(t, 'lap_length') or 0.0) > 0]
    if not vals:
        return 0.0625
    g = max(set(vals), key=vals.count)
    return 0.0625 if abs(g - 0.0625) < 0.002 else g


def build_spec(p):
    """Rebuild the baseline PoleSpec from the parsed XML, exactly as in the
    full app (tubes, taper, embedment, flange diameter steps)."""
    from pls_pole_xml_parser import get_field as gf, get_single_table as gst
    from geometry import PoleSpec, Segment
    prop = gst(p, 'steel_pole_properties')[0]
    tubes = gst(p, 'steel_tubes_properties')
    conn = gst(p, 'steel_pole_connectivity')
    is_bp = str(prop.get('base_plate', '')).lower() == 'yes'
    emb = 0.0
    if not is_bp and conn:
        emb = gf(conn[0], 'embed_override') or gf(prop, 'default_embedded_length') or 0.0
    segs = []
    for i, t in enumerate(tubes):
        lap = gf(t, 'lap_length') or 0.0
        top_ov = None
        if i > 0 and (gf(tubes[i - 1], 'lap_length') or 0.0) == 0:
            d_up = gf(tubes[i - 1], 'tube_bot_diameter')
            d_me = gf(t, 'tube_top_diameter')
            if d_up is not None and d_me is not None and abs(d_me - d_up) > 0.005:
                top_ov = d_me
        segs.append(Segment(length=gf(t, 'length'), thickness=gf(t, 'thickness'),
                            fy=gf(t, 'yield_stress') or 65.0,
                            joint_type='slip' if lap > 0 else 'flange',
                            lap_override=lap if lap > 0 else None,
                            top_diameter_override=top_ov))
    return PoleSpec(label=prop.get('steel_pole_property_label', ''),
                    tip_diameter=gf(prop, 'tip_diameter'),
                    taper=gf(tubes[0], 'calculated_taper'),
                    segments=segs, embedment=emb,
                    slip_clearance=2.0 * xml_lap_gap(tubes))


@st.cache_resource(show_spinner=False)
def run_candidate(path):
    from strength import evaluate_candidate
    p = load_parsed(path)
    return evaluate_candidate(build_spec(p), load_baseline(path),
                              bend_radius_factor=BR, shear_mode=SHEAR,
                              lap_stiffness=LAP, spacing=1.0)


def show_error(e):
    st.error(f"Error: {e}")
    st.code(traceback.format_exc())


def half(v):
    return math.floor(v * 2) / 2


# ── Sidebar ────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Upload XML")
    uploaded = st.file_uploader("PLS-POLE XML export", type=["xml"])
    if uploaded:
        st.success(f"Loaded: {uploaded.name}")
    else:
        st.info("Upload a file to begin.")
    st.caption("Export from PLS-POLE: File → Export XML. "
               "Height, embedment and loads come from the file and are not changed by the optimizer.")
    st.caption("Analysis: bend radius 4.5t, resultant shear, midpoint lap stiffness — "
               "the defaults that match PLS-POLE.")

tmp_path = save_xml(uploaded.getvalue()) if uploaded else None


# ── Tabs ───────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "1 · Overview", "2 · Geometry & Weight", "3 · Strength & Deflection",
    "4 · Optimizer", "5 · Pole View",
])

if not tmp_path:
    for t in (tab1, tab2, tab3, tab4, tab5):
        with t:
            st.info("Upload a PLS-POLE XML file in the sidebar to begin.")
    st.stop()

# ── TAB 1: OVERVIEW ────────────────────────────────────────────────────────
with tab1:
    st.header("Baseline — what PLS-POLE gave us")
    try:
        from pls_pole_xml_parser import get_single_table as gst, get_field as gf
        from weight import pole_weight
        p = load_parsed(tmp_path)
        spec = build_spec(p)
        base = load_baseline(tmp_path)
        cand = run_candidate(tmp_path)
        summ = gst(p, 'summary_of_steel_pole_usages')[0]
        pls_max = gf(summ, 'maximum_usage')
        pls_wt = gf(summ, 'weight')
        w = pole_weight(spec)['total_weight']
        gov = summ.get('load_case')
        # PLS-POLE's total weight includes the base plate; the engine's
        # shaft weight does not. Compare shaft to shaft.
        plate_wt = None
        try:
            bp_rows = gst(p, 'base_plate_properties')
            if bp_rows:
                plate_wt = gf(bp_rows[0], 'plate_weight')
        except Exception:
            plate_wt = None
        pls_shaft_wt = (pls_wt - plate_wt) if (pls_wt and plate_wt) else pls_wt
        # The governing case is whichever usage is higher overall — deflection
        # can govern even when strength looks comfortable (here: 99.4%
        # deflection on Stringing vs 78% strength).
        if cand.max_defl_usage is not None and cand.max_defl_usage >= cand.max_strength:
            gov_case, gov_what, gov_pct = cand.gov_defl_case, "deflection", cand.max_defl_usage
        else:
            gov_case, gov_what, gov_pct = cand.gov_strength_case, "strength", cand.max_strength

        c = st.columns(4)
        c[0].metric("Shaft weight (engine)", f"{w:,.0f} lb",
                    f"PLS-POLE shaft {pls_shaft_wt:,.0f} lb" if pls_shaft_wt else None)
        c[1].metric("Max strength usage (engine)", f"{cand.max_strength:.2f}%",
                    f"PLS-POLE {pls_max:.2f}%" if pls_max is not None else None)
        c[2].metric("Max deflection usage", f"{cand.max_defl_usage:.2f}%" if cand.max_defl_usage is not None else "—")
        c[3].metric("Governing case (engine)", gov_case or "—",
                    f"{gov_what} {gov_pct:.2f}%" if gov_case else None)
        if pls_wt and plate_wt:
            st.caption(f"PLS-POLE's {pls_wt:,.0f} lb total includes the {plate_wt:,.0f} lb "
                       f"base plate — the shaft-only figure ({pls_shaft_wt:,.0f} lb) is used "
                       "for the comparison above.")
        if gov:
            st.caption(f"PLS-POLE's governing strength case is {gov} "
                       f"({pls_max:.2f}%) — but the pole is governed by {gov_what} "
                       f"({gov_case}, {gov_pct:.2f}%).")
        st.caption(f"{spec.total_length:.2f} ft total · {spec.agl_height:.2f} ft above ground · "
                   f"tip {spec.tip_diameter:.2f} in → base {spec.base_diameter:.2f} in · "
                   f"taper {spec.taper:.5f} in/ft · {len(spec.segments)} tubes · "
                   f"{'base plate' if spec.embedment == 0 else f'{spec.embedment:.1f} ft embedded'}")
        st.caption("Usage is % of the ASCE 48-19 capacity. 100% = exactly at the limit. "
                   "The optimizer keeps the same height, embedment and loads, and finds "
                   "the lightest shaft that stays at or below the target.")

        st.subheader("Usage by load case — engine vs PLS-POLE")
        pls_by_case = {r['load_case']: gf(r, 'maximum_usage')
                       for r in gst(p, 'summary_of_steel_pole_usages_by_load_case')}
        st.dataframe(pd.DataFrame([{
            "load case": name,
            "engine strength %": round(cr.max_strength, 2),
            "PLS-POLE strength %": pls_by_case.get(name),
            "diff (pts)": (round(cr.max_strength - pls_by_case[name], 2)
                           if name in pls_by_case and pls_by_case[name] is not None else None),
            "deflection usage %": (round(cr.defl_check['usage'], 2)
                                   if cr.defl_check and cr.defl_check.get('usage') is not None else None),
            "tip transverse (in)": round(cr.defl.tip_trans_in, 2),
        } for name, cr in cand.cases.items()]), width="stretch", hide_index=True)
    except Exception as e:
        show_error(e)

# ── TAB 2: GEOMETRY & WEIGHT ───────────────────────────────────────────────
with tab2:
    st.header("Geometry & Weight")
    try:
        from geometry import DesignLimits, build_sections, validate
        from weight import pole_weight
        p = load_parsed(tmp_path)
        spec = build_spec(p)
        limits = DesignLimits(bend_radius_factor=BR)
        lay = spec.layout()
        st.subheader("Tube layout")
        st.dataframe(pd.DataFrame([{
            "tube #": tb['tube_no'], "length (ft)": round(tb['length'], 2),
            "thickness (in)": tb['thickness'], "D top (in)": round(tb['d_top'], 2),
            "D bot (in)": round(tb['d_bot'], 2), "joint below": tb['joint_type'],
            "lap (ft)": round(tb['lap'], 2),
        } for tb in lay]), width="stretch", hide_index=True)
        w = pole_weight(spec)
        c = st.columns(3)
        c[0].metric("Total shaft weight", f"{w['total_weight']:,.0f} lb")
        c[1].metric("Above ground", f"{w['above_ground_weight']:,.0f} lb")
        c[2].metric("Embedded steel", f"{w['embedded_weight']:,.0f} lb")
        st.dataframe(pd.DataFrame([{
            "tube #": pt['tube_no'], "length (ft)": round(pt['length'], 2),
            "thickness (in)": pt['thickness'], "D top (in)": round(pt['d_top'], 2),
            "D bot (in)": round(pt['d_bot'], 2), "weight (lb)": round(pt['weight'], 1),
        } for pt in w['per_tube']]), width="stretch", hide_index=True)

        st.subheader("Diameter and w/t along the pole")
        spacing = st.slider("Section spacing (ft)", 1.0, 10.0, 5.0, 0.5)
        secs = build_sections(spec, spacing=spacing, bend_radius_factor=BR)
        hgts = [spec.groundline_rel - s['rel_dist'] for s in secs]
        cA, cB = st.columns(2)
        with cA:
            fig, ax = plt.subplots(figsize=(6, 5))
            ax.plot([s['D'] for s in secs], hgts, color=SB['primary'], linewidth=2)
            ax.axhline(0, color=SB['text_muted'], linestyle='--', linewidth=1)
            ax.set_xlabel("Flat-to-flat diameter (in)")
            ax.set_ylabel("Height above ground (ft)")
            ax.set_title("Diameter vs height"); ax.grid(True, alpha=0.3)
            st.pyplot(fig); plt.close(fig)
        with cB:
            fig2, ax2 = plt.subplots(figsize=(6, 5))
            ax2.plot([s['w_over_t'] for s in secs], hgts, color=SB['warning'], linewidth=2)
            ax2.axvline(limits.max_wt, color=SB['danger'], linestyle='--',
                        label=f"Limit = {limits.max_wt}")
            ax2.axhline(0, color=SB['text_muted'], linestyle='--', linewidth=1)
            ax2.set_xlabel("w/t  (flat width ÷ thickness)")
            ax2.set_ylabel("Height above ground (ft)")
            ax2.set_title("w/t vs height — local buckling limit")
            ax2.legend(); ax2.grid(True, alpha=0.3)
            st.pyplot(fig2); plt.close(fig2)
        st.caption("w/t is the flat width of one face divided by the wall thickness. "
                   "A high w/t means a thin, wide face that can buckle locally — "
                   "that is why the optimizer cannot just keep thinning the wall.")

        st.subheader("Geometry check")
        viols = validate(spec, limits)
        if viols:
            for v in viols:
                st.warning(v)
        else:
            st.success("All geometry limits satisfied (taper, w/t, tube lengths, gauges).")
    except Exception as e:
        show_error(e)

# ── TAB 3: STRENGTH & DEFLECTION ───────────────────────────────────────────
with tab3:
    st.header("Strength & Deflection — ASCE 48-19")
    try:
        p = load_parsed(tmp_path)
        spec = build_spec(p)
        cand = run_candidate(tmp_path)
        cases = list(cand.cases.keys())
        # Open on whichever case governs overall — deflection can govern even
        # when strength looks comfortable (here: 99.4% Stringing vs 78%).
        gov_case = (cand.gov_defl_case if cand.max_defl_usage is not None
                    and cand.max_defl_usage >= cand.max_strength
                    else cand.gov_strength_case)
        sel = st.selectbox("Load case (detail)", cases,
                           index=cases.index(gov_case) if gov_case in cases else 0)
        cr = cand.cases[sel]
        gov_row = cr.gov_row
        c = st.columns(4)
        c[0].metric("Max strength usage", f"{cr.max_strength:.2f}%")
        c[1].metric("At height above ground", f"{gov_row.get('height_agl', float('nan')):.2f} ft")
        c[2].metric("Tip transverse deflection", f"{cr.defl.tip_trans_in:.2f} in")
        c[3].metric("Deflection usage",
                    f"{cr.defl_check['usage']:.2f}%" if cr.defl_check and cr.defl_check.get('usage') is not None else "—")
        st.caption(f"Governing section: tube {gov_row.get('tube_no')} · "
                   f"D {gov_row.get('D', float('nan')):.2f} in · t {gov_row.get('t', 0):.4f} in · "
                   f"w/t {gov_row.get('w_over_t', float('nan')):.1f} · Fa {gov_row.get('Fa', 0) or 0:.2f} ksi")

        rows = [x for x in cr.rows if x['usage'] is not None]
        cA, cB = st.columns(2)
        with cA:
            fig, ax = plt.subplots(figsize=(6, 6))
            ax.plot([x['usage'] for x in rows], [x['height_agl'] for x in rows],
                    color=SB['primary'], linewidth=2)
            ax.axvline(100, color=SB['danger'], linestyle='--', label='100% limit')
            ax.set_xlabel("Strength usage (%)"); ax.set_ylabel("Height above ground (ft)")
            ax.set_title("Usage vs height"); ax.legend(); ax.grid(True, alpha=0.3)
            st.pyplot(fig); plt.close(fig)
        with cB:
            fig2, ax2 = plt.subplots(figsize=(6, 6))
            h = spec.groundline_rel - cr.defl.s
            ax2.plot(cr.defl.y * 12, h, color=SB['primary'], linewidth=2, label='Transverse')
            if np.any(np.abs(cr.defl.x) > 1e-4):
                ax2.plot(cr.defl.x * 12, h, color=SB['success'], linewidth=1.5, label='Longitudinal')
            ax2.set_xlabel("Deflection (in)"); ax2.set_ylabel("Height above ground (ft)")
            ax2.set_title("Deflected shape (P-delta)"); ax2.legend(); ax2.grid(True, alpha=0.3)
            st.pyplot(fig2); plt.close(fig2)
        with st.expander("Section-by-section strength table"):
            st.dataframe(pd.DataFrame([{
                "height AGL (ft)": round(x['height_agl'], 2), "tube": x['tube_no'],
                "D (in)": round(x['D'], 2), "t (in)": x['t'], "w/t": round(x['w_over_t'], 1),
                "P (kips)": round(x['P'], 1), "Mx (ft-k)": round(x['Mx'], 1),
                "usage %": round(x['usage'], 2),
            } for x in rows]), width="stretch", hide_index=True)
        if spec.embedment:
            st.warning("Embedded pole: the deflection solver assumes the pole is fixed "
                       "at the ground line (rigid foundation).")
    except Exception as e:
        show_error(e)

# ── TAB 4: OPTIMIZER ───────────────────────────────────────────────────────
with tab4:
    st.header("Minimum-Weight Optimizer")
    try:
        import json
        import plotly.graph_objects as go
        from optimizer import Optimizer, OptConstraints, summarize, length_class
        from weight import pole_weight as _pw
        p = load_parsed(tmp_path)
        spec = build_spec(p)
        base = load_baseline(tmp_path)
        w_base = _pw(spec)['total_weight']

        st.subheader("Starting point (baseline XML, shaft only)")
        c = st.columns(3)
        c[0].metric("Baseline shaft weight", f"{w_base:,.0f} lb")
        c[1].metric("Baseline max strength", f"{run_candidate(tmp_path).max_strength:.2f}%")
        c[2].metric("Total length (fixed)", f"{spec.total_length:.2f} ft")
        st.caption("The optimizer changes tip/base diameter, tube lengths, tube count "
                   "and wall thickness only. Height, embedment and loads stay as in the XML.")

        # Defaults centred on the XML pole, as in the full app.
        DEF = dict(tip_min=10.0, tip_max=half(spec.tip_diameter + 7),
                   base_min=half(max(spec.base_diameter - 15, 20)),
                   base_max=half(spec.base_diameter + 10),
                   t_min=0.1875, t_max=1.0, taper_min=0.15, taper_max=0.50,
                   max_wt=38.0, max_segments=6, len_preferred=53.0,
                   len_normal_max=57.0, strength_target=100.0, time_limit_min=5.0)
        for k, v in DEF.items():
            st.session_state.setdefault(f"b_{k}", v)
        if st.button("Reset controls to defaults"):
            for k, v in DEF.items():
                st.session_state[f"b_{k}"] = v
            st.rerun()

        with st.form("opt_form"):
            st.markdown("**1 · Diameters** — tip and base stay on a 0.5 in grid; taper is derived")
            r = st.columns(4)
            r[0].number_input("Tip min (in)", key="b_tip_min", step=0.5)
            r[1].number_input("Tip max (in)", key="b_tip_max", step=0.5)
            r[2].number_input("Base min (in)", key="b_base_min", step=0.5)
            r[3].number_input("Base max (in)", key="b_base_max", step=0.5)
            st.markdown("**2 · Thickness** — standard gauges, 3/16 in to 1 in in 1/16 in steps")
            r = st.columns(2)
            r[0].number_input("Thickness min (in)", key="b_t_min", step=0.0625, format="%.4f")
            r[1].number_input("Thickness max (in)", key="b_t_max", step=0.0625, format="%.4f")
            st.markdown("**3 · Taper and local buckling**")
            r = st.columns(3)
            r[0].number_input("Min taper (in/ft)", key="b_taper_min", step=0.01, format="%.4f")
            r[1].number_input("Max taper (in/ft)", key="b_taper_max", step=0.01, format="%.4f")
            r[2].number_input("Max w/t", key="b_max_wt", step=0.5)
            st.markdown("**4 · Tubes** — preferred length is the usual shop length; "
                        "longer tubes need to earn their keep")
            r = st.columns(4)
            r[0].number_input("Max segments", key="b_max_segments", min_value=1, max_value=10, step=1)
            r[1].number_input("Preferred length (ft)", key="b_len_preferred", step=0.25)
            r[2].number_input("Normal max length (ft)", key="b_len_normal_max", step=0.25)
            r[3].number_input("Min tube length (ft)", key="b_min_tube", value=15.0, step=0.25)
            st.markdown("**5 · Acceptance**")
            r = st.columns(2)
            r[0].selectbox("Strength usage target (%)", [100.0, 95.0, 90.0, 85.0],
                           key="b_strength_target")
            r[1].number_input("Search time limit (min)", key="b_time_limit_min",
                              min_value=1.0, step=1.0,
                              help="Default is a 5-minute quick run — about 5–6 minutes wall "
                                   "time including the final verification, and the result is "
                                   "the best fully-verified design found so far. Raise it for "
                                   "a fuller search. Final verification on all load cases is "
                                   "never cut short, so the total run can be a few minutes "
                                   "longer than this limit.")
            st.caption("Fixed for this version: deflection target 100% of the XML limit, "
                       "Fy 65 ksi, slip joints, lap 1.65× female ID, extra segment or a "
                       "57–60 ft tube only if it saves ≥ 2%.")
            go_run = st.form_submit_button("▶ Run optimizer", type="primary")

        if go_run:
            S = st.session_state
            # Coarse tube-length grid that also works for short poles.
            H, mt, ls = spec.total_length, float(S.b_min_tube), float(S.b_len_normal_max) + 3.0
            max_c, min_c = min(ls, H - mt), max(mt + 2.5, 15.0)
            if max_c > min_c:
                step = max(5.0, round((max_c - min_c) / 6 / 2.5) * 2.5)
                cv, v = [], min_c
                while v <= max_c + 1e-6:
                    cv.append(round(v, 2)); v += step
                for extra in (float(S.b_len_preferred), ls):
                    if min_c <= extra <= max_c:
                        cv.append(extra)
                coarse = tuple(sorted(set(cv)))
            else:
                coarse = (round(max_c, 2),)
            C = OptConstraints(
                tip_min=S.b_tip_min, tip_max=S.b_tip_max, tip_inc=0.5,
                base_min=S.b_base_min, base_max=S.b_base_max, base_inc=0.5,
                t_min=S.b_t_min, t_max=S.b_t_max, t_inc=0.0625,
                taper_min=S.b_taper_min, taper_max=S.b_taper_max, max_wt=S.b_max_wt,
                bend_radius_factor=BR, fy=65.0, max_segments=int(S.b_max_segments),
                len_preferred=S.b_len_preferred, len_normal_max=S.b_len_normal_max,
                len_special_max=60.0, min_tube=float(S.b_min_tube),
                strength_target=float(S.b_strength_target), defl_target=100.0,
                fab_penalty_pct=2.0, n_alternates=5,
                shear_mode=SHEAR, lap_stiffness=LAP,
                time_limit_s=float(S.b_time_limit_min) * 60.0,
                # Coarse grid 2.0 in (4 x 0.5 in) instead of the full app's
                # 1.0 in: building the candidate list is the slow part
                # (~250 s on a 160 ft pole at 1.0 in, and it is not cut short
                # by the time limit), so at 1.0 in a 5-minute run spends its
                # whole budget before searching a single new design. The
                # refine stage still walks +/-0.5 in around the best coarse
                # designs, so the finer grid is recovered where it matters.
                coarse_diam_factor=4,
                coarse_len_values=coarse, bp_rules=None)
            bar = st.progress(0.0, text="Starting")
            opt = Optimizer(base, spec, C, lambda f, m: bar.progress(min(max(f, 0.0), 1.0), text=m))
            res = opt.run()
            bar.empty()
            st.session_state["opt_result"] = dict(res=res, C=C, file=tmp_path)

        R = st.session_state.get("opt_result")
        if R and R["file"] == tmp_path:
            res, C = R["res"], R["C"]
            B = res["baseline"]
            if res.get("truncated"):
                st.warning(f"Run finished in {res['elapsed']:.0f} s — the search stopped at "
                           f"{res.get('trunc_reason') or 'its limit'} and did not run to "
                           "completion. This was a quick preliminary run: the designs below "
                           f"passed full verification ({res['n_evals']:,} screening "
                           "evaluations), but a lighter design may exist — raise the time "
                           "limit and re-run for a fuller search.")
            else:
                st.success(f"Run finished in {res['elapsed']:.0f} s "
                           f"({res['n_evals']:,} screening evaluations). "
                           "Every reported design was re-checked on ALL load cases.")
            st.caption(f"Screening cases: {', '.join(res['screen_cases'])}.")
            win = res["winner"]
            if win is None:
                st.error("No design satisfied all limits and load cases. "
                         "Widen the diameter / thickness / taper ranges and re-run.")
            else:
                sw = summarize(win, C)
                st.subheader("Recommended design")
                k = st.columns(5)
                k[0].metric("Shaft weight", f"{win.weight:,.0f} lb",
                            f"{win.weight - B['weight']:+,.0f} lb vs baseline", delta_color="inverse")
                k[1].metric("Saving vs baseline", f"{(1 - win.weight / B['weight']) * 100:.1f}%")
                k[2].metric("Max strength", f"{win.strength:.2f}%")
                k[3].metric("Max deflection", f"{win.defl:.2f}%" if win.defl is not None else "—")
                k[4].metric("Governs", win.gov_check)
                st.dataframe(pd.DataFrame([sw]), width="stretch", hide_index=True)
                st.caption(f"Taper {win.spec.taper:.5f} in/ft (derived). Length class: "
                           f"{length_class(win.spec, C)['label']}. Total length "
                           f"{win.spec.total_length:.2f} ft — identical to the baseline.")
                # Base plate: feasibility only in the basic version.
                win_plate_wt = None
                if spec.embedment == 0:
                    from baseplate import BasePlateRules, size_baseplate, base_reactions
                    try:
                        out = size_baseplate(win.spec.base_diameter,
                                             win.spec.segments[-1].thickness,
                                             win.spec.segments[-1].fy,
                                             base_reactions(win.result.cases),
                                             BasePlateRules(target=C.strength_target),
                                             bend_radius_factor=BR)
                        if out['best'] is not None:
                            bb = out['best']
                            win_plate_wt = bb['total_wt'] or bb['plate_wt']
                            st.info(f"Base plate feasible: lightest layout {bb['n']} × #18J bolts, "
                                    f"{bb['t']:g} in plate, "
                                    f"{win_plate_wt:,.0f} lb plate + bolts. "
                                    "Full plate/bolt options are a phase-2 feature.")
                        else:
                            st.warning("No feasible base plate / anchor bolt layout for this shaft "
                                       "— try a larger base diameter range.")
                    except Exception as e:
                        st.warning(f"Base plate check could not run: {e}")
                    # Net saving: the recommended shaft is lighter, but a larger
                    # base usually needs a heavier plate and bolts.
                    try:
                        cand0 = run_candidate(tmp_path)
                        out0 = size_baseplate(spec.base_diameter,
                                              spec.segments[-1].thickness,
                                              spec.segments[-1].fy,
                                              base_reactions(cand0.cases),
                                              BasePlateRules(target=C.strength_target),
                                              bend_radius_factor=BR)
                        base_plate_wt = None
                        if out0['best'] is not None:
                            base_plate_wt = out0['best']['total_wt'] or out0['best']['plate_wt']
                        if win_plate_wt is not None and base_plate_wt is not None:
                            shaft_sav = int(round(B['weight'] - win.weight))
                            plate_delta = int(round(win_plate_wt - base_plate_wt))
                            net = shaft_sav - plate_delta
                            total0 = B['weight'] + base_plate_wt
                            st.caption(f"Net saving: shaft −{shaft_sav:,.0f} lb, plate + bolts "
                                       f"+{plate_delta:,.0f} lb → net −{net:,.0f} lb "
                                       f"({net / total0 * 100:.1f}% of the shaft + plate total "
                                       f"{total0:,.0f} lb). The ranking is by shaft weight alone.")
                    except Exception:
                        pass
                # Slip-joint clearance is not checked in this version — say so
                # plainly, with the joint positions to check.
                try:
                    from pole_layout import build_layout as _bl
                    _L = _bl(win.spec, base, p)
                    _sj = ", ".join(f"{s.top_agl:.1f} ft" for s in _L.slip_joints)
                    st.warning("This version does not check bracket / vang clearance to slip "
                               "joints. Before using the design, check every slip joint "
                               "against the attachment positions (Pole View → Locations): "
                               f"the recommended design has slip joints at {_sj} above ground. "
                               "A joint that lands between conductors with too little phase "
                               "spacing is not buildable.")
                except Exception:
                    st.warning("This version does not check bracket / vang clearance to slip "
                               "joints — check the joint positions against the attachments "
                               "before using the design.")

                st.subheader("Top 6 designs — recommended + 5 alternates")
                ranked = [win] + [a for a, _, _ in res["alternates"]]
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=[max(e.strength, e.defl or 0.0) for e in ranked],
                    y=[e.weight for e in ranked], mode="markers+text",
                    text=[str(i + 1) for i in range(len(ranked))], textposition="top center",
                    marker=dict(size=14, color="#f26526"),
                    hovertext=[f"Rank {i + 1} · {e.weight:,.0f} lb · D {e.design.tip}/{e.design.base} · "
                               f"strength {e.strength:.1f}% · defl {(e.defl or 0):.1f}%"
                               for i, e in enumerate(ranked)], hoverinfo="text"))
                fig.add_trace(go.Scatter(x=[B['strength']], y=[B['weight']], mode="markers",
                                         name="Baseline (XML)",
                                         marker=dict(size=14, color="#ed352c", symbol="star")))
                fig.add_vline(x=C.strength_target, line_dash="dash", line_color="#ed352c",
                              annotation_text="target")
                fig.update_layout(height=420, xaxis_title="Governing usage (%) — max of strength and deflection",
                                  yaxis_title="Shaft weight (lb)", showlegend=False)
                st.plotly_chart(fig, width="stretch")
                st.dataframe(pd.DataFrame([{
                    "rank": i + 1, **summarize(e, C),
                    "why not #1": ("" if i == 0 else res["alternates"][i - 1][1]),
                } for i, e in enumerate(ranked)]), width="stretch", hide_index=True)

                st.subheader("Export — re-verify in PLS-POLE")
                tube_csv = pd.DataFrame([{
                    "tube": t['tube_no'], "length_ft": t['length'], "thickness_in": t['thickness'],
                    "d_top_in": round(t['d_top'], 3), "d_bot_in": round(t['d_bot'], 3),
                    "joint_below": t['joint_type'], "lap_ft": t['lap'], "fy_ksi": t['fy'],
                } for t in win.spec.layout()]).assign(
                    total_length_ft=round(win.spec.total_length, 3),
                    embedment_ft=win.spec.embedment,
                    taper_in_per_ft=round(win.spec.taper, 5)).to_csv(index=False)
                ce = st.columns(2)
                ce[0].download_button("Tube table (CSV) for PLS-POLE re-verification", tube_csv,
                                      file_name="recommended_tubes.csv")
                cons = {k_: (v_ if not isinstance(v_, tuple) else list(v_))
                        for k_, v_ in C.__dict__.items()}
                ce[1].download_button("Controls used (JSON)", json.dumps(cons, indent=2, default=str),
                                      file_name="constraints.json")
    except Exception as e:
        show_error(e)

# ── TAB 5: POLE VIEW ────────────────────────────────────────────────────────
with tab5:
    st.header("Pole View — interactive 3D model")
    st.caption("Three.js, not a static image. **Left-drag = rotate · right-drag = pan · "
               "mouse wheel = zoom to cursor · double-click a part = focus on it.** "
               "Use the toolbar inside the viewer for Fit, Iso / Transverse / Longitudinal / "
               "Top views, the focus list, zoom buttons and labels. Hover any tube, joint "
               "or attachment for its dimensions.")
    try:
        from pole_layout import build_layout, location_rows
        from pole_view_3d import build_scene, show_pole_viewer, FINISHES
        from style_b import tokens
        p = load_parsed(tmp_path)
        spec = build_spec(p)
        base = load_baseline(tmp_path)
        # If the optimizer has run for this file, show the recommended design
        # — not the baseline XML pole.
        R5 = st.session_state.get("opt_result")
        view_spec = spec
        if R5 and R5["file"] == tmp_path and R5["res"].get("winner") is not None:
            view_spec = R5["res"]["winner"].spec
            st.caption("Showing the **recommended design** from the optimizer run — "
                       "not the baseline XML pole. (The base plate shown is still the "
                       "one from the XML.)")
        L = build_layout(view_spec, base, p)

        finish = st.radio("Finish", ["galvanized", "weathering"],
                          format_func=lambda f: FINISHES[f]["label"],
                          horizontal=True,
                          help="Display only — PLS-POLE does not export a finish, and the "
                               "engine does not use one. Galvanized = silver-grey, "
                               "weathering steel = rust-brown.")
        scene = build_scene(L, tokens(), finish=finish)
        show_pole_viewer(scene, height=820)
        st.caption("Slip laps are amber. The dashed square at the ground line is the "
                   "ground plane; the ring and arrows show the PLS-POLE azimuth "
                   "(0° = transverse, 90° = longitudinal).")

        m = st.columns(4)
        m[0].metric("Height", f"{L.total_length:.2f} ft")
        m[1].metric("Above ground", f"{L.agl_height:.2f} ft")
        m[2].metric("Tubes", f"{len(L.tubes)}")
        m[3].metric("Slip joints", f"{len(L.slip_joints)}")
        st.subheader("Locations — tip to base")
        st.dataframe(pd.DataFrame(location_rows(L)), width="stretch", hide_index=True)
    except Exception as e:
        show_error(e)
