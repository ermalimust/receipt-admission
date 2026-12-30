"""Render the one-column vector figure with ReportLab's bundled Vera fonts."""
import csv
from pathlib import Path
import reportlab
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor

ROOT = Path(__file__).resolve().parent
NORMAL = "Vera"
BOLD = "VeraBd"
for face in (NORMAL, BOLD):
    path = Path(reportlab.__file__).parent / 'fonts' / f'{face}.ttf'
    pdfmetrics.registerFont(TTFont(face, str(path)))
with (ROOT / 'timing_sweep.csv').open(encoding='utf8') as f:
    rows = list(csv.DictReader(f))
W, H = 248.4, 174
c = Canvas(str(ROOT/'timing_sweep.pdf'), pagesize=(W,H), invariant=True)
c.setTitle("Admission and joint completion versus the time left after control")
c.setAuthor("")
ink = '#142C3D'
guide = '#CBD4D9'
blue = '#005D93'
orange = '#B04A16'
teal = '#006A5A'
muted = '#4E5867'
left, right = 27, W-12

def txt(x,y,s,align='left',color=ink,size=7,bold=False):
    c.setFont(BOLD if bold else NORMAL, size)
    c.setFillColor(HexColor(color))
    {'left':c.drawString, 'center':c.drawCentredString,
     'right':c.drawRightString}[align](x,y,s)

def path(coords, color, width, dash=()):
    c.setLineWidth(width)
    c.setDash(list(dash))
    c.setStrokeColor(HexColor(color))
    p = c.beginPath()
    p.moveTo(*coords[0])
    for v in coords[1:]:
        p.lineTo(*v)
    c.drawPath(p,stroke=1,fill=0)
    c.setDash()

def mark(x,y,color,symbol,r=1.6):
    c.setStrokeColor(HexColor(color))
    c.setFillColor(HexColor(color if symbol!='square' else '#FFFFFF'))
    c.setLineWidth(.8)
    if symbol=='round':
        c.circle(x,y,r,stroke=1,fill=1)
    elif symbol=='square':
        c.rect(x-r,y-r,2*r,2*r,stroke=1,fill=1)
    else:
        p = c.beginPath()
        p.moveTo(x-r-.4,y-r+.1)
        p.lineTo(x+r+.4,y-r+.1)
        p.lineTo(x,y+r+.6)
        p.close()
        c.drawPath(p,stroke=1,fill=1)

def xx(margin):
    return left + (margin - 75)/120*(right-left)

def values(name, field, coord):
    return [(xx(float(r['margin_ms'])), coord(float(r[field])))
            for r in rows if r['case']==name]

def key(x,y,color,dash,symbol,s):
    path([(x,y),(x+13,y)],color,1.1,dash)
    mark(x+6.5,y,color,symbol,1.5)
    txt(x+16,y-2.5,s,size=6.8)

# Panel A shows the optional installation screen and the unchanged target.
txt(1,166,'(a)  Mean new admissions with timing check',size=7.5,bold=True)
for y,s in ((154,'14'),(136,'10.25')):
    txt(left-4,y-2.4,s,'right',size=6.9)
    path([(left,y),(right,y)],guide,.4)
x99 = xx(99)
path([(x99,133),(x99,159)],muted,.65,(2,2))
path([(left,154),(x99,154)],muted,.95,(3,2))
path([(left,136),(x99,136),(x99,154),(right,154)],blue,1.25)
for x,y in values('screen','new_admitted_mean',lambda q:136+18*(q-10.25)/3.75):
    mark(x,y,blue,'round',1.25)
txt(x99+5,141.6,'Changes require at least 99 ms',size=6.9,color=muted)
txt(1,118,'(b)  All 22 receipts on time with changes (%)',size=7.5,bold=True)
key(9,107,orange,(4,2),'square','Spacing')
key(73,107,blue,(1.7,1.7),'triangle','Wider guard')
key(160,107,teal,(),'round','Early release')
y0, y1 = 27, 96
yy = lambda q:y0 + q/100*(y1-y0)
for q in (0,25,50,75,100):
    y=yy(q)
    txt(left-4,y-2.35,str(q),'right',size=6.9)
    path([(left,y),(right,y)],guide,.48)
for m in (75,105,135,165,195):
    x = xx(m)
    path([(x,y0-2),(x,y1)],guide,.48)
    txt(x,15,str(m),'center',size=7)
for case,color,style,symbol in [('spacing',orange,(4,2),'square'),
                                ('guard',blue,(1.7,1.7),'triangle'),
                                ('release',teal,(),'round')]:
    pts=values(case,'joint_pct',yy)
    path(pts,color,1.12,style)
    for x,y in pts:
        mark(x,y,color,symbol,1.4)
txt((left+right)/2,2.5,'Time from end of control to activation (ms)','center',size=7.3)
c.showPage()
c.save()
