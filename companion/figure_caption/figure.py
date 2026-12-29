"""Generate a scientific sensitivity figure in vector PDF and PNG."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import MultipleLocator
from matplotlib.lines import Line2D

OUT=Path(__file__).resolve().parent/"results"
def read(name):
    with (OUT/name).open(encoding="utf8") as f:
        return list(csv.DictReader(f))
main={p["scenario"]:p for p in read("comparison.csv") if p["scope"]=="all_observed"}
leave={p["omitted_episode"]:p for p in read("leave_one_out.csv") if p["scenario"]=="packet"}
def diff(r):
    return float(r["ordinary_minus_parity_uJ"])

ink, muted, grid, teal, gold = "#162C40","#435568","#dce3e9","#036c72","#ac4b15"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"pdf.fonttype":42,
                   "text.color":ink,"axes.labelcolor":ink,"axes.edgecolor":muted,
                   "xtick.color":muted,"ytick.color":ink,"axes.spines.right":False,
                   "axes.spines.top":False,"axes.linewidth":.75,"axes.titlepad":10})
fig=plt.figure(figsize=(9.1,4.55),facecolor="white")
ax,bx=fig.subplots(1,2,gridspec_kw={"width_ratios":[1.14,1]})
fig.subplots_adjust(left=.081,right=.963,bottom=.235,top=.735,wspace=.35)
fig.text(.022,.94,"When does the modeled advantage disappear?",fontsize=14.5,weight="bold")
fig.text(.022,.872,"Ordinary minus All-parity in µJ per verified receipt. Positive values favor All-parity.",
         color=muted,fontsize=10)
ax.set_title("A   Extra listening by All-parity",loc="left",weight="bold",fontsize=10.5)
bx.set_title("B   Omitting one episode at a time",loc="left",weight="bold",fontsize=10.5)
ax.set_xlim(0,.50)
ax.set_ylim(-4.2,4.25)
ax.set_yticks([-4,-2,0,2,4])
ax.set_ylabel("Modeled cost difference (µJ)")
ax.set_xlabel("Additional ms per receiver per episode",labelpad=6)
ax.grid(axis="y",color=grid,linewidth=.7)
ax.axhline(0,color=muted,linewidth=.9)
for idx,(key,label,c,ls) in enumerate([("packet","Packet duration",teal,"-"),("fixed","Fixed listening",gold,"--")]):
    r=main[key]
    d=diff(r)
    margin=float(r["parity_equivalent_margin_ms"])
    ax.plot([0,.50],[d,d-.50*d/margin],color=c,ls=ls,lw=2)
    ax.scatter(margin,0,marker="o" if idx==0 else "s",color=c,s=27,zorder=4)
    ax.annotate(f"{margin:.3f} ms",(margin,0),xytext=(0,9),textcoords="offset points",
                color=c,ha="center",weight="bold",fontsize=8.6)
    ax.text(.013, -3.28-idx*.68,label,color=c,weight="bold",fontsize=8.6)
bx.set_xlim(-2.3,7.4)
bx.set_ylim(-.67,5.66)
bx.set_xticks([-2,0,2,4,6])
bx.grid(axis="x",color=grid,linewidth=.7)
bx.axvline(0,color=muted,linewidth=.95)
bx.spines["left"].set_visible(False)
bx.set_yticks(range(6),["All five"]+["Omit "+s for s in leave])
bx.tick_params(axis="y",length=0,pad=5)
bx.invert_yaxis()
bx.set_xlabel("Packet-duration model difference (µJ)",labelpad=6)
for j,v in enumerate([diff(main["packet"])]+[diff(r) for r in leave.values()]):
    col=ink if j==0 else teal if v>=0 else gold
    bx.plot([0,v],[j,j],color=col,lw=2.0)
    bx.scatter(v,j,color=col,s=33,marker="D" if j==0 else "o",zorder=4)
    bx.annotate(f"{v:+.2f}",(v,j),xytext=(6,0) if v>0 else (0,9),textcoords="offset points",
                va="center",ha="left" if v>0 else "center",fontsize=8.5,color=col,weight="bold")
fig.add_artist(Line2D([.022,.974],[.106,.106],transform=fig.transFigure,color=grid,lw=.9))
fig.text(.022,.047,"Model only · 3 V, DC/DC · Four receivers · Ordinary b033–035 and All-parity b036–037 · No current measured in these trials",
         color=muted,fontsize=8.65)
fig.savefig(OUT/"sensitivity.pdf",metadata={"CreationDate":None,"ModDate":None})
fig.savefig(OUT/"sensitivity.png",dpi=158)
plt.close(fig)
