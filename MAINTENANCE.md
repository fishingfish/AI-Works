# 维护、手机验收与恢复

## 单一维护源

只编辑 maintenance/Shadowrocket_fish.conf.in。保留模板中的说明、试验项和空自定义占位。运行 python3 scripts/render.py 重新生成 Shadowrocket_fish.conf，随模板一起提交；python3 scripts/render.py --check 可查漂移。空 Custom.list 不生成分组及下载引用，有有效规则时重新生成即可恢复。只在通配项也指向系统 DNS 时省略重复反向记录。保留 DoH 地址中的 #proxy。

分支根目录 preview.conf 是本轮 iOS 测试的静态快照，使用本轮已验证提交的自有列表，无正式更新地址。以后测试新版本应取对应 CI 工件，不能把旧预览当最新版本。合并前移除分支预览文件与 README 临时链接。

## 验证与预览

仓库根目录运行，Python 3.11+，脚本只用标准库。先提交到独立测试分支，再用与当前工作树一致的已推送提交 SHA 生成预览。不要将本地未提交内容当成远端版本。

```sh
python3 scripts/check.py
python3 scripts/check_upstreams.py --integration --commit "$(git rev-parse HEAD)"
```

Actions 的 Validate and prepare preview 也会生成 verified-config 工件。本轮 v2.4 在测试分支的运行中取 v24-test.conf，导入为单独本地配置。不要直接导入分支主文件，它保留正式 update-url。preview 和 restore 使用固定版本、无更新入口。保留旧配置，首页全局路由选择“配置”，检查 50 份资源（Custom 有效时 51 份）加载、广告组 REJECT、节点选择新加坡、AI 美国及实际首选名。测试后切回正式版。
同一工件的 A-baseline.conf 为去除冗余项后的 7debebc 基线，B-only-ads.conf 仅在 A 上增加秋风，供本次 A/B 验收；工件中的 preview.conf 和 restore.conf 默认是同一份不含试验的固定配置。A/B 固定本次评审时的 blackmatrix7 版本，不代表未来发布前的最新旧版。不要同时启用多份配置。

- 离线用 --cache 指向 43 份已验证的外部文件目录，按文件名存放，同时传 --lite-sha 指明对应 blackmatrix7 完整提交。自有 8 份从工作树读取。真实节点只在本机使用 python3 scripts/check.py --nodes /私有目录/节点名.txt 复核，不上传。无可用默认节点或多地区误判时暂停发布。
- --trial 参数每次仅在 preview 启用列出的一个注释主机，可以重复。先单测 dm.wo.com.cn，再按实际业务分别测试 login.partner.microsoftonline.cn、outlook.office365.cn、portal.azure.cn、login.chinacloudapi.cn。未验证时不修改正式规则。不要把 .cn、GEOIP,CN 或整个国内网段提前。
- 黑白名单先复现两轮。只在维护模板的放行区写精确主机和原策略组。182.254.116.116/32 为秋风拒绝与国内 /24 的已知重叠，不直接放行整段。观察 gvideo.qpic.cn、淘宝小程序、京东图片、微信、推送和支付页。原微信 DNS 例外保留，119.29.29.98/31 仍拒绝。禁用同源模块。
- 静态匹配覆盖域名和已知目的 IP。未模拟 UA、端口、URL 正则、GeoIP/ASN、解析器与内置隧道。Google 登录和 AI 跨地区异常先临时同节点复测。检查 Code Assist 状态和 Gemini、Muse、Antigravity 登录、文件、长对话。单独切流媒体组，对照页面、播放接口与视频分片。国内下载和字节共享主机按日志逐项处理。

## v2.4 手机分流与重复连接

- 根目录 preview.conf 对应无 --trial 参数时的 audit/v24-test.conf。使用模板中的四条试验项，顺序在 BlockHttpDNS 之后、公共广告表之前。它与 audit/restore.conf 仅相差这四行。正式订阅不自动启用试验。确认后再按单个主机决定去留。对照单个主机仍可用 --trial，传入时不生成组合试验。
- ac.dun.163yun.com 和 miniapp.bilibili.com 仅在测试副本放行，检查验证、登录和小程序启动。这可能恢复部分统计上报。log-hl.snssdk.com 和 lf-leads-fe-scm.bytecdn.com 仅在测试副本转入广告组，检查抖音电商页及表单资源。不得整段放行 snssdk.com、bytecdn.com 或 d.meituan.net。检查美团首页图片、地图、下单页及 B 站播放。
- [腾讯云备用线路说明](https://cloud.tencent.com/developer/article/2451606) 记录了 119.28.28.98。单地址规则采用 /32 和 no-resolve，覆盖发往该地址的所有端口。119.28.28.96 仅观察。cn.pool.ntp.org 单主机走国内，其余时间同步地址和 UDP 123 不作统一处理。
- 只在设备外本地运行 python3 scripts/repeat_report.py 旧.db 新.db，输入完整关闭的导出副本，不读取实时 WAL。只统计固定公开目标，同主机、端口及结果的相邻记录按同秒及 1–5 秒分别计数，美团按各具体子域计算后汇总。时间跨度按首尾记录计算。并发和重试无法仅凭时间戳区分。操作路径、时长、网络和广告策略一致时至少复测两次。不要提交数据库和原始输出。
- audit/v24-drop-comparison.conf 是额外实验工件。与 v24-test.conf 相比，仅 cm.bilibili.com 和 data-sdk-uuid-log.d.meituan.net 使用 REJECT-DROP，会绕过这两个主机的广告组开关。仅用于广告组保持 REJECT 时的对照。可能增加超时或重传，不能依据拒绝数量直接认定省电。常规测试继续使用 v24-test.conf。
- 新增用例保护 Gemini、Meta、TikTok、国内业务、邮件及广告。版本切换先检查 aweme.snssdk.com 的精确规则和 Mail.list 引用，再重新连接看新日志。若有问题恢复上次固定配置，合并前清理临时分发文件。

## v2.3 手机分流验收

导入新的固定链接并选中该配置，保留旧配置供回退。检查配置正文能找到 webchannel-robinfrontend-pa.googleapis.com，确认自有规则均为新快照地址，重新连接后检查新请求。旧日志中的匹配文字不能单独证明缓存状态。

- Gemini App 新对话与流式回复应走 AI。单独匹配 robinfrontend 和 webchannel-robinfrontend，避免把 signaler、Google 登录、通用存储及统计接口整体切换。检查 GitHub Copilot 建议及 GitHub 普通下载。检查 Muse 和 Meta AI，WhatsApp 共享传输仍跟社交。
- 小红书首页、图集、视频、短链接分别验证。img.dittocdn.com 和 static.dittocdn.com 在广告后按主机走国内。需要验证广告图片时分别用 --trial ads-i3.xhscdn.com 或 --trial ads-i4.xhscdn.com 生成单项对照。未确认误杀风险前不在默认配置启用。统计与崩溃报告同样不一刀切。
- 核对中国区 iCloud 邮件、地图、商店图片走苹果服务，Gmail 协议走邮件。保留苹果推送独立手选。国内 Kimi、千问等只补入口，境外版、共用 CDN 及纯 IP 流量仍需独立判断。
- 每次升级跑 tests/route_cases.json 并测试删除关键规则后能否检出异常。域名回归不等同于整款 App 验收。禁止提交日志原件、设备标识、会话时间和私人节点。

## 苹果推送与共享域

苹果推送默认 DIRECT。单个 push.apple.com 后缀覆盖 gateway、api、sandbox 等子域，也覆盖有域名可见的 443 回退。另有两个精确的 akadns.net 别名，必须在微软通用规则之前。其他主机使用 5223 时仍按实际业务匹配。仅见 IP 时走已有 IP 规则，例如 Apple.list 中的 17.0.0.0/8 默认直连；手动更改推送组不会改变这类连接。不要把整个共享 CDN 域或苹果地址段改为推送专用。

导入后核对策略组实际选择，客户端若记住旧值则手动选 DIRECT。锁屏分别在 Wi-Fi、蜂窝及切换网络后检查消息及时性。若仅特定网络异常，临时将苹果推送改为节点选择并重新建立连接做对照。参考 [Apple 的 APNs 说明](https://support.apple.com/zh-cn/102266)。

## 发布门槛

保留旧版、版本号、策略选择和原依赖。先对比仅增加秋风的副本，再依次测试 AI、视频、Google、国内例外和节点筛选。Mobile/Wi-Fi 各三轮，至少 48 小时。iPhone 14 Pro Max 对照原 Lite 和 Lite 加秋风，保持亮度、信号、节点一致，Tailscale 均关闭。A/B/B/A 四天，记录锁屏六小时掉电、启动五次、访问十次首响中位数、十次可见广告、长连接异常。连续两轮延迟增加超过 15% 应复测。推送、登录、支付、误用高倍率或关键资源加载出错即暂停。

## 更新

- 手机端“设置 → 自动更新 → 配置”建议每天一次，iOS 允许后台刷新。节点订阅分开。远程更新可能覆盖本地编辑。请更新正式配置，单独刷新规则集只会重读同一版本。
- Weekly source audit 仅限可信 main，周一北京时间 09:17。首次或每月首次成功检查提示原配置复核。对照最近成功报告和 maintenance/sources.json 基线。每次发布前人工核实并刷新基线与 original_review_base，后者记录已审核位置，不代表全部采纳。上游差异只选择性移植。手动运行默认只读。超过十天缺检查需补跑，公开仓库长期无活动检查定时任务是否停用。
- 方案 v2.2 固定 blackmatrix7 的 42 份规则与秋风 Only.Ads。先核对锁定版 SHA-256 和有效行数，再从各自最新提交比较实际规则。仅注释变化不升级。按表计算增删总量和行数差，任一超过旧行数 20% 即停止。两个源作为一个候选复验。原配置只给出差异链接，保留人工移植。
- scripts/render.py 同时整理根目录自有单策略列表，删除完全相同行及同表中已被后缀覆盖的域名。--check 只验证。跨表可能有不同优先级，第三方只在线引用，重叠仅报告。CI 若发现自有表未整理会拒绝通过。
- signals.json 列出当前样本及命中顺序。changes.json 记录候选增减的信号和各表变动数。overlap 表示跨策略，same-policy 表示同组多次命中，check-CN 表示 .cn 或国内列表样本可能被代理。AI-hint 按域名关键词提示，ads 标出广告组与其他组重叠。只覆盖已收录域名、关键词命中和显式 CIDR 两两重叠。未查询实时 DNS，无法识别全部新服务。信号不等于错误。推送遮蔽、明确回归、格式和摘要异常均会阻止提案。
- 独立写任务复算两份提交及全部摘要的候选标识（candidate.json 的 pin，用于工作流比对，lite 和 awa 才是上游提交），只允许改模板、手机文件和 sources.json。只新建 update/rules-* 和草稿 PR，不覆盖已有候选，不自动合并、打标签。保护 main，仅给可信任务创建 PR 权限。权限不足时查报告及候选分支。机器人 PR 合并前补齐文档、版本、CI 与手机验收。验证工件保留 30 天，周检工件 35 天。审核使用 source-audit 的 changes.json 和当前版本 restore.conf，候选手机预览从候选提交重新生成。
- 工作流改动先检查来源、权限和固定 Actions SHA。运行失败检查日志，先查不可达、HTML、格式、数量异常及关键域名回归。超过 20% 的异常差异人工复核。第三方输入只作数据。禁止公开私人节点、令牌、内网信息与原始日志。

## 版本和回退

update/* 分支测试。核对已有标签，建议首次通过后用 v2.0.0，补丁升级末位，新增兼容功能升级次位，破坏性修改升级主位。发布前把主文件版本和记录改成正式号，复查更新地址、已启用的个人列表指向 main，无临时 URL。只有用户确认后才合并。main 合并即可能生效，标签不能拦截发布。

在实际合并提交建立不可移动标签。归档该 SHA 生成的 manifest.json、restore.conf、验收结果和上一个恢复点。工件有保留期限，发布时另外保存，第三方原文只作私人备份。恢复配置依赖固定远程版本，提前加载确认，不能保证无网首次导入。出现问题先切换已验证旧配置并还原策略。远程文件不可用时仅回退主文件可能无效，应切换已验证的固定依赖副本。经授权单独提交回退 PR 和新的补丁号，禁止强推或改旧标签。
