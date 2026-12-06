# Neomory · 记忆商店

**如果已知命运，你会如何选择？**

Neomory 是一款以**多智能体社会**为核心的像素风经营游戏。你在小镇经营一家记忆商店，在五天里接待居民、为记忆报价，也决定怎样把看到的未来告诉别人。每次成交都会改变某个人能记起什么，下一次谈话则让你看到这笔交易留下了什么。

![小镇街道上的记忆商铺、社区房间与铁匠铺](imgs/展示_场景.png)

## 游戏理念

### 知道未来之后

当水晶球预告一场相遇，你可以原样转告、换一种说法，也可以保持沉默。预言约定的是到期会出现的公开事件，居民的回应仍取决于当时的处境、关系和可用记忆。说出未来可能给对方留下准备的时间，也可能让对方提早承担焦虑。店主会为告知收费，居民则会付出金钱与活力，因此，透露多少本身就是一次经营和人际选择。

### 忒修斯之船与一个人的记忆

如果船板可以逐块替换，一个人的记忆也能逐段换掉，那么这个人凭什么还是原来的自己？八位居民有持续存在的身份与关系，也各自依靠手中的记忆解释过去。卖掉一段往事会让它离开原持有者的核心记忆槽。买下这段往事的人获得了同一张带来源的记忆卡。在在线模式下，模型会依据两人各自仍可用的记忆重新推断他们的自我认知。玩家可以在接下来的对话中观察这些变化。

### 多智能体社会里的经营

柜台上的价格、库存和每日租金决定记忆商店能否继续经营。柜台之外，居民有各自的预算、作息与关系，会在镇上相遇、交谈，也会根据交谈提出委托。同一场相遇可以让两个人产生不同的判断。玩家可以在下一次对话里观察这些变化，也可以在小镇报纸里回看五天下来营业状况、居民幸福和相互支持的变化。

## 怎么玩

1. 在记忆相册里查看委托、接待顾客。读一读顾客的记忆，选择收购、出售、换新或编辑。顾客同意且你确认后成交。
2. 接待期间可以用命运水晶球窥探未来。离开柜台后，也可以在小镇上和居民交谈，在「居民档案」里观察记忆和自我认知的变化。
3. 用「五日纪事」播放小镇过场，回店结束白天并结租。完成夜间过场后推进日期，第五夜结束后可阅读小镇报纸。

用方向键或点击地面移动，面对居民或物件按 `Enter` 互动。柜台道具也可以直接点击。用 `Esc` 返回或打开菜单。标题的「沙盒模式」允许直接编辑居民的核心记忆，适合比较变更前后的角色反应。

| 小镇探索 | 多人对话 |
| --- | --- |
| ![玩家在小镇桥边移动，附近有多位居民](imgs/展示_移动.png) | ![两位居民在记忆商铺内参与同一场闲聊](imgs/展示_对话.png) |

## 安装与启动

在 PowerShell 中克隆图形版分支。已有源码时，从仓库根目录开始即可。

```powershell
git clone --branch rpg_main https://github.com/xintres1024/Neomory.git
cd Neomory
```

### 浏览器启动

安装 Python 3，在仓库根目录启动本地文件服务器。

```powershell
python -m http.server 8000 --bind 127.0.0.1 --directory Neomory-Windows-x64
```

在浏览器中打开 [本地游戏页面](http://127.0.0.1:8000/) 即可试玩。

### Windows 桌面启动

从 NW.js 官方站点下载 Windows x64 运行时并解压到仓库外。将 `Neomory-Windows-x64` 文件夹拖到 `nw.exe` 上即可启动，也可以在仓库根目录运行下面的命令，把示例路径换成实际的解压位置。[下载 NW.js](https://nwjs.io/downloads/) · [NW.js 启动说明](https://docs.nwjs.io/For%20Users/Getting%20Started/)

```powershell
& "C:\Tools\nwjs\nw.exe" (Resolve-Path .\Neomory-Windows-x64).Path
```

如果你已有完整的 Windows 试玩包，解压后双击包内的 `Game.exe` 即可。

## 在线配置

留空密钥即可使用本地规则、线索和备用台词体验剧情与沙盒模式。需要在线对话时，在「选项 → NPC API 设置」填写支持 **OpenAI Chat Completions** 的 HTTPS API URL、服务商的模型名称和共享 API Key。选择「测试连接」，成功后选择「保存设置」。浏览器启动时，服务商还需允许跨域请求。

API URL 可填服务商的 API 根路径（例如 `https://example.com/v1`）或完整的 `/chat/completions` 端点。八位居民与导演共用这组设置。密钥保存在本机运行环境，在线时，当前任务需要的对话、记忆和事件摘要会发送给所配置的服务商。

## 技术文档与仓库目录

记忆卡和证据的结构、柜台结算、上下文更新，以及导演、居民与引擎的职责，见 [Agent 记忆交换系统设计](docs/agent-memory.md)。

| 路径 | 内容 |
| --- | --- |
| `Neomory-Windows-x64/index.html`、`package.json` | 网页入口、NW.js 应用配置 |
| `Neomory-Windows-x64/js/` | RPG Maker MZ 引擎脚本、前端依赖和 Neomory 自定义插件 |
| `Neomory-Windows-x64/data/` | 小镇地图、事件和 RPG Maker MZ 游戏数据 |
| `Neomory-Windows-x64/` 下的 `img/`、`audio/`、`effects/`、`fonts/`、`css/`、`icon/` | 游戏运行所需的图片、音频、特效、字体、样式和图标 |
| `imgs/` | README 和技术文档使用的游戏实机图片 |

当前文档对应 `rpg_main` 的图形版。早期 Python 命令行原型及其使用说明见 [`main` 分支](https://github.com/xintres1024/Neomory/tree/main)。

`.gitignore` 排除了桌面发布包的 `Game.exe`、`nw.dll` 等 NW.js 运行时文件，以及本地存档和缓存。完整 Windows 试玩包适合作为 GitHub Release 附件分发。[GitHub 大文件说明](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)
