# 已拆除（DEPRECATED）

本目录的文件是**历史记录，不再维护、不再装机**。

开机自启路线（`/etc/ld.so.preload` → `a7c-autoexec.so` 构造函数桩 → `autoexec.sh` → `deploy_touch.sh`）在实测中不可靠：

- 构造函数触发早于 `/setting` 挂载就绪，`busybox mkdir $D || exit 0` 静默退出；
- `busybox md5sum < $BIN` 读到空输入，写下空的 `bad_md5`；
- 多次冷启动后不再生效，且用户实测**开机明显变慢**。

内存卡路线同样走不通：相机 Linux 侧读不到卡（`/dev/mmca*` → `EIO`、`mount` 被服务端 `refused`、rootfs 只读、内核无 exfat）。

现状：机身 `/etc/ld.so.preload` 已清空为 `\n`，`/setting/zvc/` 下自启脚本已删除，**开机即纯原厂**，
全部功能走 `tools/upload139.py` 的电脑注入。

保留这些文件只为记录踩坑过程，**不要再装载**。
