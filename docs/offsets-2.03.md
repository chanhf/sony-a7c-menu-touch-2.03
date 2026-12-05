# FW 2.03 偏移表 / 对象布局 / 键码

机身：ILCE-7C，FW `2.03`，`/version.txt = 39119_08.2026013101`，SN 略。
进程：`im.elf`，pid 162（重启后一般仍是 162，但脚本仍应按 `pidof` 拼命令）。

`viewUnified2.so` 基址 `0x162a0000`，文本段 `0x189d88..0x8820f8`，文件大小 `0xcf99d4`。
**文件偏移换算：`(addr & ~1) - 0x162a0000`**（符号值带 Thumb 位，直接减一遍历会得到乱码）。

## 钩点

| 用途 | 地址 | 原厂字节 | 注入后 | 说明 |
|---|---|---|---|---|
| `postMouseMove` | `0x69D53D0` | `2d e9 f0 47` | `7a f3 16 9a` | `b.w 0x754F800` |
| `postMouseRelease`（内层） | `0x69D551C` | `ff f7 42 ff` | `7a f3 a0 d9` | `bl 0x754F860` |
| `postMouseRelease` 入口（复原用） | `0x69D54C8` | `2d e9 f0 43` | — | |
| `postMousePress` 入口（复原用） | `0x69D5460` | `2d e9 f0 43` | — | |

洞穴 `0x754F800`（可用到 `0x7550000`，共 2048 B）；清理区 `0x754F700 ~ 0x7550000`。
便签 `0x0780DC00`，长 `0x50`。**便签不能用原厂每帧清零区。**

## 便签布局（`0x0780DC00`）

| 偏移 | 含义 |
|---|---|
| `+0` | flag（有按下未消费） |
| `+2` | 起点 x |
| `+4` | 末次 x |
| `+8` | 移动回调计数 |
| `+C` | 末次 dx |
| `+E` | 滑动次数 |
| `+10` | 起点 y |
| `+12` | 末次 y |
| `+14` | 本触移动数（`r3` 实测就是 y） |
| `+2C` | 菜单指针 |
| `+30` | 根节点 |
| `+38` | 页行数 |
| `+3C` | 弹层 pnode |
| `+40` | 弹层可见行数 vis |
| `+41` | 弹层顶端行 top |
| `+44` | 弹层处理次数 |
| `+46` | 进弹层次数 |
| `+48` | 空 pnode 次数 |

## 2.03 运行时地址

| 用途 | 地址 |
|---|---|
| `getWidget`（h1 `0xaadca2c7`, h2 `0xdfdc8ddd`, h3 `0xa056f604`） | `0x069AD5EF` |
| `getSRNumSelectedItem` | `0x17B0753D` |
| `getSubItemBySRNum` | `0x17B074D9` |
| `setItemSelectedBySRNum` | `0x17B07A0F` |
| `binding` | `0x16AA090D` |
| `refresh(menu, 0)` | `0x16AA0FF9` |
| `refreshTabsAndHeader` | `0x16AA1251` |
| `Event::Event(this, ms, u8, u8)` | 调 `0x06C5D2E9` |
| `EventManager::push(mgr, ev, flag)` | 调 `0x06C5E895` |
| `operator new` ARM PLT 桩 | `0x064C5C44`（**不是** `0x06C5C444`，差 `0x796800`） |
| `g_pEvtMgr` 槽 | `0x0784A210`，值 `0x001467C8` |

回放门控：`0x1529AC == 0xB9`（取景/菜单为 `0xBF`）且 `0x1579A8 != 0`（取景/菜单为 0）。

## 菜单对象布局

- `menu+0x00000` `PAS_MenuListTab`；`+0x09350 + r*0x1118` `PAS_BtnPopup`；`+0x0FB20` `PAS_MenuListPopup`（内嵌）；`+0x122A0` `PAS_BarScroll`
- `menu+0x186ac` root 指针；`menu+0x1f8` 行高亮索引；`menu+0x1fc` 弹层当前项；`menu+0x1d8` tab-bar focus 字节；`menu+0x21` 选择模式（实测 2 = 转盘，**不要改**）
- 弹层内部：`+0x6480` 可见行数、`+0x6488` 滚动模式、`+0x648c` 顶端行、`+0x648d` 当前行、`+0x6490` pnode、`+0x1070 + r*0x398` 行控件、`+0x36a8 + r*0x220` 第二排行控件、`+0x064c` 面板、`+0x60d8` 标题、`+0x5c04`、`+0x2780` 滚动条

虚表：`PAS_MenuListTab 0x16E12540`、`PAS_BtnPopup 0x16E0EC08`、`PAS_MenuListPopup 0x16E0E4B8`、设置节点（root/pnode 校验用）`0x17EE8FD8`。

## 几何（本机实测）

- 主菜单行：`row = (y-122)/49`，x 全宽
- 页签：x 阈值 `100 / 185 / 271 / 356 / 441`
- 弹层行：`r = (y-92)/48`，`x ∈ [74, 566]`，上界 `92+48*vis`
- 回放滑动：`y ∈ [130, 410]`，`|dx| >= 120`

## 键码

| 键 | 值 |
|---|---|
| ENTER / OK | `0x15010042` |
| UP | `0x15010052` |
| DOWN | `0x15010062` |
| RIGHT | `0x15010072` |
| LEFT | `0x15010082` |
| WHEEL_CW | `0x15010092` |
| WHEEL_CCW | `0x150100a2` |
| MENU | `0x150100f2` |
| KEY_MENU（MTF2 用来关弹层） | `0x15010102` |

## 已确认的死路（别重复踩）

| 尝试 | 结果 |
|---|---|
| `setItemSelectedBySRNum(pnode, …)` | 返回 1，屏幕无变化 |
| 弹层内推 `LEFT/RIGHT` | 不翻页 |
| 直接调 `PAS_MenuListPopup::moveHlt(popup, 0/1)` | 界面“乱了” |
| “pnode 为空就消费本次抬手” | 吞掉全部正常点按，并引发挂死 |
| 改 `menu+0x21` 2→0 | 无效（该字节是转盘模式，不是触控开关） |
| Astra 四点能力位补丁 | 本机出厂即已开启，无反应 |
| `.dynsym` 找 `_ZTV*` / 离线解析虚表类名 | 不可行（typeinfo 未重定位） |
