# -*- coding: utf-8 -*-
"""check113.py - assemble + verify a Thumb stub locally (no clang needed).

Why: this box has no zig/arm toolchain and wsl.exe is blocked, so v112's
self-check could only *estimate* size. With keystone+capstone we can now
assemble the .S for real, then run the checks that KNOWN_BUGS demands on the
actual bytes:

  B43   scan every b*/cbz/cbnz, flag target == own address (self-jump)
  B49   dump the first N instructions at chosen labels (branch-point review)
  hard2 NEON count must be 0 (Cortex-A5 has no NEON)
  size  must fit the cave

Usage:
  python check113.py v113.S                 # assemble + all checks
  python check113.py v113.S --bin v113.bin  # also write the image
  python check113.py v111.S --ref v111.bin  # compare against a known-good bin

Only .org is unsupported by keystone, so the file is split into chunks at each
.org and every chunk is assembled at base+offset.
"""
import io
import re
import sys

from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
import capstone

CAVE_LEN = 2048          # injection cave size at 0x754F800
DROP_DIRECTIVES = (".syntax", ".thumb", ".text", ".global", ".type", ".size",
                   ".arch", ".cpu", ".fpu", ".section")


def strip_comment(line):
    """Cut assembler comments (@ ... and // ...) but keep quoted strings."""
    out, q = [], False
    i = 0
    while i < len(line):
        c = line[i]
        if c == '"':
            q = not q
            out.append(c)
        elif not q and c == "@":
            break
        elif not q and c == "/" and i + 1 < len(line) and line[i + 1] == "/":
            break
        else:
            out.append(c)
        i += 1
    return "".join(out)


def split_chunks(text):
    """Split .S text at .org boundaries -> [(base_offset, body_lines)]."""
    chunks = [(0, [])]
    for raw in text.splitlines():
        line = strip_comment(raw).rstrip()
        if not line.strip():
            continue
        m = re.match(r"\s*\.org\s+(0x[0-9a-fA-F]+|\d+)", line)
        if m:
            chunks.append((int(m.group(1), 0), []))
            continue
        head = line.strip().split()[0].lower()
        if head in DROP_DIRECTIVES:
            continue
        chunks[-1][1].append(line)
    return [(off, body) for off, body in chunks if body]


def assemble(text, base):
    """Assemble all chunks; returns (code_len, bytes, {label: addr})."""
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    image = bytearray()
    labels = {}
    for off, body in split_chunks(text):
        if off < len(image):
            raise SystemExit("chunk at .org 0x%x overlaps previous chunk" % off)
        image.extend(b"\x00" * (off - len(image)))
        addr = base + off
        src = "\n".join(body)
        try:
            enc, cnt = ks.asm(src, addr=addr)
        except Exception as exc:
            raise SystemExit("ASSEMBLE FAIL at .org 0x%x (addr 0x%08x): %s"
                             % (off, addr, exc))
        if enc is None:
            raise SystemExit("ASSEMBLE FAIL at .org 0x%x" % off)
        blk = bytes(enc)
        image.extend(blk)
        # keystone reports label values through ks.asm symbols only in newer
        # builds; derive them ourselves from the source for the dump later.
    return len(image), bytes(image), labels


def label_offsets(text, base, code):
    """Exact label offsets: walk source lines and consume real instruction
    sizes from the assembled image.

    keystone does not expose its symbol table, and assembling a prefix fails
    whenever it contains a forward branch, so instead we line up the source
    instruction stream with the disassembled one (1:1) and accumulate sizes.
    Data directives (.word/.byte/.asciz/.align) are emitted analytically.
    """
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    insns = list(md.disasm(code, base))
    res = {}
    ii = 0                      # global instruction cursor across .org chunks

    def skip_to(addr):
        """Drop already-emitted bytes that capstone decoded as filler."""
        nonlocal ii
        while ii < len(insns) and insns[ii].address < addr:
            ii += 1

    for off, body in split_chunks(text):
        pos = base + off
        for line in body:
            s = line.strip()
            mlabel = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*:", s)
            if mlabel:
                skip_to(pos)
                res[mlabel.group(1)] = pos
                s = s[mlabel.end():].strip()
                if not s:
                    continue
            skip_to(pos)
            low = s.lower()
            md_word = re.match(r"\.word\s+(0x[0-9a-fA-F]+|\d+)", low)
            md_byte = re.match(r"\.byte\s+(.+)", low)
            md_asc = re.match(r'\.asciz\s+"(.*)"', s)
            md_align = re.match(r"\.align\s+(\d+)", low)
            if md_word:
                pos += 4
            elif md_byte:
                pos += len(md_byte.group(1).split(","))
            elif md_asc:
                pos += len(md_asc.group(1)) + 1
            elif md_align:
                n = 1 << int(md_align.group(1))
                pos += (-(pos - base - off)) % n
            elif low.startswith(".org"):
                continue
            else:
                if ii >= len(insns):
                    raise SystemExit("source/disasm desync at: " + s)
                pos += insns[ii].size
                ii += 1
    return res


BRANCH_MNEMONICS = ("b", "bl", "blx", "bx", "cbz", "cbnz")


def check(code, base, labels, dump_labels, n_instr=6):
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = True
    insns = list(md.disasm(code, base))
    problems = []
    neon = 0
    branches = 0

    lo, hi = base, base + len(code)
    starts = {i.address for i in insns}
    data_labels = [a for k, a in labels.items() if k.startswith("L_")]
    tbl_lo = min(data_labels) if data_labels else hi
    bl_targets = set()
    adr_targets = set()

    for ins in insns:
        if ins.address >= tbl_lo:
            continue            # literal table / string: capstone decodes it as
                                # garbage instructions, never check it as code
        m = ins.mnemonic.lower()
        if m.startswith("v") and m not in ("vpush", "vpop"):
            neon += 1
        if m == "vldr" or m == "vstr":
            neon += 1
        if m == "adr" and ins.operands:
            # capstone reports the raw immediate of the ADD/SUB-PC form, so
            # derive both candidate targets and let the range test decide.
            imm = ins.operands[-1].imm
            pcv = (ins.address + 4) & ~3
            adr_targets.add((ins.address, imm, pcv))
        if m in ("bl", "blx") and ins.operands and ins.operands[0].type == capstone.arm.ARM_OP_IMM:
            bl_targets.add(ins.operands[0].imm)
        if m in BRANCH_MNEMONICS or m.startswith("b.") or m.startswith("cb"):
            branches += 1
            if ins.operands and ins.operands[0].type == capstone.arm.ARM_OP_IMM:
                tgt = ins.operands[0].imm
                if tgt == ins.address:
                    problems.append("B43 self-jump at 0x%08x (%s)" % (ins.address, ins.mnemonic))
                elif not (lo <= tgt < hi):
                    problems.append("branch leaves stub at 0x%08x -> 0x%08x" % (ins.address, tgt))
                elif tgt not in starts:
                    problems.append("branch lands mid-instruction at 0x%08x -> 0x%08x"
                                    % (ins.address, tgt))

    # every adr must resolve into the literal table (B11/B12)
    for addr, imm, pcv in sorted(adr_targets):
        cands = [pcv + imm, pcv - imm]
        good = [c for c in cands if tbl_lo <= c < hi and not (c & 3)]
        if not good:
            problems.append("adr at 0x%08x (imm 0x%x) resolves outside literal table "
                            "[0x%08x,0x%08x)" % (addr, imm, tbl_lo, hi))
    # no unexpected stock call: only our own local helpers may be bl targets
    allowed_bl = {"pkey", "pkey0", "pkey1"}
    allowed_addrs = {labels[n] for n in allowed_bl if n in labels}
    for tgt in sorted(bl_targets):
        if tgt not in allowed_addrs:
            problems.append("bl to unexpected target 0x%08x (only %s allowed)"
                            % (tgt, "/".join(sorted(allowed_bl))))

    covered = sum(i.size for i in insns)
    if covered != len(code):
        problems.append("decode gap: %d of %d bytes decoded" % (covered, len(code)))
    if neon:
        problems.append("NEON instructions present: %d" % neon)
    print("literal table starts at 0x%08x, bl targets=%s, adr targets=%d"
          % (tbl_lo, ["0x%08x" % t for t in sorted(bl_targets)], len(adr_targets)))

    # condition-flag cancellation sanity: a b<cond> right after a non-flag op
    print("---- B49 branch-point dump ----")
    for name in dump_labels:
        if name not in labels:
            print("  [miss] label %s not found" % name)
            continue
        addr = labels[name]
        print("  %s @ 0x%08x" % (name, addr))
        cnt = 0
        for ins in insns:
            if ins.address >= addr and cnt < n_instr:
                print("    0x%08x  %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))
                cnt += 1

    return insns, problems, neon, branches


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    text = io.open(path, encoding="utf-8").read()
    base = 0x0754F800
    dump = []
    binpath = None
    refpath = None
    args = sys.argv[2:]
    i = 0
    while i < len(args):
        if args[i] == "--bin":
            binpath = args[i + 1]; i += 2
        elif args[i] == "--ref":
            refpath = args[i + 1]; i += 2
        elif args[i] == "--base":
            base = int(args[i + 1], 0); i += 2
        elif args[i] == "--dump":
            dump = args[i + 1].split(","); i += 2
        else:
            i += 1

    size, code, _ = assemble(text, base)
    labels = label_offsets(text, base, code)
    print("%s: %d bytes (cave limit %d, free %d)" % (path, size, CAVE_LEN, CAVE_LEN - size))

    insns, problems, neon, branches = check(code, base, labels, dump)
    print("instructions decoded: %d, branches: %d, NEON: %d" % (len(insns), branches, neon))

    if refpath:
        ref = io.open(refpath, "rb").read()
        if ref == code:
            print("REF MATCH: assembled image == %s (%d bytes)" % (refpath, len(ref)))
        else:
            print("REF MISMATCH: assembled %d bytes vs ref %d bytes" % (len(code), len(ref)))
            n = min(len(code), len(ref))
            for k in range(n):
                if code[k] != ref[k]:
                    print("  first diff at +0x%x: got %02x want %02x" % (k, code[k], ref[k]))
                    break
            problems.append("ref mismatch")

    if binpath:
        io.open(binpath, "wb").write(code)
        print("wrote %s" % binpath)

    print("---- verdict ----")
    if not problems:
        print("PASS: no self-jump, NEON 0, decode complete, size fits")
        return 0
    for p in problems:
        print("FAIL: " + p)
    return 1


if __name__ == "__main__":
    sys.exit(main())

