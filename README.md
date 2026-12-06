# BKGame

> 把手机版《心渊梦境》的存档，搬到电脑版接着打。

心渊梦境（Afterimage）手机存档搬到电脑接着玩的小工具。手机端用自带备份把游戏数据存成一个文件，拖进这里就行：它自己从包里挑出存档、验一遍、改好后缀名放进电脑版认可的目录，覆盖前先备份原件，写错了能一键退回。两边存档本来是同一种文件，只差后缀名，所以读档就能接上进度，不用从头重打。纯 Python 标准库写，不装驱动、不用 root，压缩包多大都能吃，命令行和界面都能用，只动存档不碰本体。

---

## 它替你省掉什么麻烦

游戏把存档藏在系统深处：手机上在 `/data/data/com.aurogon.Afterimage/files/...`，
电脑上在 `%LOCALAPPDATA%\Afterimage\Saved\SaveGames\`。两边都不好找，
而且手机那份没有 root 根本拿不出来。

于是常规做法是：先用手机自带的备份功能，把游戏数据备份成一个文件；
再把这个文件弄到电脑上；再从里面把存档挖出来；再改成电脑版认得的名字；
再放进正确的文件夹。这个程序把后面三步做完了。

**不用 root，不用装驱动，也不改游戏本体。**

---

## 怎么用（三步）

1. **在手机上备份一次游戏数据**。用手机自带的「备份」功能（设置里搜「备份」就能找到），
   只勾《心渊梦境》，备份到手机存储里。得到的是一个 zip。
2. **把 zip 弄到电脑上**（数据线、微信文件传输、网盘都行），双击 `run.bat`，
   选 `1` 打开界面。
3. **把 zip 拖进虚线框**，看一眼列出的存档，点「写入电脑存档」。
   启动游戏 →「开始游戏」，槽位上应该能看到你手机的时长和等级。

备份文件不用解压，压缩包多大都吃得下（1 GB 以上也只要几秒）。

### 小米手机：备份那一步长什么样

以下为小米演示（HyperOS 手机）。别的品牌菜单不一样，但你要找的是同一件东西：
应用数据 →《心渊梦境》→ 备份成一个文件。

<p align="center">
  <img src="docs/xiaomi/1-settings.jpg" width="170" alt="设置里搜备份">
  <img src="docs/xiaomi/2-backup-home.jpg" width="170" alt="备份与恢复">
  <img src="docs/xiaomi/3-app-data.jpg" width="170" alt="手机备份恢复">
</p>
<p align="center">
  <sub>① 设置里搜「备份」　② 进「备份与恢复」，点「手机备份恢复」　③ 切到「备份」，点「第三方应用程序和应用数据」</sub>
</p>

<p align="center">
  <img src="docs/xiaomi/4-pick-game.jpg" width="170" alt="勾选心渊梦境">
  <img src="docs/xiaomi/5-done.jpg" width="170" alt="备份完成">
  <img src="docs/xiaomi/6-jump.jpg" width="170" alt="跳到 AllBackup">
</p>
<p align="center">
  <sub>④ 展开「第三方应用程序和应用数据」，只勾《心渊梦境》（1.36 GB）　⑤ 点「立即备份」，等它到 100%　⑥ 用文件管理器的「跳转」直接去 AllBackup</sub>
</p>

<p align="center">
  <img src="docs/xiaomi/7-allbackup.jpg" width="170" alt="备份得到的 zip">
</p>
<p align="center">
  <sub>⑦ 备份就长这样：<code>MIUI/backup/AllBackup/20261206_140611.zip</code>，1.13 GB。传到电脑，拖进界面。</sub>
</p>

第 ③ 张截图底下那行小字就是路径：**备份文件路径 MIUI > backup > AllBackup**。
找不着就照第 ⑥ 张，在文件管理器里手动输入
`/storage/emulated/0/MIUI/backup/AllBackup/`。

界面打不开、或者 8765 端口被别的软件占了，换个端口再来：
`python main.py --ui --port 8790`。它只在本机跑，关掉那个黑窗口就结束。

---

## 能认哪些文件

| 你手上的东西 | 能不能用 |
| --- | --- |
| 手机备份导出的 **zip** | 能，直接拖 |
| 从 zip 里解压出来的**文件夹** | 能，拖文件夹 |
| 手机备份里的 **.bak / .ab** 文件 | 能，单个也行 |
| 已经手动导出的 `SaveGames` 文件夹 | 能 |
| 游戏本体安装包（apk） | 用不上，但放在备份里不影响，会被跳过 |

判定标准很简单：**只要里面有 `.../Saved/SaveGames/*.ssav`，就能装。**
不管你是小米、华为、vivo、OPPO 还是三星，只要备份工具把应用数据打成了上面这些形状之一。

---

## 写入前请做两件事

1. **退出游戏。** 游戏在跑的时候它会把内存里的存档写回去，把你刚装的覆盖掉。
   程序检测到游戏在运行会直接拒绝写入。
2. **关掉 Steam 云存档。** 否则 Steam 可能把你几天前的云端旧档同步回来，
   白装一次。装完进游戏确认没问题，再考虑要不要开回去。

---

## 会不会弄坏电脑上已有的存档

不会。要覆盖之前，原来那份会先被复制到：

```
%LOCALAPPDATA%\Afterimage\Saved\SaveGames\Bakup\
```

想反悔，把里面的 `.aisav` 复制回上一层就行。游戏自己也会在 `Bakup\<日期>\` 里留一份。

另外：**程序只写存档，不碰游戏本体、不改设置、不联网。**

---

## 常见问题

**拖进去提示「没有找到存档」**
三种可能：备份时没勾上《心渊梦境》的应用数据；备份设了密码（加密的读不了）；
文件传坏了。重新备份一次、别设密码，再来。

**装完进游戏槽位还是「新游戏」**
先确认游戏是电脑版、装的是同一个 Steam 账号；再看是不是没买 DLC ——
DLC 存档会照装，但没买对应 DLC 的槽位游戏不给显示，这是游戏自己的规矩。

**时长对得上，但地图名字/位置好像不太一样**
正常。两个版本用的是同一份存档，读进去之后游戏会按电脑版的格式重写一遍，
文件大小会变几十个字节，进度一分不少。

**手机上明明有两个档，只识别出一个**
手机里另一份通常是云备份的副本（文件名是一长串十六进制），程序会跳过它并告诉你跳了几个。

**会不会把我的存档传到网上**
不会。界面只在本机 `127.0.0.1` 上开一个端口，关掉窗口就没了。

**硬盘要留多少空**
界面方式会先把备份复制一份到 `temp/uploads\`（装完自动删），所以留出和备份差不多大的空间；
命令行方式直接读原文件，不复制。

---

## 进阶：命令行

不想开浏览器就用命令行，效果一模一样：

```bat
python main.py 备份.zip            :: 直接装
python main.py 备份.zip --list     :: 只看识别到什么
python main.py 备份.zip --dry-run  :: 演练，一个字节都不写
```

| 参数 | 作用 |
| --- | --- |
| `source` | 来源：zip / 目录 / `.bak` / `.ab` |
| `--target DIR` | 指定电脑的 `SaveGames` 目录（默认自动找） |
| `--dry-run` | 只报告，不写文件 |
| `--list` | 只列出识别到的存档 |
| `--force` | 游戏在跑也硬写（不建议） |
| `--no-backup` | 不备份电脑上已有的同名存档 |
| `--json` | 机器可读输出，方便写脚本 |
| `--ui` / `--port N` / `--no-browser` | 开界面 / 换端口 / 不自动开浏览器 |
| `--version` | 版本号 |

默认往哪写：

* Windows：`%LOCALAPPDATA%\Afterimage\Saved\SaveGames`
* macOS：`~/Library/Application Support/Afterimage/Saved/SaveGames`
* Linux（Proton）：`~/.steam/steam/steamapps/compatdata/1701520/pfx/drive_c/users/steamuser/AppData/Local/Afterimage/Saved/SaveGames`

---

## 目录结构

```
BKGame/
├── main.py              入口
├── run.bat              双击运行（1 界面 / 2 命令行）
├── bkgame/
│   ├── containers.py    打开 zip / 文件夹 / .bak，把里面的文件一个个递出来
│   ├── savefiles.py     判断哪个是存档、该叫什么名字
│   ├── installer.py     找目录、备份旧档、写新档、写完再读一遍核对
│   ├── cli.py           命令行
│   ├── server.py        界面用的小服务（只在本机）
│   ├── web/             界面的三个文件（html / css / js，无构建）
│   └── errors.py        报错类型
├── tests/               28 个自动化测试
├── docs/xiaomi/         上面那七张小米截图（README 用，480px 宽）
└── README.md
```

---

## 想改它

```bat
cd BKGame
python -m unittest discover -s tests -t . -v
```

* 只用 Python 标准库，Python 3.9+ 即可，不需要 `pip install` 任何东西。
* 测试自己造备份文件，不依赖真实手机数据；每个用例用系统临时目录，跑完即删，不会在仓库里留垃圾。
* 程序不会生成 `__pycache__`（入口里关了字节码缓存），跑测试时想保持干净可以加
  `set PYTHONDONTWRITEBYTECODE=1`。
* 界面是纯静态文件，改完 `web/app.css` 刷新浏览器就生效。

---

## 附录：它到底做了什么

不看也不影响使用。

* 两个平台的存档格式**完全一样**：开头都是 `23 0E` + 一串长度字段 + UE4 的属性流
  （能看到 `prop_status_last_run_time` 这样的名字）。所以「转换」其实只是
  **验一遍 + 改后缀**：手机 `.ssav` → 电脑 `.aisav`，内容一个字节都不改。
* 设置文件两边不通用（手机是 `Global.ssav`、电脑是 `Global.aigsav`，引擎串不同），
  而且都不含进度，所以程序跳过它，也不碰电脑自己那份。
* 备份文件的层次：`MIUI BACKUP` 5 行头 → `ANDROID BACKUP` 4 行头 → tar 流，
  里面 `apps/<包名>/f/files/...` 才是游戏数据；1.3 GB 的 `a/base.apk` 会边读边跳过，不落盘。
* 每个文件写之前先写临时文件再改名，写完再读回来比对，避免半截文件。
* 写入前检测 `Afterimage` 进程；检测到就拒绝，因为游戏退出时会把内存里的存档回写。

版本 1.0.0 · 2026-12-05
