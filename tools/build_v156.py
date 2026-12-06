"""build_v156.py - replace gal_path's stale gates in v139 with the measured
playback flag.

Why
---
v139 (and v155) gated album paging on `byte[im.elf+0x001529AC]` and
`u32[im.elf+0x001579A8]`.  Those constants came from an earlier sample and read
the *same* value on the shooting screen and on the album screen in FW 2.03, so
whatever they gate, they do not separate the two screens:

    screen      byte[0x001529AC]   u32[0x001579A8]
    shooting    0x00               0x00000000
    album       0x00               0x00000000     <- v155 was dead on both

Measured replacement (libObj rw, module offset 0x13E90D0):

    screen                u32[libObj+0x13E90D0]
    shooting              0x00000000
    album grid            0x00000100
    single-image playback 0x00000100

Samples were taken twice per screen with a 3 s gap; the only bytes that moved
between two samples of the *same* screen were four timestamp bytes in the tail
of the segment (0x792b0ab / 0x792b0af / 0x792e620 / 0x792e6f0), which is why the
earlier "52 byte diff" list had to be filtered before anything in it was trusted.

What
----
32 bytes at 0x4a2, the same slot v155 rewrote, first thing in gal_path:

    ldr  the flag word
    strh it to note+0x50          (diagnostic: tells "gate never ran" from
                                   "gate saw an unexpected value")
    cmp  with 0x100
    bne.w done                    (fail-closed: not playback -> no keys at all)

Absolute constants below are build-time (libObj base 0x63BD000); reloc4.py
shifts them per session by module offset, exactly like the note constants.

Build-time output: 1808 B, md5 49f12793c9cb544d694a63a92c5018cf
"""
import hashlib
import os

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'payload', 'v139.bin')
DST = os.path.join(ROOT, 'payload', 'v156.bin')

NOTE = 0x0780DC00          # build-time note base (base + 0x1450C00)
FLAG = 0x077A60D0          # build-time libObj rw + 0x13E90D0
EXPECT = 0x100

ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
md.detail = True

b = bytearray(open(SRC, 'rb').read())
assert len(b) == 1808, len(b)
insns = list(md.disasm(bytes(b), 0))

gal = next(x.address for x in insns if x.mnemonic == 'movw' and x.op_str == 'r0, #0x29ac')
gates_end = next(x.address for x in insns if x.address > gal and x.mnemonic == 'ldrb.w'
                 and x.op_str == 'r3, [sp, #0x28]')
done = next(x.address for x in insns if x.mnemonic == 'add' and x.op_str == 'sp, #0x34')
assert gates_end - gal == 0x20, hex(gates_end - gal)
assert done == 0x680, hex(done)


def asm(text, addr):
    return bytes(ks.asm(text, addr)[0])


def cond_b_w(mnem, target, addr):
    code = asm('%s #%d' % (mnem, target - (addr + 4)), addr)
    assert len(code) == 4
    got = next(md.disasm(code, addr))
    assert got.operands[0].imm == target, 'branch @%#x -> %#x' % (addr, got.operands[0].imm)
    return code


code = b''
code += asm('movw r0, #0x%04x' % (FLAG & 0xFFFF), gal)
code += asm('movt r0, #0x%04x' % (FLAG >> 16), gal + len(code))
code += asm('ldr r2, [r0]', gal + len(code))
code += asm('movw r0, #0x%04x' % (NOTE & 0xFFFF), gal + len(code))
code += asm('movt r0, #0x%04x' % (NOTE >> 16), gal + len(code))
code += asm('strh r2, [r0, #0x50]', gal + len(code))
code += asm('movw r1, #0x%04x' % EXPECT, gal + len(code))
code += asm('cmp r2, r1', gal + len(code))
code += cond_b_w('bne.w', done, gal + len(code))
assert len(code) == 0x20, len(code)

b[gal:gates_end] = code
open(DST, 'wb').write(bytes(b))
for i in md.disasm(bytes(b[gal:gates_end]), gal):
    print('  %04x  %-8s %s' % (i.address, i.mnemonic, i.op_str))
print('wrote %s  %d B  md5 %s' % (DST, len(b), hashlib.md5(bytes(b)).hexdigest()))
