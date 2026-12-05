@ v91.S = ??? + ???? + ???????????????
@  ?? 0x0780DC00: +0 ??u8 +2 ??x +4 ??x +8 ???? +C ??dx +E ????
    .syntax unified
    .thumb
    .text
    .global _start
_start:
    push    {r0,r1,r2,r3,r4,r5,ip,lr}
    movw    r4, #0xDC00
    movt    r4, #0x0780
    ldr     r5, [r4, #8]
    adds    r5, #1
    str     r5, [r4, #8]
    movw    r5, #0x7fff
    cmp     r2, r5
    beq     m_out
    ldrb    r5, [r4, #0]
    cbnz    r5, m_have
    strh    r2, [r4, #2]
    movs    r5, #1
    strb    r5, [r4, #0]
m_have:
    strh    r2, [r4, #4]
m_out:
    pop     {r0,r1,r2,r3,r4,r5,ip,lr}
    push.w  {r4,r5,r6,r7,r8,sb,sl,lr}
    movw    ip, #0x53d5
    movt    ip, #0x069d
    bx      ip

    .org 0x60
@ v72.S ????(x/80+1) + ?? /setting/zvc/t74.log?? x??????
@ ? 0x69D551C?ff f7 42 ff ? bl 0x754FB00???? 0x69D5521
@ ????? y<122 ???root ????????????
@   ? menu+0x1d8 ? setItemSelectedBySRNum(root,tab) ? binding ? refreshTabsAndHeader(0x16AA1251) ? refresh(menu,0)
    .syntax unified
    .thumb
    .text
    .global _start
release_start:
    push    {r0,r1,r2,r3,r4,r5,r6,r7,r8,ip,lr}
    sub     sp, #52

    @ ---- ???idx 0? ----
    adr     r4, L_SLOT
    ldr     r4, [r4]
    ldr     r4, [r4]
    cmp.w   r4, #0x1000
    blo.w   done
    mov.w   r6, #0x08000000
    cmp     r4, r6
    bhs.w   done
    ldr     r5, [r4]
    cmp.w   r5, #0x1000
    blo.w   done
    cmp     r5, r6
    bhs.w   done
    ldrh.w  r0, [r5, #0x4a8]
    ldrh.w  r1, [r5, #0x4aa]
    movw    r2, #0x7fff
    cmp     r0, r2
    beq.w   done
    cmp     r1, r2
    beq.w   done
    strh    r0, [sp, #36]
    strh    r1, [sp, #38]
    @ ---- ???? ----
    movs    r3, #0
    strb    r3, [sp, #40]
    strb    r3, [sp, #41]
    strb    r3, [sp, #42]
    ldrh    r0, [sp, #38]
    cmp     r0, #122
    blo     nsw
    movw    r5, #0xDC00
    movt    r5, #0x0780
    ldrb    r6, [r5, #0]
    cmp     r6, #0
    beq     nsw
    strb    r3, [r5, #0]
    ldrh    r6, [r5, #2]
    movw    r3, #0x7fff
    cmp     r6, r3
    beq     nsw
    ldrh    r0, [sp, #36]
    subs    r2, r0, r6
    sxth    r2, r2
    strh    r2, [r5, #12]
    mov     r0, r2
    cmp     r0, #0
    bge     sw1
    rsbs    r0, r0, #0
sw1:
    cmp     r0, #36
    blt     nsw
    movs    r3, #1
    cmp     r2, #0
    blt     sw2
    rsbs    r3, r3, #0
sw2:
    strb    r3, [sp, #41]
    movs    r3, #1
    strb    r3, [sp, #40]
    ldrh    r0, [r5, #14]
    adds    r0, #1
    strh    r0, [r5, #14]
nsw:
    ldrh    r0, [sp, #38]
    lsls    r0, r0, #16
    ldrh    r1, [sp, #36]
    orrs    r0, r0, r1

    @ ---- menu ----
    movs    r0, #0
    mvn     r0, r0
    str     r0, [sp, #0]
    adr     r0, L_H1
    ldr     r0, [r0]
    adr     r1, L_H2
    ldr     r1, [r1]
    adr     r2, L_H3
    ldr     r2, [r2]
    add     r3, sp, #0
    adr     r6, L_GETWGT
    ldr     r6, [r6]
    blx     r6
    str     r0, [sp, #28]
    movw    r5, #0xDC00
    movt    r5, #0x0780
    str     r0, [r5, #0x34]
    ldr     r3, [sp, #0]
    str     r3, [r5, #0x38]
    cmp     r0, #0
    beq.w   gal_path
    ldr     r3, [sp, #0]
    cmp     r3, #0
    bne.w   done
    tst     r0, #3
    bne.w   done
    movw    r3, #0x0000
    movt    r3, #0x0001
    cmp     r0, r3
    blo.w   done
    movw    r3, #0x0000
    movt    r3, #0x8000
    cmp     r0, r3
    bhs.w   done
    ldr     r3, [r0, #0x1c]
    cmp     r3, r0
    bne.w   done

    @ ============ ?????????? ============
    @ ????(pnode ??) -> ??????????????????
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
    ldr     r0, [sp, #28]          @ restore menu for the L1 path

    @ ---- root ----
    movw    r2, #0x86ac
    movt    r2, #0x0001
    add     r2, r0, r2
    ldr     r0, [r2]
    str     r0, [sp, #32]
    str     r0, [r5, #0x30]
    cmp     r0, #0
    beq.w   done
    tst     r0, #3
    bne.w   done
    movw    r3, #0x0000
    movt    r3, #0x0001
    cmp     r0, r3
    blo.w   done
    movw    r3, #0x0000
    movt    r3, #0x8000
    cmp     r0, r3
    bhs.w   done
    ldr     r2, [r0]
    movw    r3, #0x8fd8
    movt    r3, #0x17ee
    cmp     r2, r3
    bne.w   done

    ldrb    r3, [sp, #40]
    cmp     r3, #0
    bne.w   swipe_path

    @ ---- ???y<122 ?????? ----
    ldrh    r2, [sp, #38]
    cmp     r2, #122
    blo.w   tabpath

    @ ---- ????tab_sel ----
    ldr     r0, [sp, #32]
    add     r1, sp, #4
    adr     r6, L_SEL
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    ldr     r3, [sp, #4]
    cmp     r3, #0
    beq.w   done
    ldr     r0, [sp, #32]
    ldr     r1, [sp, #4]
    add     r2, sp, #8
    adr     r6, L_CHILD
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    ldr     r0, [sp, #8]
    cmp     r0, #0
    beq.w   done
    ldr     r3, [r0]
    cmp     r3, #0
    beq.w   done

    @ ---- page_sel ----
    add     r1, sp, #12
    adr     r6, L_SEL
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    ldr     r3, [sp, #12]
    cmp     r3, #0
    beq.w   done

    @ ---- page_node ----
    ldr     r0, [sp, #8]
    ldr     r1, [sp, #12]
    add     r2, sp, #16
    adr     r6, L_CHILD
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    ldr     r0, [sp, #16]
    cmp     r0, #0
    beq.w   done
    ldr     r3, [r0]
    cmp     r3, #0
    beq.w   done
    ldr     r3, [r0, #8]
    str     r3, [sp, #20]
    str     r3, [r5, #0x38]
    cmp     r3, #0
    beq.w   done
    cmp     r3, #32
    bhi.w   done

    @ ---- row_sel ? menu+0x1f8 ??? ----
    add     r1, sp, #24
    adr     r6, L_SEL
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    ldr     r1, [sp, #28]
    movw    r2, #0x01f8
    add     r2, r1, r2
    ldr     r3, [r2]
    adds    r3, #1
    ldr     r2, [sp, #24]
    cmp     r3, r2
    bne.w   done

    @ ---- ??? ----
    ldrh    r2, [sp, #38]
    subs    r2, #122
    movw    r3, #0x539a
    muls    r2, r3, r2
    lsrs    r2, r2, #20
    ldr     r3, [sp, #20]
    cmp     r2, r3
    bhs.w   done
    adds    r1, r2, #1
    ldr     r0, [sp, #16]
    adr     r6, L_SET
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    movs    r3, #1
    strb    r3, [sp, #42]
    b       bindrefr


gal_path:
    @ ---- ??????????????????????? ----
    movw    r0, #0x29ac
    movt    r0, #0x0015          @ 0x001529AC: ??/??=0xBF ??=0xB9
    ldrb    r1, [r0]
    cmp     r1, #0xb9
    bne.w   done
    movw    r0, #0x79a8
    movt    r0, #0x0015          @ 0x001579A8: ????????
    ldr     r1, [r0]
    cmp     r1, #0
    beq.w   done

    ldrb    r3, [sp, #40]
    cmp     r3, #0
    beq.w   done
    ldrh    r0, [sp, #38]
    cmp     r0, #130
    blo.w   done
    cmp     r0, #410
    bhi.w   done
    movw    r5, #0xDC00
    movt    r5, #0x0780
    ldrsh   r1, [r5, #0x0c]
    mov     r0, r1
    cmp     r0, #0
    bge     gal1
    rsbs    r0, r0, #0
gal1:
    cmp     r0, #120
    blt.w   done
    ldrh    r2, [r5, #0x2a]
    adds    r2, #1
    strh    r2, [r5, #0x2a]
    cmp     r1, #0
    blt     gal_right
    adr     r6, L_KEYL
    b       gal_go
gal_right:
    adr     r6, L_KEYR
gal_go:
    ldr     r0, [r6]
    bl      pkey
    movw    r5, #0xDC00
    movt    r5, #0x0780
    ldrh    r1, [r5, #0x28]
    adds    r1, #1
    strh    r1, [r5, #0x28]
    b.w     done

pkey:
    push    {r0,r1,r2,r3,r4,r5,r6,r7,lr}
    sub     sp, #4
    mov     r7, r0
    movs    r0, #16
    adr     r6, L_NEW
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #0
    beq     pk_out
    mov     r4, r0
    mov     r0, r4
    mov     r1, r7
    movs    r2, #4
    movs    r3, #1
    adr     r6, L_CTOR
    ldr     r6, [r6]
    blx     r6
    adr     r6, L_MGR
    ldr     r6, [r6]
    ldr     r0, [r6]
    cmp     r0, #0
    beq     pk_out
    mov     r1, r4
    movs    r2, #1
    adr     r6, L_PUSH
    ldr     r6, [r6]
    blx     r6
pk_out:
    add     sp, #4
    pop     {r0,r1,r2,r3,r4,r5,r6,r7,pc}

swipe_path:
    @ ???? -> ????
    ldr     r0, [sp, #32]
    add     r1, sp, #4
    adr     r6, L_SEL
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    ldr     r0, [sp, #32]
    ldr     r1, [sp, #4]
    add     r2, sp, #8
    adr     r6, L_CHILD
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    ldr     r4, [sp, #8]
    cmp     r4, #0
    beq.w   done
    @ ???
    mov     r0, r4
    add     r1, sp, #12
    adr     r6, L_SEL
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    ldr     r7, [sp, #12]
    @ ??
    ldr     r5, [r4, #8]
    cmp     r5, #1
    ble.w   done
    @ ??? = cur + dir????
    ldrsb   r1, [sp, #41]
    add     r0, r7, r1
    cmp     r0, #1
    blt.w   done
    cmp     r0, r5
    bgt.w   done
    cmp     r0, r7
    beq.w   done
    str     r0, [sp, #12]
    @ ?????
    ldr     r0, [sp, #8]
    ldr     r1, [sp, #12]
    adr     r6, L_SET
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    @ binding + refreshTabsAndHeader + refresh
    ldr     r0, [sp, #28]
    adr     r6, L_BIND
    ldr     r6, [r6]
    blx     r6
    ldr     r0, [sp, #28]
    adr     r6, L_RT
    ldr     r6, [r6]
    blx     r6
    b       refr

tabpath:
    @ tab = ?????? 100/185/271/356/441
    ldrh    r0, [sp, #36]
    movs    r4, #1
    movw    r1, #100
    cmp     r0, r1
    blo     tabset
    adds    r4, #1
    movw    r1, #185
    cmp     r0, r1
    blo     tabset
    adds    r4, #1
    movw    r1, #271
    cmp     r0, r1
    blo     tabset
    adds    r4, #1
    movw    r1, #356
    cmp     r0, r1
    blo     tabset
    adds    r4, #1
    movw    r1, #441
    cmp     r0, r1
    blo     tabset
    adds    r4, #1
tabset:
    @ ????
    ldr     r0, [sp, #32]
    add     r1, sp, #4
    adr     r6, L_SEL
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    ldr     r0, [sp, #4]
    cmp     r0, r4
    beq.w   done
    @ ? menu+0x1d8?????????
    ldr     r1, [sp, #28]
    movw    r2, #0x01d8
    add     r2, r1, r2
    movs    r3, #0
    strb    r3, [r2]
    @ ??????
    ldr     r0, [sp, #32]
    mov     r1, r4
    adr     r6, L_SET
    ldr     r6, [r6]
    blx     r6
    cmp     r0, #1
    bne.w   done
    @ binding
    ldr     r0, [sp, #28]
    adr     r6, L_BIND
    ldr     r6, [r6]
    blx     r6
    @ refreshTabsAndHeader
    ldr     r0, [sp, #28]
    adr     r6, L_RT
    ldr     r6, [r6]
    blx     r6
    b       refr

bindrefr:
    ldr     r0, [sp, #28]
    adr     r6, L_BIND
    ldr     r6, [r6]
    blx     r6

refr:
    ldr     r0, [sp, #28]
    movs    r1, #0
    adr     r6, L_REFR
    ldr     r6, [r6]
    blx     r6

    ldrb    r3, [sp, #42]
    cmp     r3, #0
    beq     done2
    movw    r0, #0x0042
    movt    r0, #0x1501          @ OK / ENTER
    bl      pkey
done2:
done:
    add     sp, #52
    pop     {r0,r1,r2,r3,r4,r5,r6,r7,r8,ip,lr}
    push    {r0,r1,r2,r3,ip,lr}
    movw    ip, #0x53a5
    movt    ip, #0x069d
    blx     ip
    pop     {r0,r1,r2,r3,ip,lr}
    bx      lr


    .align 2
L_PATH:  .asciz "/setting/zvc/t74.log"
    .align 2
L_SLOT:  .word 0x07797390
L_H1:    .word 0xaadca2c7
L_H2:    .word 0xdfdc8ddd
L_H3:    .word 0xa056f604
L_GETWGT:.word 0x069AD5EF
L_SEL:   .word 0x17B0753D
L_CHILD: .word 0x17B074D9
L_SET:   .word 0x17B07A0F
L_SETROW:.word 0x16A89DE1
L_BIND:  .word 0x16AA090D
L_REFR:  .word 0x16AA0FF9
L_RT:    .word 0x16AA1251

L_MGR:   .word 0x0784A210
L_NEW:   .word 0x064C5C44
L_CTOR:  .word 0x06C5D2E9
L_PUSH:  .word 0x06C5E895
L_KEYL:  .word 0x15010082
L_KEYR:  .word 0x15010072


