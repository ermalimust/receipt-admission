"""Render the two diagnostic comparisons using only the published summaries."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
D=Path(__file__).resolve().parent
doc=json.loads((D/'account.json').read_bytes())
slots=json.loads((D.parent/'slots/summary.json').read_bytes())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8.3,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.edgecolor':'#b2bdc0','text.color':'#182d44','xtick.color':'#314151','ytick.color':'#182d44'})
fig,(a,b)=plt.subplots(1,2,figsize=(7.28,2.35),gridspec_kw={'left':.115,'right':.967,'bottom':.214,'top':.771,'wspace':.45})
blue,red='#075f79','#a44212'
for ax in (a,b):
 ax.grid(axis='x',lw=.6,color='#d9dee3')
 ax.set_axisbelow(True)
 ax.axvline(0,lw=.9,color='#596479',ls=':')
 ax.tick_params(length=0,pad=3)
def series(ax,items,y,col,mark,label):
 x,l,h=np.array(items).T
 ax.errorbar(x,y,xerr=[x-l,h-x],color=col,fmt=mark,ms=4,lw=1.1,capsize=1.6,label=label,mfc=col if mark=='o' else 'white')
modes=['O','AP','K','S','P']
for key,d,c,m,l in [('whole',.15,blue,'o','Full window'),('events',-.15,red,'s','Two events')]:
 series(a,[doc[k][key+'_diff_uC_per_success'] for k in modes],np.arange(4,-1,-1)+d,c,m,l)
a.set(yticks=range(4,-1,-1),yticklabels=[f'{k}  ({doc[k]["n"]})' for k in modes],xlabel='Service minus markers (µC / verification)',xlim=(-10,23),ylim=(-.42,4.44),xticks=[-10,0,10,20])
a.axhline(2.5,color='#e4e8eb',lw=.65)
for key,d,c,m,l in [('O_minus_AP',.12,blue,'o','O − AP'),('P_minus_S',-.12,red,'s','P − S')]:
 series(b,[np.array(slots[key]['above_'+h+'_us']['delta_ci95'])/1000 for h in ['55','65','75']],np.array([3,2,1])+d,c,m,l)
 b.scatter(slots[key]['packet_model_delta_us']/1000,0+d,s=17,edgecolor=c,color=c if m=='o' else 'white',marker=m)
b.set(yticks=[3,2,1,0],yticklabels=['5.5 mA','6.5 mA','7.5 mA','Model'],xlabel='Duration difference per trial (ms)',xlim=(-.05,1.45),ylim=(-.38,3.39),xticks=[0,.4,.8,1.2])
b.axhline(.5,color='#ccd5da',lw=.8)
for ax,title in zip((a,b),['(a)  Sensitivity to the integration window','(b)  Activity at the changed positions']):
 ax.set_title(title,loc='left',fontweight='bold',fontsize=8.8,pad=23)
 ax.legend(loc='lower left',bbox_to_anchor=(-.012,1.03),frameon=False,ncol=2,handletextpad=.35,columnspacing=1.2,borderaxespad=0,borderpad=0,fontsize=8)
fig.savefig(D/'window_checks.pdf',bbox_inches='tight',pad_inches=.04)
