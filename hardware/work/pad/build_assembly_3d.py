#!/usr/bin/env python3
"""Generate an offline, explanatory 3D assembly viewer from project artifacts."""
import csv, json, re
from pathlib import Path
root=Path(__file__).resolve().parents[2]
out=root/'output/assembly-3d/pad/index.html'
def stl(path):
    rows=[]
    for line in path.read_text().splitlines():
        p=line.split()
        if len(p)==4 and p[0]=='vertex': rows.append([round(float(x),3) for x in p[1:]])
    assert len(rows)%3==0 and rows
    return [rows[i:i+3] for i in range(0,len(rows),3)]
def csvs(path):
    with path.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
input_dir=root/'output'
sensors=csvs(input_dir/'pad-layout/구멍_좌표.csv')
sensors=[{'id':r['ID'],'x':float(r['x_mm'])+6,'y':float(r['y_mm'])+6,'mux':int(r['먹스(0~6)']),'ch':int(r['채널(0~10)'])} for r in sensors if r['종류']=='센서']
led=csvs(input_dir/'pad-layout/LED_좌표.csv')
led=[{'chain':int(r['데이터선']),'n':int(r['체인번호']),'row':int(r['줄']),'col':int(r['열']),'x':float(r['x_mm'])+6,'y':float(r['y_mm'])+6} for r in led]
assert len(sensors)==77 and len(led)==384
boards=[]
for name,ox,oy in [('ctrl',21,6.5),('data',22,35.5),('input',166,8)]:
    d=json.loads((input_dir/f'pad-pcb/{name}/pad_{name}_spec.json').read_text())
    dims=[max(p[i] for p in d['outline']) for i in (0,1)]
    parts=[]
    for p in d['parts']:
        if p['ref'].startswith('J_'): continue
        flat=p.get('flat_body')
        if flat and flat[2]-flat[0]<40 and flat[3]-flat[1]<40:
            parts.append({'x':ox+flat[0],'y':oy+flat[1],'w':flat[2]-flat[0],'h':flat[3]-flat[1], 'z':min(float(p.get('h') or 1),5.5),'id':p['ref']})
        elif p.get('x') is not None:
            parts.append({'x':ox+float(p['x'])-1.5,'y':oy+float(p['y'])-1,'w':3,'h':2,'z':min(float(p.get('h') or 1),5.5),'id':p['ref']})
    boards.append({'id':name,'x':ox,'y':oy,'w':dims[0],'h':dims[1],'parts':parts})
data={'left':stl(input_dir/'pad-split-v2/left.stl'),'right':stl(input_dir/'pad-split-v2/right.stl'),'sensors':sensors,'leds':led,'boards':boards}
template=(root/'work/pad/assembly_3d_template.html').read_text()
out.write_text(template.replace('/*__DATA__*/', 'const DATA='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';'))
print('saved',out,'bytes',out.stat().st_size,'stl triangles',len(data['left'])+len(data['right']),'sensors',len(sensors),'led',len(led))
