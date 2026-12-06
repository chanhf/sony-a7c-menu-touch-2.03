"""flash113.py (PC path) - push v139 into im.elf RAM over USB.

v139 = v111 + popup_path (B40 key synthesis). Cave layout/steps follow
D:\\fw203\\touch_probe\\v139.S section 9.

Order matters: disarm the hooks first, then rewrite the cave, then re-arm.
Zeroing the cave while a hook is live would send a tap into half-written code.

usage: python upload113.py [session-dir]
"""
import hashlib
import os
import subprocess
import sys
import time

sys.path.insert(0, r'D:\fw203\touch_probe')
import cam

HOST = r'D:\fw203\zv-e10-toolkit\zv-e10-toolkit-main\linux\host'
CLIENT = os.path.join(HOST, 'zve10_terminal_client.py')
PY = sys.executable
BIN = r'D:\fw203\touch_probe\v139.bin'
MD5_v139 = '668e555dc4c599b4c1c30f0e3e8a6fae'
SIZE = 1808

CAVE = 123009024
CLEAN_FROM = 123008768
CLEAN_LEN = 2304
SCRATCH = 125885440
SCRATCH_LEN = 88
HOOK_MOVE = 110973904
HOOK_REL = 110974236
PID = '162'
D = '/setting/zvc/'


def sh(cmd, tag, timeout=90):
    r = cam.send(cmd, tag, timeout)
    out = r.get('output') if r else None
    if out is None:
        raise RuntimeError('fail %s: %r' % (tag, str(r)[:300]))
    return out


def hexat(addr, n, tag):
    o = sh('busybox dd if=/proc/%s/mem bs=1 skip=%d count=%d 2>/dev/null|busybox xxd -p' % (PID, addr, n), tag)
    return ''.join(c for c in o if c in '0123456789abcdefABCDEF').lower()


def put_file(addr, name, tag, count):
    sh('busybox dd if=%s%s of=/proc/%s/mem bs=1 seek=%d count=%d 2>/dev/null' % (D, name, PID, addr, count), tag)


def upload(src, dst):
    o = subprocess.run([PY, '-B', CLIENT, '--session-dir', cam.SESSION, '--timeout', '120',
                        '--upload-file', src, '--upload-dest', dst, '--upload-mode', '644'],
                       capture_output=True, text=True, cwd=HOST)
    if o.returncode != 0:
        raise RuntimeError('upload failed ' + (o.stdout + o.stderr)[-300:])


def run():
    local = hashlib.md5(open(BIN, 'rb').read()).hexdigest()
    print('local v139', local, SIZE)
    if local != MD5_v139 or os.path.getsize(BIN) != SIZE:
        print('local payload mismatch, abort')
        return 3

    pid = sh('pidof im.elf', 'a0').strip()
    print('pid', pid)
    if pid != PID:
        print('pid mismatch, abort')
        return 2
    vm, vr = hexat(HOOK_MOVE, 4, 'a1'), hexat(HOOK_REL, 4, 'a2')
    print('hooks before', vm + '/' + vr)

    upload(BIN, D + 'touch_v139.bin')
    got = sh('busybox md5sum %stouch_v139.bin' % D, 'a3').split()[0]
    print('device copy', got)
    if got != MD5_v139:
        print('device copy mismatch, abort')
        return 4

    sh('busybox dd if=%shook_move_factory.bin of=/proc/%s/mem bs=1 seek=%d count=4 2>/dev/null'
       % (D, PID, HOOK_MOVE), 'a4')
    sh('busybox dd if=%shook_rel_factory.bin of=/proc/%s/mem bs=1 seek=%d count=4 2>/dev/null'
       % (D, PID, HOOK_REL), 'a5')
    print('hooks disarmed')

    sh('busybox dd if=/dev/zero of=/proc/%s/mem bs=1 seek=%d count=%d 2>/dev/null'
       % (PID, CLEAN_FROM, CLEAN_LEN), 'a6')
    sh('busybox dd if=/dev/zero of=/proc/%s/mem bs=1 seek=%d count=%d 2>/dev/null'
       % (PID, SCRATCH, SCRATCH_LEN), 'a7')
    put_file(CAVE, 'touch_v139.bin', 'a8', SIZE)

    rb = sh('busybox dd if=/proc/%s/mem bs=1 skip=%d count=%d 2>/dev/null|busybox md5sum'
            % (PID, CAVE, SIZE), 'a9').split()[0]
    print('readback', rb)
    if rb != MD5_v139:
        print('READBACK_FAIL, hooks left factory')
        return 5

    put_file(HOOK_MOVE, 'hook_move_on.bin', 'b1', 4)
    put_file(HOOK_REL, 'hook_rel_on.bin', 'b2', 4)
    vm2, vr2 = hexat(HOOK_MOVE, 4, 'b3'), hexat(HOOK_REL, 4, 'b4')
    print('hooks after', vm2 + '/' + vr2)
    if vm2 != '7af3169a' or vr2 != '7af3a0d9':
        put_file(HOOK_MOVE, 'hook_move_factory.bin', 'c1', 4)
        put_file(HOOK_REL, 'hook_rel_factory.bin', 'c2', 4)
        print('HOOK_FAIL, restored factory')
        return 6

    time.sleep(3)
    p2 = sh('pidof im.elf', 'b5').strip()
    if p2 != PID:
        put_file(HOOK_MOVE, 'hook_move_factory.bin', 'c3', 4)
        put_file(HOOK_REL, 'hook_rel_factory.bin', 'c4', 4)
        print('PID_CHANGED', p2, 'restored factory')
        return 7
    print('v139_ARMED pid=%s scratch zeroed' % PID)
    return 0


if __name__ == '__main__':
    if len(sys.argv) > 1:
        cam.SESSION = sys.argv[1]
    sys.exit(run())



