from pathlib import Path
import html, math
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

for name,suffix in [('KR','Medium'),('KB','Bold')]:
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name,str(next((Path.home()/'Library/Fonts').glob('*'+suffix+'.ttf')))))
W,H=2400,1750
INK='#243e45'; MUTED='#657a80'; WIRE='#2f6c59'; POWER='#af4650'; SIGNAL='#236b98'; BORDER='#cbd9d9'; GOLD='#97601d'
def hc(value):
    if len(value)==4 and value.startswith('#'):value='#'+''.join(c*2 for c in value[1:])
    return HexColor(value)

def netcolor(n):
    if n=='GND':return INK
    if n in ('VBAT','V_A1','3V3','DOCK5V','DOCK_RAW','BAT_PLUS','BAT_MINUS','+5V_LED','P5V_IN','USB_5V','3V3S','3V3M'):return POWER
    return SIGNAL

class Sheet:
    def __init__(self,circuit,code,title,sub):
        self.circuit=circuit;self.code=code;self.title=title;self.ops=[];self.anchors={};self.attached=set();self.drawn=set();self.textboxes=[]
        self.rect(0,0,W,H,'#ffffff','#ffffff')
        self.t(42,44,'CUBE SPACE / ELECTRICAL SCHEMATIC',20,True,WIRE)
        self.t(W-42,44,code+' | 2026.09.22 | 검토안 R2',18,False,MUTED,'end')
        self.t(42,95,title,38,True);self.t(42,131,sub,18,False,MUTED)
        self.l([(40,153),(2360,153)],BORDER)
        self.l([(40,H-61),(2360,H-61)],BORDER)
        self.t(42,H-30,'같은 이름의 선은 전기적으로 연결됨 | 채워진 점 = 분기 접속 | X = 미연결 | 단위: ohm / F | 배치·길이는 축척 없음',16,False,MUTED)
        self.t(2360,H-30,code,17,True,MUTED,'end')
    def t(self,x,y,s,size=17,bold=False,color=INK,anchor='start',net=None):
        s=str(s);font='KB' if bold else 'KR';wid=pdfmetrics.stringWidth(s,font,size)
        left=x if anchor=='start' else x-wid if anchor=='end' else x-wid/2
        assert left>=-1 and left+wid<=W+1 and y<=H and y-size>=0,(self.code,s,x,y,wid)
        self.ops.append(('text',(x,y,s,size,bold,color,anchor),net));self.textboxes.append((left,y-size,wid,size,s))
    def l(self,pts,color=INK,width=2,net=None,dash=False):self.ops.append(('line',(pts,color,width,dash),net))
    def rect(self,x,y,w,h,fill='#fff',stroke=BORDER,r=0):self.ops.append(('rect',(x,y,w,h,fill,stroke,r),None))
    def circ(self,x,y,r=4,fill=INK,stroke=None,net=None):self.ops.append(('circle',(x,y,r,fill,stroke or fill),net))
    def poly(self,pts,fill='#fff',stroke=INK):self.ops.append(('poly',(pts,fill,stroke),None))
    def wire(self,n,*pts):self.l(list(pts),netcolor(n),2.1,n)
    def dot(self,x,y,n):self.circ(x,y,4,netcolor(n),net= n)
    def ground(self,x,y):
        self.l([(x,y),(x,y+10)],INK,2,'GND')
        for yy,hw in [(10,13),(16,8),(22,3)]:self.l([(x-hw,y+yy),(x+hw,y+yy)],INK,2,'GND')
    def label(self,x,y,n,anchor='start',size=15):self.t(x,y,n,size,True,netcolor(n),anchor,n)
    def panel(self,x,y,w,h,title,sub=''):
        self.rect(x,y,w,h,'#fff',BORDER,9);self.t(x+22,y+33,title,24,True)
        if sub:self.t(x+22,y+60,sub,16,False,MUTED)
    def note(self,x,y,lines,size=17,color=MUTED):
        for i,s in enumerate(lines):self.t(x,y+i*(size*1.65),s,size,False,color)
    def pin(self,ref,pin,x,y):
        assert pin in self.circuit.parts[ref]['pins'],(ref,pin)
        key=(ref,pin);assert key not in self.anchors,(self.code,key)
        self.anchors[key]=(x,y);self.drawn.add(ref)
    def point(self,ref,pin):return self.anchors[(ref,pin)]
    def net(self,ref,pin):return self.circuit.parts[ref]['pins'][pin]
    def stub(self,ref,pin,dx=0,dy=-35,anchor='middle',label=True,size=15):
        x,y=self.point(ref,pin);n=self.net(ref,pin);self.attached.add((ref,pin));xx,yy=x+dx,y+dy
        if n is None:
            self.l([(x-5,y-5),(x+5,y+5)],MUTED);self.l([(x-5,y+5),(x+5,y-5)],MUTED);return
        self.wire(n,(x,y),(xx,yy))
        if n=='GND' and dx==0 and dy>=0:self.ground(xx,yy)
        elif label:self.label(xx,yy-8,n,anchor,size)
    def link(self,a,b,via=()):
        n=self.net(*a);assert n==self.net(*b) and n is not None,(a,b,n,self.net(*b))
        self.wire(n,self.point(*a),*via,self.point(*b));self.attached.update((a,b))
    def r(self,ref,x,y,vertical=False,**kwargs):return self.two(ref,x,y,vertical,**kwargs)
    def two(self,ref,x,y,vertical=False,reverse=False,small=False):
        p=self.circuit.parts[ref];k=p['kind'];keys=list(p['pins']);scale=(.7 if isinstance(small,bool) else small) if small else 1
        def tr(xx,yy):
            if reverse:xx=-xx
            if vertical:xx,yy=-yy,xx
            return x+xx*scale,y+yy*scale
        def seg(pts):self.l([tr(*q) for q in pts],INK,1.8)
        ends=[tr(-45,0),tr(45,0)]
        for key,xy in zip(keys,ends):self.pin(ref,key,*xy)
        if k=='R':
            seg([(-45,0),(-23,0)]);seg([(23,0),(45,0)])
            self.poly([tr(-23,-8),tr(23,-8),tr(23,8),tr(-23,8)],'#fff',INK)
        elif k=='F':
            seg([(-45,0),(45,0)]);self.poly([tr(-23,-10),tr(23,-10),tr(23,10),tr(-23,10)],'#fff',INK);seg([(-25,0),(25,0)])
        elif k in ('C','CP'):
            seg([(-45,0),(-5,0)]);seg([(5,0),(45,0)]);seg([(-5,-16),(-5,16)]);seg([(5,-16),(5,16)])
            if k=='CP':self.t(*tr(-20,-19),'+',15)
        elif k in ('D','LED'):
            seg([(-45,0),(-15,0)]);self.poly([tr(-15,-13),tr(-15,13),tr(12,0)],'#fff',INK)
            seg([(12,-15),(12,15)]);seg([(12,0),(45,0)])
            self.t(*tr(-24,23),'A',10);self.t(*tr(20,23),'K',10)
            if k=='LED':
                for d in (0,15):
                    seg([(-3+d,-23),(14+d,-39)]);self.poly([tr(14+d,-39),tr(7+d,-35),tr(11+d,-31)],INK,INK)
        else:raise ValueError(k)
        size=13 if small else 16
        if vertical:
            self.t(x+17,y-5,ref,size,True);self.t(x+17,y+16,p['value'],size-1)
        else:
            self.t(x,y-31*scale,ref,size,True,anchor='middle');self.t(x,y-12*scale,p['value'],size-1,anchor='middle')
        return ends
    def npn(self,ref,x,y):
        p=self.circuit.parts[ref];keys=list(p['pins']);bk=next(k for k in keys if k.endswith('B'));ck=next(k for k in keys if k.endswith('C'));ek=next(k for k in keys if k.endswith('E'))
        self.circ(x,y,35,'#fff',INK);self.l([(x-16,y-22),(x-16,y+22)],INK,3)
        self.l([(x-60,y),(x-16,y)],INK);self.l([(x-16,y-12),(x+20,y-35),(x+20,y-60)],INK)
        self.l([(x-16,y+12),(x+20,y+35),(x+20,y+60)],INK)
        self.poly([(x+16,y+32),(x+3,y+28),(x+10,y+18)],INK,INK)
        self.pin(ref,bk,x-60,y);self.pin(ref,ck,x+20,y-60);self.pin(ref,ek,x+20,y+60)
        self.t(x+51,y-18,ref,18,True);self.t(x+51,y+5,p['value'],14)
        self.t(x-53,y-10,bk,12);self.t(x+25,y-44,ck,12);self.t(x+25,y+49,ek,12)
    def pmos(self,ref,x,y):
        self.circ(x,y,38,'#fff',INK)
        self.l([(x-60,y),(x-23,y)],INK);self.l([(x-23,y-24),(x-23,y+24)],INK,2.5)
        for a,b in [(-29,-11),(-7,7),(11,29)]:self.l([(x-9,y+a),(x-9,y+b)],INK,3)
        self.l([(x-9,y-23),(x+20,y-23),(x+20,y-65)],INK)
        self.l([(x-9,y+23),(x+20,y+23),(x+20,y+65)],INK)
        self.l([(x+20,y-23),(x+20,y),(x-9,y)],INK)
        self.poly([(x+6,y),(x-2,y-5),(x-2,y+5)],INK,INK)
        self.pin(ref,'1G',x-60,y);self.pin(ref,'2S',x+20,y-65);self.pin(ref,'3D',x+20,y+65)
        self.t(x+57,y-7,ref+' AO3401A',18,True);self.t(x+57,y+19,'P-MOS / 1=G 2=S 3=D',14)
        self.t(x-54,y-12,'1G',12);self.t(x+24,y-43,'2S',12);self.t(x+24,y+50,'3D',12)
    def switch(self,ref,x,y):
        p=self.circuit.parts[ref];pins=list(p['pins']);top='NO' if ref=='S1' else '1';bottom='COM' if ref=='S1' else '2'
        self.l([(x,y-45),(x,y-17)],INK);self.l([(x,y+17),(x,y+45)],INK)
        self.circ(x,y-17,3,'#fff',INK);self.circ(x,y+17,3,'#fff',INK);self.l([(x,y+17),(x+24,y-12)],INK)
        self.pin(ref,top,x,y-45);self.pin(ref,bottom,x,y+45)
        self.t(x+40,y-7,ref,17,True);self.t(x+40,y+17,p['value'],14)
        self.t(x-8,y-22,top,11,anchor='end');self.t(x-8,y+34,bottom,11,anchor='end')
        if 'NC' in pins:
            self.pin(ref,'NC',x+40,y-17);self.stub(ref,'NC');self.t(x+43,y-30,'NC',11)
    def module(self,ref,x,y,w,h,left,right=(),title=None):
        self.rect(x,y,w,h,'#f5f8f6',WIRE,6);self.t(x+w/2,y+31,ref,21,True,anchor='middle')
        self.t(x+w/2,y+57,title or self.circuit.parts[ref]['value'],16,False,anchor='middle')
        for side,items in [('L',left),('R',right)]:
            for pin,yy in items:
                px=x-24 if side=='L' else x+w+24;bx=x if side=='L' else x+w
                self.pin(ref,pin,px,yy);n=self.net(ref,pin)
                self.l([(px,yy),(bx,yy)],netcolor(n) if n else MUTED,2,n)
                self.t(x+12 if side=='L' else x+w-12,yy+5,pin,15,False,INK,'start' if side=='L' else 'end')
    def svg(self):
        a=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(self.title)}" style="font-family:Apple SD Gothic Neo,Malgun Gothic,sans-serif"><title>{html.escape(self.title)}</title>']
        for kind,p,n in self.ops:
            at=f' data-net="{html.escape(n,quote=True)}" class="net"' if n else ''
            if kind=='text':
                x,y,s,z,b,c,al=p;a.append(f'<text x="{x}" y="{y}" font-size="{z}" font-weight="{700 if b else 400}" fill="{c}" text-anchor="{al}"{at}>{html.escape(s)}</text>')
            elif kind=='line':
                pts,c,lw,dash=p;v=' '.join(f'{x},{y}' for x,y in pts);a.append(f'<polyline points="{v}" fill="none" stroke="{c}" stroke-width="{lw}"'+(' stroke-dasharray="7 6"' if dash else '')+at+'/>')
            elif kind=='rect':
                x,y,w,h,f,s,r=p;a.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}" stroke="{s}"/>')
            elif kind=='circle':
                x,y,r,f,s=p;a.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" stroke="{s}"{at}/>')
            elif kind=='poly':
                pts,f,s=p;v=' '.join(f'{x},{y}' for x,y in pts);a.append(f'<polygon points="{v}" fill="{f}" stroke="{s}" stroke-width="1.8"/>')
        return ''.join(a)+'</svg>'
    def pdf(self,c):
        for kind,p,n in self.ops:
            if kind=='text':
                x,y,s,z,b,col,al=p;c.setFillColor(hc(col));c.setFont('KB' if b else 'KR',z)
                {'start':c.drawString,'end':c.drawRightString,'middle':c.drawCentredString}[al](x,H-y,s)
            elif kind=='line':
                pts,col,lw,dash=p;c.saveState();c.setStrokeColor(hc(col));c.setLineWidth(lw)
                if dash:c.setDash(7,6)
                path=c.beginPath();path.moveTo(pts[0][0],H-pts[0][1])
                for x,y in pts[1:]:path.lineTo(x,H-y)
                c.drawPath(path);c.restoreState()
            elif kind=='rect':
                x,y,w,h,f,s,r=p;c.setFillColor(hc(f));c.setStrokeColor(hc(s));c.setLineWidth(1);c.roundRect(x,H-y-h,w,h,r,fill=1,stroke=1)
            elif kind=='circle':
                x,y,r,f,s=p;c.setFillColor(hc(f));c.setStrokeColor(hc(s));c.circle(x,H-y,r,fill=1,stroke=1)
            elif kind=='poly':
                pts,f,s=p;c.setFillColor(hc(f));c.setStrokeColor(hc(s));c.setLineWidth(1.8);path=c.beginPath();path.moveTo(pts[0][0],H-pts[0][1])
                for x,y in pts[1:]:path.lineTo(x,H-y)
                path.close();c.drawPath(path,fill=1,stroke=1)
