#!/usr/bin/env python3
"""Build offline cube assembly view from generated STLs and A2 PCB data."""
import json, re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
out=ROOT/'hardware/output/assembly-3d/cube'
out.mkdir(parents=True,exist_ok=True)
source=ROOT/'hardware/output/cube-print-prototype'
def mesh(name, transform):
    text=(source/name).read_text()
    v=[list(map(float,x)) for x in re.findall(r'vertex\s+([^\s]+)\s+([^\s]+)\s+([^\s]+)',text)]
    if not v or len(v)%3: raise ValueError(name)
    return [round(t,3) for p in v for t in transform(*p)]
meshes={
 'body':mesh('body.stl',lambda x,y,z:(x,35-y,35-z)),
 'tray':mesh('battery_tray.stl',lambda x,y,z:(x,y,z+14.55)),
 'lid':mesh('lid.stl',lambda x,y,z:(x,y,z+.4)),
 'baffle':mesh('led_baffle.stl',lambda x,y,z:(x+4,y+4,33.5-z)),
}
pads=json.loads((ROOT/'hardware/output/cube-pcb/a2_pads.json').read_text())
parts=json.loads((ROOT/'hardware/output/cube-pcb/a2pcb_spec.json').read_text())['parts']
data={'mesh':meshes,'pads':{k:[round(v['x']+2.26,3),round(26.39-v['y'],3),8.4] for k,v in pads.items() if k.startswith('J_')},'parts':[{'ref':p['ref'],'x':round(p['x']+2.26,3),'y':round(26.39-p['y'],3),'h':p.get('h',1),'side':p['side'],'value':p['value']} for p in parts]}
template=(ROOT/'hardware/work/assembly3d/cube_view_template.html').read_text()
(out/'index.html').write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':'))))
print('created',out/'index.html','meshes', {k:len(v)//9 for k,v in meshes.items()},'parts',len(parts))
