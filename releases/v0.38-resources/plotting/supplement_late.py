#!/usr/bin/env python3
"""Apply the eleven approved R2 late-supplement changes to saved aggregates.

Only package-local inputs/data/selected and inputs/index are opened. Scientific
number lexemes and nulls are copied into the sixteen-column mark audit. Float
casts, categorical offsets, colors and shared plotting limits are display only.
"""
from pathlib import Path
import csv
import gzip
import hashlib
import json
import math
import os
import sys
import tempfile
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR', tempfile.mkdtemp(prefix='dti-late-mpl-'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import MaxNLocator, ScalarFormatter

INPUT = ROOT / 'inputs'
FIG = ROOT / 'figures/supplement'
AUD = ROOT / 'audit'
SEEDS = ['17', '29', '43', '71', '101', 'MEAN5']
FUN = ['q', 'h0', 'h_aff', 'h1']
OPS = ['D', 'P', 'DP', 'ALL3_EQUAL']
OPLABEL = ['D', 'P', 'DP', 'ALL3']
POLICY = 'FIT_ROW_UNIFORM'
LAM = [1/32, 1/16, 1/8, 1/4, 1/2, 1]
LAMLABEL = ['1/32', '1/16', '1/8', '1/4', '1/2', '1']
CG = ['C3_DIRECTION', 'C7_SAME_SIGN_HARM', 'OTHER_C0_C1_C2_C4_C5_C6']
RG = ['SOURCE_ZERO_PROJECTION', 'REVERSAL_OBSERVED', 'NOT_OBSERVED_ON_GRID']
COLORS = ['#173B57', '#007D80', '#B65A22', '#735B9A', '#74818A', '#243341']
MARKERS = ['o', 's', '^', 'v', 'P', 'D']
LINES = ['-', '--', '-.', ':', (0, (3, 1, 1, 1)), '-']
OPCOLORS = ['#173B57', '#007D80', '#B65A22', '#735B9A']
TRACE, REVIEWS, SOURCES, TABLES = [], [], {}, {}
R2_LAYOUT = {}
R2_TARGETS = ['S11A','S11B','S15','S12C','S12D','S10A','S10B','S10C','S10D','S14','S13']
FIELDS = ['figure_id','panel','mark_or_cell','series','archive','member','member_sha256',
          'line_or_json_pointer','field','complete_selection','raw_value','display_value',
          'unit','value_status','verification','notes']
FILES = {'span':'data_s5/B1_SPAN.jsonl', 'curve':'data_s6/C07_CURVE.jsonl.gz',
         'path':'data_s6/C07_PATH.jsonl', 'readout':'data_s6/C07_READOUT.jsonl',
         'joint':'data_s6/C07_SAME_PATH_JOINT.jsonl'}


class Number(str):
    """Original JSON numeric token, retained without scientific recomputation."""


def init():
    for name in ['Arial.ttf', 'Arial Bold.ttf']:
        p = Path('/System/Library/Fonts/Supplemental') / name
        if p.exists():
            font_manager.fontManager.addfont(str(p))
    plt.rcParams.update({'font.family':['Arial','DejaVu Sans'], 'font.size':7.2,
        'axes.titlesize':9, 'axes.labelsize':7.2, 'xtick.labelsize':7,
        'ytick.labelsize':7, 'legend.fontsize':7, 'axes.spines.top':False,
        'axes.spines.right':False, 'axes.linewidth':.65, 'pdf.fonttype':42,
        'ps.fonttype':42, 'svg.fonttype':'none', 'figure.facecolor':'white',
        'axes.facecolor':'white', 'savefig.facecolor':'white', 'axes.unicode_minus':True,
        'hatch.linewidth':.45, 'text.color':'#243341', 'axes.labelcolor':'#243341',
        'xtick.color':'#243341', 'ytick.color':'#243341'})
    FIG.mkdir(parents=True, exist_ok=True); AUD.mkdir(parents=True, exist_ok=True)
    with (INPUT/'index/data_members.csv').open(encoding='utf-8-sig', newline='') as f:
        members = {r['selected']:r for r in csv.DictReader(f)}
    for sid, rel in FILES.items():
        path = INPUT/'data/selected'/rel
        meta = members['data/selected/'+rel]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest == meta['sha256'], rel
        SOURCES[sid] = meta
        index = {}
        opener = gzip.open if path.suffix == '.gz' else open
        with opener(path, 'rt', encoding='utf-8') as f:
            for line_no, line in enumerate(f,1):
                r = json.loads(line, parse_float=Number, parse_int=Number)
                if r.get('endpoint_layer') != 'KD_KI_EQUAL': continue
                r['_line'] = line_no; r['_sid'] = sid
                key = rowkey(r)
                assert key not in index, (sid,key)
                index[key] = r
        TABLES[sid] = index


def rowkey(r):
    return (r['arm'],r['reference_scheme'],str(r['seed_layer']),r['operation_layer'],
            r['function_id'],float(r['lambda']) if 'lambda' in r else None,
            int(r['k']) if 'k' in r else None,r.get('class_group_at_lambda1'),r.get('sampled_reversal_group'))


def row(sid, arm='G', policy=POLICY, seed='MEAN5', op='D', fn='q', lam=None, k=None, cg=None, rg=None):
    return TABLES[sid][(arm,policy,seed,op,fn,lam,k,cg,rg)]


def get(r, pointer):
    v = r
    for key in pointer.strip('/').split('/'):
        v = v[int(key)] if isinstance(v,list) else v[key]
    return v


def unit(field):
    return 'dimensionless weight mass' if field in ['M','qualification_mass','source_zero_mass','first_observed_reversal_mass_histogram'] else (
        'pAffinity per displacement-fraction parameter' if field in ['m','abs_m','u_conditional','C_readout_m','E_per_lambda','Skill_per_lambda'] else 'pAffinity')


def take(r, pointer, fid, panel, series, mark, display=None, extra=None):
    v = get(r,pointer); sid = r['_sid']; m = SOURCES[sid]
    sel = {'population':'original fixed development path: 32 sources / 64 links'}
    for key in ['arm','endpoint_layer','reference_scheme','seed_layer','function_id','operation_layer',
                'lambda','k','class_group_at_lambda1','sampled_reversal_group']:
        if key in r: sel[key] = str(r[key])
    if extra: sel.update(extra)
    raw = 'null' if v is None else str(v)
    status = 'SAVED_NULL' if v is None else 'SAVED_ZERO' if float(v)==0 else 'SAVED_NONZERO'
    metadata = {k:str(r[k]) for k in ['evidence_tier','qualification_status','conditional_status',
        'population_may_differ_across_functions','first_observed_reversal_is_not_continuous_boundary'] if k in r}
    leaf = pointer.strip('/').split('/')[-1]
    top = pointer.strip('/').split('/')[0]
    TRACE.append(dict(zip(FIELDS,[fid,panel,mark,series,m['archive'],m['member'],m['sha256'],
        str(r['_line']),pointer,json.dumps(sel,sort_keys=True,ensure_ascii=False),raw,
        raw if display is None else display,unit(top if top!='conditional' else leaf),status,
        'EXACT_SAVED_TOKEN_DIRECT_DISPLAY',json.dumps(metadata,sort_keys=True)])))
    return np.nan if v is None else float(v)


def values(rr, pointer, fid, panel, series, mode='points'):
    return [take(r,pointer,fid,panel,series,
        ('lambda='+str(r['lambda'])) if 'lambda' in r else ('k='+str(r['k'])) if 'k' in r else r['operation_layer']) for r in rr]


def legend(fig, mode='seeds', y=.925):
    if mode=='seeds':
        hh=[Line2D([],[],color=COLORS[i],ls=LINES[i],marker=MARKERS[i],lw=1.3 if i==5 else .7,
                   ms=3,label='MEAN5 (saved)' if s=='MEAN5' else s) for i,s in enumerate(SEEDS)]
    else:
        hh=[Line2D([],[],color=OPCOLORS[i],marker=MARKERS[i],ls=LINES[i],lw=1,ms=3,label=op) for i,op in enumerate(OPS[:3])]
    fig.legend(handles=hh,frameon=False,ncol=len(hh),loc='upper left',bbox_to_anchor=(.115,y),
               fontsize=7,handlelength=1.6,columnspacing=1.1,handletextpad=.4,borderaxespad=0)


def base(fid, title, arm='G', function=None, policy=POLICY, height=190, seeds=True):
    fig=plt.figure(figsize=(170/25.4,height/25.4))
    fig.text(.055,1-4/height,f'{fid}  |  {title}',ha='left',va='top',fontsize=10.2,fontweight='bold')
    ref='restricted row-uniform' if policy==POLICY else 'restricted protein-input-uniform'
    model='GINE' if arm=='G' else 'SMILES'
    fig.text(.055,1-12/height,f'{model}'+(' / '+function if function else '')+'  ·  original fixed development path: 32 sources / 64 links',fontsize=7.2)
    fig.text(.055,1-16/height,f'Equal Kd/Ki  ·  {ref} reference'+('  ·  saved MEAN5' if not seeds else ''),fontsize=7.2)
    if seeds:legend(fig,y=1-20/height)
    return fig


def footer(fig, lines):
    height=fig.get_figheight()*25.4
    top_mm=6.5+4*(len(lines)-1)
    for i,line in enumerate(lines):fig.text(.055,(top_mm-4*i)/height,line,fontsize=7,va='top')


def op_label(op):
    return 'ALL3' if op=='ALL3_EQUAL' else op


def axes_grid(fig,nr,nc,top=.865,bottom=.15,left=.14,right=.975):
    aa=fig.subplots(nr,nc,squeeze=False)
    # Reserve an actual 31 mm header band; text/legend spacing must not shrink
    # when a compact one- or two-row figure uses a shorter physical page.
    top=min(top,1-31/(fig.get_figheight()*25.4))
    fig.subplots_adjust(left=left,right=right,top=top,bottom=bottom,wspace=.38,hspace=.54)
    return aa


def clean(ax, zero=True):
    if zero:ax.axhline(0,color='#8D989F',lw=.6,zorder=0)
    ax.grid(axis='y',color='#DDE3E7',lw=.4);ax.set_axisbelow(True)
    ax.tick_params(axis='both',labelsize=7,pad=2,length=2.7,width=.6)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4,min_n_ticks=3))
    fmt=ScalarFormatter(useOffset=False,useMathText=False);fmt.set_powerlimits((-3,4));ax.yaxis.set_major_formatter(fmt)
    ax.yaxis.get_offset_text().set_fontsize(7)


def shared_row(aa, i, nonnegative=False, mass=False):
    if mass:
        lo,hi=-.04,1.05
    else:
        yy=[]
        for ax in aa[i]:
            for line in ax.lines:
                if line.get_gid()=='data': yy.extend(float(v) for v in line.get_ydata() if np.isfinite(v))
            for col in ax.collections:
                for xy in col.get_offsets():
                    if np.isfinite(xy[1]):yy.append(float(xy[1]))
        lo=min([0]+yy);hi=max([0]+yy);span=max(hi-lo,abs(hi)*.1,1e-8)
        lo-=span*.08;hi+=span*.1
        if nonnegative:lo=-span*.035
    for ax in aa[i]:ax.set_ylim(lo,hi)


def plot_line(ax,xx,yy,index=5,label=None, sparse=False):
    line=ax.plot(xx,yy,color=COLORS[index],marker=MARKERS[index],ls=LINES[index],
        lw=1.25 if index==5 else .65,ms=(2.6 if index==5 else 2) if sparse else (2 if index==5 else 1.5),
        markeredgewidth=.35,zorder=6 if index==5 else 3,label=label)[0]
    line.set_gid('data')
    for x,y in zip(xx,yy):
        if not np.isfinite(y):ax.plot([x],[.035],marker='x',color=COLORS[index],ms=3,lw=0,
            transform=ax.get_xaxis_transform(),clip_on=False)


def span_axis(ax,bottom,log2_label=False):
    ax.set_xscale('log',base=2);ax.set_xlim(LAM[0]*.88,1.12)
    ax.set_xticks(LAM,LAMLABEL if bottom else ['']*6)
    if bottom:ax.set_xlabel('Measured span λ\n(log₂ scale)' if log2_label else 'Measured span λ',fontsize=7.2,labelpad=3)
    clean(ax)


def finish(fig,fid,notes,expected):
    fig.canvas.draw();renderer=fig.canvas.get_renderer();ww,hh=fig.canvas.get_width_height()
    bad=[]
    for t in fig.findobj(matplotlib.text.Text):
        if t.get_visible() and t.get_text():
            bb=t.get_window_extent(renderer)
            if bb.x0<-.5 or bb.y0<-.5 or bb.x1>ww+.5 or bb.y1>hh+.5:bad.append(t.get_text())
    assert not bad,(fid,'text outside canvas',bad)
    # Check every joint number against its own vector cell, using the actual
    # font renderer at the fixed physical size. This is a layout check only.
    cell_checks=[]
    for ax in fig.axes:
        for t in ax.texts:
            if t.get_gid()!='joint-value':continue
            x,y=t.get_position();bb=t.get_window_extent(renderer)
            p0=ax.transData.transform((x-.5,y-.5));p1=ax.transData.transform((x+.5,y+.5))
            lo=np.minimum(p0,p1);hi=np.maximum(p0,p1)
            assert bb.x0>=lo[0]-.1 and bb.x1<=hi[0]+.1 and bb.y0>=lo[1]-.1 and bb.y1<=hi[1]+.1,(fid,'cell text overflow',t.get_text())
            cell_checks.append({'text':t.get_text(),'inside_cell':True,'text_color':t.get_color()})
    R2_LAYOUT[fid]={'width_mm':fig.get_figwidth()*25.4,'height_mm':fig.get_figheight()*25.4,
        'minimum_visible_font_pt':min(t.get_fontsize() for t in fig.findobj(matplotlib.text.Text) if t.get_visible() and t.get_text()),
        'all_text_inside_canvas':True,'joint_cells':cell_checks,
        'axes':[{'ylabel':ax.get_ylabel(),'xlabel':ax.get_xlabel(),'ylim':list(ax.get_ylim()),
                 'ytick_labels':[t.get_text() for t in ax.get_yticklabels()]} for ax in fig.axes],
        'visible_text':[t.get_text() for t in fig.findobj(matplotlib.text.Text) if t.get_visible() and t.get_text()]}
    stem='fig-s9d' if fid=='S9D' else fid
    fig.savefig(FIG/(stem+'.pdf'),format='pdf',metadata={'Title':fid+' | v0.37 saved aggregates','Creator':'DTI figure refinement R2; static rendering only'})
    fig.savefig(FIG/(stem+'.png'),format='png',dpi=300)
    with Image.open(FIG/(stem+'.png')) as image:
        image.convert('RGB').save(FIG/(stem+'.png'),dpi=(300,300))
    plotted=[r for r in TRACE if r['figure_id']==fid]
    assert len(plotted)==expected,(fid,len(plotted),expected)
    REVIEWS.append({'figure_id':fid,'reference_png':'inputs/references/assets/supplement/'+stem+'.png',
        'revised_pdf':'figures/supplement/'+stem+'.pdf','revised_png':'figures/supplement/'+stem+'.png',
        'editable_source':'code/supplement_late.py','source_value_log':'audit/late_values.csv',
        'science_check':'PASS_DIRECT_SAVED_TOKEN_BINDING','visual_check':'PENDING_ACTUAL_REVIEW',
        'pdf_font_line_dpi_check':'PENDING_TECHNICAL_REVIEW','caption_alt_check':'SEMANTICS_PRESERVED_v0.37',
        'final_sha256':'','reviewer':'Codex static redraw and readback','date':'2026-11-30',
        'decision':'PENDING_VISUAL_AND_TECHNICAL_QA','notes':notes+f'; {len(plotted)} saved value slots; no new statistics'})
    plt.close(fig)
    print(fid,len(plotted),'saved slots',flush=True)


def s8(fid,arm,policy):
    fig=base(fid,'Function-self Skill',arm,policy=policy)
    aa=axes_grid(fig,4,3)
    for i,fn in enumerate(FUN):
        for j,op in enumerate(OPS[:3]):
            ax=aa[i,j]
            for si,seed in enumerate(SEEDS):
                rr=[row('span',arm,policy,seed,op,fn,lam=l) for l in LAM]
                yy=values(rr,'/Skill',fid,f'{fn}/{op}',seed);plot_line(ax,LAM,yy,si,sparse=True)
            span_axis(ax,i==3)
            if i==0:ax.set_title(op,fontweight='bold')
            if j==0:ax.set_ylabel(fn+'\nSkill (pAffinity)')
        shared_row(aa,i)
    footer(fig,['q = h1 − h_aff; each function uses its own zero-response baseline B.',
        'Five individual fits and saved MEAN5; lines connect six measured spans only.'])
    finish(fig,fid,'Four functions × three operations; row-wise common y-scale; exact negative values retained',432)


def s9pair(fid,arm):
    fig=base(fid,'Paired Skill contrasts',arm,height=135)
    aa=axes_grid(fig,2,3,top=.82,bottom=.22)
    for i,comp in enumerate(['h0','h_aff']):
        for j,op in enumerate(OPS[:3]):
            for si,seed in enumerate(SEEDS):
                rr=[row('span',arm,seed=seed,op=op,fn='h1',lam=l) for l in LAM]
                yy=values(rr,f'/h1_paired_differences/{comp}/DeltaSkill',fid,f'h1−{comp}/{op}',seed)
                plot_line(aa[i,j],LAM,yy,si,sparse=True)
            span_axis(aa[i,j],i==1)
            if i==0:aa[i,j].set_title(op,fontweight='bold')
            if j==0:aa[i,j].set_ylabel('h1 − '+comp+'\nΔSkill (pAffinity)')
        shared_row(aa,i)
    footer(fig,['Paired contrasts use matched links, spans, operations and weights.',
        'ΔSkill is not function-self Skill; saved differences are not recomputed.'])
    finish(fig,fid,'Two paired-comparator rows × three operations; shared y-scale within row',216)


def s9c():
    fid='S9C';fig=base(fid,'Saved span-normalized q quantities',function='q',height=105,seeds=False)
    aa=axes_grid(fig,1,2,top=.76,bottom=.28,left=.13)
    for i,(field,label) in enumerate([('E_per_lambda','E / λ'),('Skill_per_lambda','Signed Skill(q) / λ')]):
        ax=aa[0,i]
        for j,op in enumerate(OPS[:3]):
            rr=[row('span',op=op,lam=l) for l in LAM]
            yy=values(rr,'/'+field,fid,label,op)
            line=ax.plot(LAM,yy,color=OPCOLORS[j],marker=MARKERS[j],ls=LINES[j],lw=1,ms=3,label=op)[0];line.set_gid('data')
        span_axis(ax,True);ax.set_title(label,fontweight='bold');ax.set_ylabel('pAffinity / displacement fraction')
    legend(fig,'ops',y=.795)
    footer(fig,['Direct saved E_per_lambda and Skill_per_lambda; no new normalization.',
        'Six measured spans; these curves do not define a reliability radius.'])
    finish(fig,fid,'Two distinct normalized fields; signed Skill retained',36)


def s9d():
    fid='S9D';fig=base(fid,'Approximation and zero-response errors',function='q',height=105,seeds=False)
    aa=axes_grid(fig,1,3,top=.76,bottom=.28,left=.12)
    for j,op in enumerate(OPS[:3]):
        ax=aa[0,j]
        for i,field in enumerate(['E','B']):
            rr=[row('span',op=op,lam=l) for l in LAM]
            yy=values(rr,'/'+field,fid,op,field)
            line=ax.plot(LAM,yy,color=OPCOLORS[i],marker=MARKERS[i],ls=LINES[i],lw=1,ms=3)[0];line.set_gid('data')
        span_axis(ax,True);ax.set_title(op,fontweight='bold')
        if j==0:ax.set_ylabel('E or B (pAffinity)')
    shared_row(aa,0)
    handles=[Line2D([],[],color=OPCOLORS[i],marker=MARKERS[i],ls=LINES[i],lw=1,label=label)
             for i,label in enumerate(['E: approximation error','B: zero-response error'])]
    fig.legend(handles=handles,frameon=False,loc='upper left',bbox_to_anchor=(.12,.805),ncol=2,fontsize=7)
    footer(fig,['B is also the mean finite-response magnitude: the error of a zero response.',
        'All panels share one y-scale; saved MEAN5 and all six measured spans.'])
    finish(fig,fid,'E and B directly saved; B zero-response error/response magnitude equivalence retained',36)


def s10(fid,arm,fn):
    fig=base(fid,'Directional projections',arm,function=fn,height=195)
    aa=axes_grid(fig,4,4,left=.14)
    fields=['m','abs_m','u_conditional','qualification_mass']
    labels=['Signed projection\nm','Magnitude\nabs_m','Conditional\nsource-aligned\nprojection u','Qualification mass\n(unitless)']
    for i,field in enumerate(fields):
        for j,op in enumerate(OPS):
            ax=aa[i,j]
            for si,seed in enumerate(SEEDS):
                rr=[row('curve',arm,seed=seed,op=op,fn=fn,k=k) for k in range(33)]
                yy=values(rr,'/'+field,fid,field+'/'+op,seed)
                plot_line(ax,[float(r['t']) for r in rr],yy,si)
            clean(ax);ax.set_xlim(-.02,1.02);ax.set_xticks([0,.25,.5,.75,1],['0','.25','.5','.75','1'] if i==3 else ['']*5)
            if i==0:ax.set_title(op_label(op),fontweight='bold')
            if i==3:ax.set_xlabel('t = k/32')
            if j==0:ax.set_ylabel(labels[i])
        shared_row(aa,i,nonnegative=i==1,mass=i==3)
        if i==3:
            for ax in aa[i]:ax.set_yticks([0,.25,.5,.75,1],['0','0.25','0.5','0.75','1'])
    footer(fig,['Projection units are pAffinity per unit t, where t = k/32 is the displacement fraction.',
        'Weight mass is unitless. × = saved null, not a y-value.',
        'All 33 sampled nodes are shown; lines are reading guides, not continuous guarantees.',
        'ALL3 = saved ALL3_EQUAL (equal-operation summary).'])
    finish(fig,fid,'Four fields × four operations × six saved layers × 33 nodes; qualification per function',3168)


def joint_limits():
    out={}
    for field in ['Skill','conditional/Skill']:
        vv=[]
        for arm in ['G','S']:
            for op in OPS:
                for cg in CG:
                    for rg in RG:
                        v=get(row('joint',arm,op=op,cg=cg,rg=rg),'/'+field)
                        if v is not None:vv.append(abs(float(v)))
        out[field]=max(vv) or 1
    return out


def contrast_text_color(rgb):
    """Pick white or dark ink by actual displayed sRGB contrast, not data sign."""
    def luminance(values):
        linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in values]
        return .2126*linear[0]+.7152*linear[1]+.0722*linear[2]
    background=luminance(rgb)
    ink=luminance([int(v,16)/255 for v in ['24','33','41']])
    return '#FFFFFF' if 1.05/(background+.05) > (background+.05)/(ink+.05) else '#243341'


def joint(fid,arm='G',ops=OPS):
    fig=base(fid,'Full-span class × sampled reversal',arm,function='q',height=175,seeds=False)
    nc=len(ops);gs=fig.add_gridspec(3,nc,left=.13,right=.90,bottom=.25,top=.87,hspace=.58,wspace=.18)
    signed_cm=LinearSegmentedColormap.from_list('signed',['#B65A22','#FFFFFF','#007D80'])
    mass_cm=LinearSegmentedColormap.from_list('mass',['#FFFFFF','#173B57'])
    for i,field in enumerate(['M','Skill','conditional/Skill']):
        aa=[fig.add_subplot(gs[i,j]) for j in range(nc)]
        lim=1 if i==0 else JOINT_LIMITS[field]
        for j,(ax,op) in enumerate(zip(aa,ops)):
            matrix=np.empty((3,3));labs=[]
            for ci,cg in enumerate(CG):
                for ri,rg in enumerate(RG):
                    r=row('joint',arm,op=op,cg=cg,rg=rg);v=get(r,'/'+field)
                    label='null' if v is None else '0' if float(v)==0 else format(float(v),'.3g')
                    if v is not None and len(label)>7:
                        mantissa,exponent=format(float(v),'.2e').split('e')
                        label=mantissa+'e'+str(int(exponent))
                    matrix[ci,ri]=take(r,'/'+field,fid,field+'/'+op,'saved MEAN5',f'{cg}|{rg}',display=label)
                    labs.append((ci,ri,label))
            masked=np.ma.masked_invalid(matrix)
            cmap=(mass_cm if i==0 else signed_cm).copy();cmap.set_bad('#EEF1F3')
            im=ax.pcolormesh(np.arange(4)-.5,np.arange(4)-.5,masked,cmap=cmap,
                vmin=0 if i==0 else -lim,vmax=lim,shading='flat',rasterized=False)
            ax.set_xlim(-.5,2.5);ax.set_ylim(2.5,-.5)
            for ci,ri,label in labs:
                if label=='null':
                    ax.add_patch(Rectangle((ri-.5,ci-.5),1,1,fill=False,hatch='///',edgecolor='#84929C',linewidth=.4))
                v=matrix[ci,ri]
                color=contrast_text_color(im.cmap(im.norm(v))[:3]) if np.isfinite(v) else '#243341'
                ax.text(ri,ci,label,ha='center',va='center',fontsize=7,color=color).set_gid('joint-value')
            ax.set_xticks([0,1,2],['Zero','Seen','Not seen'],fontsize=7)
            ax.set_yticks([0,1,2],['C3','C7','OTHER'] if j==0 else ['','',''],fontsize=7)
            ax.set_xticks([-.5,.5,1.5,2.5],minor=True);ax.set_yticks([-.5,.5,1.5,2.5],minor=True)
            ax.grid(which='minor',color='white',lw=.6);ax.tick_params(which='both',length=0,pad=2)
            if i==0:ax.set_title(op_label(op),fontweight='bold')
            if j==0:ax.set_ylabel(['Weighted mass M\n(unitless)','Full-panel Skill\ncontribution\n(pAffinity)',
                'Within-cell\nconditional Skill\n(pAffinity)'][i],fontsize=7.2)
        pos=aa[-1].get_position();cax=fig.add_axes([.928,pos.y0,.018,pos.height])
        cb=fig.colorbar(im,cax=cax,ticks=[0,.5,1] if i==0 else [-lim,0,lim]);cb.ax.tick_params(labelsize=7,length=2)
        cb.ax.set_yticklabels([format(v,'.2g') for v in ([0,.5,1] if i==0 else [-lim,0,lim])]);cb.outline.set_linewidth(.5)
        if cb.solids is not None:cb.solids.set_rasterized(False)
    notes=['Columns: source-zero | observed reversal | not observed on the grid.',
        'C3 is direction error. Reversal is assessed at 33 sampled nodes.',
        'Each path is classified by its own full-span (λ = 1) response and approximation.',
        'C7 is same-sign harmful overshoot. OTHER pools C0, C1, C2, C4, C5 and C6.',
        'Conditional Skill is the full-panel contribution divided by cell mass for positive-mass cells.',
        'Empty cells have zero mass and contribution and a null conditional value.']
    if nc==4:notes.append('ALL3 = saved ALL3_EQUAL (equal-operation summary).')
    footer(fig,notes)
    finish(fig,fid,'Same-path 3×3 cells; distinct mass/full-denominator/conditional quantities; shared metric-specific colorbars',len(ops)*27)


def histogram(fid,arm):
    fig=base(fid,'First observed reversal on the sampled grid',arm,height=190,seeds=False)
    aa=axes_grid(fig,4,4,top=.87,left=.12,bottom=.17)
    maxheight=0
    for i,fn in enumerate(FUN):
        for j,op in enumerate(OPS):
            r=row('path',arm,op=op,fn=fn);yy=[]
            for pos in range(32):
                yy.append(take(r,f'/first_observed_reversal_mass_histogram/{pos}',fid,fn+'/'+op,'saved MEAN5',
                    'k='+str(pos+1),extra={'histogram_index':pos,'sampled_k':pos+1,'t_fraction':f'{pos+1}/32'}))
            maxheight=max(maxheight,max(yy));ax=aa[i,j]
            ax.bar(range(1,33),yy,width=.82,color=OPCOLORS[j],edgecolor='#243341',linewidth=.3,hatch=['','//','..','xx'][j])
            clean(ax);ax.set_xlim(.2,32.8);ax.set_xticks([1,8,16,24,32],['1','8','16','24','32'] if i==3 else ['']*5)
            if i==0:ax.set_title(op_label(op),fontweight='bold')
            if i==3:ax.set_xlabel('First observed k')
            if j==0:ax.set_ylabel(fn+'\nWeight mass')
    for ax in aa.ravel():ax.set_ylim(0,maxheight*1.1)
    footer(fig,['Native bin j maps to k = j + 1 (k = 1…32; t = k/32).',
        'Source-zero and not-observed masses are separate; no continuous crossing-time claim.',
        'ALL3 = saved ALL3_EQUAL (equal-operation summary).'])
    finish(fig,fid,'Four functions × four operations × 32 histogram bins; zero-height bars retained; excluded statuses not inserted as bins',512)


def cancellation(fid,arm):
    fig=base(fid,'Path cancellation and signed residuals',arm,height=195)
    aa=axes_grid(fig,4,4,left=.14)
    fields=['C_increment','C_projected32','resolution_difference','endpoint_integral_residual']
    labels=['Increment\ncancellation','Projected-area\ncancellation','Q32 − Q16','r(1) − Q32']
    for i,field in enumerate(fields):
        for j,fn in enumerate(FUN):
            ax=aa[i,j]
            for si,seed in enumerate(SEEDS):
                rr=[row('path',arm,seed=seed,op=op,fn=fn) for op in OPS]
                yy=values(rr,'/'+field,fid,field+'/'+fn,seed);xx=[x+(si-2.5)*.075 for x in range(4)]
                ax.scatter(xx,yy,color=COLORS[si],marker=MARKERS[si],s=12 if si==5 else 8,linewidth=.4,zorder=6 if si==5 else 3)
                for x,y in zip(xx,yy):
                    if not np.isfinite(y):ax.plot([x],[.035],marker='x',ms=3,color=COLORS[si],transform=ax.get_xaxis_transform(),clip_on=False)
            clean(ax);ax.set_xlim(-.45,3.45);ax.set_xticks(range(4),OPLABEL if i==3 else ['']*4)
            if i==0:ax.set_title(fn,fontweight='bold')
            if j==0:ax.set_ylabel(labels[i])
        shared_row(aa,i,nonnegative=i<2)
    footer(fig,['Rows: C_increment; C_projected32; resolution_difference; endpoint_integral_residual.',
        'All four rows use pAffinity. Signed residuals are unaltered; × = saved null, not a y-value.',
        'ALL3 = saved ALL3_EQUAL (equal-operation summary).'])
    finish(fig,fid,'Four path fields × four functions × four operations × six layers; signed residuals not absolute or percentage',384)


def readout(fid,arm):
    fig=base(fid,'Two-head cancellation in q',arm,function='q',height=165)
    aa=axes_grid(fig,3,4,left=.14,bottom=.17)
    for i,(field,label) in enumerate([('C_readout_r','Cancellation in r\n(pAffinity)'),('C_readout_A','Cancellation in A\n(pAffinity)'),('C_readout_m','Cancellation in m\n(pAffinity per unit t)')]):
        for j,op in enumerate(OPS):
            ax=aa[i,j]
            for si,seed in enumerate(SEEDS):
                rr=[row('readout',arm,seed=seed,op=op,lam=l) for l in LAM]
                yy=values(rr,'/'+field,fid,field+'/'+op,seed);plot_line(ax,LAM,yy,si,sparse=True)
            span_axis(ax,i==2,log2_label=True)
            if i==0:ax.set_title(op_label(op),fontweight='bold')
            if j==0:ax.set_ylabel(label)
        shared_row(aa,i)
    footer(fig,['Rows map to saved C_readout_r, C_readout_A and C_readout_m, respectively.',
        't is the displacement fraction. All six measured spans use the log₂ axis.',
        'ALL3 = saved ALL3_EQUAL (equal-operation summary).'])
    finish(fig,fid,'Three saved two-head cancellation fields × four operations × six spans × six layers',432)


def s13():
    fid='S13';fig=base(fid,'Function-self Skill and paired contrasts',function='q / h1',height=190,seeds=False)
    # A section and B legend have dedicated physical bands; full paired labels
    # therefore do not compete with the section heading or operation titles.
    ax=fig.add_axes([.14,.68,.835,.15])
    for j,op in enumerate(OPS[:3]):
        rr=[row('span',op=op,lam=l) for l in LAM]
        yy=values(rr,'/Skill',fid,'A/q/'+op,op)
        li=ax.plot(LAM,yy,color=OPCOLORS[j],marker=MARKERS[j],ls=LINES[j],lw=1,ms=3)[0];li.set_gid('data')
    span_axis(ax,True,log2_label=True);ax.set_ylabel('Skill(q) (pAffinity)');ax.set_title('A  Function-self Skill of q',loc='left',fontweight='bold')
    legend(fig,'ops',y=.889)
    delta=[];selfaxes=[]
    for j,op in enumerate(OPS[:3]):
        ax=fig.add_axes([.14+j*(.835+.07)/3,.38,(.835-2*.07)/3,.14]);delta.append(ax)
        for ci,comp in enumerate(['h0','h_aff']):
            rr=[row('span',op=op,fn='h1',lam=l) for l in LAM]
            yy=values(rr,f'/h1_paired_differences/{comp}/DeltaSkill',fid,'B/paired/'+op,'h1−'+comp)
            li=ax.plot(LAM,yy,color=OPCOLORS[ci],marker=MARKERS[ci],ls=LINES[ci],lw=1,ms=3)[0];li.set_gid('data')
        span_axis(ax,True,log2_label=True);ax.set_title(op,fontweight='bold')
        if j==0:ax.set_ylabel('Paired ΔSkill\n(pAffinity)')
        ax=fig.add_axes([.14+j*(.835+.07)/3,.16,(.835-2*.07)/3,.14]);selfaxes.append(ax)
        rr=[row('span',op=op,fn='h1',lam=l) for l in LAM]
        yy=values(rr,'/Skill',fid,'B/self/'+op,'h1 self')
        plot_line(ax,LAM,yy,5,sparse=True);span_axis(ax,True,log2_label=True)
        if j==0:ax.set_ylabel('Skill(h1)\n(pAffinity)')
    shared_row(np.array([delta]),0);shared_row(np.array([selfaxes]),0)
    fig.text(.055,.60,'B  Paired contrasts and h1 self-Skill',fontweight='bold',fontsize=9)
    handles=[Line2D([],[],color=OPCOLORS[i],marker=MARKERS[i],ls=LINES[i],lw=1,
        label='Skill(h1) − Skill('+comp+')') for i,comp in enumerate(['h0','h_aff'])]
    fig.legend(handles=handles,ncol=2,frameon=False,loc='upper left',bbox_to_anchor=(.14,.568),fontsize=7,borderaxespad=0)
    footer(fig,['Paired ΔSkill and each function’s own Skill use their respective saved fields.',
        'Original path panel only; all six measured spans; line segments guide reading.'])
    finish(fig,fid,'Expanded original-path GINE panel; A q Skill, B paired ΔSkill and h1 self-Skill kept distinct',72)


def s14():
    fid='S14';fig=base(fid,'Signed projection, magnitude and source alignment',function='q',height=185,seeds=False)
    aa=axes_grid(fig,4,3,top=.87,bottom=.18)
    fields=['m','abs_m','u_conditional']
    for i,field in enumerate(fields):
        for j,op in enumerate(OPS[:3]):
            rr=[row('curve',op=op,k=k) for k in range(33)]
            yy=values(rr,'/'+field,fid,field+'/'+op,'saved MEAN5')
            plot_line(aa[i,j],[float(r['t']) for r in rr],yy,5)
            clean(aa[i,j]);aa[i,j].set_xlim(-.02,1.02);aa[i,j].set_xticks([0,.25,.5,.75,1],['']*5)
            if i==0:aa[i,j].set_title(op,fontweight='bold')
            if j==0:aa[i,j].set_ylabel(['Signed projection\nm','Magnitude\nabs_m','Conditional\nsource-aligned\nprojection u'][i])
        shared_row(aa,i,nonnegative=i==1)
    for j,op in enumerate(OPS[:3]):
        ax=aa[3,j]
        for i,field in enumerate(['qualification_mass','source_zero_mass']):
            rr=[row('curve',op=op,k=k) for k in range(33)]
            yy=values(rr,'/'+field,fid,'masses/'+op,field)
            li=ax.plot([float(r['t']) for r in rr],yy,color=OPCOLORS[i],marker=MARKERS[i],ls=LINES[i],lw=1,ms=2)[0];li.set_gid('data')
        clean(ax);ax.set_xlim(-.02,1.02);ax.set_ylim(-.05,1.05);ax.set_xticks([0,.25,.5,.75,1],['0','.25','.5','.75','1']);ax.set_xlabel('t = k/32')
        ax.set_yticks([0,.25,.5,.75,1],['0','0.25','0.5','0.75','1'])
        if j==0:ax.set_ylabel('Weight mass\n(unitless)')
    handles=[Line2D([],[],color=OPCOLORS[i],marker=MARKERS[i],ls=LINES[i],lw=1,label=lab) for i,lab in enumerate(['Qualification mass','Source-zero mass'])]
    fig.legend(handles=handles,ncol=2,frameon=False,loc='upper left',bbox_to_anchor=(.14,.135),fontsize=7)
    footer(fig,['Projection units are pAffinity per unit t, where t = k/32 is the displacement fraction.',
        'Weight mass is unitless; qualification and source-zero masses are distinct saved fields.',
        'Original development path: 32 sources / 64 links. All five fields are saved MEAN5.',
        '33 sampled nodes; no certification of behavior between nodes.'])
    finish(fig,fid,'Expanded GINE q; three projection fields and both distinct mass fields; 99 rows',495)


def write_logs():
    with (AUD/'late_values.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();writer.writerows(TRACE)
    reviewfields=['figure_id','reference_png','revised_pdf','revised_png','editable_source','source_value_log',
        'science_check','visual_check','pdf_font_line_dpi_check','caption_alt_check','final_sha256','reviewer','date','decision','notes']
    with (AUD/'late_review.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=reviewfields);writer.writeheader();writer.writerows(REVIEWS)


def write_r2_logs():
    """R2 adds its own evidence; the two frozen R1 late audit CSVs stay intact."""
    baseline=json.loads((AUD/'r2_late_baseline.json').read_text())
    for rel in ['audit/late_values.csv','audit/late_review.csv']:
        assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==baseline['files'][rel],rel
    with (AUD/'late_values.csv').open(encoding='utf-8-sig',newline='') as f:
        original=list(csv.DictReader(f))
    expected={fid:[r for r in original if r['figure_id']==fid] for fid in R2_TARGETS}
    produced=[r['figure_id'] for r in REVIEWS]
    for fid in produced:
        actual=[r for r in TRACE if r['figure_id']==fid]
        assert actual==expected[fid],(fid,'R1 source/display/selection audit changed')
    assert len(TRACE)==sum(len(expected[fid]) for fid in produced)
    unchanged={}
    for rel,digest in baseline['files'].items():
        if not rel.startswith('figures/'):continue
        if Path(rel).stem in R2_TARGETS:continue
        assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==digest,rel
        unchanged[rel]=digest
    with (AUD/'r2_late_values.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader()
        writer.writerows(r for r in original if r['figure_id'] in R2_TARGETS)
    reviewfields=list(REVIEWS[0])
    for review in REVIEWS:
        review['source_value_log']='audit/r2_late_values.csv'
        review['reviewer']='Codex R2 targeted redraw and saved-token readback'
    if set(produced)!=set(R2_TARGETS):
        with (AUD/'r2_late_review.csv').open(encoding='utf-8-sig',newline='') as f:
            previous={r['figure_id']:r for r in csv.DictReader(f)}
        previous.update({r['figure_id']:r for r in REVIEWS})
        final_reviews=[previous[fid] for fid in R2_TARGETS]
        prior_layout=json.loads((AUD/'r2_late.json').read_text())['layout']
        prior_layout.update(R2_LAYOUT)
    else:
        final_reviews=REVIEWS
        prior_layout=R2_LAYOUT
    with (AUD/'r2_late_review.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=reviewfields);writer.writeheader();writer.writerows(final_reviews)
    judgements={
        'S11A':'R1 title did not state full-span class assignment; unconditional was not explicit full-panel contribution. Added approved class, overshoot and conditional denominator definitions.',
        'S11B':'Same semantic deficit as S11A; retained SMILES identity, independent saved cells and common R1 color ranges.',
        'S15':'Same semantic deficit as S11A; retained three-operation large-panel role and exact corresponding GINE cells.',
        'S12C':'R1 row labels named readout objects without saying cancellation. Added cancellation labels, t definition and local log2 label.',
        'S12D':'Same label deficit as S12C; preserved SMILES ranges and larger full-span values.',
        'S13':'R1 paired legend did not explicitly state Skill operands. Added full paired labels and local log2 labels, with a dedicated legend band.',
        'S14':'R1 projection labels and pAffinity/t shorthand lacked explicit source alignment and t definition; mass ticks omitted exact endpoints. Applied approved local labels/ticks.',
    }
    for fid in ['S10A','S10B','S10C','S10D']:
        judgements[fid]='R1 projection labels and pAffinity/t shorthand lacked explicit source alignment and t definition; auto mass ticks did not display the full 0–1 ladder. Applied approved local labels/ticks.'
    audit={'revision':'v0.37 R2','scope':R2_TARGETS,'baseline':baseline['scope'],
        'judgements':judgements,'saved_mark_count':14400,'exact_r1_audit_identity':True,
        'identity_fields':FIELDS,'original_late_audits_unchanged':True,
        'untouched_late_outputs_sha256':unchanged,
        'fixed_joint_color_ranges':{'M':[0,1],'Skill':[-JOINT_LIMITS['Skill'],JOINT_LIMITS['Skill']],
            'conditional/Skill':[-JOINT_LIMITS['conditional/Skill'],JOINT_LIMITS['conditional/Skill']]},
        'joint_fields':{'weighted_mass':'/M','full_panel_contribution':'/Skill','within_cell_conditional':'/conditional/Skill'},
        'joint_order':{'classes':CG,'reversal_status':RG},'layout':prior_layout,
        'science_scope':'original 32-source/64-link fixed development path; q/h1 as labeled; KD_KI_EQUAL; FIT_ROW_UNIFORM; no new statistics',
        'visual_check':'PENDING_ACTUAL_COLOR_AND_GRAYSCALE_REVIEW','technical_check':'PENDING_PDF_READBACK',
        'output_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
            for fid in R2_TARGETS for ext in ['pdf','png'] for p in [FIG/(fid+'.'+ext)]}}
    (AUD/'r2_late.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    init();JOINT_LIMITS={'Skill':0.477072052836113,'conditional/Skill':1.1565383099057285}
    assert joint_limits()==JOINT_LIMITS,'R1 shared joint display limits must remain identical'
    # Only the eleven approved R2 targets are written. R1 all-23 entry point
    # remains deliberately unavailable, protecting the twelve accepted plates.
    requested=set(sys.argv[1:]) if len(sys.argv)>1 else set(R2_TARGETS)
    assert requested and requested<=set(R2_TARGETS),requested
    jobs={'S11A':lambda:joint('S11A','G'),'S11B':lambda:joint('S11B','S'),'S15':lambda:joint('S15','G',OPS[:3]),
        'S12C':lambda:readout('S12C','G'),'S12D':lambda:readout('S12D','S'),
        'S10A':lambda:s10('S10A','G','q'),'S10B':lambda:s10('S10B','G','h1'),
        'S10C':lambda:s10('S10C','S','q'),'S10D':lambda:s10('S10D','S','h1'),
        'S14':s14,'S13':s13}
    for fid in R2_TARGETS:
        if fid in requested:jobs[fid]()
    write_r2_logs()
    print('COMPLETE R2',len(REVIEWS),'figures;',len(TRACE),'unchanged saved mark values',flush=True)
