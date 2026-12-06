#!/bin/sh
# deploy_touch.sh — A7C FW2.03 触控 v111 开机自动注入
# 三级验证 + 失败注销（写回原厂钩子）
#   L1 装载前：载荷大小/md5、钩点字节合法性、pid 就绪
#   L2 写入后：载荷回读 md5、两处钩子回读比对，失败立即写回原厂 4 字节
#   L3 开机熔断：try flag 残留即判上次死在这一步，跳过并计数，连续 3 次永久停用

LOG=/setting/zvc/touch-boot.log
FLAG=/setting/zvc/touch_try.flag
BLK=/setting/zvc/touch_blocked.flag
CNT=/setting/zvc/touch_fail.n
BIN=/setting/zvc/touch_v111.bin
Z=/setting/zvc

CAVE=123009024          # 0x754F800
CLEAN_FROM=123008768    # 0x754F700
CLEAN_LEN=2304          # 到 0x7550000（与 flash111 一致，勿扩）
SCRATCH=125885440       # 0x0780DC00
SCRATCH_LEN=80
HOOK_MOVE=110973904     # 0x69D53D0
HOOK_REL=110974236      # 0x69D551C
MD5_GOOD=b6adbfc6bc9610a65c6d3d521fae2eb2
SIZE_GOOD=1324

log() { echo "$1" >> $LOG; }

[ -f $BLK ] && exit 0

N=0
[ -f $CNT ] && N=$(cat $CNT)
UP=$(busybox cat /proc/uptime 2>/dev/null); UP=${UP%%.*}
if [ -f $FLAG ]; then
    N=$((N+1))
    echo $N > $CNT
    log "skip_prev_fail n=$N up=$UP"
    [ $N -ge 3 ] && { echo "blocked up=$UP n=$N" > $BLK; log "blocked up=$UP n=$N"; }
    rm -f $FLAG
    exit 0
fi

# ---------- L1 ----------
PID=$(pidof im.elf)
i=0
while [ -z "$PID" ] && [ $i -lt 120 ]; do
    sleep 1
    PID=$(pidof im.elf)
    i=$((i+1))
done
[ -z "$PID" ] && { log no_im_elf; exit 1; }

[ -f $BIN ] || { log no_payload; exit 1; }
# /setting 在构造函数触发时可能还没挂载好，读出来是空的，先等文件真的可读
k=0
SZ=
while [ $k -lt 30 ]; do
    SZ=$(busybox wc -c < $BIN 2>/dev/null)
    [ -n "$SZ" ] && [ "$SZ" != "0" ] && break
    sleep 1
    k=$((k+1))
done
[ "$SZ" = "$SIZE_GOOD" ] || { log "bad_size ${SZ:-none}"; exit 1; }
k=0
MD=
while [ $k -lt 5 ]; do
    MD=$(busybox md5sum < $BIN 2>/dev/null)
    MD=${MD%% *}
    [ "$MD" = "$MD5_GOOD" ] && break
    sleep 1
    k=$((k+1))
done
[ "$MD" = "$MD5_GOOD" ] || { log "bad_md5 ${MD:-none}"; exit 1; }

# 钩点当前字节只允许两种：原厂 或 我们已注入
MOK=0
R0K=0
CUR_M=$(busybox md5sum < $Z/hook_move_factory.bin); CUR_M=${CUR_M%% *}
NOW_M=$(busybox dd if=/proc/$PID/mem bs=1 skip=$HOOK_MOVE count=4 2>/dev/null | busybox md5sum)
NOW_M=${NOW_M%% *}
CUR_M2=$(busybox md5sum < $Z/hook_move_on.bin); CUR_M2=${CUR_M2%% *}
[ "$NOW_M" = "$CUR_M" ] && MOK=1
[ "$NOW_M" = "$CUR_M2" ] && MOK=1
[ $MOK = 1 ] || { log hook_move_unexpected; exit 1; }

CUR_R=$(busybox md5sum < $Z/hook_rel_factory.bin); CUR_R=${CUR_R%% *}
NOW_R=$(busybox dd if=/proc/$PID/mem bs=1 skip=$HOOK_REL count=4 2>/dev/null | busybox md5sum)
NOW_R=${NOW_R%% *}
CUR_R2=$(busybox md5sum < $Z/hook_rel_on.bin); CUR_R2=${CUR_R2%% *}
[ "$NOW_R" = "$CUR_R" ] && R0K=1
[ "$NOW_R" = "$CUR_R2" ] && R0K=1
[ $R0K = 1 ] || { log hook_rel_unexpected; exit 1; }

# already injected and payload intact: pass without rewriting memory
if [ "$MOK" = 1 ] && [ "$R0K" = 1 ] && [ "$NOW_M" = "$CUR_M2" ] && [ "$NOW_R" = "$CUR_R2" ]; then
    RB0=$(busybox dd if=/proc/$PID/mem bs=1 skip=$CAVE count=$SIZE_GOOD 2>/dev/null | busybox md5sum)
    RB0=${RB0%% *}
    if [ "$RB0" = "$MD5_GOOD" ]; then
        log "already_ok pid=$PID up=$UP"
        rm -f $FLAG
        echo 0 > $CNT
        exit 0
    fi
fi

touch $FLAG

# ---------- 写载荷 ----------
busybox dd if=/dev/zero of=/proc/$PID/mem bs=1 seek=$CLEAN_FROM count=$CLEAN_LEN 2>/dev/null
busybox dd if=/dev/zero of=/proc/$PID/mem bs=1 seek=$SCRATCH count=$SCRATCH_LEN 2>/dev/null
busybox dd if=$BIN of=/proc/$PID/mem bs=1 seek=$CAVE count=$SIZE_GOOD 2>/dev/null

# ---------- L2 ----------
k=0
RB=
while [ $k -lt 3 ]; do
    RB=$(busybox dd if=/proc/$PID/mem bs=1 skip=$CAVE count=$SIZE_GOOD 2>/dev/null | busybox md5sum)
    RB=${RB%% *}
    [ "$RB" = "$MD5_GOOD" ] && break
    sleep 1
    busybox dd if=$BIN of=/proc/$PID/mem bs=1 seek=$CAVE count=$SIZE_GOOD 2>/dev/null
    k=$((k+1))
done
if [ "$RB" != "$MD5_GOOD" ]; then
    log "readback_fail ${RB:-none}"
    rm -f $FLAG
    exit 1
fi

# ---------- 挂钩 ----------
busybox dd if=$Z/hook_move_on.bin of=/proc/$PID/mem bs=1 seek=$HOOK_MOVE count=4 2>/dev/null
busybox dd if=$Z/hook_rel_on.bin of=/proc/$PID/mem bs=1 seek=$HOOK_REL count=4 2>/dev/null

V_M=$(busybox dd if=/proc/$PID/mem bs=1 skip=$HOOK_MOVE count=4 2>/dev/null | busybox md5sum); V_M=${V_M%% *}
V_R=$(busybox dd if=/proc/$PID/mem bs=1 skip=$HOOK_REL count=4 2>/dev/null | busybox md5sum); V_R=${V_R%% *}
if [ "$V_M" != "$CUR_M2" ] || [ "$V_R" != "$CUR_R2" ]; then
    busybox dd if=$Z/hook_move_factory.bin of=/proc/$PID/mem bs=1 seek=$HOOK_MOVE count=4 2>/dev/null
    busybox dd if=$Z/hook_rel_factory.bin of=/proc/$PID/mem bs=1 seek=$HOOK_REL count=4 2>/dev/null
    log "hook_verify_fail"
    rm -f $FLAG
    exit 1
fi

# ---------- 稳定性 ----------
sleep 3
P2=$(pidof im.elf)
if [ "$P2" != "$PID" ]; then
    busybox dd if=$Z/hook_move_factory.bin of=/proc/$PID/mem bs=1 seek=$HOOK_MOVE count=4 2>/dev/null
    busybox dd if=$Z/hook_rel_factory.bin of=/proc/$PID/mem bs=1 seek=$HOOK_REL count=4 2>/dev/null
    log "pid_changed $PID $P2"
    rm -f $FLAG
    exit 1
fi

rm -f $FLAG
echo 0 > $CNT
log "touch_ok pid=$PID up=$UP"
exit 0
