# Shadowrocket 配置文件

一份开箱即用的 Shadowrocket 规则配置，导入后添加自己的节点或订阅即可使用。

> v2.0.0 正式版对应方案 v2.4。下方正式入口和二维码指向 main。分支验收请使用 [测试说明](MAINTENANCE.md) 生成的独立副本。

## 配置文件

- 正式配置包含 21 个策略组、111 条规则和 49 份远程规则集。四条试验规则仅在 CI 的 v24-test.conf 中启用。
- 正式订阅仍使用 Shadowrocket_fish.conf。
- 维护只编辑 maintenance/Shadowrocket_fish.conf.in，运行 python3 scripts/render.py 生成手机文件。

## 自动维护

正式配置固定 41 份 blackmatrix7 和 1 份秋风资源。周检对比新版本，校验通过且有规则变化时尝试创建草稿 PR。人工确认合并后，在小火箭更新正式配置即可采用该版本。只刷新规则集不会更改配置中的固定地址。测试链接始终停留在指定快照。

## v2.4 实机测试

抖音业务和电商图片按主机走国内，TikTok 继续归社交。中国 NTP 池单独直连，其他地区不变。Hotmail 和 Outlook 同步走邮件服务，仍可选代理。补充腾讯 HTTPDNS 备用单地址。AI 策略、节点和规则不变。

测试副本允许网易易盾和 B 站小程序各一个具体主机，并将两个疑似日志或营销主机交给广告组。观察登录、验证、小程序和抖音电商页功能。出现异常时切回上一份固定配置。常规拒绝不改为静默丢包。详见 [对照说明](MAINTENANCE.md)。

## 默认策略

| 服务 | 默认策略 | 可选策略 |
|------|----------|----------|
| 🧱 DNS 防泄露 | REJECT | 节点选择、DIRECT |
| 🛑 广告拦截 | REJECT | DIRECT、节点选择 |
| 🧩 自定义规则（按需） | 🚀 节点选择 | PROXY、DIRECT、REJECT |
| 📧 邮件服务 | PROXY | DIRECT、节点选择、日本节点、香港节点 |
| Google 通用服务 | 🚀 节点选择 | 随普通节点切换 |
| 🤖 AI 服务 | 🇺🇸 美国节点 | 🇸🇬 新加坡节点、🇯🇵 日本节点、🇭🇰 香港节点、🏠 家宽节点（美/新/日/港家宽、住宅及星链，组内默认 🇺🇸 美国-家宽 02丨5x US） |
| 🎬 流媒体 | 🚀 节点选择 | 新加坡/香港/日本/美国节点、PROXY、DIRECT |
| 💬 社交平台 | 🚀 节点选择 | 新加坡/香港/日本/美国节点、PROXY、DIRECT |
| 🍎 苹果推送 | DIRECT | 节点选择、PROXY、REJECT |
| 🍏 苹果服务 | DIRECT | 节点选择、PROXY |
| 🌍 非中国 | PROXY | 节点选择、DIRECT、日本节点 |
| 🐟 漏网之鱼 | PROXY | 节点选择、DIRECT、日本节点 |

## 快速开始

1. 复制配置文件的 Raw 链接：
   `https://raw.githubusercontent.com/fishingfish/AI-Works/refs/heads/main/Shadowrocket_fish.conf`
2. 打开 Shadowrocket → 配置 → 右上角 `+` → 粘贴链接 → 下载
3. 点击已下载的配置，设为使用中（✔️）
4. 首页添加你自己的节点或订阅
5. 首页全局路由选“配置”，连通性测试，选择可用节点连接

或者扫描二维码

<img width="200" height="200" alt="订阅二维码" src="qrcode.png" />

## 分流顺序

1. 微信、私网名称、国内 AI 和推送例外，随后为 BlockHttpDNS。
2. 经验证的精确放行、个人拒绝、AdvertisingLite 两表和秋风 Only.Ads。三份公共广告列表共用广告组。不使用 MITM 或 URL 重写。
3. Custom.list 只放普通自定义分流，邮件协议单独匹配，中国区 iCloud 邮件跟随苹果服务。苹果推送使用 push.apple.com 后缀和两个精确别名，优先于微软共享域，默认直连。Gmail 网页跟随普通节点。
4. AI 专用主机和 YouTube 视频接口优先。Muse、Meta AI、Gemini iOS、AI Studio、Antigravity、NotebookLM、Copilot 专用端点跟随 AI。Google 账号和 OAuth 默认跟随节点选择。cloudcode-pa 同时影响 Code Assist，需实机复核。
5. Google.list 直接使用节点选择，默认新加坡。其后为原有 AI、视频、社交、GitHub、GitLab、微软和苹果规则。国内列表、Global、GEOIP,CN、FINAL 保持原序。非中国和兜底默认仍为 PROXY。

## 节点与更新

21 个常用手选组。Custom.list 有有效规则时才生成第 22 组。美国普通组仅收明确 1X 或 1.0X，游戏和家宽单列。AI 默认美国，家宽需手选。保留 DNS 与 QUIC 基线。Tailscale 在客户端按需使用。自动更新配置可设 1 天，iOS 后台运行可能延迟。远程配置刷新会覆盖本地正文改动。

[维护、验收及回退](MAINTENANCE.md) · [版本记录](CHANGELOG.md)

## 规则集来源

- [LingJingMaster/Shadowrocket-Rules](https://github.com/LingJingMaster/Shadowrocket-Rules) — 本仓库的基础，由其 fork/改写而来（MIT License，原版权声明保留在 `LICENSE`）
- [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) — 主要规则集
- [iab0x00/ProxyRules](https://github.com/iab0x00/ProxyRules) — AI 服务补充规则
- `Mail.list` 收录 Apple、Gmail、Outlook、Yahoo、Yandex 的邮件协议端点
- `Apple.list` 基于 blackmatrix7 Apple 规则，并配套加载 `Apple_Domain.list`，补充 iCloud Photos / Apple CDN 直连域名

- [秋风广告规则](https://github.com/TG-Twilight/AWAvenue-Ads-Rule) 仅引用固定版本 Surge RULE-SET Only.Ads，不重复订阅模块。

## License

MIT。第三方规则遵循来源许可。

## 我的修改记录

以下旧记录按历史保留，当前行为以上方策略表为准。

- 加入 blackmatrix7 `AdvertisingLite` 去广告规则（策略组 `🛑 广告拦截`）
- 规则链接全部指向本仓库；新增 `Custom.list` 与策略组 `🧩 自定义规则`，个人规则写在这里
- 删除汇丰香港、香港银行相关规则
- 国内常见域名用阿里 DoH 解析（`[Host]`）
- 每周自动同步上游（`.github/workflows/sync-upstream.yml`），以 PR 形式合并
- 删除 `[URL Rewrite]` 与 `[MITM]`（google.cn 跳转及对应的 HTTPS 解密），不再使用 MITM
- `AI.list` 补充 Hugging Face、Cursor、Mistral、Character.AI、Poe、Midjourney、ElevenLabs、Suno
- 新增策略组 `🎬 流媒体`、`💬 社交平台`，规则来自 blackmatrix7 各服务规则集
- `Netflix.list`、`Facebook.list` 改为本仓库的精简版（域名 + IP-ASN），不再加载上游约 1100 / 570 条规则；这两份不随上游自动更新，条目参考 blackmatrix7/ios_rule_script 手工整理
- 删除券商服务相关规则（`HK_Broker.list` 与 `📈 券商服务` 策略组）
- 二维码换成本仓库的订阅地址（`qrcode.png`）
- 配置文件改名为 `Shadowrocket_fish.conf`，订阅地址与二维码同步更新
- 新增策略组 `🎮 游戏节点`（节点名含“游戏”），其余地区组、其他节点组都过滤掉含“游戏”的节点
- 取消 GitHub Actions 自动同步，改为由 AI 助手按 `CLAUDE.md` 的流程手动同步上游；新增 `scripts/check.py` 校验配置
- 合并策略组：`📲 电报消息` 并入 `💬 社交平台`，`📹 油管视频` 并入 `🎬 流媒体`
- 新增 `AGENTS.md`，指向 `CLAUDE.md`，让其他 AI 编程助手也能按同一流程维护
- 谷歌服务默认跟随 `🚀 节点选择`；美国节点组同样过滤 家宽/星链/住宅/5X/游戏 节点；`🤖 AI 服务` 改为只包含名称含“家宽”或“星链”的美国节点（并排除“游戏”）
- 谷歌服务默认改回美国节点；`🤖 AI 服务` 默认选中节点名为“🇺🇸 美国-家宽 02丨5x US”的节点
- `🇺🇸 美国节点` 只保留名称含 `1x` 倍率的节点（排除 0.1x、11x 等）
- `🇺🇸 美国节点` 默认选中 `🇺🇸 美国-洛杉矶 02丨1X US`
- `🤖 AI 服务` 新增 `🇺🇸 美国节点`、`🇸🇬 新加坡节点` 两个组作为备选
- `🤖 AI 服务` 改为两层：外层可选 `🤖 AI 家宽节点`（美国家宽/星链节点）、美国节点、新加坡节点
- `🤖 AI 服务` 默认改为 `🇺🇸 美国节点`
- `🤖 AI 服务` 改为选组：美国（默认）、新加坡、日本、香港、`🏠 家宽节点`；删除 `🤖 AI 家宽节点`，新增 `🏠 家宽节点`（美/新/日/港中名称含“家宽”的节点）
- `🏠 家宽节点` 也包含星链节点

- 2026-12-17 · v2.0.0-rc.1：移除独立谷歌组，前置 AI 和视频接口，加入固定秋风纯广告源，修复倍率筛选，增加只读校验、候选 PR、快照和恢复流程。国内测试例外默认未启用。
- 验收补充：CI 输出独立的 A 基线和 B 单变量广告试验配置；周检候选增加权限与失败路径测试。

- 2026-12-17 · 测试分支提供独立 preview.conf，依赖固定至当次验证快照，不跟随 main。正式合并前移除测试分发文件。
- 2026-12-17 · rc.2 将维护源与 iOS 文件分离，移除说明、空段、空自定义引用和冗余 DNS-SD 映射。
- 2026-12-17 · rc.3 苹果推送默认直连，移除全局 TCP 5223 匹配。精简 Google、AI 及推送的同组重复域名。
- 2026-12-17 · v2.0.0-rc.4（方案 v2.2）锁定外部依赖，增加双源联合更新、重叠分析、自有列表去重和恢复验证。
- 2026-12-24 · v2.0.0-rc.5（方案 v2.3）修复 Gemini 原生接口、Copilot、国内 App 资源和中国区 iCloud 邮件分流，收窄苹果 AI 范围。测试链接须重新导入。
- 2026-12-24 · v2.0.0-rc.6（方案 v2.4）调整国内分流、DNS 和移动邮件。增加精确误拦对照、离线重复连接统计和范围回归。
- 2026-12-24 · 周检查询公开上游版本遭遇 API 限流时，可只读查询同一 Git 分支。
- 2026-12-24 · v2.0.0-rc.7 移除独立代码托管组及 Atlassian 规则源。GitHub、GitLab 跟随节点选择，Copilot 专用接口保留 AI 优先，Gitee 继续走国内服务。
- 2026-12-24 · 发布 v2.0.0，正式入口跟随 main，固定预览不再随分支分发。
