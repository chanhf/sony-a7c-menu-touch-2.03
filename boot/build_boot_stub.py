"""build_boot_stub.py - boot-time autoexec stub for A7C FW2.03 (v6)

Idea (from huannanfeng/a7c-203-look-kit): take a copy of /usr/lib/libAK8975.so,
put a constructor stub at the start of .text and point DT_INIT at it, then load
it through /etc/ld.so.preload. The stub double-forks and execs the deploy script.

Deviations from the upstream design, each forced by a measured failure here:
 1. exist check uses open(O_RDONLY); access() is filtered in some contexts
 2. no /tmp_bt + mount(tmpfs): rootfs is read-only, mount() is refused in
    restricted processes
 3. recursion guard by /proc/self/cmdline: the child we spawn is exec'd with
    argv[0] = /setting/zvc/autoexec.sh, so its own constructor recognises it and
    returns immediately. The env-token variant was not reliable here and a
    failed guard doubles processes until RLIMIT_NPROC.
 4. 120 s uptime window (or /setting/zvc/a7c-force.flag): the stub only works
    right after boot, so a later exec never spawns helpers.
 5. stdin/stdout/stderr are redirected to /dev/null before exec, so helpers
    never hold a pipe that the camera tooling is waiting on.

usage: python build_boot_stub.py <libAK8975.so> <out.so> [--marker]
"""
from __future__ import annotations
import hashlib
import struct
import sys
from pathlib import Path

from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM

AUTOEXEC_SH = "/setting/zvc/autoexec.sh"
MARKER_PATH = "/setting/zvc/a7c-hook.log"
KILL1 = "/mnt/disable_hook"
KILL2 = "/mnt/disable.txt"
KILL3 = "/tmp/disable_hook"
FORCE = "/setting/zvc/a7c-force.flag"
ENVIRON = "/proc/self/environ"
CMDLINE = "/proc/self/cmdline"
UPTIME = "/proc/uptime"
DEVNULL = "/dev/null"
MARKER_MSG = "A7C_HOOK_RAN\n"


def words(data: bytes):
    return [struct.unpack_from("<I", data, i)[0] for i in range(0, len(data), 4)]


def emit_cmp(prefix: str, off: int, word: int, ok_label: str, fail_label: str) -> str:
    return (
        "    ldr r0, [r6, #%d]\n"
        "    movw r1, #%d\n"
        "    movt r1, #%d\n"
        "    cmp r0, r1\n"
        "    bne %s\n" % (off, word & 0xFFFF, (word >> 16) & 0xFFFF, fail_label)
    )


def build_code(with_marker: bool) -> bytes:
    path = AUTOEXEC_SH.encode()
    guard = []
    for i, w in enumerate(words(path)):
        guard.append(emit_cmp("cmd", i * 4, w, "guard_ok", "not_ours"))

    body = """
    push {r4, r5, r6, r7, lr}
    sub sp, sp, #128

    @ ---- guard: is this process the shell we spawned ourselves? ----
    adr r0, str_cmdline
    mov r1, #0
    mov r7, #5
    svc #0
    cmp r0, #0
    blt guard_skip
    mov r4, r0
    mov r0, r4
    mov r1, sp
    mov r2, #64
    mov r7, #3
    svc #0
    mov r5, r0
    mov r0, r4
    mov r7, #6
    svc #0
    cmp r5, #GUARD_LEN
    blt guard_skip
    mov r6, sp
""" + "".join(guard) + """
    b exit_clean
not_ours:
guard_skip:
GUARD_MARKER
    @ ---- killswitch ----
    adr r0, str_kill1
    mov r1, #0
    mov r7, #5
    svc #0
    cmp r0, #0
    bge exit_clean
    adr r0, str_kill2
    mov r1, #0
    mov r7, #5
    svc #0
    cmp r0, #0
    bge exit_clean
    adr r0, str_kill3
    mov r1, #0
    mov r7, #5
    svc #0
    cmp r0, #0
    bge exit_clean

    @ ---- boot window: uptime < 120 s, or force flag ----
    adr r0, str_uptime
    mov r1, #0
    mov r7, #5
    svc #0
    cmp r0, #0
    blt exit_clean
    mov r4, r0
    mov r0, r4
    mov r1, sp
    mov r2, #16
    mov r7, #3
    svc #0
    mov r5, r0
    mov r0, r4
    mov r7, #6
    svc #0
    cmp r5, #1
    blt exit_clean
    mov r6, sp
    mov r5, #0
    mov r4, #0
upt_loop:
    ldrb r3, [r6]
    sub r3, r3, #0x30
    cmp r3, #9
    bhi upt_done
    mov r2, #10
    mul r5, r2, r5
    add r5, r5, r3
    add r6, r6, #1
    add r4, r4, #1
    cmp r4, #6
    blo upt_loop
upt_done:
    cmp r5, #120
    bls work
    adr r0, str_force
    mov r1, #0
    mov r7, #5
    svc #0
    cmp r0, #0
    blt exit_clean
work:

    @ ---- double fork ----
    mov r7, #2
    svc #0
    cmp r0, #0
    bne exit_clean
    mov r7, #2
    svc #0
    cmp r0, #0
    beq in_grandchild
    mov r0, #0
    mov r7, #1
    svc #0

in_grandchild:
    mov r7, #66
    svc #0
    @ stdin/stdout/stderr -> /dev/null
    adr r0, str_devnull
    mov r1, #2
    mov r7, #5
    svc #0
    cmp r0, #0
    blt exec_now
    mov r4, r0
    mov r0, r4
    mov r1, #0
    mov r7, #63
    svc #0
    mov r0, r4
    mov r1, #1
    mov r7, #63
    svc #0
    mov r0, r4
    mov r1, #2
    mov r7, #63
    svc #0
exec_now:
    adr r0, str_script
    adr r1, str_script
    adr r3, str_ae_flag
    adr r5, str_env_path
    mov r2, #0
    str r1, [sp, #0]
    str r2, [sp, #4]
    str r3, [sp, #16]
    str r5, [sp, #20]
    str r2, [sp, #24]
    adr r0, str_script
    mov r1, sp
    add r2, sp, #16
    mov r7, #11
    svc #0
    mov r0, #1
    mov r7, #1
    svc #0

exit_clean:
    add sp, sp, #128
    pop {r4, r5, r6, r7, pc}
"""

    marker = """
    adr r0, str_marker
    movw r1, #1089
    movw r2, #420
    mov r7, #5
    svc #0
    cmp r0, #0
    blt marker_done
    mov r4, r0
    adr r1, str_marker_msg
    mov r2, #MARKER_LEN
    mov r7, #4
    svc #0
    mov r0, r4
    mov r7, #6
    svc #0
marker_done:
"""

    body = body.replace("GUARD_MARKER", marker if with_marker else "")
    body = body.replace("#GUARD_LEN", str(len(path)))
    body = body.replace("#MARKER_LEN", str(len(MARKER_MSG.encode())))

    strings = [
        ("str_kill1", KILL1),
        ("str_kill2", KILL2),
        ("str_kill3", KILL3),
        ("str_script", AUTOEXEC_SH),
        ("str_ae_flag", "A7C_AE=1"),
        ("str_env_path", "PATH=/usr/bin:/bin:/sbin:/usr/sbin"),
        ("str_cmdline", CMDLINE),
        ("str_uptime", UPTIME),
        ("str_force", FORCE),
        ("str_devnull", DEVNULL),
        ("str_marker", MARKER_PATH),
        ("str_marker_msg", MARKER_MSG.replace("\n", "\\n")),
    ]
    text = body + "\n".join('%s:\n    .asciz "%s"\n    .align 2' % (n, v) for n, v in strings)
    enc, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(text)
    return bytes(enc)


def u32(b: bytes, off: int) -> int:
    return struct.unpack_from("<I", b, off)[0]


def patch(src: bytes, code: bytes) -> bytes:
    so = bytearray(src)
    e_shoff = u32(so, 0x20)
    shent = struct.unpack_from("<H", so, 0x2E)[0]
    shnum = struct.unpack_from("<H", so, 0x30)[0]
    shstr = struct.unpack_from("<H", so, 0x32)[0]
    shstr_off = u32(so, e_shoff + shstr * shent + 0x10)
    text_addr = text_off = text_size = rodata_off = None
    dyn_off = dyn_size = None
    for i in range(shnum):
        sh = e_shoff + i * shent
        nm = u32(so, sh)
        end = so.index(b"\x00", shstr_off + nm)
        name = so[shstr_off + nm:end].decode("ascii", "replace")
        if name == ".text":
            text_addr, text_off, text_size = u32(so, sh + 0xC), u32(so, sh + 0x10), u32(so, sh + 0x14)
        elif name == ".rodata":
            rodata_off = u32(so, sh + 0x10)
        if u32(so, sh + 4) == 6:
            dyn_off, dyn_size = u32(so, sh + 0x10), u32(so, sh + 0x14)
    if rodata_off is not None and text_off + len(code) >= rodata_off:
        raise ValueError("hook overruns .rodata")
    if len(code) > text_size:
        raise ValueError("hook larger than .text")
    assert (text_off & 3) == 0 and (text_addr & 3) == 0
    so[text_off:text_off + len(code)] = code

    off = dyn_off
    while off < dyn_off + dyn_size:
        tag = u32(so, off)
        if tag == 12:
            raise ValueError("host already defines DT_INIT")
        if tag == 0:
            break
        off += 8
    struct.pack_into("<II", so, off, 12, text_addr)
    struct.pack_into("<II", so, off + 8, 0, 0)
    return bytes(so)


def main() -> int:
    src = Path(sys.argv[1]).read_bytes()
    code = build_code("--marker" in sys.argv[3:])
    out = patch(src, code)
    Path(sys.argv[2]).write_bytes(out)
    print("stub", len(code), "so", len(out), "md5", hashlib.md5(out).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
