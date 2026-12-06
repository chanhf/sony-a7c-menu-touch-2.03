# sony-a7c-menu-touch-2.03

Sony **ILCE-7C（α7C）FW 2.03** 原厂设置菜单的**触摸操作**，用运行时 RAM 注入实现。
不刷固件、不改 flash，断电即恢复原厂。

- 机身：ILCE-7C，FW `2.03`，`/version.txt = 39119_08.2026013101`，SoC `CXD90045`
- 目标进程：`im.elf`（pid 恒为 162），宿主库 `viewUnified2.so`（基址 `0x162a0000`）
- 形态：payload 1324 B，注入洞穴 `0x754F800`，挂两个原厂钩子

> 本仓库只包含**我们自己写的汇编、脚本与逆向结论**，不包含任何 Sony 固件或二进制。

---

## 一、上下游关系（Upstream / Downstream）

### 上游链条

```
ivica00/bionz-x-research                    ← 最上游，方法论来源
  └── mods/menu_touch_full（MTF2）           A6400 真机验证；ZV-E10 走直接 RAM 注入
        │                                    同一 CXD90045，菜单对象偏移一致
        ├── waisiwei17/sony-a7c-open-plugin  ← 同代移植，A7C 侧最近的一版
        │     └── src/mods/menu_touch_full   直接调用型（非我们这种钩子式）
        │
        └── nolan2628/ZVE10-Astra-Public     ← 旁支：6000 系能力位补丁（对 2.03 无效）
```

| 角色 | 仓库 | 许可证 | 我们从它这里拿了什么 |
|---|---|---|---|
| 上游（最上） | [ivica00/bionz-x-research](https://github.com/ivica00/bionz-x-research) `mods/menu_touch_full` | MIT | 弹层对象布局（`+0xfb20 / +0x6480 / +0x648c / +0x1070+r*0x398`）、行几何 `(y-92)/48`、`setRow → 写 menu+0x1fc → ENTER` 的顺序、“不能拿基类虚表判弹层”的警告 |
| 上游（同代移植） | [waisiwei17/sony-a7c-open-plugin](https://github.com/waisiwei17/sony-a7c-open-plugin) `src/mods/menu_touch_full` | MIT（NOTICE 已标 derived from bionz-x-research） | A7C 侧偏移与坐标的交叉验证；确认它自己也是移植而非原生实现 |
| 旁支（已证无效） | [nolan2628/ZVE10-Astra-Public](https://github.com/nolan2628/ZVE10-Astra-Public) | 见仓库 | 四点能力位补丁（`isTouchToggleSupported` 等）在 2.03 上无反应，用于排除死路 |
| 相关（非触控） | [huannanfeng/a7c-203-look-kit](https://github.com/huannanfeng/a7c-203-look-kit) | 见仓库 | 2.03 逆向的踩坑记录与工具链习惯 |

### 本仓库（下游）

```
chanhf/sony-a7c-menu-touch-2.03   ← 你在这里
  差异：钩子式（b.w 劫持 postMouseMove / postMouseRelease），不调用 Sony 内部函数做选中，
        只用原厂键码走 EventManager；二级弹层主动不支持。
```

### 下游登记

目前**没有**已知的下游项目。如果你基于本仓库做了移植（别的机型 / 别的固件），
欢迎开 issue 或 PR 在本节登记：`机型 - 固件 - 仓库地址`。

---

## 二、已实现（真机验收）

| # | 功能 | 状态 |
|---|---|---|
| 1 | 菜单行点选 | ✅ |
| 2 | 单击即入（行点选后自动 ENTER） | ✅ |
| 3 | 顶部页签切换 | ✅ |
| 4 | 页内左右滑翻页 | ✅ |
| 5 | 回放相册左右滑翻页 | ✅ |
| 6 | 弹层打开时静默（不动父级） | ✅ 预期行为 |
| — | 二级弹层点选 | ❌ 主动移除，见 §五 |

取景界面（实时取景）**不做任何事**，原厂对焦逻辑零接触。

---

## 三、实现要点

**钩子（全部用 `b.w`，绝不能用 `bl`——会改 `lr`）**

| 用途 | 地址 | 原厂 → 注入后 |
|---|---|---|
| 移动 | `0x69D53D0` | `2d e9 f0 47` → `7a f3 16 9a` |
| 抬手（内层） | `0x69D551C` | `ff f7 42 ff` → `7a f3 a0 d9` |

**分派逻辑**

- 触点坐标从 `r2/r3`（x / y）与 `postMouseRelease` 系统对象 `+0x4a8/+0x4aa` 双路取，`0x7fff` 表示无触。
- 用 `getWidget(0xaadca2c7, 0xdfdc8ddd, 0xa056f604, &err)` 拿菜单对象；`err!=0` 即菜单未开。
- 菜单树：`root → tab_node → page_node → row = (y-122)/49`，走 `getSRNumSelectedItem` / `getSubItemBySRNum` / `setItemSelectedBySRNum`，再 `binding` + `refreshTabsAndHeader` + `refresh`。
- 行点选成功后推原厂 `ENTER=0x15010042`（`operator new` + `Event` ctor + `EventManager::push`，type=4、flag=1）。
- 回放翻页门控：`0x1529AC == 0xB9` 且 `0x1579A8 != 0`（取景/菜单分别是 `0xBF` 与 0），命中才推 `LEFT 0x15010082` / `RIGHT 0x15010072`。

完整地址表、对象布局、键码见 [`docs/offsets-2.03.md`](docs/offsets-2.03.md)。

---

## 四、构建与上机

```bash
zig cc -target arm-linux-gnueabihf -mcpu=cortex_a5 -mthumb -mfloat-abi=softfp \
  -Xclang -target-feature -Xclang -neon -mno-unaligned-access -c -Os \
  -fno-stack-protector -fno-unwind-tables -o v111.o src/v111.S
zig objcopy -O binary -j .text v111.o payload/v111.bin
```

**编译后必须做两道检查**（v108 / v111 两次踩出来的）：

1. 反汇编扫全部 `b*`，若分支目标 == 自身地址，判废。未定义标签会被 clang 静默编成自跳死循环，`-c` 阶段不报错。
2. 把关键分叉点附近 3~5 条指令打出来核对。文本替换的边界写错时，能编译、无自跳，但整段功能会静默死掉。

上机流程见 `tools/flash111.py`：复原四钩 → 清洞穴与便签 → 上传 payload → 写内存 → 回读校验 → 挂钩 → 再回读。
**`/proc/<pid>/mem` 的写入必须回读验证**。

### 开机自启（最终上机版）

`boot/` 是现在实际装机的那一套，**断电无、开机有**：

| 文件 | 作用 |
|---|---|
| `boot/a7c-autoexec.so` | 构造函数桩（45 428 B，md5 `d0e2028982127e958f79531e40e8fc32`） |
| `boot/build_boot_stub.py` | 桩构建器，输入一份机身自带 `.so` 的副本，输出可被 `ld.so.preload` 加载的桩 |
| `boot/autoexec.sh` | 单实例锁 `ae.<boot_id>` + 等 `im.elf`（≤90 s）→ 调 deploy |
| `boot/deploy_touch.sh` | 三级验证 + 挂钩 + 稳定性复查 + 熔断计数 |

装载方法、和上游 look-kit 的四处置偏离、熔断规则、以及“preload 把工具链搞坏时”的裸文件协议自救，
见 [`docs/boot-autostart.md`](docs/boot-autostart.md)。

冷启动实测：`touch_ok pid=162 up=122`，`touch_fail.n = 0`，钩点与 payload md5 全部回读一致。

`deploy_touch.sh` 有一次开机没注入，日志留了空的 `bad_md5`：构造函数触发早于 `/setting` 挂载就绪，
`busybox md5sum < $BIN` 读到空输入直接退出。现已改成先 `wc -c` 轮询文件可读（≤30 s）、md5 再重试 5 次、
L2 回读加 3 次重试；上机 md5 `a895241963ed3c848d74ad897c6b313a`。

### 载荷放内存卡？

相机自己的 Linux 读不到卡（`/dev/mmca` 直接 `EIO`，`mount` 被服务端拒绝，rootfs 只读，内核无 exfat），
所以走 **PC 读卡 → `upload-file` → `dd` 进 RAM**：`python tools/sd_push.py <carddir> <session-dir>`。
改卡上的 `touch_v111.bin` 即改功能，不碰固件。细节与踩坑见 [`docs/sd-source.md`](docs/sd-source.md)。

---

## 五、未移植 / 未验证（说清楚边界）

- **二级弹层（`PAS_MenuListPopup`）点选未实现且已冻结。**
  我们试过三条路：`setItemSelectedBySRNum(pnode, …)` 返回成功但屏幕无变化；推 `UP/DOWN` 在部分弹层会把**父级行**带跑；调 `moveHlt` 直接“乱了”。反汇编推出的候选 `0x16A89DE0`（疑似 `setRow`，内部走 `pnode->vtable[0x88]`）调用约定未经证实，最后一版上机后相机掉出 USB，诊断数据没取到。
  若要继续，请从原因码诊断重新取数，**不要在当前版本上叠加**。
- 上游那条“界外点按 = 关弹层”的分支没做；当前弹层打开时触摸一律不响应。
- 页签 x 阈值 `100/185/271/356/441`、行高 49px、回放 y 区间 `130..410`，都按本机屏幕实测定的，换屏或换固件需重标。

---

## 六、风险与合规

- RAM 注入，**断电即失效**；开机自启靠 `/etc/ld.so.preload` 指向 `/setting/zvc/a7c-autoexec.so`，重启后自动重新注入，断电不留痕迹。
- 注入失败的最坏后果是相机死机，需手动断电重启；不会写坏 flash。连续 3 次注入失败会写下 `touch_blocked.flag` 永久停手（删文件即恢复），此时菜单回到原厂状态。
- 开机自启常驻的代价：前 120 秒内每个动态链接进程会多跑一次构造函数（实测无堆积），个别进程 stderr 可能出现 `cannot be preloaded`，均不致命。
- `/etc/ld.so.preload` 是唯一有“把自己关在门外”风险的一步，恢复方法见 `docs/boot-autostart.md` §五。
- 本项目**不提供** Sony 固件、不提供任何 Sony 二进制、不绕过任何授权校验；所有地址都是对本机固件的逆向结论，仅用于自己机器的功能定制。
- 按 MIT 发布，见 `LICENSE` 与 `NOTICE.md`（上游归属）。
- 自行承担风险。机身保修、地区法规、以及“改了之后算不算原厂”这类问题不在本项目讨论范围。

---

## 七、致谢

`ivica00`（bionz-x-research 的 MTF2 是本项目唯一的方法论主线）、`waisiwei17`（A7C 侧移植提供交叉验证）、
`nolan2628`（Astra 补丁帮我们排掉了能力位这条死路），以及所有把逆向结论公开出来的人。
