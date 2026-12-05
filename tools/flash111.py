import os, sys, hashlib, subprocess, struct
sys.path.insert(0, r"D:\fw203\touch_probe")
import cam, capstone
cam.SESSION = r"D:\fw203\sess_cam311"
HOST = r"D:\fw203\zv-e10-toolkit\zv-e10-toolkit-main\linux\host"
PY = r"D:\fw203\zv-e10-toolkit\zv-e10-toolkit-main\linux\.venv\Scripts\python.exe"
CLIENT = os.path.join(HOST, "zve10_terminal_client.py")
BIN  = r"D:\fw203\touch_probe\v111.bin"
CAVE = 0x754F800
CLEAN_FROM, CLEAN_TO = 0x754F700, 0x7550000
SCRATCH = 0x0780DC00
SCRATCH_LEN = 0x50
REL_INNER = 0x69D551C
REL_ENTRY = 0x69D54C8
PRESS     = 0x69D5460
MOVE      = 0x69D53D0
ORIGS = {REL_ENTRY: bytes([0x2d,0xe9,0xf0,0x43]),
         PRESS:     bytes([0x2d,0xe9,0xf0,0x43]),
         MOVE:      bytes([0x2d,0xe9,0xf0,0x47]),
         REL_INNER: bytes([0xff,0xf7,0x42,0xff])}
data = open(BIN,'rb').read()
print("payload", len(data), "md5", hashlib.md5(data).hexdigest())
assert CAVE+len(data) <= CLEAN_TO

def enc(src,dst,link):
    off = dst-(src+4); S=(off>>24)&1; I1=(off>>23)&1; I2=(off>>22)&1
    h1 = 0xF000|(S<<10)|((off>>12)&0x3FF)
    base = 0xD000 if link else 0x9000
    h2 = base|(((~I1)&1)<<13)|(((~I2)&1)<<11)|((off>>1)&0x7FF)
    return struct.pack("<HH",h1,h2)
md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
def esc(bs): return ''.join('\\%03o'%c for c in bs)
def w(a,bs,tag):
    cam.send("printf '%s'|busybox dd of=/proc/%s/mem bs=1 seek=%d count=%d 2>/dev/null;echo %s"
             % (esc(bs),PID,a,len(bs),tag), tag)
    return cam.dump(a,len(bs),tag+"r")

PID = str(cam.send("busybox pidof im.elf","d0").get("output") or "").strip()
print("pid:", PID)
if not PID.isdigit():
    raise SystemExit("拿不到 pid，停")

H_MOV = enc(MOVE, CAVE+0x00, False)
H_REL = enc(REL_INNER, CAVE+0x60, True)
assert [i.op_str for i in md.disasm(H_MOV,MOVE)] == ["#0x%x"%(CAVE+0x00)]
assert [i.op_str for i in md.disasm(H_REL,REL_INNER)] == ["#0x%x"%(CAVE+0x60)]
print("move -> %08x %s | release -> %08x %s"%(CAVE,H_MOV.hex(' '),CAVE+0x60,H_REL.hex(' ')))

# 1) 先把四个钩子全部复原
for a in (REL_ENTRY, PRESS, MOVE, REL_INNER):
    cur = cam.dump(a,4,"r%x"%a)
    if cur != ORIGS[a]:
        print("  复原 %08x: %s -> %s"%(a, cur.hex(' '), w(a,ORIGS[a],"o%x"%a).hex(' ')))
# 2) 清洞穴与便签
cam.send("busybox dd if=/dev/zero of=/proc/%s/mem bs=1 seek=%d count=%d 2>/dev/null;echo z1"
         % (PID, CLEAN_FROM, CLEAN_TO-CLEAN_FROM), "z1")
cam.send("busybox dd if=/dev/zero of=/proc/%s/mem bs=1 seek=%d count=%d 2>/dev/null;echo z2"
         % (PID, SCRATCH, SCRATCH_LEN), "z2")
# 3) 预检
tail = cam.dump(CAVE+0x404, (CLEAN_TO-1)-(CAVE+0x404)+1, "pc")
ok = len(tail) > 0 and tail.count(0) == len(tail)
print("清后洞穴尾 %d 字节全零: %s" % (len(tail), ok))
if not ok:
    raise SystemExit("洞穴尾部不干净，停")
# 4) 上传
o = subprocess.run([PY,"-B",CLIENT,"--session-dir",cam.SESSION,"--timeout","60",
                    "--upload-file",BIN,"--upload-dest","/setting/zvc/v111.bin"],
                   capture_output=True,text=True,cwd=HOST)
print("upload rc", o.returncode)
# 5) 写 payload + 回读
cam.send("busybox dd if=/setting/zvc/v111.bin of=/proc/%s/mem bs=1 seek=%d count=%d 2>/dev/null;echo w1"
         % (PID, CAVE, len(data)), "w1")
print("payload 回读一致:", cam.dump(CAVE,len(data),"w2")==data)
# 6) 挂钩 + 回读
r = w(MOVE, H_MOV, "h1");      print("move 钩:", r.hex(' '), r==H_MOV)
r = w(REL_INNER, H_REL, "h2"); print("release 钩:", r.hex(' '), r==H_REL)
print("现场: 551C=%s 54C8=%s 5460=%s 53D0=%s 便签=%s" % (
    cam.dump(REL_INNER,4,"e1").hex(' '), cam.dump(REL_ENTRY,4,"e2").hex(' '),
    cam.dump(PRESS,4,"e3").hex(' '), cam.dump(MOVE,4,"e4").hex(' '),
    cam.dump(SCRATCH,SCRATCH_LEN,"e5").hex(' ')))











