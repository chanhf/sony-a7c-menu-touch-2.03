#!/bin/sh
# autoexec.sh — 由 /setting/zvc/a7c-autoexec.so 的构造函数在开机后拉起（root）
# 单实例锁：用 boot_id 做每开机唯一目录（mkdir 原子），旧开机目录自清
# 只做触控注入，不碰 look / 内核模块

LKROOT=/setting/zvc
[ -f /mnt/disable_hook ] && exit 0
[ -f /mnt/disable.txt ] && exit 0
[ -f /tmp/disable_hook ] && exit 0

BID=$(busybox cat /proc/sys/kernel/random/boot_id 2>/dev/null)
[ -z "$BID" ] && exit 0
D=$LKROOT/ae.$BID
busybox mkdir $D 2>/dev/null || exit 0
for d in $LKROOT/ae.* ; do
    [ "$d" = "$D" ] || busybox rm -rf "$d" 2>/dev/null
done

i=0
while [ $i -lt 90 ]; do
    [ -n "$(pidof im.elf)" ] && break
    sleep 1
    i=$((i+1))
done
/bin/sh /setting/zvc/deploy_touch.sh
