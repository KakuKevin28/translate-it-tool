# 翻译并复制为项目名

选中中文，右键点「翻译并复制为项目名」，英文 kebab-case 名字直接进剪贴板。

```
用户登录页面        → user-login-page
数据备份脚本.tar.gz → data-backup-script.tar.gz
微信小程序登录接口  → wechat-mini-program-login-api
```

零第三方依赖：只用 Python 标准库（urllib / tkinter / ctypes / winreg）。

## 三条使用路径

| 场景 | 操作 | 说明 |
| --- | --- | --- |
| 资源管理器里的文件 / 文件夹 / 空白处 | 右键 →「翻译并复制为项目名」 | 安装脚本已写好注册表，开箱可用 |
| 浏览器里选中的文字 | 右键 →「翻译并复制为项目名」 | 需在 Chrome/Edge 里手动加载 `extension/` 目录 |
| 任何应用里的文字 | `Ctrl+Alt+T` | 详见下方「热键的真实能力」 |

三种方式都会：翻译 → 规范化成项目名 → 写进剪贴板，随后直接 Ctrl+V 粘贴。

## 安装

```
python install.py
```

写 HKCU 下三个右键菜单项（`Directory\shell`、`Directory\Background\shell`、`*\shell`）和开机自启项 `TranslateItHotkey`。不需要管理员权限。

卸载：

```
python install.py --uninstall
```

## 浏览器扩展（选中文字右键）

1. 打开 `chrome://extensions`（Edge 是 `edge://extensions`）
2. 右上角打开「开发者模式」
3. 点「加载已解压的扩展程序」，选本项目的 `extension` 目录
4. 任意网页选中中文 → 右键 →「翻译并复制为项目名」

图标角标 `OK` 表示已复制，`!` 表示失败。失败原因不用开控制台：**点工具栏上的扩展图标**，弹层里会写清楚上一次的结果（成功显示项目名，失败显示红色原因），下面还列着最近 8 条，点一下即可再复制。最近 20 条记录存在 `chrome.storage.local` 的 `history` 里。

改了 `extension/` 里的文件，必须回 `chrome://extensions` 点该扩展卡片上的刷新按钮，新代码才生效。

> 为什么需要 `offscreen` + `clipboardWrite` 两个权限：右键菜单点下去时浏览器只认「用户手势」，而翻译要等网络返回，等结果回来手势已经过期，直接在页面里写剪贴板会被静默拒绝。所以扩展另开一个隐藏的 offscreen 文档来写剪贴板——这条路径要求 `offscreen` 权限（建文档）和 `clipboardWrite` 权限（无手势也能复制）。少了 `clipboardWrite`，`execCommand("copy")` 会返回 false 且不报错，表现就是「点了没反应」。

> 注意：品牌版 Google Chrome 137+ 会忽略命令行 `--load-extension`（日志原文 `--load-extension is not allowed in Google Chrome, ignoring.`），所以自动化测试里用开源 Chromium 跑，手动加载不受影响。

## 命令行

```
python run_translate.py --text "用户登录页面"          # 打印结果
python run_translate.py --clipboard                    # 翻译剪贴板内容并写回
python run_translate.py --path ".\数据备份脚本.tar.gz"  # 文件名转项目名，保留扩展名
python run_translate.py --path ".\数据备份脚本" --rename # 顺便重命名文件
python run_translate.py --text "用户登录" --style snake  # data_backup_script 风格
python run_translate.py --text "用户登录" --no-ui        # 只打印，不弹窗
```

样式可选 `kebab`（默认，`user-login-page`）、`snake`（`user_login_page`）、`pascal`（`UserLoginPage`）。

退出码：`0` 成功 / `1` 翻译失败 / `2` 参数错误 / `3` 剪贴板不可用 / `4` 重命名失败。

## 热键的真实能力

`Ctrl+Alt+T` 的逻辑是：先发 Ctrl+C，等剪贴板内容变化，然后翻译抓到的文本。

在本机 Win11 build 26300 实测：热键注册、单实例、消息处理都正常，但**新版记事本（WinUI3）不响应本进程注入的 Ctrl+C**，所以抓不到选中文字时会退化为「翻译剪贴板上已有的内容」。浏览器和传统 Win32 应用里通常正常，但这一点未逐一验证——请当作「翻译当前剪贴板内容」来用最稳。

## 测试

```
python -m unittest discover -s tests        # 22 条：命名规范化规则
node tests/extension-naming.test.cjs        # 7 条：JS 版规范化与 Python 对齐
node tests/background-harness.cjs           # 13 条：假 chrome API 跑通菜单→翻译→写剪贴板链路
node tests/chrome-live.cjs                  # 10 条：真实 Chromium 加载扩展、连 service worker、真写剪贴板
```

`chrome-live.cjs` 默认用 Playwright 自带的 Chromium；要用别的内核设 `CHROME_PATH` 环境变量。headless 模式用的是假剪贴板（`execCommand` 返回 true 但系统剪贴板不变），所以「系统剪贴板里真有这段文本」这条断言只在有头模式跑：

```
$env:TI_HEADED="1"; node tests\chrome-live.cjs
```

实测结果：headless 10 条通过 + 1 条 SKIP，有头 11 条全部通过。

## 目录

```
translate_it/        naming 规范化、translate 翻译+缓存、clipboard、ui、paths、__main__
extension/           MV3 扩展：manifest.json、background.js、naming.mjs、offscreen.html/js（写剪贴板）、popup.html/js（结果与历史）、icon128.png
tests/               上面四套测试
design-preview/      界面截图（ui-actual.png）与资源管理器右键截图（ctx-menu-file.png）
hotkey.py            Ctrl+Alt+T 全局热键
install.py           安装/卸载右键菜单与自启
run_translate.py     pythonw 入口
```

翻译走 Google（`translate.googleapis.com`），失败自动降级到 MyMemory；结果缓存在 `%LOCALAPPDATA%\TranslateIt\cache.json`。