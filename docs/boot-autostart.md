# 开机自启：断电无、开机有

目标：把 v111 触控做成**开机自动在 RAM 里注入**，断电后不留任何痕迹。做到了。

冷启动实测（2026-12，本机 FW 2.03）：

```
/setting/zvc/ae.c787c0b7-7ed0-415f-b9a9-4d4aac9e4f28     ← 本次 boot 的单实例锁
/setting/zvc/touch-boot.log: touch_ok pid=162 up=122
/setting/zvc/touch_fail.n:   0
钩点 0x69D53D0 = 7a f3 16 9a, 0x69D551C = 7a f3 a0 d9
洞穴 0x754F800 回读 md5 = b6adbfc6bc9610a65c6d3d521fae2eb2
```

## 一、链路

```
/etc/ld.so.preload  →  /setting/zvc/a7c-autoexec.so（构造函数桩）
                          ├─ 守卫：本进程是不是自己 exec 出来的 sh？
                          ├─ killswitch ×3
                          ├─ 开机窗口：uptime ≤ 120 s（或 /setting/zvc/a7c-force.flag）
                          └─ double-fork → exec /bin/sh /setting/zvc/autoexec.sh
                                              ├─ mkdir /setting/zvc/ae.<boot_id>（原子单实例）
                                              ├─ 等 im.elf 最多 90 s
                                              └─ /bin/sh /setting/zvc/deploy_touch.sh
                                                    ├─ L1 装载前校验
                                                    ├─ 写洞穴 + 便签、回读 md5（L2）
                                                    ├─ 挂钩 + 回读比对
                                                    └─ sleep 3 比 pid，成功才 log touch_ok
```

`.so` 的做法借自 [huannanfeng/a7c-203-look-kit](https://github.com/huannanfeng/a7c-203-look-kit)：
拿一份机身自带库的副本，在 `.text` 头部放桩、把 `DT_INIT` 指过去，再用 `ld.so.preload` 加载。
**原库 `/usr/lib/libAK8975.so` 一个字节都没动**，桩是 `/setting/zvc/` 下的独立副本。

## 二、和上游实现的四处偏离（每处都是踩出来的）

| 原版做法 | 本机实测 | 本仓库改成 |
|---|---|---|
| `access()` 判断脚本存在 | 在受限进程里会误判为“不存在”，桩静默退出 | `open(O_RDONLY)`，读得到才算存在 |
| `/tmp_bt` + `mount(tmpfs)` 做单实例锁 | rootfs 只读，`mount` 被服务端 `refused` | 锁放到 shell 侧：`mkdir /setting/zvc/ae.<boot_id>`（原子） |
| 环境变量 `A7C_AE=1` 做递归守卫 | `DT_INIT` 上下文里 envp 不可靠 → 守卫失效 → 每代 `sh` 再 fork，撞 RLIMIT_NPROC（实测约 1021 次、load 85） | 改读 `/proc/self/cmdline`：桩 exec 时把 `argv[0]` 设成脚本自身路径，子 shell 一进构造函数就认出自己、直接返回 |
| 继承父进程 fd | 子进程攥着 jiritsu 的管道，工具链会卡住 | exec 前把 0/1/2 重定向到 `/dev/null` |

## 三、三级验证与熔断

| 级别 | 时机 | 内容 | 失败处理 |
|---|---|---|---|
| L1 | 装载前 | payload 大小 1324 / md5 `b6adbfc6…`；两处钩点字节只允许“原厂”或“已注入”两种；`pidof im.elf` | 记日志退出，不动内存 |
| L2 | 写入后 | 洞穴回读 md5；两处钩点回读比对 | 钩点写回原厂 4 字节，`touch_try.flag` 清掉 |
| L3 | 下次开机 | 发现 `touch_try.flag` 残留 ⇒ 上次死在写入/挂钩中途 | `touch_fail.n` +1，连续 3 次写 `touch_blocked.flag` 永久停用 |

- 稳定性检查：挂钩后 `sleep 3` 再比 `pidof im.elf`，pid 变了就写回原厂
- 删除 `/setting/zvc/touch_blocked.flag` 即恢复尝试
- 软关开关：`/mnt/disable_hook`、`/mnt/disable.txt`、`/tmp/disable_hook`，任一存在桩就不动作

## 四、装机步骤

```sh
# 1) 放文件（/setting 是持久分区）
/setting/zvc/a7c-autoexec.so     45428 B  md5 d0e2028982127e958f79531e40e8fc32
/setting/zvc/autoexec.sh           744 B  md5 d6146b86542c82d86b61e7820f70a171
/setting/zvc/deploy_touch.sh      4675 B  md5 45951ba0e8899e12c208c168d5ed6dc6
/setting/zvc/touch_v111.bin       1324 B  md5 b6adbfc6bc9610a65c6d3d521fae2eb2
/setting/zvc/hook_move_on.bin / hook_rel_on.bin / hook_*_factory.bin

# 2) 开自启
echo /setting/zvc/a7c-autoexec.so > /etc/ld.so.preload

# 3) 断电重开，开机后看
cat /setting/zvc/touch-boot.log
```

`.so` 用 `boot/build_boot_stub.py <一份机身自带 so 的副本> <输出.so>` 生成（需 keystone-engine）；
`--marker` 会额外往 `/setting/zvc/a7c-hook.log` 写一次运行标记，只用于调试，生产版不要加。

## 五、自救（preload 把工具链搞坏时）

写 `/etc/ld.so.preload` 是唯一有“把自己关在门外”风险的一步。恢复通道是裸文件协议，不需要 shell：

```python
jz.jcmd(camera, 2, b"\x00\x00")                      # 初始化 workspace
jz.jcmd(camera, 15, b"\x00/tmp/jiritsu/../../etc/ld.so.preload\x00")
jz.jcmd(camera, 16, b"\x00\xff\x00" + b"\n")         # 清成单个换行
```

**路径必须带 `/tmp/jiritsu/../..` 前缀**：SET_FILE2 的路径是相对它自己的 workspace 挂载点的，
直接写 `/etc/ld.so.preload` 会静默落到 `/tmp/jiritsu/etc/` 下，表现为“写成功、读回没变”。
写完后用 `read_file(camera, "/etc/ld.so.preload", 64)` 回读确认。

## 六、已知边界

- 开机后的前 120 秒里，每个动态链接进程都会跑一次构造函数；守卫让它们各 fork 一次 `sh`，
  脚本靠 `ae.<boot_id>` 立刻退出。代价是个别早期进程慢几十毫秒，实测没有残留锁和堆积。
- 若 `/setting` 在最早几个进程启动时还没挂载，桩会因为找不到脚本而什么都不做；
  后续进程会自然重试，窗口内仍能完成注入（本次实测 up=122 属于正常范围）。
- 早期进程 stderr 可能刷 `cannot be preloaded`，非致命。
