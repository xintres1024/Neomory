# Neomory · 五日因果典当行

这是独立的五日玩法入口，原七日原型、数据库、旧存档不变。要求 Python 3.10+；无第三方依赖。

## 立即开始

Windows 双击 `启动五日游戏.cmd` 默认使用环境变量配置的真实模型，启动时自动调用原有探针检查连接，不需要手动触发API。离线试玩请在此目录运行：

```powershell
python neomory_five.py --demo
```

`--demo` 是**离线规则试玩**：可以完整经营五天、交换记忆、占卜、观看夜晚并生成报纸，但居民话语与事件为规则模板，不是 LLM 自主涌现。真实 Agent 游戏请使用下一节的在线模式。

## 真实 LLM 模式

支持兼容 OpenAI Chat Completions / Anthropic Messages 的服务。Python 3.10+，无需安装第三方包。**密钥仅在本机设置，禁止提交到 GitHub。**

### PowerShell：当前窗口配置并启动（推荐）

在项目目录执行；地址和模型名按服务商实际支持的配置替换：

```powershell
# 清除完整端点，避免旧值覆盖 API_BASE
Remove-Item Env:NEOMORY_API_URL -ErrorAction SilentlyContinue
$env:NEOMORY_API_FORMAT = 'openai'
$env:NEOMORY_API_BASE = 'https://api.openai-next.com/v1'
$env:NEOMORY_MODEL = 'gpt-6.1-sol'
$env:NEOMORY_MAX_TOKENS = '4096'

# 隐藏输入，不把密钥写进命令历史或代码
$secret = Read-Host '请输入模型 API Key' -AsSecureString
$env:NEOMORY_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
Remove-Variable secret

# 真实请求测试，成功后启动游戏
python check_api.py
if ($LASTEXITCODE -eq 0) { python neomory_five.py }
```

`API_BASE` 是带版本前缀的服务根地址，程序自动追加 `/chat/completions`。如果使用 DeepSeek 官方服务，可将地址设为 `https://api.deepseek.com/v1`、模型设为 `deepseek-chat`。上面的第三方网关和模型只是可替换示例，不保证账号权限与服务可用性。

### 可选：保存为 Windows 用户环境变量

先执行上面的配置，再运行以下代码。以后新开终端或双击启动脚本即可使用；当前已运行的程序不会自动继承新值。

```powershell
'NEOMORY_API_FORMAT','NEOMORY_API_BASE','NEOMORY_MODEL','NEOMORY_MAX_TOKENS','NEOMORY_API_KEY' | ForEach-Object {
    [Environment]::SetEnvironmentVariable($_, [Environment]::GetEnvironmentVariable($_, 'Process'), 'User')
}
[Environment]::SetEnvironmentVariable('NEOMORY_API_URL', $null, 'User')
```

用户环境变量不是加密保险箱，同一账户下的程序可能读取；共享电脑建议只使用当前窗口环境变量。不要截图或打印密钥。

### 可选：本地配置文件

可将 `.env.example` 复制为 `.env` 后在本机填入配置；**只有游戏会自动加载 `.env`，独立 `check_api.py` 使用终端环境变量**。`.env` 及带密钥的配置不应加入版本控制。`NEOMORY_API_URL` 可指定完整端点，优先于 BASE；Anthropic 服务另设置 `NEOMORY_API_FORMAT=anthropic`。调用会产生服务商费用。

常见问题：响应外层不是JSON时先核对 `/v1` 与端点；提示输出token上限时可调高 `NEOMORY_MAX_TOKENS` 至 `8192`；401检查密钥权限，429检查额度或限流。不要通过关闭校验或改用离线台词掩盖真实调用失败。

调用失败时显示错误，**不会静默改用离线台词**。白天交易先在副本校验，居民同意且玩家确认后才提交；夜晚全场成功才统一结算，失败可用 `继续` 重试。失败前已显示的监控台词只是未提交的执行尝试。LLM 不具有直接修改余额、槽位或任意状态的权限。

## 第一局建议

1. `队列` 看今天的2~3位顾客；`槽位` 看当前顾客的四格记忆。
2. 输入 `说 你想忘掉什么，为什么？`，随后可直接打字继续谈判。
3. `收购 3 20`：买走第三槽记忆，店款减20，库存增加，顾客留下空槽。
4. `库存` 查看ID，再 `出售 m0033 3 60`：把通用记忆植入该空槽。具体库存ID以显示为准。
5. 或用 `换新 m0033 2 20 70` 完成原子交换；用 `编辑 2 50 我愿意在争执时先听对方把话说完` 直接改写。编辑空槽可增加新记忆。
6. 所有记忆操作须居民同意，并由你输入 `y` 确认；低价/诱导可能被在线居民拒绝。
7. `窥探未来`：先由居民自主决定是否愿意。导演给店主看一条今晚可兑现的**客观现实刺激**，并锁定，不可反复重抽。
8. `剧透` 收60G、活力减25；或 `模糊 你也许会发现事情仍有转机` 收30G、活力减8。玩家传达的文本写入居民命运信念，影响之后谈判与夜间行为。
9. `送客` 接待下一位。全部送走后 `结束白天` 结租，再 `继续` 生成导演计划，再 `继续` 观看夜间三轮自主对话。
10. 重复到第五夜结束，输入 `报纸` 生成图文HTML报纸和可审计JSON。输入 `退出` 保存。

### 规则与设计选择

- 严格采用小升/飞飞、吴老师/玉蕊、佟君/辛向及纽来、露露八人，初始每人四格核心记忆。
- 四槽容量固定。收购是移走而非复制，库存最多12条；编辑会永久替换旧内容，不会顺便复制旧记忆到库存。
- 原真性 = 自己原生记忆占四个槽位的比例，恢复自己的原件可回升；空槽/外来/编辑记忆不计原生。它不是道德评分。
- 初始店款180G，每天租金60G，顾客资金有限。欠租会记债而不直接截断五日剧情；债务留在经营结算中，不会假装盈利。
- 在线导演看全镇当前状态、交易与历史；居民获取自己的当前核心记忆、基础属性、称谓，以及自己的长期交互经历。不把已售记忆的审计快照重新塞进居民提示词。
- **长期对话记忆**：每位居民最多保留80条聊天/决策/交易回执/亲历夜间摘要，每次聊天、交易决策、夜间互动都读取最近24条，跨天和存读档保留，不占四个核心槽。输入 `回忆` 查看当前顾客可用的记录。口头承诺影响判断但不保证成交；玩家声称的事情只记作“玩家说过”，不变成真实经历或技能。
- **防记忆回流**：自由文本保守绑定记录时所有已占用核心槽。一旦其中任何记忆被移除或改写，就永久删去该记录的原话/摘要，仅保留动作、金额、槽号、成交状态等结构化回执。不会凭旧聊天恢复被卖掉的记忆，重新买回原件也不会复活已脱敏原话。此策略偏保守，可能同时遗忘无关聊天；向空槽新增记忆不会清空既有长期聊天。旧版日间缓存仍会清除，但不再清空安全长期经历。
- 旧五日存档可直接加载；已有、未被旧逻辑清除的日间聊天会在读档时迁移，无法恢复之前已清空的记录。
- 导演预言只能保证场景里实际发生的客观刺激，不强行保证恋人一定分手或某人必然悔改。居民自己的反应仍由当前记忆与信念产生。
- 导演每天安排2~3组居民事件，每场3轮独立对话。场景新增 `time_of_day: DAY/NIGHT`：白天可选公园、铁匠铺、木匠铺、广场、钟表修理间、社区房间、苗圃、咖啡店；晚上只在露露的深夜酒吧。旧计划没有时段时按地点推断，咖啡馆归白天。
- 当前CLI仍集中在接待完当天顾客后调用导演；这里的日间事件指顾客离店后、入夜前发生的事，然后进入晚间酒吧，按白天→夜晚顺序观看，并非倒填上午事件，也没有增加店主自由移动阶段。存档中的 `NIGHT_SIM` 为兼容保留的内部阶段名，界面已改叫“小镇事件监控”。预言若承诺“今晚”，强制安排夜晚酒吧兑现，不能挪到白天。事件时段进入长期经历和结局报纸。
- 结局有幸福均值与Gini不平等、支持网络有向密度 `E/(8*7)`、孤立人数、凝聚力、原真性、当下活力、命运信念及经营债务。具体阈值与公式在JSON指标中展示。这是借鉴福祉/SNA维度的游戏代理，不冒充OECD正式调查。

## 保存与验收

```powershell
python neomory_five.py --demo --load neomory_five_save.json
python neomory_five.py --demo --auto --save five_demo_save.json --output five_demo_output
python -m unittest test_neomory_five_engine test_neomory_five_agents test_neomory_five_cli -v
```

自动演示是固定交易脚本，只用于端到端验收，不替代在线 LLM 评测。默认存档 `neomory_five_save.json` 与原版隔离。报纸默认写入 `neomory_output/`，可用 `--output` 指定目录。HTML含内嵌SVG幸福度分布图，无外部资源和脚本，可离线浏览。
