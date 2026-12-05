# v111 = v109 去掉二级弹层处理：弹层开着就一律不响应，只保留 L1（行/页签/页内滑/单击即入/回放翻页）
import io
SRC = r"D:\fw203\touch_probe\v109.S"
DST = r"D:\fw203\touch_probe\v111.S"
t = io.open(SRC, encoding="utf-8", errors="replace").read()

START = "    @ ================= L2 popup"
END = "no_popup:\n"
i0 = t.index(START)
i1 = t.index(END) + len(END)

NEW = r"""    @ ============ 二级弹层：本版不处理 ============
    @ 弹层开着(pnode 非空) -> 直接返回，绝不动父级，也不做任何选中
    movw    r5, #0xDC00
    movt    r5, #0x0780
    ldr     r0, [sp, #28]
    str     r0, [r5, #0x2c]
    movw    r2, #0xfb20
    add     r2, r0, r2
    movw    r3, #0x6490
    ldr     r3, [r2, r3]
    str     r3, [r5, #0x3c]
    cmp     r3, #0
    bne.w   done
"""

t = t[:i0] + NEW + t[i1:]
io.open(DST, "w", encoding="ascii", errors="replace").write(t)
print("ok")

