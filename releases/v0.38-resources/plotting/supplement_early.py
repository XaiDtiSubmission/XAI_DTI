#!/usr/bin/env python3
"""Redraw v0.37 S1–S7 using saved aggregate cells only.

No model, sample data, scientific arithmetic, statistics, or archived renderer
is executed. Float conversion and limits/offsets are presentation operations.
Run from any working directory with the packaged inputs beside code/.
"""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import string

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager, colors
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator, ScalarFormatter
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "inputs"
FIGURES = ROOT / "figures/supplement"
AUDIT = ROOT / "audit"
STAGE = AUDIT / "r2_early_stage"
R2_PLATES = {"S6G", "S1A", "S1B", "S2A", "S2B", "S7A", "S7B", "S7G"}
ACTIVE_PLATES = set(R2_PLATES)
SEEDS = [17, 29, 43, 71, 101, "MEAN5"]
SEED20 = ["seed_017", "seed_029", "seed_043", "seed_071", "seed_101", "MEAN5"]
SEED30 = [17, 29, 43, 71, 101, "MEAN5"]
SEED40 = ["17", "29", "43", "71", "101", "MEAN5"]
PALETTE = ["#173B57", "#007D80", "#B65A22", "#735B9A", "#74818A", "#243341"]
MARKERS = ["o", "s", "^", "v", "P", "D"]
POLICIES = ["FIT_ROW_UNIFORM", "FIT_PROTEIN_INPUT_UNIFORM"]
OPS = ["D", "P", "DP", "ALL3_EQUAL"]
OPLABELS = ["D", "P", "DP", "ALL3"]
FUNS = ["q", "h0", "h_aff", "h1"]
F4 = ["h0", "h_aff", "h_1d", "h1"]
F5 = ["h0", "h_aff", "h_1d", "h1_minus_bar_qI", "h1"]
Q = ["q0", "qD", "qP", "qI", "rD_obs", "rP_obs"]
QLABELS = [r"$q_0$", r"$q_D$", r"$q_P$", r"$q_I$", r"$r_D^{\mathrm{obs}}$", r"$r_P^{\mathrm{obs}}$"]
TARGETS = ["q", "q_bg", "q_nl"]
FUNLABELS = {"q": r"$q$", "q_bg": r"$q_{bg}$", "q_nl": r"$q_{nl}$",
             "h0": r"$h_0$", "h_aff": r"$h_{aff}$", "h_1d": r"$h_{1d}$",
             "h1": r"$h_1$", "h1_minus_bar_qI": r"$h_1-\bar{q}_I$"}
LOG_FIELDS = "figure_id,panel,mark_or_cell,series,archive,member,member_sha256,line_or_json_pointer,field,complete_selection,raw_value,display_value,unit,value_status,verification,notes".split(",")
REVIEW_FIELDS = "figure_id,reference_png,revised_pdf,revised_png,editable_source,source_value_log,science_check,visual_check,pdf_font_line_dpi_check,caption_alt_check,final_sha256,reviewer,date,decision,notes".split(",")
VALUES, REVIEWS, CELLS, DISPLAY_EXCEPTIONS = [], [], {}, {}
GEOMETRY = {}
FILES, JSON, ROWS, INDEX = {}, {}, {}, {}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_load(path):
    return json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":"))


def configure():
    try:
        font_manager.findfont("Arial", fallback_to_default=False)
        family = "Arial"
    except ValueError:
        family = "DejaVu Sans"
    plt.rcParams.update({
        "font.family": family, "font.size": 7.2, "axes.labelsize": 7.2,
        "axes.titlesize": 9, "xtick.labelsize": 7, "ytick.labelsize": 7,
        "legend.fontsize": 7, "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": .6, "lines.linewidth": .75, "patch.linewidth": .5,
        "text.color": "#243341", "axes.labelcolor": "#243341",
        "xtick.color": "#243341", "ytick.color": "#243341",
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "figure.facecolor": "white", "axes.facecolor": "white",
        "mathtext.fontset": "dejavusans", "axes.unicode_minus": True,
    })
    return family


def inputs():
    with (INPUTS / "index/data_members.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            name = Path(row["selected"]).name
            if name in {"C02_AMPLITUDES.json", "C02_REFERENCE.json", "C01_CASES.json", "C01_SUMMARY.json",
                        "C03_RISKS.json", "C03_CONTRASTS.json", "C03_REFERENCE.json", "B2_SUMMARY.jsonl",
                        "C05_DIAGNOSTIC.jsonl", "C05_CLASSES.jsonl", "C05_SOURCE_JOINT.jsonl",
                        "C05_PAIRED.jsonl", "C05_GAIN_GROUP.jsonl"}:
                path = INPUTS / row["selected"]
                assert path.is_file() and sha(path) == row["sha256"], name
                FILES[name] = row
                if path.suffix == ".jsonl":
                    ROWS[name] = [(i + 1, json.loads(line, parse_float=Decimal)) for i, line in enumerate(path.read_text().splitlines()) if line]
                else:
                    JSON[name] = json_load(path)
    assert len(FILES) == 13, list(FILES)
    with (INPUTS / "index/figure_catalog.csv").open(encoding="utf-8-sig", newline="") as f:
        return {r["figure_id"]: r for r in csv.DictReader(f)}


def saved(name, container=None, **selection):
    """Resolve exactly one saved row without aggregating or interpolating."""
    key = (name, container, canonical(selection))
    if key in INDEX:
        return INDEX[key]
    if name in ROWS:
        found = [(f"/line/{i}", r) for i, r in ROWS[name]
                 if all(k in r and type(r[k]) is type(v) and r[k] == v for k, v in selection.items())]
    else:
        rows = JSON[name][container]
        found = [(f"/{container}/{i}", r) for i, r in enumerate(rows)
                 if all(k in r and type(r[k]) is type(v) and r[k] == v for k, v in selection.items())]
    assert len(found) == 1, (name, container, selection, len(found))
    pointer, row = found[0]
    result = (name, pointer, row, selection)
    INDEX[key] = result
    return result


def direct(name, pointer, row, selection):
    return name, pointer, row, selection


def display(value, digits=3):
    if value is None:
        return "null"
    value = float(value)
    if value == 0:
        return "0"
    token = format(value, f".{digits}g")
    # Preserve three significant digits by default; compact redundant padding.
    token = re.sub(r"e([+-])0+(\d+)$", r"e\1\2", token).replace("e+", "e")
    if len(token) > 5 and "e" not in token:
        token = re.sub(r"^(-?)0\.", r"\1.", token)
    return token


def val(ref, field, fig, panel, mark, series, unit="pAffinity", notes="", annotation=False):
    name, pointer, row, selection = ref
    raw = row
    for part in field.split("/"):
        raw = raw[part]
    assert raw is None or (isinstance(raw, (int, Decimal)) and not isinstance(raw, bool)), (name, field, type(raw))
    source = FILES[name]
    qualified = {k: v for k, v in row.items() if k in {"status", "conditional_status", "harm_status", "cancellation_numeric_status", "evidence_tier", "numeric_target_id", "source_denominator_map", "source_denominators", "denominator_map", "source_denominator", "link_count"}}
    if raw is None:
        state = "SAVED_NULL"
    elif raw == 0:
        state = "SAVED_NUMBER_EXACT_ZERO"
    else:
        state = "SAVED_NUMBER"
    complete = dict(selection, endpoint_layer=selection.get("endpoint_layer", "KD_KI_EQUAL"))
    complete.setdefault("support", "whole_GATE_5697" if name.startswith("C01_") else "complete_original_O_SRC_2242_sources_322659_links")
    if name == "C02_REFERENCE.json":
        complete.update(reference_pair=POLICIES, difference_direction="FIT_PROTEIN_INPUT_UNIFORM_minus_FIT_ROW_UNIFORM")
    VALUES.append(dict(figure_id=fig, panel=panel, mark_or_cell=mark, series=str(series),
                       archive=source["archive"], member=source["member"], member_sha256=source["sha256"],
                       line_or_json_pointer=pointer, field=field,
                       complete_selection=canonical(complete),
                       raw_value="null" if raw is None else str(raw),
                       display_value=display(raw) if annotation else ("null" if raw is None else str(raw)), unit=unit,
                       value_status=state, verification="EXACT_SAVED_CELL_DIRECT_FLOAT_COORDINATE",
                       notes=canonical(dict(saved_qualification=qualified, display_only="categorical x-offset; no value aggregation", note=notes))))
    if annotation:
        CELLS[(fig, panel, mark)] = VALUES[-1]
    return float(raw) if raw is not None else math.nan


def ref20(name, container, arm, seed, policy=None, **extra):
    args = dict(arm=arm, seed_layer=seed, endpoint_layer="KD_KI_EQUAL", **extra)
    if policy:
        args["reference_scheme"] = policy
    return saved(name, container, **args)


def ref30(name, container, arm, seed, policy=None, **extra):
    return ref20(name, container, arm, seed, policy, target_id="q", **extra)


def ref40(name, arm, seed, **extra):
    args = dict(arm=arm, seed_layer=seed, endpoint_layer="KD_KI_EQUAL", **extra)
    if name == "B2_SUMMARY.jsonl":
        args.setdefault("policy_id", POLICIES[0])
    else:
        args.setdefault("reference_scheme", POLICIES[0])
    return saved(name, **args)


def base(fig_id, arm, title, rows=1, cols=1, height=None, policy=POLICIES[0], mean_only=False, support="O_SRC: 2,242 sources / 322,659 links", reference_label=None):
    if height is None:
        height = {1: 93, 2: 132, 3: 166, 4: 190}[rows]
    fig = plt.figure(figsize=(170 / 25.4, height / 25.4))
    fig.saved_figure_id = fig_id
    fig.suptitle(f"{fig_id}  |  {'GINE' if arm == 'G' else 'SMILES'}: {title}",
                 x=.075, y=1-4/height, ha="left", fontsize=10.2, fontweight="bold")
    pol = reference_label or {POLICIES[0]: "full FIT row-uniform", POLICIES[1]: "full protein-input-uniform", None: "complete reference comparison"}[policy]
    fig.text(.075, 1-12/height, f"{support} | Kd/Ki equal | {pol}", fontsize=7.1)
    if not mean_only:
        handles = [Line2D([], [], marker=m, color=c, linestyle="none", markersize=3.6 if i < 5 else 4.6,
                          markeredgewidth=.5, markerfacecolor="white" if i == 4 else c,
                          label=str(SEEDS[i]) if i < 5 else "MEAN5 (saved)")
                   for i, (c, m) in enumerate(zip(PALETTE, MARKERS))]
        fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(.062, 1-18/height), ncol=6,
                   frameon=False, handletextpad=.35, columnspacing=1.0, borderaxespad=0)
    else:
        fig.text(.075, 1-20/height, "Saved MEAN5 only; no reconstructed seed average", fontsize=7.1)
    axes = fig.subplots(rows, cols, squeeze=False)
    fig.subplots_adjust(left=.10 if cols < 4 else .085, right=.978, bottom=.16 if rows == 1 else .105,
                        top=1-31/height, wspace=.55 if cols >= 3 else .40,
                        hspace=.86 if rows >= 3 else .68)
    return fig, axes


def scatter(ax, x, y, seed_idx):
    offset = (seed_idx - 2.5) * (.075 if len(x) < 8 else .065)
    ax.scatter(np.asarray(x) + offset, y, s=18 if seed_idx == 5 else 10,
               marker=MARKERS[seed_idx], color=PALETTE[seed_idx], linewidths=.45,
               edgecolors="#FFFFFF" if seed_idx != 4 else PALETTE[seed_idx],
               facecolors="white" if seed_idx == 4 else PALETTE[seed_idx],
               zorder=8 if seed_idx == 5 else 4, clip_on=False)


def axis(ax, labels, title, values, unit=None, signed=False, risk=False, zero_only=False):
    ax.set_title(title, loc="left", fontsize=9, fontweight="bold", pad=5)
    ax.set_xticks(range(len(labels)), labels)
    ax.set_xlim(-.48, len(labels) - .52)
    ax.tick_params(length=2.5, width=.55, pad=2)
    ax.grid(axis="y", color="#DDE3E8", linewidth=.4, zorder=0)
    ax.set_axisbelow(True)
    finite = [v for v in values if math.isfinite(v)]
    assert finite, title
    lo, hi = min(finite), max(finite)
    if zero_only:
        assert lo == hi == 0
        ax.set_ylim(-1, 1)
        ax.set_yticks([0])
    elif signed:
        extent = max(abs(lo), abs(hi))
        extent = extent * 1.16 if extent else 1
        ax.set_ylim(-extent, extent)
        ax.axhline(0, color="#71808B", linewidth=.65, zorder=1)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    elif risk:
        width = hi - lo or max(abs(hi) * .05, .01)
        ax.set_ylim(lo - width * .16, hi + width * .16)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    else:
        ax.set_ylim(0, hi * 1.17 if hi > 0 else 1)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    if not zero_only:
        formatter = ScalarFormatter(useMathText=True)
        formatter.set_scientific(True)
        formatter.set_powerlimits((-2, 3))
        formatter.set_useOffset(False)
        ax.yaxis.set_major_formatter(formatter)
        ax.yaxis.get_offset_text().set_fontsize(7)
    if unit:
        ax.set_ylabel(unit, labelpad=2)


def finish(fig, fig_id, note, expected_marks):
    if fig_id not in ACTIVE_PLATES:
        plt.close(fig)
        return
    assert sum(r["figure_id"] == fig_id for r in VALUES) == expected_marks, (fig_id, expected_marks, sum(r["figure_id"] == fig_id for r in VALUES))
    fig.text(.075, .043, note, fontsize=7.1, color="#52616E", va="bottom")
    for ax in fig.axes:
        if not ax.axison:
            continue
        lo, hi = sorted(ax.get_ylim())
        ax.set_yticks([tick for tick in ax.get_yticks() if lo <= tick <= hi])
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width, height = fig.canvas.get_width_height()
    clipped, text_boxes = [], []
    for t in fig.findobj(matplotlib.text.Text):
        if not t.get_visible() or not t.get_text():
            continue
        b = t.get_window_extent(renderer)
        text_boxes.append(dict(text=t.get_text(), fontsize_pt=t.get_fontsize(),
                               bbox_pt=[round(v*72/fig.dpi, 4) for v in (b.x0,b.y0,b.x1,b.y1)]))
        if b.x0 < -.8 or b.y0 < -.8 or b.x1 > width + .8 or b.y1 > height + .8:
            clipped.append(t.get_text())
        if t.get_gid() == "saved_heat_cell":
            x, y = t.get_position()
            left = t.axes.transData.transform((x-.5, y))[0]
            right = t.axes.transData.transform((x+.5, y))[0]
            assert b.x0 >= left+.2 and b.x1 <= right-.2, (fig_id, "heat annotation exceeds cell", t.get_text())
    assert not clipped, (fig_id, clipped)
    for ax in fig.axes:
        if not ax.axison: continue
        ticks=[t.get_window_extent(renderer) for t in ax.get_xticklabels() if t.get_visible() and t.get_text()]
        assert all(a.x1 <= b.x0+.2 for a,b in zip(ticks,ticks[1:])), (fig_id,"x tick labels overlap")
    if fig_id == "S7G":
        for table in fig.findobj(matplotlib.table.Table):
            for cell in table.get_celld().values():
                t=cell.get_text().get_window_extent(renderer);b=cell.get_window_extent(renderer)
                assert t.x0 >= b.x0-.3 and t.x1 <= b.x1+.3 and t.y0 >= b.y0-.3 and t.y1 <= b.y1+.3, (fig_id,"table text exceeds cell",cell.get_text().get_text())
    GEOMETRY.setdefault(fig_id, {})["text_boxes"] = text_boxes
    GEOMETRY[fig_id]["canvas_pt"] = [v*72/fig.dpi for v in (width,height)]
    GEOMETRY[fig_id]["text_within_canvas"] = True
    if fig_id == "S6G":
        b4=fig.axes[3]
        for point in GEOMETRY[fig_id]["b4_points"]:
            point["canvas_coordinate_pt"]=[float(v*72/fig.dpi) for v in b4.transData.transform((point["x"],point["y"]))]
        GEOMETRY[fig_id]["b4_marker_area_pt2"] = 17
        GEOMETRY[fig_id]["b4_zero_marker_count"] = 11
    stem = Path(CATALOG[fig_id]["approved_png"]).stem
    png = STAGE / "figures" / f"{stem}.png"
    pdf = STAGE / "figures" / f"{stem}.pdf"
    fig.savefig(pdf, metadata={"Title": f"{fig_id}: saved v0.37 aggregate cells", "Author": "", "Subject": "Publication redraw; no new scientific computation"})
    fig.savefig(png, dpi=300)
    plt.close(fig)
    review_note = note
    if fig_id in DISPLAY_EXCEPTIONS:
        review_note += " DISPLAY ROUNDING EXCEPTION: " + canonical(DISPLAY_EXCEPTIONS[fig_id])
    REVIEWS.append(dict(figure_id=fig_id, reference_png="inputs/" + CATALOG[fig_id]["approved_png"],
                        revised_pdf=str((FIGURES / pdf.name).relative_to(ROOT)), revised_png=str((FIGURES / png.name).relative_to(ROOT)),
                        editable_source="code/supplement_early.py", source_value_log="audit/early_values.csv",
                        science_check=f"PASS: {expected_marks} saved marks; exact source selection and field",
                        visual_check="PENDING_ACTUAL_SIZE_AND_GRAYSCALE_REVIEW",
                        pdf_font_line_dpi_check="PDF Type42 configured; 170mm / 300dpi; font/metadata inspection pending",
                        caption_alt_check="v0.37 identities and group scope preserved; no scientific copy change proposed",
                        final_sha256=sha(pdf), reviewer="Codex; renderer and direct-value audit",
                        date="2026-11-30", decision="SAVED_DATA_AND_CANVAS_BOUNDS_PASS; VISUAL_REVIEW_PENDING",
                        notes=review_note))


def s1_s2():
    for arm, suffix in [("G", "A"), ("S", "B")]:
        for family in ["S1", "S2"]:
            fid = family + suffix
            metrics = ["M", "U", "signed_mean"] if family == "S1" else ["mean_delta", "mean_abs_delta", "strict_sign_flip_fraction"]
            names = ["M amplitude", "U amplitude", "Signed mean"] if family == "S1" else ["Signed difference", "Absolute difference", "Strict sign flip"]
            name = "C02_AMPLITUDES.json" if family == "S1" else "C02_REFERENCE.json"
            container = "functional" if family == "S1" else "complete_six_quantity_summaries"
            fig, axs = base(fid, arm, "component amplitudes" if family == "S1" else "complete-reference sensitivity", 3, 3,
                            policy=POLICIES[0] if family == "S1" else None)
            fig.subplots_adjust(bottom=.127)
            for a, target in enumerate(TARGETS):
                for b, field in enumerate(metrics):
                    ax = axs[a, b]
                    all_y = []
                    for j, seed in enumerate(SEED20):
                        yy = [val(ref20(name, container, arm, seed, POLICIES[0] if family == "S1" else None,
                                        target_id=target, quantity_id=q), field, fid, f"{target}/{field}", q, SEEDS[j],
                                  "fraction" if field == "strict_sign_flip_fraction" else "pAffinity") for q in Q]
                        all_y.extend(yy)
                        scatter(ax, range(6), yy, j)
                    panel_title = (f"{FUNLABELS[target]} | Strict sign-flip\nfraction"
                                   if family == "S2" and b == 2 else f"{FUNLABELS[target]} | {names[b]}")
                    axis(ax, QLABELS, panel_title, all_y,
                         signed=field in ["signed_mean", "mean_delta"])
            observed = r"$r_D^{\mathrm{obs}}$ and $r_P^{\mathrm{obs}}$"
            note = ("M/U are amplitudes, not label-risk gains. Units: pAffinity; signed means retain direction.\nObserved drug and protein responses are " + observed + "."
                    if family == "S1" else "Difference = protein-input-uniform − row-uniform. Observed responses: " + observed + ".\nLeft and middle columns are in pAffinity. The right column shows a unitless fraction (0–1).")
            finish(fig, fid, note, 324)
    for arm, suffix in [("G", "C"), ("S", "D")]:
        fid = "S1" + suffix
        fields = ["M_f", "U_f", "C_U_MINUS_M"]
        fig, axs = base(fid, arm, "basic-function amplitudes", 1, 3, height=105)
        for b, field in enumerate(fields):
            all_y = []
            for j, seed in enumerate(SEED20):
                yy = [val(ref20("C02_AMPLITUDES.json", "basic_amplitudes", arm, seed, POLICIES[0], function_id=f),
                          field, fid, field, f, SEEDS[j]) for f in F4]
                all_y.extend(yy)
                scatter(axs[0, b], range(4), yy, j)
            axis(axs[0, b], [FUNLABELS[f] for f in F4], ["M amplitude", "U amplitude", "Saved U − M"][b], all_y,
                 signed=field == "C_U_MINUS_M")
        finish(fig, fid, "Units: pAffinity. U − M is the saved cancellation difference; no subtraction is recomputed.", 72)


def s3():
    for arm, suf in [("G", "A"), ("S", "B")]:
        fid = "S3" + suf
        fig, axs = base(fid, arm, "whole-GATE risks and gains", 1, 2, height=102,
                        support="Whole GATE: 5,697 groups; development-exposed", policy=None,
                        reference_label="No donor-reference weighting")
        all_values = [[], []]
        for j, seed in enumerate(SEED20):
            if seed == "MEAN5":
                r = JSON["C01_SUMMARY.json"]["summary"][arm]
                rr = direct("C01_SUMMARY.json", f"/summary/{arm}", r, dict(arm=arm, seed_layer="MEAN5", endpoint_layer="KD_KI_EQUAL", support="whole_GATE"))
                ff = ["risks/" + f for f in F4]
            else:
                case = "formal_" + seed.split("_")[1] + "_" + arm
                r = JSON["C01_CASES.json"]["cases"][case]
                rr = direct("C01_CASES.json", "/cases/" + case, r, dict(case_id=case, arm=arm, seed_layer=seed, endpoint_layer="KD_KI_EQUAL", support="whole_GATE"))
                ff = [f + "/EBMAE" for f in F4]
            for k, fields in enumerate([ff, ["J_aff", "J_1d"]]):
                yy = [val(rr, f, fid, ["risks", "gains"][k], f, SEEDS[j]) for f in fields]
                all_values[k].extend(yy)
                scatter(axs[0, k], range(len(yy)), yy, j)
        axis(axs[0, 0], [FUNLABELS[f] for f in F4], "A  Saved risk (lower better)", all_values[0], "pAffinity", risk=True)
        axis(axs[0, 1], [r"$J_{aff}$", r"$J_{1d}$"], "B  Gain (positive better)", all_values[1], "pAffinity", signed=True)
        finish(fig, fid, "Whole-GATE comparison has no donor-reference axis. Categories are not a training trajectory.", 36)
    contrasts = ["J30_aff", "J30_1d", "C_I", "J30_minusI_aff", "J30_minusI_1d"]
    labels = [r"$J_{30,aff}$", r"$J_{30,1d}$", r"$C_I$", "After I\nvs aff", "After I\nvs 1d"]
    for arm, suf in [("G", "C"), ("S", "D")]:
        fid = "S3" + suf
        fig, axs = base(fid, arm, "complete-source risks and contrasts", 1, 2, height=108)
        all_y = [[], []]
        for j, seed in enumerate(SEED30):
            yy = [val(ref30("C03_RISKS.json", "rows", arm, seed, POLICIES[0], function_id=f), "risk", fid, "risks", f, SEEDS[j]) for f in F5]
            all_y[0].extend(yy); scatter(axs[0, 0], range(5), yy, j)
            yy = [val(ref30("C03_CONTRASTS.json", "rows", arm, seed, POLICIES[0], contrast_id=c), "difference", fid, "contrasts", c, SEEDS[j]) for c in contrasts]
            all_y[1].extend(yy); scatter(axs[0, 1], range(5), yy, j)
        axis(axs[0, 0], [FUNLABELS[f] for f in F5], "A  Same-source risk", all_y[0], "pAffinity", risk=True)
        axis(axs[0, 1], labels, "B  Saved signed contrasts", all_y[1], "pAffinity", signed=True)
        finish(fig, fid, "All contrasts are saved difference fields. Deletion object: " + r"$h_1-\bar{q}_I$" + " (reference-composed).", 60)


def s4():
    for arm, suf in [("G", "A"), ("S", "B")]:
        fid = "S4" + suf
        fig, axs = base(fid, arm, "deletion-loss sign composition", 1, 2, height=104)
        for b, fields in enumerate([["A_plus", "A_minus"], ["p_plus", "p_minus", "p_zero"]]):
            yy_all = []
            for j, seed in enumerate(SEED30):
                rr = ref30("C03_CONTRASTS.json", "secondary_composition", arm, seed, POLICIES[0])
                yy = [val(rr, field, fid, ["magnitudes", "mass"][b], field, SEEDS[j], "pAffinity" if b == 0 else "weight fraction") for field in fields]
                yy_all.extend(yy); scatter(axs[0, b], range(len(fields)), yy, j)
            axis(axs[0, b], ["A+", "A− magnitude"] if b == 0 else ["p+", "p−", "p0"],
                 ["A  Nonnegative part magnitudes", "B  Positive / negative / zero mass"][b], yy_all,
                 "pAffinity" if b == 0 else "Fraction (0–1)")
        finish(fig, fid, "Negative-part amplitude is nonnegative. Proportions retain the saved weighted denominator.", 30)
    refs = ["delta_CI", "delta_J30_minusI_aff", "delta_J30_minusI_1d"]
    for arm, suf in [("G", "C"), ("S", "D")]:
        fid = "S4" + suf
        fig, axs = base(fid, arm, "complete-reference sensitivity", 1, 3, height=109, policy=None)
        yy_all = [[], [], []]
        for j, seed in enumerate(SEED30):
            yy = [val(ref30("C03_REFERENCE.json", "risk_difference_views", arm, seed, None,
                            contrast_id=c, direction="sensitivity_minus_main"), "difference", fid, "risk-difference", c, SEEDS[j]) for c in refs]
            yy_all[0].extend(yy); scatter(axs[0, 0], range(3), yy, j)
            yy = [val(ref30("C03_REFERENCE.json", "M_I", arm, seed, pol), "value", fid, "M_I", pol, SEEDS[j]) for pol in POLICIES]
            yy_all[1].extend(yy); scatter(axs[0, 1], range(2), yy, j)
            yy = [val(ref30("C03_REFERENCE.json", "D_ref", arm, seed, None, policy_pair=POLICIES), "value", fid, "D_ref", "reference-distance", SEEDS[j])]
            yy_all[2].extend(yy); scatter(axs[0, 2], [0], yy, j)
        axis(axs[0, 0], [r"$\Delta C_I$", "Δ after I\nvs aff", "Δ after I\nvs 1d"], "A  Saved risk differences", yy_all[0], signed=True)
        axis(axs[0, 1], ["Row\nuniform", "Protein\nuniform"], r"B  $M_I$ amplitude", yy_all[1])
        axis(axs[0, 2], [r"$D_{ref}$"], "C  Reference distance", yy_all[2])
        finish(fig, fid, "A: protein-input-uniform − row-uniform. B/C: amplitudes / distance, not signed differences.\nUnits: original FR30 pAffinity scale; not the FR20 semantic reference view.", 36)


def s5():
    for fid, arm, policy in [("S5A", "G", POLICIES[0]), ("S5B", "G", POLICIES[1]), ("S5C", "S", POLICIES[0]), ("S5D", "S", POLICIES[1])]:
        fig, axs = base(fid, arm, "complete-operation controls", 4, 4, height=190, policy=policy)
        for a, fun in enumerate(FUNS):
            for b, field in enumerate(["E", "B", "E_perm", "Skill"]):
                yy_all = []
                for j, seed in enumerate(SEED40):
                    yy = [val(ref40("B2_SUMMARY.jsonl", arm, seed, function_id=fun, operation_layer=op, policy_id=policy),
                              field, fid, f"{fun}/{field}", op, SEEDS[j]) for op in OPS[:3]]
                    yy_all.extend(yy); scatter(axs[a, b], range(3), yy, j)
                axis(axs[a, b], OPS[:3], f"{FUNLABELS[fun]} | {field}", yy_all, signed=field == "Skill")
        finish(fig, fid, "Units: pAffinity. B is the function-specific zero-response error; E_perm is the fixed permutation control.\nSkill is signed. ALL3_EQUAL is saved separately and is not plotted in S5.", 288)


def s6():
    fields = ["E_diag_minus_saved", "Skill_diag_minus_saved", "max_abs_eps_replay_difference"]
    short = ["E re-read difference", "Skill re-read difference", "Maximum residual re-read difference"]
    for arm, suf in [("G", "A"), ("S", "B")]:
        fid = "S6" + suf
        fig, axs = base(fid, arm, "saved diagnostic re-read checks", 3, 4, height=177)
        for a, field in enumerate(fields):
            for b, fun in enumerate(FUNS):
                yy_all = []
                for j, seed in enumerate(SEED40):
                    yy = [val(ref40("C05_DIAGNOSTIC.jsonl", arm, seed, function_id=fun, operation_layer=op),
                              field, fid, f"{fun}/{field}", op, SEEDS[j], notes="Existing saved diagnostic reread; not a new validation experiment") for op in OPS]
                    assert all(v == 0 for v in yy)
                    yy_all.extend(yy); scatter(axs[a, b], range(4), yy, j)
                axis(axs[a, b], OPLABELS, f"{FUNLABELS[fun]} | " + ["ΔE", "ΔSkill", "Δresidual"][a], yy_all, zero_only=True)
        finish(fig, fid, "All 288 plotted saved values are exact zero. No perturbation, replay, inference, or residual was recomputed.\nRows: E, Skill, maximum residual re-read differences (pAffinity). ALL3 = saved ALL3_EQUAL.", 288)
    for arm, suf, field in [("G", "C", "M"), ("S", "D", "M"), ("G", "E", "H"), ("S", "F", "H")]:
        fid = "S6" + suf
        fig, axs = base(fid, arm, "diagnostic class mass" if field == "M" else "class-specific harmful magnitude", 4, 4, height=196)
        for a, fun in enumerate(FUNS):
            for b, op in enumerate(OPS):
                yy_all = []
                for j, seed in enumerate(SEED40):
                    yy = [val(ref40("C05_CLASSES.jsonl", arm, seed, function_id=fun, operation_layer=op, class_id=f"C{k}"),
                              field, fid, f"{fun}/{op}", f"C{k}", SEEDS[j], "weight mass" if field == "M" else "pAffinity") for k in range(8)]
                    yy_all.extend(yy); scatter(axs[a, b], range(8), yy, j)
                axis(axs[a, b], [f"C{k}" for k in range(8)], f"{FUNLABELS[fun]} | {OPLABELS[b]}", yy_all)
                for label in axs[a, b].get_xticklabels():
                    label.set_rotation(45); label.set_ha("right")
        finish(fig, fid, ("M = weight mass (0–1). " if field == "M" else "H = nonnegative harmful magnitude (pAffinity). ") + "C0–C7 retain original order; ALL3 = saved ALL3_EQUAL.\nC1: false response; C3: wrong direction; C7: harmful same-direction overshoot. Class definitions: Supplement S5.1.", 768)
    fid = "S6G"
    fig, axs = base(fid, "G", "q diagnostic decomposition", 2, 2, height=145, mean_only=True)
    configs = [("B1", ["P_total", "H_total"], ["Helpful P", "Harmful H"], ["#007D80", "#B65A22"]),
               ("B2", ["H_direction", "H_overshoot", "H_false_response"],
                ["C3 wrong direction", "C7 overshoot", "C1 false response (exact zero)"], ["#173B57", "#B65A22", "#007D80"])]
    for ax, (panel, fields, labels, panel_colors) in zip(axs[0], configs):
        width = .72 / len(fields)
        yy_all = []
        for i, field in enumerate(fields):
            yy = [val(ref40("C05_DIAGNOSTIC.jsonl", "G", "MEAN5", function_id="q", operation_layer=op),
                      field, fid, panel, op, field) for op in OPS[:3]]
            xx = np.arange(3) + (i - (len(fields) - 1) / 2) * width
            exact_zero = panel == "B2" and field == "H_false_response"
            ax.bar(xx, yy, width=width, color=panel_colors[i], hatch=["", "//", ""][i], edgecolor="#243341",
                   label="_nolegend_" if exact_zero else labels[i])
            ax.scatter(xx, yy, marker="o", s=10, color=panel_colors[i], edgecolors="white", linewidths=.45, zorder=4,
                       clip_on=False, label=labels[i] if exact_zero else "_nolegend_")
            yy_all.extend(yy)
        axis(ax, OPS[:3], panel + ("  Helpful / harmful" if panel == "B1" else "  Harm components"), yy_all, "pAffinity")
        ax.legend(frameon=True, framealpha=1, facecolor="white", edgecolor="none", fontsize=7, loc="upper left", ncol=1 if len(fields) == 3 else 2,
                  columnspacing=.6, handlelength=1.2, borderaxespad=0)
    yy_all = []
    for i, field in enumerate(["Skill_diag", "Skill_saved"]):
        yy = [val(ref40("C05_DIAGNOSTIC.jsonl", "G", "MEAN5", function_id="q", operation_layer=op), field, fid, "B3", op, field) for op in OPS[:3]]
        axs[1, 0].scatter(np.arange(3) + (i - .5) * .1, yy, color=PALETTE[i], marker=["o", "D"][i], s=20,
                          label=["Diagnostic", "Saved"][i], facecolors="white" if i else PALETTE[i], linewidths=.7)
        yy_all.extend(yy)
    axis(axs[1, 0], OPS[:3], "B3  Matched Skill values", yy_all, "pAffinity", signed=True)
    axs[1, 0].legend(frameon=False, fontsize=7, loc="upper left", ncol=2, borderaxespad=0)
    yy_all, b4_points = [], []
    for i, op in enumerate(OPS[:3]):
        yy = [val(ref40("C05_CLASSES.jsonl", "G", "MEAN5", function_id="q", operation_layer=op, class_id=f"C{k}"),
                  "M", fid, "B4", f"C{k}", op, "weight mass") for k in range(8)]
        xx = np.arange(8) + (i - 1) * .22
        axs[1, 1].scatter(xx, yy, color=PALETTE[i], marker=["o", "s", "^"][i], s=17,
                           edgecolors="white", linewidths=.6, label=op, zorder=8, clip_on=False)
        b4_points.extend(dict(operation=op, class_id=f"C{k}", x=float(x), y=y,
                              marker=["o", "s", "^"][i]) for k,(x,y) in enumerate(zip(xx,yy)))
        yy_all.extend(yy)
    axis(axs[1, 1], [f"C{k}" for k in range(8)], "B4  Class mass M", yy_all, "Weighted mass (unitless)")
    b4 = axs[1, 1]
    b4.set_ylim(-.025, b4.get_ylim()[1])
    b4.axhline(0, color="#71808B", linewidth=.65, zorder=1)
    p_c0 = next(p for p in b4_points if p["operation"] == "P" and p["class_id"] == "C0")
    b4.annotate(r"P × C0 = $9.09\times10^{-4}$", xy=(p_c0["x"],p_c0["y"]),
                xytext=(.35,.083), fontsize=7, color="#243341",
                arrowprops=dict(arrowstyle="-", color="#52616E", linewidth=.6,
                                connectionstyle="angle,angleA=0,angleB=90,rad=3"),
                ha="left", va="center", zorder=10)
    GEOMETRY[fid] = dict(b4_points=b4_points, b4_zero_count=sum(p["y"]==0 for p in b4_points),
                         b4_y_range=list(b4.get_ylim()),
                         p_c0_annotation=dict(raw_value=str(p_c0["y"]), displayed_value="9.09e-4", coordinate=[p_c0["x"],p_c0["y"]]))
    axs[1, 1].legend(frameon=False, fontsize=7, loc="upper left", ncol=3, borderaxespad=0)
    finish(fig, fid, "B1/B2 share the object and saved source with main Fig.3B. Harmful amplitude and class mass are different quantities.", 45)


def matrix_values(fid, arm, op, field, panel):
    matrix = np.zeros((3, 3))
    for a, g in enumerate([-1, 0, 1]):
        for b, skill in enumerate([-1, 0, 1]):
            rr = ref40("C05_SOURCE_JOINT.jsonl", arm, "MEAN5", operation_layer=op, gain_sign=g, Skill_diag_sign=skill)
            matrix[a, b] = val(rr, field, fid, panel, f"g={g};Skill={skill}", op,
                               "weight mass" if field == "source_mass" else "pAffinity",
                               notes="Unconditional full-denominator cell; conditional null does not replace saved zero contribution", annotation=True)
    return matrix


def heat(ax, matrix, field, vmax, title, left=False, bottom=False, audit_panel=None):
    if field == "source_mass":
        cmap = colors.LinearSegmentedColormap.from_list("early_mass", ["#FFFFFF", "#007D80"])
        norm = colors.Normalize(0, vmax if vmax else 1)
    else:
        cmap = colors.LinearSegmentedColormap.from_list("early_signed", ["#B65A22", "#FFFFFF", "#173B57"])
        norm = colors.TwoSlopeNorm(vmin=-vmax if vmax else -1, vcenter=0, vmax=vmax if vmax else 1)
    im = ax.pcolormesh(np.arange(4)-.5, np.arange(4)-.5, matrix,
                       cmap=cmap, norm=norm, shading="flat", rasterized=False)
    ax.set_xlim(-.5, 2.5); ax.set_ylim(2.5, -.5); ax.set_aspect("equal")
    ax.apply_aspect()
    ax.set_title(title, fontsize=9, fontweight="bold", pad=5)
    ax.set_xticks([0, 1, 2], ["−", "0", "+"])
    ax.set_yticks([0, 1, 2], ["−", "0", "+"])
    ax.tick_params(length=0, pad=2, labelsize=7)
    if left:
        ax.set_ylabel("g sign", fontsize=7, labelpad=1)
    if bottom:
        ax.set_xlabel("Full q Skill sign", fontsize=7, labelpad=2)
    for a in range(3):
        for b in range(3):
            rgba = cmap(norm(matrix[a, b]))
            lum = .2126 * rgba[0] + .7152 * rgba[1] + .0722 * rgba[2]
            token = display(matrix[a, b])
            text = ax.text(b, a, token, ha="center", va="center", fontsize=7,
                    color="white" if lum < .50 else "#243341")
            text.set_gid("saved_heat_cell")
            renderer = ax.figure.canvas.get_renderer()
            cell_width = ax.transData.transform((b+.5, a))[0] - ax.transData.transform((b-.5, a))[0]
            precision = 3
            if text.get_window_extent(renderer).width > cell_width-.4:
                precision = 2
                token = display(matrix[a, b], digits=2)
                text.set_text(token)
                entry = dict(panel=audit_panel, row_gain_sign=[-1, 0, 1][a],
                             column_Skill_sign=[-1, 0, 1][b], significant_digits=2,
                             reason="Three significant digits exceed actual heat-cell width at Arial 7 pt; compact exponent already applied")
                DISPLAY_EXCEPTIONS.setdefault(ax.figure.saved_figure_id, []).append(entry)
            assert precision == 3, (ax.figure.saved_figure_id, audit_panel, a, b, "R2 requires three significant digits")
            row = CELLS[(ax.figure.saved_figure_id, audit_panel, f"g={[-1, 0, 1][a]};Skill={[-1, 0, 1][b]}")]
            row["display_value"] = token
            qualification = json.loads(row["notes"])
            qualification["annotation_significant_digits"] = precision
            row["notes"] = canonical(qualification)
            bounds=[ax.transData.transform((x,y)) for x,y in [(b-.5,a-.5),(b+.5,a+.5)]]
            GEOMETRY.setdefault(ax.figure.saved_figure_id, {}).setdefault("heat_cells", []).append(dict(
                panel=audit_panel,gain_sign=[-1,0,1][a],Skill_sign=[-1,0,1][b],
                source_pointer=row["line_or_json_pointer"],field=row["field"],raw_value=row["raw_value"],
                displayed_value=token,significant_digits=precision,font_size_pt=7,
                normalization_range=[float(norm.vmin),float(norm.vmax)],
                mapped_rgba=[float(v) for v in rgba],
                cell_bbox_pt=[float(min(v[0] for v in bounds)*72/ax.figure.dpi),
                              float(min(v[1] for v in bounds)*72/ax.figure.dpi),
                              float(max(v[0] for v in bounds)*72/ax.figure.dpi),
                              float(max(v[1] for v in bounds)*72/ax.figure.dpi)],
                text_bbox_pt=[float(v*72/ax.figure.dpi) for v in text.get_window_extent(renderer).bounds]))
    for spine in ax.spines.values():
        spine.set_visible(True); spine.set_color("#DDE3E8"); spine.set_linewidth(.5)
    return im


def s7():
    fields = ["source_mass", "Skill_contribution", "gain_contribution"]
    for arm, suf in [("G", "A"), ("S", "B")]:
        fid = "S7" + suf
        fig, axs = base(fid, arm, "deletion g and full-q joint signs", 3, 4, height=180, mean_only=True)
        fig.subplots_adjust(left=.085, right=.885, bottom=.13, top=.825, wspace=.42, hspace=.7)
        for a, field in enumerate(fields):
            matrices = [matrix_values(fid, arm, op, field, f"{field}/{op}") for op in OPS]
            vmax = {"source_mass":1.0, "Skill_contribution":.45, "gain_contribution":.10}[field]
            for b, matrix in enumerate(matrices):
                im = heat(axs[a, b], matrix, field, vmax, OPLABELS[b] if a == 0 else "", left=b == 0, bottom=a == 2, audit_panel=f"{field}/{OPS[b]}")
            pos = axs[a, -1].get_position()
            cax = fig.add_axes([.915, pos.y0, .018, pos.height])
            cb = fig.colorbar(im, cax=cax)
            if cb.solids is not None: cb.solids.set_rasterized(False)
            cb.ax.tick_params(labelsize=7, width=.5, length=2, pad=2)
            cb.set_ticks([0,.5,1] if field == "source_mass" else [-vmax,0,vmax])
            cb.ax.set_title(["Source mass\n(unitless)", "Skill contribution\n(pAffinity)", "g contribution\n(pAffinity)"][a], fontsize=7, pad=5)
            fig.text(.015, pos.y0 + pos.height / 2, ["Source mass (unitless)", "Skill contribution (pAffinity)", "g contribution (pAffinity)"][a], rotation=90, va="center", ha="left", fontsize=7)
            GEOMETRY.setdefault(fid, {}).setdefault("color_ranges", {})[field] = [0,vmax] if field == "source_mass" else [-vmax,vmax]
        finish(fig, fid, "Rows: deletion g sign; columns: full-q Skill sign. Full-denominator mass / signed contributions.\nALL3 = saved ALL3_EQUAL. Exact zeros: 0; small nonzero cells retain scientific notation. Conditional results: saved tables.", 108)
    paired_fields = ["delta_E_saved", "delta_E_diag", "delta_B", "delta_P_total", "delta_H_total", "delta_Skill_diag", "residual_error", "residual_skill"]
    titles = ["Δ saved error", "Δ diagnostic error", "Δ zero-response B", "Δ helpful P", "Δ harmful H", "Δ diagnostic Skill", "Error residual", "Skill residual"]
    for fid, arm, comparator in [("S7C", "G", "h0"), ("S7D", "G", "h_aff"), ("S7E", "S", "h0"), ("S7F", "S", "h_aff")]:
        fig, axs = base(fid, arm, f"paired h1 − {comparator} ledger", 4, 2, height=185)
        for i, field in enumerate(paired_fields):
            ax = axs.flat[i]; yy_all = []
            for j, seed in enumerate(SEED40):
                yy = [val(ref40("C05_PAIRED.jsonl", arm, seed, comparator_id=comparator, operation_layer=op),
                          field, fid, field, op, SEEDS[j]) for op in OPS]
                yy_all.extend(yy); scatter(ax, range(4), yy, j)
            axis(ax, OPLABELS, f"{string.ascii_uppercase[i]}  {titles[i]}", yy_all, signed=True)
        finish(fig, fid, "All values are saved h1 − comparator fields (pAffinity). Residuals retain tiny signed values. ALL3 = saved ALL3_EQUAL.", 192)
    fid = "S7G"
    fig, axs = base(fid, "G", "q source-joint and g-sign margins", 2, 3, height=185, mean_only=True)
    fig.subplots_adjust(left=.10, right=.875, bottom=.43, top=.825, wspace=.6, hspace=.72)
    for a, field in enumerate(fields[:2]):
        matrices = [matrix_values(fid, "G", op, field, f"{field}/{op}") for op in OPS[:3]]
        vmax = {"source_mass":1.0, "Skill_contribution":.45}[field]
        for b, matrix in enumerate(matrices):
            im = heat(axs[a, b], matrix, field, vmax, OPS[b] if a == 0 else "", left=b == 0, bottom=a == 1, audit_panel=f"{field}/{OPS[b]}")
        pos = axs[a, -1].get_position(); cax = fig.add_axes([.915, pos.y0, .018, pos.height])
        cb = fig.colorbar(im, cax=cax); cb.ax.tick_params(labelsize=7, width=.5, length=2, pad=2)
        if cb.solids is not None: cb.solids.set_rasterized(False)
        cb.set_ticks([0,.5,1] if field == "source_mass" else [-vmax,0,vmax])
        cb.ax.set_title(["Source mass\n(unitless)", "Skill contribution\n(pAffinity)"][a], fontsize=7, pad=5)
        GEOMETRY.setdefault(fid, {}).setdefault("color_ranges", {})[field] = [0,vmax] if field == "source_mass" else [-vmax,vmax]
    table_ax = fig.add_axes([.075, .14, .88, .20]); table_ax.axis("off")
    headings = [f"g {sign}\n{label}\n{unit}" for sign in ["−", "0", "+"]
                for label,unit in [("Mass","(unitless)"),("Skill","(pAffinity)"),("g gain","(pAffinity)")]]
    rows = []
    for op in OPS[:3]:
        cells = []
        for sign in [-1, 0, 1]:
            rr = ref40("C05_GAIN_GROUP.jsonl", "G", "MEAN5", operation_layer=op, gain_sign=sign)
            for field in fields:
                v = val(rr, field, fid, "saved-g-sign-margins", f"g={sign};{field}", op,
                        "weight mass" if field == "source_mass" else "pAffinity", notes="Direct saved margin; not a sum of rounded heatmap annotations", annotation=True)
                cells.append(display(v))
        rows.append(cells)
    table = table_ax.table(cellText=rows, rowLabels=OPS[:3], colLabels=headings, loc="center", cellLoc="center", bbox=[0, 0, 1, 1])
    table.auto_set_font_size(False); table.set_fontsize(7)
    for (a, b), cell in table.get_celld().items():
        cell.set_edgecolor("#DDE3E8"); cell.set_linewidth(.5)
        if a == 0 or b == -1:cell.set_facecolor("#EEF2F5")
    table_ax.set_title("Saved g-sign marginal fields (full denominator)", fontsize=9, loc="left", fontweight="bold", pad=8)
    finish(fig, fid, "g is the per-source label-loss change after deleting the anchored component " + r"$\bar{q}_I$" + ". Skill concerns the full q.\nOperation labels match the corresponding full-q approximation; the anchored deletion object is fixed.\nMargins are saved fields, not reconstructed sums.", 81)


def main():
    global CATALOG, ACTIVE_PLATES
    parser = argparse.ArgumentParser()
    parser.add_argument("--plates", default="S6G,S1A,S1B,S2A,S2B,S7A,S7B,S7G", help="R2 early plate subset; only these staged assets are installed")
    args = parser.parse_args()
    ACTIVE_PLATES = set(args.plates.split(","))
    assert ACTIVE_PLATES and ACTIVE_PLATES <= R2_PLATES, ACTIVE_PLATES
    FIGURES.mkdir(parents=True, exist_ok=True); AUDIT.mkdir(parents=True, exist_ok=True)
    (STAGE / "figures").mkdir(parents=True, exist_ok=True)
    family = configure(); CATALOG = inputs()
    selected = {fid[:2] for fid in ACTIVE_PLATES}
    if selected.intersection({"S1", "S2"}):s1_s2()
    if "S3" in selected:s3()
    if "S4" in selected:s4()
    if "S5" in selected:s5()
    if "S6" in selected:s6()
    if "S7" in selected:s7()
    key = lambda r: tuple(r[k] for k in ("figure_id","panel","mark_or_cell","series"))
    fresh = [r for r in VALUES if r["figure_id"] in ACTIVE_PLATES]
    fresh_map = {key(r):r for r in fresh}
    assert len(fresh_map) == len(fresh)
    value_path = AUDIT / "early_values.csv"
    with value_path.open(encoding="utf-8",newline="") as f: old_values = list(csv.DictReader(f))
    old_keys = {key(r) for r in old_values if r["figure_id"] in ACTIVE_PLATES}
    assert old_keys == set(fresh_map), "R2 must retain every original target value slot"
    display_changes = []
    for row in old_values:
        if key(row) not in fresh_map: continue
        new = fresh_map[key(row)]
        for field in LOG_FIELDS:
            if field not in ("display_value","notes"):
                assert row[field] == new[field], (key(row),field,row[field],new[field])
        if row["display_value"] != new["display_value"]:
            display_changes.append(dict(figure_id=row["figure_id"],panel=row["panel"],mark_or_cell=row["mark_or_cell"],
                                        old=row["display_value"],new=new["display_value"]))
        row["display_value"],row["notes"] = new["display_value"],new["notes"]
        if row["figure_id"] == "S6G" and row["panel"] == "B4" and row["series"] == "P" and row["mark_or_cell"] == "C0":
            note=json.loads(row["notes"]);note["annotation_text"]="P × C0 = 9.09 × 10^-4"
            note["annotation_coordinate"]=[0,float(new["raw_value"])];row["notes"]=canonical(note)
    assert {r["figure_id"] for r in REVIEWS} == ACTIVE_PLATES
    for review in REVIEWS:
        for field in ("revised_pdf","revised_png"):
            destination = ROOT / review[field]
            shutil.copyfile(STAGE / "figures" / destination.name,destination)
    with value_path.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=LOG_FIELDS);writer.writeheader();writer.writerows(old_values)
    review_path=AUDIT/"early_review.csv"
    with review_path.open(encoding="utf-8",newline="") as f: old_reviews=list(csv.DictReader(f))
    reviewed={r["figure_id"]:r for r in REVIEWS}
    with review_path.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=REVIEW_FIELDS);writer.writeheader()
        writer.writerows(reviewed.get(r["figure_id"],r) for r in old_reviews)
    geometry_path=AUDIT/"r2_early_geometry.json"
    prior_geometry=json.loads(geometry_path.read_text()) if geometry_path.exists() else {}
    prior_geometry.update({k:v for k,v in GEOMETRY.items() if k in ACTIVE_PLATES})
    geometry_path.write_text(json.dumps(prior_geometry,ensure_ascii=False,indent=2)+"\n")
    render_path=AUDIT/"r2_early_render.json"
    prior_render=json.loads(render_path.read_text()) if render_path.exists() else {}
    completed=set(prior_render.get("plates",[]))|ACTIVE_PLATES
    changes={canonical(r):r for r in prior_render.get("display_changes",[])+display_changes}
    render_path.write_text(json.dumps(dict(plates=sorted(completed),
        saved_value_slots=sum(r["figure_id"] in completed for r in old_values),
        all_scientific_fields_identical=True,display_changes=list(changes.values()),
        stage="audit/r2_early_stage",geometry="audit/r2_early_geometry.json"),ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(dict(figures=len(REVIEWS), saved_marks=len(fresh), font=family,
                         matplotlib=matplotlib.__version__, numpy=np.__version__,
                         output="figures/supplement", audit="audit/early_values.csv"), indent=2))


if __name__ == "__main__":
    main()
