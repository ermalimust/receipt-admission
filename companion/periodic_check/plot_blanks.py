"""Rebuild the two-panel validation figure with Python and Matplotlib.

Run python -B plot_blanks.py beside plot_blanks.csv. Each startup contributes
two comparisons sharing the initial 800 ms interval. Current RMS is computed
on paired 1 ms bins. Charge differences retain their signs in the CSV.
The phase model uses the preceding 2 s. No hardware or network is used.
"""
import csv
import math
from pathlib import Path
import matplotlib as mpl

mpl.use("Agg")
from matplotlib import font_manager
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
BLUE, ORANGE, INK = "#104569", "#C4570B", "#171B20"
W, H = 3.45*72, 2.25*72
LEFT, RIGHT = 22, W-4
RAW_SIZE, ADJ_SIZE = 6.2, 3.55


def read_values():
    with (HERE/"plot_blanks.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows.sort(key=lambda r: (int(r["lag_ms"]), int(r["startup"])))
    keys = [(int(r["lag_ms"]), int(r["startup"])) for r in rows]
    if keys != [(lag,i) for lag in (1200,1600) for i in (1,2,3)]:
        raise ValueError("Expected two lags for each of three startups")
    def pairs(metric, unit):
        return [(float(r[f"raw_{metric}_{unit}"]), float(r[f"adjusted_{metric}_{unit}"])) for r in rows]
    current = pairs("rms","mA")
    charge = [(abs(a),abs(b)) for a,b in pairs("delta","uC")]
    for data,top in [(current,2),(charge,22)]:
        if not all(0 <= x <= top for pair in data for x in pair):
            raise ValueError("Check units and plotting range")
    return current,charge


def label(fig, x, y, text, size=8.4, bold=False, align="left"):
    fig.text(x/W, y/H, text, fontsize=size, va="center", ha=align,
             fontweight="bold" if bold else "normal")


def symbol(where, x, y, raw, fig):
    marker = Line2D([x],[y], ls="none", marker="o", markersize=RAW_SIZE if raw else ADJ_SIZE,
                    markeredgewidth=1.05 if raw else 0,
                    markerfacecolor="white" if raw else ORANGE,
                    markeredgecolor=BLUE if raw else ORANGE, clip_on=False,
                    transform=where, zorder=4 if raw else 5)
    fig.add_artist(marker)


def panel(fig, data, heading, bottom, top, lim, ticks, bottom_panel):
    ax = fig.add_axes([LEFT/W,bottom/H,(RIGHT-LEFT)/W,(top-bottom)/H])
    ax.set(xlim=(-.5,5.5), ylim=lim, yticks=ticks)
    ax.set_xticks(range(6),["1","2","3"]*2 if bottom_panel else [""]*6)
    ax.tick_params(axis="x", length=0, pad=2.2)
    ax.tick_params(axis="y", length=2.4, width=.55, pad=2.8, direction="in")
    for y in ticks:
        ax.axhline(y, color="#D8DDE0", lw=.47, zorder=0)
    ax.axvline(2.5, color="#9AA3AA", lw=.6, ls=(0,(2.2,2.2)), zorder=1)
    same = 0
    for k,(before,after) in enumerate(data):
        tied = math.isclose(before,after,abs_tol=1e-8,rel_tol=0)
        same += int(tied)
        # Coincident endpoints use a concentric marker. The small horizontal
        # separation elsewhere leaves the smallest change legible in print.
        dx = 0 if tied else .118
        ax.plot([k-dx,k+dx],[before,after],lw=1.15,color="#858F96",zorder=2)
        symbol(ax.transData,k-dx,before,True,fig)
        symbol(ax.transData,k+dx,after,False,fig)
    lower = sum(b < a-1e-8 for a,b in data)
    if lower+same != len(data):
        raise ValueError("Unexpected increase in the archived comparisons")
    count = f"{lower} lower, {same} unchanged" if same else f"All {lower} lower"
    label(fig,3,top+7,heading,9.1,True)
    label(fig,RIGHT,top+7,count,8.35,False,"right")


def main():
    current,charge = read_values()
    installed = {font.name for font in font_manager.fontManager.ttflist}
    family = "Times New Roman" if "Times New Roman" in installed else "STIXGeneral"
    with mpl.rc_context({"font.family":family, "font.size":8.35, "text.color":INK,
                         "xtick.color":INK, "ytick.color":INK, "axes.edgecolor":INK,
                         "axes.spines.top":False, "axes.spines.right":False,
                         "axes.linewidth":.64, "text.hinting":"none",
                         "pdf.fonttype":42, "pdf.use14corefonts":False,
                         "savefig.bbox":None, "figure.facecolor":"white"}):
        fig = plt.figure(figsize=(W/72,H/72))
        for x,text in [(32,"Raw"),(86,"Phase-adjusted"),(175,"Unchanged")]:
            if text != "Phase-adjusted":
                symbol(fig.transFigure,x/W,155/H,True,fig)
            if text != "Raw":
                symbol(fig.transFigure,x/W,155/H,False,fig)
            label(fig,x+6.5,155,text)
        panel(fig,current,"(a)  RMS current difference (mA)",90,133,(-.10,2.04),[0,1,2],False)
        panel(fig,charge,"(b)  Absolute charge gap at 800 ms (µC)",25,68,(-2.5,22),[0,10,20],True)
        label(fig,3,19.4,"Startup",8.1)
        label(fig,3,6.4,"Lag",8.3,True)
        for j,lag in enumerate((1200,1600)):
            label(fig,LEFT+(RIGHT-LEFT)*(.25+j*.5),6.4,f"{lag:,} ms",8.6,True,"center")
        fig.savefig(HERE/"blank_phase.pdf", metadata={"CreationDate":None,"ModDate":None})
        fig.savefig(HERE/"preview.png",dpi=400)
        plt.close(fig)


if __name__ == "__main__":
    main()
