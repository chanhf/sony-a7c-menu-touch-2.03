"""sd_push.py - card-sourced injection: verify the files on the SD card on the PC,
push the payload to /setting/zvc/touch_v111.bin, then dd it into im.elf's RAM.

This closes the "replaceable source" loop: edit touch_v111.bin on the card, plug
the card into the PC, run this, and the camera runs the new bytes. The camera's
own Linux cannot read the card (raw /dev/mmca is EIO), so the PC is the reader.

usage:
    python sd_push.py <carddir> [session] [--no-upload]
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

MD5_PAY = 'b6adbfc6bc9610a65c6d3d521fae2eb2'
MD5_MM = '6364346309da6e0795f14c4cfc01eda7'
MD5_MF = '7619bd799104e93fb139aefe07478756'
MD5_RM = 'e3513b79e706a39cffa8bb38fa8f95f8'
MD5_RF = 'f13f47ae5520198506cfad02dd752742'

CAVE = 123009024
CLEAN_FROM = 123008768
CLEAN_LEN = 2304
SCRATCH = 125885440
SCRATCH_LEN = 80
HOOK_MOVE = 110973904
HOOK_REL = 110974236
PID = '162'
D = '/setting/zvc/'


def md5f(p):
    with open(p, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()


def sh(cmd, tag, timeout=90):
    r = cam.send(cmd, tag, timeout)
    out = r.get('output') if r else None
    if out is None:
        raise RuntimeError('fail %s: %r' % (tag, str(r)[:300]))
    return out


def hexat(addr, n, tag):
    o = sh('busybox dd if=/proc/%s/mem bs=1 skip=%d count=%d 2>/dev/null|busybox xxd -p' % (PID, addr, n), tag)
    return ''.join(c for c in o if c in '0123456789abcdefABCDEF').lower()


def upload(src, dst, mode='644'):
    o = subprocess.run([PY, '-B', CLIENT, '--session-dir', cam.SESSION, '--timeout', '120',
                        '--upload-file', src, '--upload-dest', dst, '--upload-mode', mode],
                       capture_output=True, text=True, cwd=HOST)
    if o.returncode != 0:
        raise RuntimeError('upload %s failed rc=%d %s' % (dst, o.returncode, (o.stdout + o.stderr)[-300:]))
    return True


def put(addr, name, tag):
    sh('busybox dd if=%s%s of=/proc/%s/mem bs=1 seek=%d 2>/dev/null' % (D, name, PID, addr), tag)


def run(d, do_upload=True):
    names = {'touch_v111.bin': MD5_PAY, 'hook_move_on.bin': MD5_MM,
             'hook_rel_on.bin': MD5_RM, 'hook_move_factory.bin': MD5_MF,
             'hook_rel_factory.bin': MD5_RF}
    for n, want in names.items():
        got = md5f(os.path.join(d, n))
        print(('OK ' if got == want else 'BAD'), n, got)
        if got != want:
            print('card file mismatch, abort (nothing pushed)')
            return 3

    pid = sh('pidof im.elf', 'a0').strip()
    print('pid', pid)
    if pid != PID:
        print('pid mismatch, abort')
        return 2
    vm, vr = hexat(HOOK_MOVE, 4, 'a1'), hexat(HOOK_REL, 4, 'a2')
    print('before hooks', vm + '/' + vr)
    # 先把钩子摘掉再改洞穴：否则清洞/重写的那一两秒里，钩子会跳到半截代码
    if vm == '7af3169a' or vr == '7af3a0d9':
        put(HOOK_MOVE, 'hook_move_factory.bin', 'a1f')
        put(HOOK_REL, 'hook_rel_factory.bin', 'a2f')
        print('hooks disarmed before rewrite')

    if do_upload:
        upload(os.path.join(d, 'touch_v111.bin'), D + 'touch_v111.bin')
        print('uploaded touch_v111.bin')
        got = sh('busybox md5sum %stouch_v111.bin' % D, 'a3').split()[0]
        print('device copy md5', got)
        if got != MD5_PAY:
            print('device copy mismatch after upload, abort')
            return 4

    sh('busybox dd if=/dev/zero of=/proc/%s/mem bs=1 seek=%d count=%d 2>/dev/null'
       % (PID, CLEAN_FROM, CLEAN_LEN), 'a4')
    sh('busybox dd if=/dev/zero of=/proc/%s/mem bs=1 seek=%d count=%d 2>/dev/null'
       % (PID, SCRATCH, SCRATCH_LEN), 'a5')
    put(CAVE, 'touch_v111.bin', 'a6')
    rb = sh('busybox dd if=/proc/%s/mem bs=1 skip=%d count=1324 2>/dev/null|busybox md5sum'
            % (PID, CAVE), 'a7').split()[0]
    print('payload readback', rb)
    if rb != MD5_PAY:
        print('READBACK_FAIL, hooks untouched')
        return 5

    put(HOOK_MOVE, 'hook_move_on.bin', 'a8')
    put(HOOK_REL, 'hook_rel_on.bin', 'a9')
    vm, vr = hexat(HOOK_MOVE, 4, 'b1'), hexat(HOOK_REL, 4, 'b2')
    print('after hooks', vm + '/' + vr)
    if vm != '7af3169a' or vr != '7af3a0d9':
        put(HOOK_MOVE, 'hook_move_factory.bin', 'c1')
        put(HOOK_REL, 'hook_rel_factory.bin', 'c2')
        print('HOOK_FAIL, restored factory')
        return 6

    time.sleep(3)
    p2 = sh('pidof im.elf', 'b3').strip()
    if p2 != PID:
        put(HOOK_MOVE, 'hook_move_factory.bin', 'c3')
        put(HOOK_REL, 'hook_rel_factory.bin', 'c4')
        print('PID_CHANGED', p2, 'restored factory')
        return 7
    print('SD_PUSH_OK pid=%s' % PID)
    return 0


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    d = args[0] if args else r'D:\fw203\sdcard\ZVC\a7c'
    sess = args[1] if len(args) > 1 else None
    if sess:
        cam.SESSION = sess
    sys.exit(run(d, '--no-upload' not in sys.argv))
