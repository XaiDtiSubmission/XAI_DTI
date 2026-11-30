#!/usr/bin/env python3
"""Draw the four v0.37 main figures from whitelisted saved aggregates only.

Run from any directory: python code/main_figures.py
All scientific inputs are under this release's inputs/ directory. No model,
sample, label, prediction, calibration payload or research code is read/run.
This is a display-only rendering; no estimates or statistics are recalculated.
"""
from __future__ import annotations

import csv
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch
from matplotlib.ticker import FixedLocator, FormatStrFormatter
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "inputs"
OUT = ROOT / "figures/main"
AUDIT = ROOT / "audit"
BLUE, TEAL, OCHRE, PURPLE, INK = "#173B57", "#007D80", "#B65A22", "#735B9A", "#243341"
GRID, PALE, EDGE = "#DCE3E8", "#F4F7F9", "#AEBCC6"
OPS = ("D", "P", "DP")
OPSTYLE = {"D": (BLUE, "o", "-"), "P": (TEAL, "s", "--"), "DP": (OCHRE, "^", "-.")}
FUNCTIONS = (r"$h_0$", r"$h_{\mathrm{aff}}$", r"$h_{\mathrm{1d}}$", r"$h_1$")
FSTYLE = [(BLUE, "o"), (OCHRE, "s"), (TEAL, "^"), (INK, "D")]
MM = 1 / 25.4
VALUE_FIELDS = "figure_id,panel,mark_or_cell,series,archive,member,member_sha256,line_or_json_pointer,field,complete_selection,raw_value,display_value,unit,value_status,verification,notes".split(",")
REVIEW_FIELDS = "figure_id,reference_png,revised_pdf,revised_png,editable_source,source_value_log,science_check,visual_check,pdf_font_line_dpi_check,caption_alt_check,final_sha256,reviewer,date,decision,notes".split(",")
LEDGER = []
REVIEWS = []
TEXT_BOXES = []
SOURCE_MAP = {
    "C01_SUMMARY.json": "data_s2/C01_SUMMARY.json",
    "C03_RISKS.json": "data_s2/C03_RISKS.json",
    "C03_CONTRASTS.json": "data_s2/C03_CONTRASTS.json",
    "B2_SUMMARY.jsonl": "data_s3/B2_SUMMARY.jsonl",
    "C05_DIAGNOSTIC.jsonl": "data_s4/C05_DIAGNOSTIC.jsonl",
}


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def source(relative):
    """Require local, nonsymlinked scientific input paths inside the package."""
    p = INPUT / relative
    if not p.resolve().is_relative_to(INPUT.resolve()) or p.is_symlink():
        raise ValueError(f"Input is not a local package file: {relative}")
    return p


def read_json(relative):
    return json.loads(source(relative).read_text(encoding="utf-8"))


def record(figure, panel, mark, series, archive, member, digest, location,
           field, selection, value, *, unit="pAffinity", display=None, notes=""):
    LEDGER.append(dict(zip(VALUE_FIELDS, (
        figure, panel, mark, series, archive, member, digest, location, field,
        json.dumps(selection, sort_keys=True, separators=(",", ":")), repr(value),
        (f"{value:.5f}" if display is None else display), unit,
        "exact_zero" if value == 0 else "saved_finite", "PASS_EXACT_SOURCE_VALUE", notes,
    ))))
    return value


def at_pointer(data, pointer):
    for part in pointer.strip("/").split("/"):
        data = data[int(part)] if isinstance(data, list) else data[part]
    return data


def collect_2_3():
    receipt = read_json("verification/figures_2_3_receipt.json")
    values = {"Fig2": {"A": [], "B": [], "C": [], "D": []}, "Fig3": {"A": [], "B": []}}
    for slot in receipt["saved_source_slots"]:
        member = slot["member"]
        payload = source("data/selected/" + SOURCE_MAP[member]).read_bytes()
        if sha(payload) != slot["member_sha256"]:
            raise ValueError(f"Source hash mismatch: {member}")
        loc = slot["location"]
        row = (json.loads(payload.splitlines()[loc["line"] - 1]) if isinstance(loc, dict)
               else at_pointer(json.loads(payload), loc))
        for key, value in slot["axes"].items():
            # The C01 summary stores its aggregation at a surrounding level.
            if key in row and row[key] != value:
                raise ValueError(f"Selector mismatch: {member}, {key}")
        fields = {}
        for field, expected in slot["saved_fields"].items():
            if row[field] != expected:
                raise ValueError(f"Saved value mismatch: {member}, {loc}, {field}")
            fields[field] = row[field]
        fig = "Fig" + slot["panel"][5]
        panel = slot["panel"][-1]
        values[fig][panel].append((slot, fields))
        if fig == "Fig2" and panel == "D":
            assert all(row[k] is None for k in ("n_plus", "n_minus", "n_zero", "N_e"))
    return values


def log_slot(fig, panel, slot, fields):
    out = []
    for field, value in fields.items():
        axes = slot["axes"]
        operation = axes.get("operation_layer", "")
        target = axes.get("function_id", axes.get("contrast_id", field))
        series = field if operation else target
        mark = f"{operation}:{field}" if operation else str(target)
        display = "0.0" if value == 0 else f"{value:.4f}"
        out.append(record(fig, panel, mark, series, slot["attachment"], slot["member"],
                          slot["member_sha256"], json.dumps(slot["location"]) if isinstance(slot["location"], dict) else slot["location"],
                          field, axes, value, display=display,
                          unit="dimensionless" if field.startswith("p_") else "pAffinity",
                          notes="Raw value controls mark geometry; displayed precision retained from v0.37." if fig == "Fig2" else "Raw value controls mark geometry; no rounded numeric annotation added."))
    return out


def collect_4():
    table = list(csv.DictReader(source("data/selected/Data_S7_path_followup/display_source_values.csv").open(encoding="utf-8")))
    payloads = {
        "Original": source("data/selected/data_s5/B1_SPAN.jsonl").read_bytes(),
        "Follow-up": source("data/selected/Data_S7_path_followup/span_summary.jsonl").read_bytes(),
    }
    lines = {k: v.splitlines() for k, v in payloads.items()}
    selected = [r for r in table if r["use"] in (
        "Fig. 4A–B / Table 2", "Results 3.4 / Fig. 4C", "Results 3.4 / Fig. 4D / Table 2")]
    assert len(selected) == 48
    by_key = {}
    for r in selected:
        name = r["panel"]
        assert sha(payloads[name]) == r["sha256"]
        row = json.loads(lines[name][int(r["line"]) - 1])
        opkey = "operation_layer" if name == "Original" else "operation"
        for k, v in {"arm": r["arm"], "seed_layer": r["seed_layer"],
                     "reference_scheme": r["reference_scheme"], "function_id": r["function_id"],
                     opkey: r["operation"], "lambda": float(r["lambda"]),
                     "endpoint_layer": r["endpoint_layer"]}.items():
            assert row[k] == v, (k, row[k], v)
        value = row
        for key in r["field"].split("."):
            value = value[key]
        assert value == float(r["full_precision"])
        key = (name, r["operation"], float(r["lambda"]), r["endpoint_layer"], r["function_id"], r["field"])
        if key in by_key:
            previous, previous_value = by_key[key]
            assert previous_value == value and previous["line"] == r["line"]
        by_key[key] = (r, value)
    assert len(by_key) == 46
    return by_key


def get4(data, panel, op, span, endpoint="KD_KI_EQUAL", function="q", field="Skill", panel_id="", mark=""):
    r, value = data[panel, op, span, endpoint, function, field]
    member = "B1_SPAN.jsonl" if panel == "Original" else "span_summary.jsonl"
    archive = "Additional_file_06_Data_S5.zip" if panel == "Original" else "Additional_file_08_Data_S7_path_followup.zip"
    selection = {k: r[k] for k in ("panel", "sources", "links", "arm", "seed_layer", "reference_scheme", "function_id", "operation", "lambda", "endpoint_layer")}
    return record("Fig4", panel_id, mark, panel, archive, member, r["sha256"],
                  "line " + r["line"], field, selection, value,
                  notes="Stored original frozen support; C q full-span and D pooled half-span repeat the corresponding A/B marks.")


def style():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
        "font.size": 8, "text.color": INK, "axes.labelcolor": INK,
        "axes.edgecolor": INK, "xtick.color": INK, "ytick.color": INK,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.65, "axes.axisbelow": True,
        "xtick.labelsize": 7.3, "ytick.labelsize": 7.8,
        "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "xtick.major.size": 3, "ytick.major.size": 3,
        "legend.frameon": False, "legend.fontsize": 7.3,
        "pdf.fonttype": 42, "ps.fonttype": 42,
        "mathtext.fontset": "custom", "mathtext.rm": "Arial", "mathtext.it": "Arial:italic",
        "mathtext.bf": "Arial:bold", "mathtext.fallback": "stixsans",
        "savefig.facecolor": "white", "figure.facecolor": "white",
        "hatch.linewidth": 0.6,
    })


def fig_text(fig, x, y, text, *, size=7.5, bold=False, **kw):
    t = fig.text(x, y, text, fontsize=size, weight="bold" if bold else "normal", **kw)
    TEXT_BOXES.append((fig, t))
    return t


def title(fig, x, y, text):
    return fig_text(fig, x, y, text, size=9.2, bold=True, va="bottom")


def clean(ax, axis="x"):
    ax.grid(axis=axis, color=GRID, linewidth=0.5)


def save(fig, n, height, note):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    # Explicit figure text must stay within the fixed, uncropped publication canvas.
    for f, t in TEXT_BOXES:
        if f is fig:
            box = t.get_window_extent(renderer).transformed(fig.transFigure.inverted())
            assert box.x0 >= -0.001 and box.x1 <= 1.001 and box.y0 >= -0.001 and box.y1 <= 1.001, (n, t.get_text(), box)
    path = OUT / f"Fig{n}"
    # Exclude wall-clock metadata so identical saved inputs produce identical PDFs.
    fig.savefig(path.with_suffix(".pdf"), metadata={"Title": f"Figure {n}", "Subject": "DTI v0.37 R1; display-only saved aggregates", "CreationDate": None, "ModDate": None})
    fig.savefig(path.with_suffix(".png"), dpi=300)
    with Image.open(path.with_suffix(".png")) as image:
        rgb = image.convert("RGB")
        rgb.save(path.with_suffix(".png"), dpi=(300, 300))
    REVIEWS.append(dict(zip(REVIEW_FIELDS, (
        f"Fig{n}", f"inputs/references/assets/Fig{n}.png", f"figures/main/Fig{n}.pdf", f"figures/main/Fig{n}.png",
        "code/main_figures.py", "audit/main_values.csv", "PASS_SAVED_FIELD_AND_SCOPE_CHECK",
        "PENDING_FINAL_SIZE_VISUAL_REVIEW", "VECTOR_PDF_EMBEDDED_TTF;PNG_RGB_300DPI;WIDTH_170MM",
        "UNCHANGED_V0_37_CAPTION_AND_ALT", sha(path.with_suffix(".pdf").read_bytes()),
        "Codex internal", "2026-11-30", "INTERNAL_REVIEW_PENDING", note + f" Fixed canvas 170 × {height} mm; minimum base label 7.2 pt; panel headings 9.2 pt.",
    ))))
    plt.close(fig)


def design_box(ax, x, y, w, h, head, lines, *, color=BLUE, headsize=8.1, body=7.35, step=0.019):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006,rounding_size=0.008",
                               linewidth=0.7, edgecolor=EDGE, facecolor=PALE))
    ax.plot([x + 0.013, x + w - 0.013], [y+h-0.043, y+h-0.043], color=color, linewidth=1.4, solid_capstyle="round")
    ax.text(x+0.013, y+h-0.016, head, size=headsize, color=color, weight="bold", va="top")
    for i, s in enumerate(lines):
        ax.text(x+0.013, y+h-0.055-i*step, s, size=body, va="top", linespacing=1.25)


def figure1():
    height = 188
    fig = plt.figure(figsize=(170*MM, height*MM))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set(xlim=(0,1), ylim=(0,1)); ax.axis("off")
    # The A card shows a single encoder pair feeding both heads within a fit.
    ax.text(.025,.975,"A  Fit the encoders and define the readout functions",size=9.2,weight="bold",va="top")
    design_box(ax,.025,.756,.237,.19,"Training roles",[
        "FIT: 46,140 label groups", "SELECT: 5,125 label groups", "SMILES and GINE", "Five fits per pipeline", "Freeze each fit's encoders"],step=.023)
    design_box(ax,.286,.756,.403,.19,"Shared representations within a fit",[],headsize=8.1)
    ax.add_patch(FancyBboxPatch((.312,.868),.35,.026,boxstyle="round,pad=.004",facecolor="white",edgecolor=BLUE,linewidth=.7))
    ax.text(.487,.881,"Original frozen drug + protein encoders",ha="center",va="center",size=7.2)
    for xx, label in ((.396,r"$h_0$: original"),(.579,r"$h_1$: refitted")):
        ax.annotate("",xy=(xx,.839),xytext=(.487,.865),arrowprops=dict(arrowstyle="-|>",color=BLUE,lw=.7,mutation_scale=7))
        ax.text(xx,.832,label,ha="center",va="top",size=7.7,weight="bold")
    ax.text(.487,.806,r"$h_1$: new initialization; same head architecture",ha="center",va="top",size=7.2)
    ax.text(.301,.785,r"Within each fit, $h_0$ and $h_1$ share the original frozen",va="top",size=7.2)
    ax.text(.301,.769,"drug and protein encoders.",va="top",size=7.2)
    design_box(ax,.713,.756,.262,.19,"FIT-only score comparators",[
        r"Affine map of $h_0$: $h_{\mathrm{aff}}$", r"Monotone map of $h_0$: $h_{\mathrm{1d}}$",
        r"Readout update $q=h_1-h_{\mathrm{aff}}$", r"Explain $h_1$ and $q$ separately"],headsize=7.7,step=.027)
    for xx in (.271,.699):
        ax.annotate("",xy=(xx+.009,.852),xytext=(xx-.009,.852),arrowprops=dict(arrowstyle="-|>",color=BLUE,lw=.9,mutation_scale=8))

    ax.text(.025,.729,"B  Evaluate prediction on development and external labels",size=9.2,weight="bold",va="top")
    design_box(ax,.025,.577,.459,.123,"Development prediction: full GATE",[
        "5,697 label groups; development exposure", r"$h_0$, $h_1$ and both fixed calibrators"],step=.026)
    design_box(ax,.516,.577,.459,.123,"External prediction: frozen-model Pack 01",[
        "5,000 label groups: Kd 1,000; Ki 4,000", "Same frozen models and FIT-only calibration", "Prediction transfer; no external XAI audit"],color=TEAL,headsize=7.8,step=.021)

    ax.text(.025,.551,"C  Compare exact finite responses with source projections",size=9.2,weight="bold",va="top")
    design_box(ax,.025,.412,.95,.111,"Complete observed-source support O_SRC",[
        "2,242 sources / 322,659 links; complete FIT row-uniform and protein-input-uniform references",
        r"Anchored $\bar q_I$ deletion; complete D / P / DP; zero response and fixed coordinate permutation"],step=.025)
    design_box(ax,.025,.241,.459,.143,"Original path panel",[
        "32 sources / 64 links", "Six measured displacement fractions", "33 sampled nodes: directional diagnostics", "Restricted reference; function-own zero response"],step=.022)
    design_box(ax,.516,.241,.459,.143,"Follow-up path panel",[
        "128 sources / 256 links; different source pairs", "Same six fractions and frozen functions", "Single-interior response estimate", "Restricted reference; function-own zero response"],color=TEAL,step=.022)

    ax.text(.025,.221,"D  Test candidate prioritization as a separate use",size=9.2,weight="bold",va="top")
    design_box(ax,.025,.08,.459,.118,"Original ranking panel",[
        "32 sources; 32 candidates per source", "4 or 8 exact response checks", "Gradient, distance and fixed-hash rankings"],color=PURPLE,step=.022)
    design_box(ax,.516,.08,.459,.118,"New-source ranking panel",[
        "32 sources; 32 candidates per source", "4 or 8 checks; same ranking comparisons", "Different source pairs"],color=PURPLE,step=.022)
    ax.text(.025,.064,"Both ranking panels use the uniform-without-replacement expectation.",size=7.2,va="top")
    ax.text(.025,.046,"All four path and ranking panels use development-exposed O_SRC support with disjoint source pair groups.",size=7.2,va="top")
    ax.text(.025,.028,"D = drug; P = protein; DP = joint displacement. Compounds, proteins and FIT donors may recur.",size=7.2,va="top")

    # Frozen design counts are annotations, not newly analyzed data.
    brief_rel = "briefs/01_正文图.md"
    brief = source(brief_rel).read_bytes()
    text = brief.decode()
    numeric = [("A","FIT",46140,"46,140","label groups"), ("A","SELECT",5125,"5,125","label groups"),
        ("A","fits_per_pipeline",5,"Five","fits"),("B","full_GATE",5697,"5,697","label groups"),
        ("B","Pack01",5000,"5,000","label groups"),("B","Pack01_Kd",1000,"1,000","label groups"),
        ("B","Pack01_Ki",4000,"4,000","label groups"),("C","complete_sources",2242,"2,242","sources"),
        ("C","complete_links",322659,"322,659","links"),("C","original_sources",32,"32","sources"),
        ("C","original_links",64,"64","links"),("C","followup_sources",128,"128","sources"),
        ("C","followup_links",256,"256","links"),("C","measured_spans_original",6,"Six","measured fractions"),
        ("C","measured_spans_followup",6,"six","measured fractions"),("C","sampled_grid_nodes",33,"33","sampled nodes"),
        ("D","original_ranking_sources",32,"32","sources"),("D","new_ranking_sources",32,"32","sources"),
        ("D","original_candidates_per_source",32,"32","candidates/source"),("D","new_candidates_per_source",32,"32","candidates/source"),
        ("D","response_budget_original_4",4,"4","checks"),("D","response_budget_original_8",8,"8","checks"),
        ("D","response_budget_new_4",4,"4","checks"),("D","response_budget_new_8",8,"8","checks")]
    for panel, field, value, display, unit in numeric:
        assert str(value) in text.replace(",", "") or value in (5,6)
        record("Fig1",panel,field,field,"not_applicable_design_summary",brief_rel,sha(brief),
               "section Fig. 1 / panel "+panel,field,{"scope":"original frozen design"},value,
               display=display,unit=unit,notes="Frozen design annotation; not a new result or retained-support count.")
    coverage = read_json("data/selected/methods_and_dictionaries/panel_coverage_v0_20.json")
    assert [r["values"]["selected_sources"] for r in coverage["path_rows"]] == [16,16,64,64]
    assert all(r["values"]["selected_sources"]==16 for r in coverage["ranking_rows"])
    ext = read_json("data/selected/external_prediction/external_evidence_receipt.json")
    assert ext["cohort"]["counts"] == {"N":5000,"Kd":1000,"Ki":4000,"common_input_rejections":0}
    save(fig,1,height,"Replaced the text-only encoder card with one shared encoder pair branching to h0/h1; preserved A–D and all seven evaluation panels, support units and development scope.")


def horizontal_points(ax, labels, values, styles, limits, ticks):
    pos = list(reversed(range(len(labels))))
    for y, value, (color, marker) in zip(pos, values, styles):
        ax.plot(value,y,marker=marker,color=color,ms=5.0,lw=0,zorder=3)
        ax.annotate(f"{value:.4f}",(value,y),xytext=(6,-2.5),textcoords="offset points",fontsize=7.5)
    ax.set_yticks(pos, labels)
    ax.set_ylim(-.5,len(labels)-.5);ax.set_xlim(*limits);ax.set_xticks(ticks)
    ax.xaxis.set_major_formatter(FormatStrFormatter("%.2f"))
    ax.set_xlabel("Mean absolute error (pAffinity)",fontsize=7.7,labelpad=6)
    ax.tick_params(axis="y",length=0,pad=5)
    clean(ax)


def horizontal_bars(ax, labels, values, colors, limits, ticks, xlabel, hatches=None):
    pos=list(reversed(range(len(labels))))
    for i,(y,value,color) in enumerate(zip(pos,values,colors)):
        if value==0:
            ax.plot(0,y,"o",color=PURPLE,ms=4,clip_on=False,zorder=4)
        else:
            ax.barh(y,value,height=.4,color=color,edgecolor="white",linewidth=.65,hatch=(hatches or [""]*len(values))[i],zorder=3)
        ax.annotate("0.0" if value==0 else f"{value:.4f}",(value,y),xytext=(6,-2.5),textcoords="offset points",fontsize=7.5)
    ax.set_yticks(pos,labels);ax.set_ylim(-.5,len(labels)-.5);ax.set_xlim(*limits);ax.set_xticks(ticks)
    ax.set_xlabel(xlabel,fontsize=7.7,labelpad=6);ax.tick_params(axis="y",length=0,pad=5);clean(ax)


def figure2(data):
    f=data["Fig2"]
    vals={p:sum([log_slot("Fig2",p,s,v) for s,v in f[p]],[]) for p in "ABCD"}
    fig=plt.figure(figsize=(170*MM,160*MM))
    fig_text(fig,.035,.968,"GINE · five-fit mean · equal Kd/Ki weights · original frozen support",size=7.7)
    fig_text(fig,.035,.944,"B–D: complete O_SRC, FIT row-uniform reference",size=7.5)
    title(fig,.035,.897,"A  Full GATE risks");fig_text(fig,.035,.873,"5,697 label groups · development support",size=7.4)
    title(fig,.545,.897,"B  Same-support risk gains");fig_text(fig,.545,.873,r"Calibrator risk minus $h_1$ risk",size=7.4)
    a=fig.add_axes([.13,.56,.335,.276]);b=fig.add_axes([.645,.56,.31,.276])
    horizontal_points(a,FUNCTIONS,vals["A"],FSTYLE,(.53,.591),[.54,.55,.56,.57,.58])
    horizontal_bars(b,[r"$J30_{\mathrm{aff}}$",r"$J30_{\mathrm{1d}}$"],vals["B"],[BLUE,OCHRE],(0,.062),[0,.02,.04,.06],"Risk gain (pAffinity)",["","///"])
    title(fig,.035,.465,"C  Same-support risks");fig_text(fig,.035,.441,"2,242 sources · complete O_SRC",size=7.4)
    title(fig,.545,.465,"D  Deletion-loss composition")
    c=fig.add_axes([.13,.095,.335,.305]);d1=fig.add_axes([.68,.285,.275,.115]);d2=fig.add_axes([.68,.095,.275,.12])
    horizontal_points(c,[*FUNCTIONS[:3],r"$h_1-\bar q_I$",FUNCTIONS[-1]],vals["C"],[*FSTYLE[:3],(PURPLE,"v"),FSTYLE[-1]],(.51,.591),[.52,.54,.56,.58])
    horizontal_bars(d1,[r"Positive $A_+$",r"Negative $A_-$"],vals["D"][:2],[TEAL,OCHRE],(0,.145),[0,.05,.1],"Loss magnitude (pAffinity)",["","///"])
    horizontal_bars(d2,[r"Positive $p_+$",r"Negative $p_-$",r"Exact-zero $p_0$"],vals["D"][2:],[TEAL,OCHRE,PURPLE],(0,.67),[0,.2,.4,.6],"Sign proportion (dimensionless)",["","///",""])
    save(fig,2,160,"Separated full-GATE and complete-source support; retained all 16 saved values, function markers, two independent D axes and the exact-zero proportion. All count fields remain null in source, not displayed as counts.")


def bar_axes(ax, ylabel, ylim, ticks=None):
    ax.set_xticks(range(3),OPS);ax.set_xlim(-.55,2.55);ax.set_ylim(*ylim)
    if ticks is not None:ax.set_yticks(ticks)
    ax.set_ylabel(ylabel,fontsize=7.7,labelpad=5);clean(ax,"y")


def figure3(data):
    a=[];b=[]
    for slot,fields in data["Fig3"]["A"]:
        a.append(log_slot("Fig3","A",slot,fields))
    for slot,fields in data["Fig3"]["B"]:
        b.append(log_slot("Fig3","B1/B2",slot,fields))
    assert all(r[1]<r[0]<r[2] and r[3]<0 for r in a)
    assert [r[-1] for r in b]==[0.,0.,0.]
    fig=plt.figure(figsize=(170*MM,148*MM))
    fig_text(fig,.035,.967,r"GINE $q$ · five-fit mean · equal Kd/Ki weights",size=7.7)
    fig_text(fig,.035,.943,"Original complete O_SRC · FIT row-uniform reference",size=7.5)
    title(fig,.035,.892,"A  Complete-operation controls")
    fig_text(fig,.115,.86,"Response errors",size=8.2,bold=True)
    fig_text(fig,.595,.86,r"Function-self signed Skill($q$)",size=8.2,bold=True)
    ax1=fig.add_axes([.115,.555,.36,.215]);ax2=fig.add_axes([.605,.555,.35,.215])
    keys=[("First-order error (E)",BLUE,""),("Zero-response error (B)",OCHRE,"///"),(r"Fixed permutation ($E_{\mathrm{perm}}$)",PURPLE,"xx")]
    for j,(_,color,hatch) in enumerate(keys):
        ax1.bar([i+(j-1)*.24 for i in range(3)],[r[j] for r in a],width=.22,color=color,hatch=hatch,edgecolor="white",linewidth=.6)
    bar_axes(ax1,"Mean absolute error (pAffinity)",(0,1.22),[0,.4,.8,1.2])
    ax1.legend(handles=[Patch(facecolor=c,edgecolor="white",hatch=h,label=l) for l,c,h in keys],loc="lower left",bbox_to_anchor=(-.025,1.03),fontsize=7.2,handlelength=1.7,labelspacing=.35,borderaxespad=0)
    for i,r in enumerate(a):
        c,m,_=OPSTYLE[OPS[i]]
        ax2.bar(i,r[3],width=.48,color=c,edgecolor="white",linewidth=.7,hatch=["","///","xx"][i])
    bar_axes(ax2,"Signed Skill (pAffinity)",(-.62,.0),[-.6,-.4,-.2,0])
    ax2.axhline(0,color=INK,lw=.9,clip_on=False)
    fig_text(fig,.605,.79,r"Skill($q$) = $B-E$",size=7.4)

    title(fig,.035,.455,"B  Helpful and harmful contributions")
    fig_text(fig,.115,.422,"B1  Total contributions",size=9.2,bold=True)
    fig_text(fig,.605,.422,"B2  Named harmful contributions",size=9.2,bold=True)
    ax3=fig.add_axes([.115,.09,.36,.215]);ax4=fig.add_axes([.605,.09,.35,.215])
    for j,(field,label,color,hatch) in enumerate([(0,r"Helpful ($P_{\mathrm{total}}$)",TEAL,""),(1,r"Harmful ($H_{\mathrm{total}}$)",OCHRE,"///")]):
        xs=[i+(j-.5)*.27 for i in range(3)];ys=[r[field] for r in b]
        ax3.bar(xs,ys,width=.245,color=color,hatch=hatch,edgecolor="white",linewidth=.6)
        ax3.plot(xs,ys,"o",color=color,ms=3.8,zorder=4)
    bar_axes(ax3,"Contribution (pAffinity)",(0,.72),[0,.2,.4,.6])
    ax3.legend(handles=[Patch(facecolor=TEAL,label=r"Helpful ($P_{\mathrm{total}}$)"),Patch(facecolor=OCHRE,hatch="///",edgecolor="white",label=r"Harmful ($H_{\mathrm{total}}$)")],loc="lower left",bbox_to_anchor=(-.025,1.04),fontsize=7.2,borderaxespad=0,labelspacing=.45)
    for j,(idx,color,hatch) in enumerate([(2,BLUE,""),(3,OCHRE,"///"),(4,TEAL,"")]):
        xs=[i+(j-1)*.24 for i in range(3)];ys=[r[idx] for r in b]
        if j<2:ax4.bar(xs,ys,width=.22,color=color,hatch=hatch,edgecolor="white",linewidth=.6)
        ax4.plot(xs,ys,"o",color=color,ms=4.1,clip_on=False,zorder=5)
    bar_axes(ax4,"Contribution (pAffinity)",(0,.4),[0,.1,.2,.3,.4])
    ax4.legend(handles=[Patch(facecolor=BLUE,label="C3  Direction error"),Patch(facecolor=OCHRE,hatch="///",edgecolor="white",label="C7  Harmful same-direction overshoot"),Line2D([0],[0],marker="o",linestyle="",color=TEAL,label="C1  False response: exact zero")],loc="lower left",bbox_to_anchor=(-.025,1.03),fontsize=7.2,borderaxespad=0,labelspacing=.35,handlelength=1.7)
    fig_text(fig,.115,.035,"D = drug; P = protein; DP = joint displacement. Circles in B mark stored contribution heights.",size=7.2)
    save(fig,3,148,"Retained 27 saved marks, B<E<E_perm for all operations, three negative function-self Skill values, and three individually visible exact C1 zero circles. C3/C7 remain approximation classes.")


def figure4(data):
    fig=plt.figure(figsize=(170*MM,154*MM))
    fig_text(fig,.035,.971,"GINE · five-fit mean · original frozen paths · restricted FIT row-uniform reference",size=7.5)
    op_handles=[Line2D([0],[0],color=c,marker=m,linestyle=ls,label=l,lw=1.15,ms=4) for l,(c,m,ls) in zip(("Drug (D)","Protein (P)","Joint (DP)"),OPSTYLE.values())]
    fig.legend(handles=op_handles,loc="upper center",bbox_to_anchor=(.54,.956),ncol=3,columnspacing=2.2,fontsize=7.5)
    title(fig,.115,.866,"A  Original path panel");title(fig,.605,.866,"B  Follow-up path panel")
    fig_text(fig,.115,.842,"32 sources / 64 links",size=7.3);fig_text(fig,.605,.842,"128 sources / 256 links",size=7.3)
    spans=(1/32,1/16,1/8,1/4,1/2,1)
    a=fig.add_axes([.115,.56,.36,.256]);b=fig.add_axes([.605,.56,.35,.256],sharey=a)
    for ax,name,pid in [(a,"Original","A"),(b,"Follow-up","B")]:
        for op,(c,m,ls) in OPSTYLE.items():
            ys=[get4(data,name,op,s,panel_id=pid,mark=f"{op}:lambda={s}") for s in spans]
            ax.plot(spans,ys,color=c,marker=m,linestyle=ls,lw=1.15,ms=4.0,mew=.7)
        ax.set_xscale("log",base=2);ax.set_xticks(spans,["1/32","1/16","1/8","1/4","1/2","1"])
        ax.set_xlim(.027,1.15);ax.set_ylim(-.65,.105);ax.set_yticks([-.6,-.4,-.2,0])
        clean(ax,"y");ax.axhline(0,color=INK,lw=.85)
        ax.set_xlabel(r"Measured displacement fraction, $\lambda$ (log$_2$)",fontsize=7.3,labelpad=6)
    a.set_ylabel(r"Skill($q$) (pAffinity)",fontsize=7.7);b.tick_params(labelleft=False)
    title(fig,.115,.453,"C  Full drug displacement");title(fig,.605,.453,"D  Half drug displacement")
    fig_text(fig,.115,.428,"Function-own Skill and paired differences",size=7.2)
    fig_text(fig,.605,.428,"Endpoints and equal-weight mean",size=7.2)
    c=fig.add_axes([.185,.185,.29,.215]);d=fig.add_axes([.70,.185,.255,.215])
    labels=[r"Skill($q$)",r"Skill($h_1$)",r"$\Delta$Skill$_{1,0}$",r"$\Delta$Skill$_{1,\mathrm{aff}}$"]
    for name,offset,fill in [("Original",.11,True),("Follow-up",-.11,False)]:
        values=[get4(data,name,"D",1,panel_id="C",mark="Skill(q)"),get4(data,name,"D",1,function="h1",panel_id="C",mark="Skill(h1)"),get4(data,name,"D",1,function="h1",field="h1_paired_differences.h0.DeltaSkill",panel_id="C",mark="DeltaSkill_1_0"),get4(data,name,"D",1,function="h1",field="h1_paired_differences.h_aff.DeltaSkill",panel_id="C",mark="DeltaSkill_1_aff")]
        for y,v,marker,color in zip([3,2,1,0],values,["o","o","D","D"],[BLUE,BLUE,PURPLE,PURPLE]):
            c.plot(v,y+offset,marker=marker,ms=4.7,mec=color,mfc=color if fill else "white",mew=1.0,lw=0,zorder=3)
        half=[get4(data,name,"D",.5,endpoint=e,panel_id="D",mark=e) for e in ("Kd","Ki","KD_KI_EQUAL")]
        for y,v in zip([2,1,0],half):
            d.plot(v,y+offset,marker="o",ms=4.7,mec=BLUE,mfc=BLUE if fill else "white",mew=1.0,lw=0,zorder=3)
    c.set_yticks([3,2,1,0],labels);c.set_xlim(-.28,.34);c.set_ylim(-.45,3.45);c.set_xticks([-.2,0,.2]);c.set_xlabel(r"Skill / paired $\Delta$Skill (pAffinity)",fontsize=7.3,labelpad=6)
    c.axhline(1.5,color=GRID,lw=.7)
    d.set_yticks([2,1,0],["Kd","Ki","Kd/Ki equal\n(pooled)"]);d.set_xlim(-.045,.045);d.set_ylim(-.45,2.45);d.set_xticks([-.04,-.02,0,.02,.04]);d.xaxis.set_major_formatter(FormatStrFormatter("%.2f"));d.set_xlabel(r"Skill($q$) (pAffinity)",fontsize=7.3,labelpad=6)
    for ax in (c,d):
        ax.tick_params(axis="y",length=0,pad=5);ax.spines["left"].set_visible(False);clean(ax);ax.axvline(0,color=INK,lw=.85)
    fig_text(fig,.115,.101,r"$\Delta$Skill$_{1,c}$ = Skill($h_1$) − Skill($c$); each function uses its own zero-response error.",size=7.2)
    handles=[Line2D([0],[0],marker="o",color=INK,linestyle="",mfc=INK,label="Original (32 sources / 64 links)",ms=4.5),Line2D([0],[0],marker="o",color=INK,linestyle="",mfc="white",label="Follow-up (128 sources / 256 links)",ms=4.5)]
    fig.legend(handles=handles,loc="lower center",bbox_to_anchor=(.54,.043),ncol=2,columnspacing=2.0,fontsize=7.2)
    fig_text(fig,.115,.027,"A–C and D pooled: equal Kd/Ki weights. Lines connect measured spans only.",size=7.2)
    save(fig,4,154,"Retained 50 plotted positions from 48 registered display records / 46 distinct source-field combinations: shared A/B axes, six measured fractions, 8 C points and 6 D points. Preserved endpoint reversal and each function's own zero benchmark.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figures", nargs="+", type=int, choices=(1,2,3,4), default=(1,2,3,4),
                        help="Render selected main figures; retain other artwork and ledger rows byte-for-byte.")
    args = parser.parse_args()
    selected = set(args.figures)
    OUT.mkdir(parents=True,exist_ok=True);AUDIT.mkdir(parents=True,exist_ok=True)
    style();values=collect_2_3();path_values=collect_4()
    if 1 in selected: figure1()
    if 2 in selected: figure2(values)
    if 3 in selected: figure3(values)
    if 4 in selected: figure4(path_values)
    for path, target in ((AUDIT/"main_values.csv", LEDGER), (AUDIT/"main_review.csv", REVIEWS)):
        if path.is_file() and selected != {1,2,3,4}:
            with path.open(encoding="utf-8", newline="") as f:
                target.extend(row for row in csv.DictReader(f) if int(row["figure_id"][3:]) not in selected)
            target.sort(key=lambda row: int(row["figure_id"][3:]))
    assert len([r for r in LEDGER if r["figure_id"]=="Fig2"])==16
    assert len([r for r in LEDGER if r["figure_id"]=="Fig3"])==27
    assert len([r for r in LEDGER if r["figure_id"]=="Fig4"])==50
    # Reuse a manual review only for the exact same reviewed output bytes.
    review_path = AUDIT / "main_technical_check.json"
    if review_path.is_file():
        reviewed = json.loads(review_path.read_text(encoding="utf-8"))
        for row in REVIEWS:
            key = row["figure_id"]
            evidence = reviewed.get("figures", {}).get(key, {})
            if (reviewed.get("status") == "PASS_INTERNAL_MAIN_FIGURE_REVIEW"
                    and evidence.get("pdf_sha256") == row["final_sha256"]
                    and evidence.get("png_sha256") == sha((ROOT / row["revised_png"]).read_bytes())):
                row["visual_check"] = "PASS_COLOR_PNG_AND_INDEPENDENT_PDF_GRAYSCALE_VIEW"
                row["decision"] = "PASS_INTERNAL"
    for path,fields,rows in [(AUDIT/"main_values.csv",VALUE_FIELDS,LEDGER),(AUDIT/"main_review.csv",REVIEW_FIELDS,REVIEWS)]:
        with path.open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    (AUDIT/"main_render_settings.json").write_text(json.dumps({"width_mm":170,"png_dpi":300,"fonts":["Arial","DejaVu Sans fallback"],"base_min_label_pt":7.2,"panel_heading_pt":9.2,"line_width_pt":{ "axes":.65,"grid":.5,"curve":1.15 },"palette":{"blue":BLUE,"teal":TEAL,"ochre":OCHRE,"purple":PURPLE,"ink":INK},"matplotlib":matplotlib.__version__,"Pillow":Image.__version__,"rendering_only":True,"new_statistics":False,"input_scope":"package-local inputs/ only; selected saved scalar aggregates and frozen design descriptions"},ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({"status":"RENDERED_FOR_VISUAL_REVIEW","figures":len(selected),"rendered_figure_ids":[f"Fig{n}" for n in sorted(selected)],"numeric_marks":{f:sum(r["figure_id"]==f for r in LEDGER) for f in ("Fig1","Fig2","Fig3","Fig4")}},ensure_ascii=False))


if __name__=="__main__":main()
