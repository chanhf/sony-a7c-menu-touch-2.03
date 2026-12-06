# sony-a7c-menu-touch-2.03

Sony **ILCE-7C（α7C）FW 2.03** 原厂设置菜单的**触摸操作**，用运行时 RAM 注入实现。
不刷固件、不改 flash、不写 `/etc/ld.so.preload`，**断电即恢复原厂**，每次开机由电脑注入。

- 机身：ILCE-7C，FW `2.03`，`/version.txt = 39119_08.2026013101`，SoC `CXD90045`
- 目标进程：`im.elf`（pid 恒为 162），宿主库 `viewUnified2.so`（基址 `0x162a0000`）
- 形态：payload **1808 B**（v156），注入洞穴 `libObj+0x1192B00`，挂两个原厂钩子
- 状态：**v156 定版，真机验收通过**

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
| 上游（最上） | [ivica00/bionz-x-research](https://github.com/ivica00/bionz-x-research) `mods/menu_touch_full` | MIT | 弹层对象布局（`+0xfb20 / +0x6480 / +0x648c`）、行几何 `(y-92)/48`、键合成走 `EventManager::push` 的做法、“不能拿基类虚表判弹层”的警告 |
| 上游（同代移植） | [waisiwei17/sony-a7c-open-plugin](https://github.com/waisiwei17/sony-a7c-open-plugin) `src/mods/menu_touch_full` | MIT（NOTICE 已标 derived from bionz-x-research） | A7C 侧偏移与坐标的交叉验证；确认它自己也是移植而非原生实现 |
| 旁支（已证无效） | [nolan2628/ZVE10-Astra-Public](https://github.com/nolan2628/ZVE10-Astra-Public) | 见仓库 | 四点能力位补丁（`isTouchToggleSupported` 等）在 2.03 上无反应，用于排除死路 |
| 相关（非触控） | [huannanfeng/a7c-203-look-kit](https://github.com/huannanfeng/a7c-203-look-kit) | 见仓库 | 2.03 逆向的踩坑记录与工具链习惯 |

### 本仓库（下游）

```
chanhf/sony-a7c-menu-touch-2.03   ← 你在这里
  差异：钩子式（b.w 劫持 postMouseMove / postMouseRelease），不写 menu+0x1FC，
        一律只用原厂键码走 EventManager::push。
```

### 下游登记

目前**没有**已知的下游项目。如果你基于本仓库做了移植（别的机型 / 别的固件），
欢迎开 issue 或 PR 在本节登记：`机型 - 固件 - 仓库地址`。

---

## 二、已实现（真机验收，v156）

| # | 功能 | 状态 |
|---|---|---|
| 1 | 菜单行点选 | ✅ |
| 2 | 单击即入（行点选后自动 ENTER） | ✅ |
| 3 | 顶部页签切换 | ✅ |
| 4 | 页内左右滑翻页（56 px） | ✅ |
| 5 | 回放相册左右滑翻页（100 px） | ✅ |
| 6 | 普通 3 项弹层：点行 = 应用并关闭 | ✅ |
| 7 | 普通 3 项弹层：点空白 = 返回 | ✅ |
| 8 | 记录设置 6 项弹层：点行 = 应用并关闭 | ✅ |
| 9 | 录制文件格式：点行 = 选中并提交关闭 | ✅ |
| 10 | 录制文件格式：点预留空槽 / 空白 = 返回 | ✅ |

取景界面（实时取景）**不做任何事**，原厂对焦逻辑零接触。
弹层命中后走独占分支，不会带跑父级菜单行。

回放翻页与取景页的分流靠一个**回放标志字** `u32[libObj+0x13E90D0]`：
取景 `0x00000000`、相册网格 `0x00000100`、单张回放 `0x00000100`。
闸采用精确相等（fail-closed），不符即直接返回，不发任何按键。
v139 当时用的 `im.elf .data` 两个常量（`0x001529AC` / `0x001579A8`）在两种画面上同值，
装了闸会把相册一起关掉——这条已记进 [`docs/KNOWN_BUGS.md`](docs/KNOWN_BUGS.md) B67。

弹层的完整结构、判废路线与阈值见 [`docs/popup-touch.md`](docs/popup-touch.md)。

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
- 弹层：`pnode = [menu+0xFB20+0x6490]`，非 0 即弹层打开；按 `pnode` 虚表分三类处理，`delta = (top+row) - menu[0x1FC]`，只发必要的一次键。
- 滑动：只判 x 位移（菜单 56 px、相册 100 px），y 只作行带门控。
- 回放翻页门控：`0x1529AC == 0xB9` 且 `0x1579A8 != 0`，命中才推 `LEFT 0x15010082` / `RIGHT 0x15010072`。

完整地址表、对象布局、键码见 [`docs/offsets-2.03.md`](docs/offsets-2.03.md)。

---

## 四、构建、自检与上机

汇编与自检（本机无 arm 工具链也能做二进制级检查）：

```bash
python tools/check_payload.py src/v139.S --bin payload/v139.bin
# 期望：PASS: no self-jump, NEON 0, decode complete, size fits
```

`check_payload.py` 做的事：keystone 汇编 → capstone 反汇编 → 扫自跳分支 → 校验分支落点、
`adr` 落点、NEON 指令、尺寸上限（洞穴 2048 B）。**编译通过不等于能跑**，这三类静默错误
（自跳、`.org` 游标错位、字面量被当指令）都只能靠反汇编抓。

v156 只有 32 字节与 v139 不同，构建是“打补丁”而不是重新汇编：

```bash
python tools/build_v156.py
# 期望：wrote payload/v156.bin  1808 B  md5 49f12793c9cb544d694a63a92c5018cf
```

补丁内容是 `gal_path` 开头的回放标志闸（见上文），绝对常量按构建期基址写死后由
`reloc4.py` 按模块偏移逐次平移，和便签常量同一套机制。

上机（电脑注入，**唯一支持的路线**）：

```bash
python tools/upload139.py <session-dir>
```

流程：复原钩点 → 清洞穴与便签 → 上传 payload → 写内存 → **md5 回读校验** → 挂钩 → 再回读钩点 → 校验 pid 存活 → 失败自动回写原厂。
`/proc/<pid>/mem` 的写入必须回读验证。

### 关于开机自启与内存卡（已拆除）

`boot/` 与 `docs/boot-autostart.md`、`docs/sd-source.md` 是**历史记录，不再维护**：

- 开机自启（`/etc/ld.so.preload` → 构造函数桩 → `autoexec.sh`）在多次冷启动后不再可靠：
  `/setting` 挂载就绪时间晚于构造函数 → `mkdir` 静默失败退出；md5 读到空串写 `bad_md5`。且实测开机明显变慢。
- 内存卡路线走不通：相机 Linux 读不到卡（`/dev/mmca*` 直接 `EIO`、`mount` 被服务端 `refused`、rootfs 只读、内核无 exfat）。
- 当前机身 `/etc/ld.so.preload` 已清空，`/setting/zvc/` 下的自启脚本已删除，**开机即纯原厂**，全部靠电脑注入。

---

## 五、未移植 / 未验证（说清楚边界）

- **三类弹层都能点选 + 提交**：早先“记录设置 `ENTER` 不提交”的判断是误判，真正原因是该控件会把连发的同一个键去重，键数不够导致落点不对；改成按差值只发必要的一次后，选中与提交都正常。
- 上游那条“界外点按 = 关弹层”的分支我们做成“点空白 = 返回（推 MENU）”，行为等价但实现不同。
- 页签 x 阈值 `100/185/271/356/441`、行高 49 px、菜单 y 下限 122、相册 y 区间 130..410，都按本机屏幕实测定的，换屏或换固件需重标。
- 三类弹层的判定依赖 `pnode` 虚表常量（`0x17ee8fd8`/`0x17f5e9f0`/`0x17ef70c8`），固件换了必须重新 dump。
- 完整踩坑台账见 [`docs/KNOWN_BUGS.md`](docs/KNOWN_BUGS.md)（B1~B66）。

---

## 六、风险与合规

- RAM 注入，**断电即失效**，不写固件、不写 flash、不碰 `ld.so.preload`，重启后不留任何痕迹。
- 注入失败的最坏后果是相机死机，需手动断电重启；不会写坏 flash。`upload139.py` 在任一校验失败时会把钩点回写原厂。
- 已知能让相机崩机的写法（虚表取项数、吞事件）都记在 `docs/KNOWN_BUGS.md`，**不要重试**。
- 本项目**不提供** Sony 固件、不提供任何 Sony 二进制、不绕过任何授权校验；所有地址都是对本机固件的逆向结论，仅用于自己机器的功能定制。
- 按 MIT 发布，见 `LICENSE` 与 `NOTICE.md`（上游归属）。
- 自行承担风险。机身保修、地区法规、以及“改了之后算不算原厂”这类问题不在本项目讨论范围。

---

## 七、致谢

`ivica00`（bionz-x-research 的 MTF2 是本项目唯一的方法论主线）、`waisiwei17`（A7C 侧移植提供交叉验证）、
`nolan2628`（Astra 补丁帮我们排掉了能力位这条死路），以及所有把逆向结论公开出来的人。
