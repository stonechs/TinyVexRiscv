import json,re,collections
from pathlib import Path
import sys
folder=Path(sys.argv[1])
m=json.loads((folder/'mapped.json').read_bytes())['modules']
from nangate45 import CPU, TOP
indices={}
board_ids={}
cpu=m['VexRiscv']; soc=m['murax_tangnano4k_jtag']
def safe(n):return re.sub('[^A-Za-z0-9_]+','_',n).strip('_')
def label(m):
 r=collections.defaultdict(list)
 for net,s in m['netnames'].items():
  if net.startswith('$'):continue
  for i,b in enumerate(s['bits']):
   r[b].append(net+('_'+str(i+s.get('offset',0)) if len(s['bits'])>1 else ''))
 return {b:min(l,key=lambda n:(not n.startswith(('RegFilePlugin_regFile[','FazyFetch_base_','FazyFetch_fetched','execute_FazyShift_count','FazyPipeline_result_reg','memory_arbitration_isValid','execute_arbitration_isValid','execute_FazyShift_running')),len(n))) for b,l in r.items()}
def export(top):
 ports={};cells=[];used=set();alias={};assign=[];kinds=collections.Counter()
 def add(p,name,ls):
  for i,b in enumerate(ls):
   if b in ('0','1','x','z'):continue
   ident=safe(name)+(f'_{i}' if len(ls)>1 else '')
   if p=='input' and b in alias:continue
   assert ident not in ports
   ports[ident]=p
   if p=='input':alias[b]=ident
   else:assign.append((ident,b))
 def emit(mod,prefix,bind):
  labels=label(mod)
  def ref(b):return bind.get(b,prefix+str(b)) if type(b)==int else b
  for j,(name,c) in enumerate(mod['cells'].items()):
   k=c['type'];con=c['connections']
   if k=='$scopeinfo':continue
   if k=='VexRiscv':
    mp={}
    for p,vs in sorted(con.items(),key=lambda pair:cpu["ports"][pair[0]]["direction"]):
     for b,x in zip(cpu['ports'][p]['bits'],vs):
      if type(b)==str and b in ('0','1') and cpu['ports'][p]['direction']=='output' and type(x)==int:
       alias[ref(x)]="1'b"+b
      if type(b)==int:
       if b in mp and ref(x)!=mp[b]:
        if cpu['ports'][p]['direction']=='output':assign.append((ref(x),mp[b]))
        else:raise RuntimeError((p,b,x))
       else:mp[b]=ref(x)
    emit(cpu,'C',mp)
   elif k=='$mem_v2':
    params=c['parameters']
    assert [int(params[x],2) for x in ('SIZE','WIDTH','RD_PORTS','WR_PORTS',
            'RD_CLK_ENABLE','RD_CLK_POLARITY','WR_CLK_ENABLE','WR_CLK_POLARITY')]==[32,32,2,1,3,3,1,0]
    assert con['RD_CLK']==cpu['ports']['io_mainClk']['bits']*2
    assert con['WR_CLK']==cpu['ports']['io_mainClk']['bits']
    assert set(con['RD_ARST']+con['RD_SRST'])=={'0'}
    assert len(set(con['WR_EN']))==1
    add('input','RF_Q',[ref(b) for b in con['RD_DATA']])
    for p in ('RD_ADDR','RD_EN','WR_ADDR','WR_DATA','WR_EN'):
     bits=con[p][:1] if p=='WR_EN' else con[p]
     add('output','RF_'+p,[ref(b) for b in bits])
   elif k=='SP':
    ir='instructionRam' in name
    width=int(c['parameters']['BIT_WIDTH'],2)
    for p,vs in con.items():
     if p=='CLK':continue
     if p in ('DO','DI'):vs=vs[:width]
     add('input' if p=='DO' else 'output',('IR' if ir else 'DR')+'_'+safe(name.split('.')[-1])+'_'+p,[ref(b) for b in vs])
   elif k in ('PLLVR','GW_JTAG'):
    for p,vs in con.items():
     if not vs:continue
     if p=='CLKOUT':add('input','clk',[ref(vs[0])])
     if p=='LOCK' or p.endswith('_o') and p!='tdo_pad_o':add('input','async_'+p,[ref(vs[0])])
     if p.startswith('tdo_er'):add('output','async_'+p,[ref(vs[0])])
   else:
    assert re.fullmatch(r'\w+_X\d+', k),k
    nm=prefix+str(j)
    if k.startswith('DFF'):nm+='_'+safe(labels.get(con['Q'][0],'unnamed'))
    if prefix=='C':indices[name]=nm
    else:board_ids[name]=nm
    args={p:ref(v[0]) for p,v in con.items() if v}
    cells.append((k,nm,args))
    kinds[k]+=1
 if top=='cpu':
  for p,d in cpu['ports'].items():
   if p=='io_mainClk':n='clk'
   elif p in ('iBus_rsp_payload_inst','iBus_rsp_valid') or p in ('iBus_cmd_payload_pc','iBus_cmd_valid'):n='IR_'+p
   elif p.startswith('dBus') or p=='storeSource' or p=='iBus_cmd_ready':n='DR_'+p
   else:n='async_'+p
   add(d['direction'],n,['C'+str(b) if type(b)==int else b for b in d['bits']])
  emit(cpu,'C',{})
 else:
  add('input','async_reset_n',['S'+str(soc['ports']['reset_n']['bits'][0])])
  add('output','async_LED',['S'+str(soc['ports']['LED']['bits'][0])])
  emit(soc,'S',{})
 def v(b):return alias.get(b,("1'b"+b if b in ('x','0','1','z') else 'n'+b))
 def w(b):return b if b in ports else v(b)
 lines=[]; active=set()
 for k,n,args in cells:
  active.update(args.values())
  lines.append(k+' '+n+' ('+', '.join('.'+p+'('+v(b)+')' for p,b in args.items())+');')
 for n,b in assign:
  if w(n)!=v(b):lines.append('assign '+w(n)+' = '+v(b)+';')
  active.add(b)
  if n not in ports:active.add(n)
 ports={p:d for p,d in ports.items() if d=='output' or p in {alias[b] for b in active if b in alias}}
 wires=sorted({v(b) for b in active if v(b).startswith('n')})
 pre=['module '+top+'('+','.join(ports)+');']+[d+' '+p+';' for p,d in ports.items()]+['wire '+n+';' for n in wires]
 (folder/(top+'.v')).write_text('\n'.join(pre+lines+['endmodule','\n']))
 print(top,len(cells),sum(v for k,v in kinds.items() if k.startswith('DFF')),collections.Counter((n.split('_')[0],d)for n,d in ports.items()))
 assert len(cells)==sum(v for n,v in kinds.items())
 if top=='cpu':(folder/'cpu_cells.json').write_text(json.dumps(indices))
for t in ['cpu','soc']:export(t)
(folder/'soc_cells.json').write_text(json.dumps(board_ids))
