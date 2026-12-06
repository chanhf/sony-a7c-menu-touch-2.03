"""sd_inject.py - PC-driven injection, payload sourced from the SD card copy.

The camera's Linux side cannot read the SD card (raw /dev/mmca returns EIO), so
the flow is: PC reads the card (reader or the camera in mass-storage mode),
verifies every byte against known md5, then writes only im.elf's RAM through the
terminal session. No flash is touched.

usage:
    python sd_inject.py verify E:\ZVC\a7c          # check a card/dir, copy to cache
    python sd_inject.py inject [dir] [session]     # inject from dir/cache

cache default: D:\\fw203\\sdcard\\ZVC\\a7c
"""
import hashlib
import os
import shutil
import sys
import time

sys.path.insert(0, r'D:\fw203\touch_probe')
import cam

CACHE = r'D:\fw203\sdcard\ZVC\a7c'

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

NEED = {
    'touch_v111.bin': MD5_PAY,
    'hook_move_on.bin': MD5_MM,
    'hook_move_factory.bin': MD5_MF,
    'hook_rel_on.bin': MD5_RM,
    'hook_rel_factory.bin': MD5_RF,
}


def md5(b):
    return hashlib.md5(b).hexdigest()


def verify_dir(d):
    ok = True
    for name, want in NEED.items():
        p = os.path.join(d, name)
        if not os.path.exists(p):
            print('MISSING', name)
            ok = False
            continue
        got = md5(open(p, 'rb').read())
        flag = 'OK ' if got == want else 'BAD'
        print('%s %s %s' % (flag, name, got))
        ok = ok and got == want
    return ok


def sh(cmd, tag='i', timeout=60):
    r = cam.send(cmd, tag, timeout)
    if not r or 'output' not in r:
        raise RuntimeError('cmd failed: %s -> %r' % (cmd[:60], str(r)[:400]))
    return r['output']


def read_md5(addr, n, tag):
    out = sh('busybox dd if=/proc/%s/mem bs=1 skip=%d count=%d 2>/dev/null | busybox md5sum'
             % (PID, addr, n), tag)
    return out.split()[0]


def read_hex(addr, n, tag):
    out = sh('busybox dd if=/proc/%s/mem bs=1 skip=%d count=%d 2>/dev/null | busybox xxd -p'
             % (PID, addr, n), tag)
    return ''.join(c for c in out if c in '0123456789abcdefABCDEF').lower()


def write_hex(addr, data, tag, tries=2):
    h = data.hex()
    step = 96  # 48 B per command: the service caps a command line at 200 chars
    for i, off in enumerate(range(0, len(h), step)):
        chunk = h[off:off + step]
        cmd = ('echo %s | busybox xxd -r -p | busybox dd of=/proc/%s/mem bs=1 seek=%d 2>&1'
               % (chunk, PID, addr + off // 2))
        for k in range(tries):
            out = sh(cmd, '%s_%d_%d' % (tag, i, k))
            if not out.strip():
                break
            print('  chunk %d/%d retry %d: %s' % (i, (len(h) + step - 1) // step, k + 1, out.strip()[:80]))
        else:
            raise RuntimeError('chunk write failed at offset %d' % off)


def inject(d):
    global PID
    pay = open(os.path.join(d, 'touch_v111.bin'), 'rb').read()
    mm = open(os.path.join(d, 'hook_move_on.bin'), 'rb').read()
    rm = open(os.path.join(d, 'hook_rel_on.bin'), 'rb').read()
    mf = open(os.path.join(d, 'hook_move_factory.bin'), 'rb').read()
    rf = open(os.path.join(d, 'hook_rel_factory.bin'), 'rb').read()

    PID = sh('pidof im.elf', 'p0').strip()
    print('pid', PID)
    assert PID.isdigit(), 'im.elf not found'

    cur_m = read_hex(HOOK_MOVE, 4, 'p1')
    cur_r = read_hex(HOOK_REL, 4, 'p2')
    print('before move=%s rel=%s' % (cur_m, cur_r))
    if cur_m == mm.hex() and cur_r == rm.hex():
        got = read_md5(CAVE, len(pay), 'p3')
        print('hooks already on, payload md5 %s' % ('match' if got == MD5_PAY else 'MISMATCH ' + got))
        return 0 if got == MD5_PAY else 9
    if cur_m not in (mf.hex(), mm.hex()) or cur_r not in (rf.hex(), rm.hex()):
        print('UNEXPECTED hook bytes, abort (nothing written)')
        return 8

    sh('busybox dd if=/dev/zero of=/proc/%s/mem bs=1 seek=%d count=%d 2>/dev/null'
       % (PID, CLEAN_FROM, CLEAN_LEN), 'c1')
    sh('busybox dd if=/dev/zero of=/proc/%s/mem bs=1 seek=%d count=%d 2>/dev/null'
       % (PID, SCRATCH, SCRATCH_LEN), 'c2')
    write_hex(CAVE, pay, 'w1')

    got = read_md5(CAVE, len(pay), 'v1')
    if got != MD5_PAY:
        print('READBACK_FAIL', got)
        return 5
    print('payload readback ok')

    write_hex(HOOK_MOVE, mm, 'h1')
    write_hex(HOOK_REL, rm, 'h2')
    v_m = read_hex(HOOK_MOVE, 4, 'v2')
    v_r = read_hex(HOOK_REL, 4, 'v3')
    if v_m != mm.hex() or v_r != rm.hex():
        write_hex(HOOK_MOVE, mf, 'r1')
        write_hex(HOOK_REL, rf, 'r2')
        print('HOOK_FAIL', v_m, v_r)
        return 6
    print('hooks ok', v_m, v_r)

    time.sleep(3)
    p2 = sh('pidof im.elf', 'p9').strip()
    if p2 != PID:
        write_hex(HOOK_MOVE, mf, 'r3')
        write_hex(HOOK_REL, rf, 'r4')
        print('PID_CHANGED', PID, p2)
        return 7
    print('SD_OK pid=%s' % PID)
    return 0


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'inject'
    if mode == 'verify':
        src = sys.argv[2] if len(sys.argv) > 2 else CACHE
        if not verify_dir(src):
            sys.exit(3)
        if os.path.abspath(src) != os.path.abspath(CACHE):
            os.makedirs(CACHE, exist_ok=True)
            for n in NEED:
                shutil.copy2(os.path.join(src, n), os.path.join(CACHE, n))
            print('copied to cache')
        sys.exit(0)
    d = sys.argv[2] if len(sys.argv) > 2 else CACHE
    default_sess = open(r'D:\fw203\touch_probe\session.txt').read().strip()
    cam.SESSION = sys.argv[3] if len(sys.argv) > 3 else default_sess
    if not verify_dir(d):
        print('source verify FAILED, abort')
        sys.exit(3)
    sys.exit(inject(d))
