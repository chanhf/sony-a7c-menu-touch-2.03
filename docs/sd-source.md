# 内存卡作为可替换来源（PC 中转）

目标：把 `touch_v111.bin` 放在 SD 卡上，改卡即改功能，不在固件里打包任何东西。

结论分两半：**相机自身读不到卡**，但**PC 读卡 + USB 中转完全可行**，已实测通过。

## 一、相机 Linux 侧读不到卡（已实测否决）

| 尝试 | 结果 |
| --- | --- |
| `/proc/mounts` | 13 个挂载点全是 `nflasha*` 与 tmpfs，**没有任何 SD/MMC 挂载** |
| `/sys/block` | 只有 `mmca10`，`size=249753600` 扇区 = 127.9 GB，即那张卡 |
| `dd if=/dev/mmca` / `/dev/mmca1` | 均 `Input/output error` |
| `mount -t vfat -o ro /dev/mmca1 /mnt` | 服务端直接 `refused: mount operation` |
| `mkdir /mnt/x` | `Read-only file system`（rootfs 只读） |
| `/proc/filesystems` | 只有 `vfat`，**无 exfat** |

原因：卡由 RTOS（`av-cam.bin`）独占，Linux 侧只有一个未初始化的块设备节点，拿不到总线。

唯一线索来自上游 w17（`waisiwei17/sony-a7c-open-plugin`）v0.2.1 的修复说明：`stop raw /dev/mmca* fallback after libInfraFsys resolve` —— 说明经 `libInfraFsys` 的 C++ 接口可以读到卡上 `/ZVC/`。这条路要摸 C++ ABI、对象布局和调用约定，属独立工程，暂不做。

## 二、PC 中转方案（已跑通）

链路：卡 → PC 校验 md5 → `upload-file` 写 `/setting/zvc/touch_v111.bin` → `dd` 进 im.elf RAM → 挂钩 → 三级回读。

`tools/sd_push.py`：

```
python sd_push.py <carddir> [session-dir]
```

实测输出：

```
OK  touch_v111.bin b6adbfc6bc9610a65c6d3d521fae2eb2
OK  hook_move_on.bin 6364346309da6e0795f14c4cfc01eda7
...
pid 162
before hooks 7af3169a/7af3a0d9
uploaded touch_v111.bin
device copy md5 b6adbfc6bc9610a65c6d3d521fae2eb2
payload readback b6adbfc6bc9610a65c6d3d521fae2eb2
after hooks 7af3169a/7af3a0d9
SD_PUSH_OK pid=162
```

### 顺序上的一条硬规矩

**先摘钩子，再动洞穴，最后重新挂钩。** 早期版本在钩子还挂着的状态下清零洞穴，那一两秒里若正好触碰屏幕，跳转会落进半截代码。`sd_push.py` 现在开头就检测 `7af3169a` / `7af3a0d9`，命中则先写回原厂四字节。

### 为什么不再用分块 hex 灌包

`tools/sd_inject.py` 走的是 `echo <hex> | xxd -r -p | dd` 逐块写。实测两个坑：

1. **终端服务单条命令上限 200 字符**，超了直接 `refused: command too long`。
2. **这个 busybox 的 `xxd -r -p` 单条最多解出 30 字节**：喂 31 对、32 对、48 对 hex，输出恒为 30 字节（30 对以内正常）。于是 1324 B 要 45 条命令。

而这条 USB 终端通道很脆：实测会话在 15～83 条命令之间自毁（`Root command timed out` / `Senser channel unusable after a failed exchange`），之后必须断电重来。45 条命令的灌包路径因此不可用，改用设备侧文件当传输管道（字节等价，md5 三重核对）。

## 三、会话资源限制（踩过的坑）

- 单条命令 ≤ 200 字符，`mount` 被拒，rootfs 只读。
- busybox 缺 `stat/printf/head/awk/tr/df/id/ps/cut/basename`；可用 `dd/md5sum/xxd/pidof/ls/rm/mkdir/cat/echo/sleep/grep/wc`。
- 会话死掉后常需要断电量重置；换新空 session 目录有时能救回来，有时不行（`GenericUsbException`）。
- 启动服务端时**不能带 `PYTHONIOENCODING`**，否则 icacls 的 GBK 0x2d2 解码抛 `UnicodeDecodeError`，会话建不起来。

## 四、开机自启与它的时序 bug

自启链：`/etc/ld.so.preload` → `/setting/zvc/a7c-autoexec.so`（构造函数桩）→ `autoexec.sh` → `deploy_touch.sh`。

曾出现一次开机没注入，日志只有 `bad_md5`（值为空）。根因：构造函数触发时机早于 `/setting` 挂载就绪，`busybox md5sum < $BIN` 读到空输入直接 `exit 1`。

修法（`boot/deploy_touch.sh`，已上机，md5 `a895241963ed3c848d74ad897c6b313a`）：

- 校验前先 `wc -c` 轮询文件真实可读，最多 30×1 秒；
- md5 单独再重试 5 次，失败日志写 `bad_md5 none` 而不是空值；
- L2 回读加 3 次重试，每次重试前重写一遍载荷。

幂等性已验证：脚本在已注入状态下直接执行会走 `already_ok` 分支，不重复写内存。

## 五、当前状态

- v111（1324 B，md5 `b6adbfc6bc9610a65c6d3d521fae2eb2`）功能已在真机验收：菜单行点选、单击即入、页签切换、页内左右滑、回放翻页。
- 卡源推送链路已跑通（本文第二节）。
- 开机自启补丁已上机但**尚未做真实冷启动复验**，下次开机看 `/setting/zvc/touch-boot.log` 最后一行是否为 `touch_ok`。
