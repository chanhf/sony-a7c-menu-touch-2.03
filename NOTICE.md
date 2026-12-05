# NOTICE — 归属与来源

本仓库：`sony-a7c-menu-touch-2.03` — Sony ILCE-7C（α7C）FW 2.03 原厂菜单触控（RAM 注入）

License: MIT

## 公开的办法论来源

```
Repository : https://github.com/ivica00/bionz-x-research
Path       : mods/menu_touch_full/    (MTF2)
License    : MIT
```

```
Repository : https://github.com/waisiwei17/sony-a7c-open-plugin
Path       : src/mods/menu_touch_full/
License    : MIT (NOTICE 自述 derived from bionz-x-research)
```

```
Repository : https://github.com/nolan2628/ZVE10-Astra-Public
用途       : 旁支验证（四点能力位补丁在本固件上无效，用于排除死路）
```

## 本仓库相对上游的独立性

- 本仓库的 payload 是**钩子式**实现：劫持 `postMouseMove` / `postMouseRelease` 的入口，自己读坐标、自己维护便签（`0x0780DC00`），选中一律通过原厂键码走 `EventManager::push`。
- 上游 MTF2 / w17 是**直接调用型**：在菜单对象上直接调 `setItemSelectedBySRNum` / `setRow` 等内部函数。
- 两者只共享“原厂对象布局、坐标几何、键码”这类逆向事实，不共享代码行。
- 本仓库的汇编、脚本、台账均为本机实测得出，地址针对 FW 2.03（`39119_08.2026013101`）。

## 不含 Sony 资产

本仓库不包含 Sony 固件、`viewUnified2.so`、`libObj.so` 或任何 Sony 二进制及其片段。
仓库中出现的地址与偏移是对**用户自有设备固件**的逆向结论，不构成对 Sony 代码的分发。

## MIT License

```
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
