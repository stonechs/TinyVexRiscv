from pathlib import Path
import sys,io,os,tarfile,re,struct,subprocess,stat,gzip,json,hashlib
def pack(files):
 buf=bytearray()
 def append(b):
  buf.extend(b)
  buf.extend(b'\0'*(-len(buf)%4))
 for i,(name,(mode,data)) in enumerate(list(files.items())+[('TRAILER!!!',(0,b''))]):
  name=name.encode()+b'\0'
  append(b'070701'+(''.join('%08x'%val for val in (i+1,mode,0,0,1,0,len(data),0,0,5 if name==b'dev/console\0' else 0,1 if name==b'dev/console\0' else 0,len(name),0))).encode()+name)
  append(data)
 return bytes(buf)
def add(name,data,mode=0o100755):
 for p in reversed(Path(name).parents):
  if str(p)!='.':files.setdefault(p.as_posix(),(0o40755,b''))
 files[name]=(mode,data)
files={}
vm_dir=Path(os.getenv('STA_VM_DIR','.')).resolve()
pre=vm_dir/'pre.cpio'
if not pre.exists():
 for name,info in json.loads((vm_dir/'dep.json').read_text()).items():
  d=(vm_dir/(name+'.deb')).read_bytes()
  assert hashlib.sha256(d).hexdigest()==info['SHA256']
  i=8
  while i<len(d):
   h=d[i:i+60];l=int(h[48:58]);body=d[i+60:i+60+l];i+=60+l+l%2
   if h.startswith(b'data.tar'):break
  with tarfile.open(fileobj=io.BytesIO(body)) as t:
   for x in t:
    p=x.name.removeprefix('./')
    if not p.startswith(('usr/bin/','bin/','lib/','usr/lib/','lib64/','usr/share/tcltk/')):continue
    if x.isfile():add(p,t.extractfile(x).read())
    if x.issym():add(p,x.linkname.encode(),0o120777)
 add('bin/sh',b'busybox',0o120777)
 add('dev/console',b'',0o20600)
 add('dev/null',b'',0o100666)
 for d in ('proc','sys','tmp','root'):add(d,b'',0o40755)
 print([n for n in files if n.startswith(('bin/','usr/bin/','lib64/'))])
 pre.write_bytes(pack(files))
 files={}
add('init',b"""#!/bin/sh
export PATH=/bin:/usr/bin HOME=/root TCL_LIBRARY=/usr/share/tcltk/tcl8.6
busybox mount -t proc proc /proc
busybox mount -t sysfs sysfs /sys
busybox mount -t devtmpfs devtmpfs /dev
echo READY
sta -version
for TOP in cpu soc; do export TOP; sta -no_init -exit /main.tcl; echo status $?; done
echo FINISHED $?
busybox poweroff -f
""")
tag=sys.argv[1]
for f in sys.argv[2:]:add(Path(f).name,Path(f).read_bytes())
add('main.tcl',Path(tag+'.tcl').read_bytes())
Path(tag+'.cpio').write_bytes(pre.read_bytes()+pack(files))
cmd=[vm_dir/'qemu/qemu-system-x86_64.exe','-L',vm_dir/'qemu/share','-nodefaults','-machine','pc,accel=tcg','-cpu','max','-m','384M','-nic','none','-display','none','-serial','stdio','-no-reboot','-kernel',vm_dir/'linux','-initrd',tag+'.cpio','-append','console=ttyS0 panic=-1 quiet nokaslr random.trust_cpu=on']
with open(tag+'.log','wb') as out:subprocess.run(cmd,stdout=out,stderr=subprocess.STDOUT,timeout=1400,check=True)
print(Path(tag+'.log').read_text(errors='replace')[-360:])
