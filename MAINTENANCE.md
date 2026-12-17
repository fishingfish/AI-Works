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

Actions 的 Validate and prepare preview 也会生成 verified-config 工件。在测试分支的运行中取 preview.conf，导入为单独本地配置。不要直接导入分支主文件，它保留正式 update-url。preview 和 restore 使用固定版本、无更新入口。保留旧配置，首页全局路由选择“配置”，检查 50 份资源（Custom 有效时 51 份）加载、广告组 REJECT、节点选择新加坡、AI 美国及实际首选名。测试后切回正式版。
同一工件的 A-baseline.conf 为去除冗余项后的 7debebc 基线，B-only-ads.conf 仅在 A 上增加秋风，供本次 A/B 验收；preview.conf 为完整候选，restore.conf 是该提交的固定引用快照。A/B 固定本次评审时的 blackmatrix7 版本，不代表未来发布前的最新旧版。不要同时启用多份配置。

- 离线用 --cache 指向 43 份已验证的外部文件目录，按文件名存放，同时传 --lite-sha 指明对应 blackmatrix7 完整提交。自有 8 份从工作树读取。真实节点只在本机使用 python3 scripts/check.py --nodes /私有目录/节点名.txt 复核，不上传。无可用默认节点或多地区误判时暂停发布。
- --trial 参数每次仅在 preview 启用列出的一个注释主机，可以重复。先单测 dm.wo.com.cn，再按实际业务分别测试 login.partner.microsoftonline.cn、outlook.office365.cn、portal.azure.cn、login.chinacloudapi.cn。未验证时不修改正式规则。不要把 .cn、GEOIP,CN 或整个国内网段提前。
- 黑白名单先复现两轮。只在维护模板的放行区写精确主机和原策略组。182.254.116.116/32 为秋风拒绝与国内 /24 的已知重叠，不直接放行整段。观察 gvideo.qpic.cn、淘宝小程序、京东图片、微信、推送和支付页。原微信 DNS 例外保留，119.29.29.98/31 仍拒绝。禁用同源模块。
- 静态匹配覆盖域名和已知目的 IP。未模拟 UA、端口、URL 正则、GeoIP/ASN、解析器与内置隧道。Google 登录和 AI 跨地区异常先临时同节点复测。检查 Code Assist 状态和 Gemini、Muse、Antigravity 登录、文件、长对话。单独切流媒体组，对照页面、播放接口与视频分片。国内下载和字节共享主机按日志逐项处理。

## 苹果推送与共享域

苹果推送默认 DIRECT。单个 push.apple.com 后缀覆盖 gateway、api、sandbox 等子域，也覆盖有域名可见的 443 回退。另有两个精确的 akadns.net 别名，必须在微软通用规则之前。其他主机使用 5223 时仍按实际业务匹配。仅见 IP 时走已有 IP 规则，例如 Apple.list 中的 17.0.0.0/8 默认直连；手动更改推送组不会改变这类连接。不要把整个共享 CDN 域或苹果地址段改为推送专用。

导入后核对策略组实际选择，客户端若记住旧值则手动选 DIRECT。锁屏分别在 Wi-Fi、蜂窝及切换网络后检查消息及时性。若仅特定网络异常，临时将苹果推送改为节点选择并重新建立连接做对照。参考 [Apple 的 APNs 说明](https://support.apple.com/zh-cn/102266)。

## 发布门槛

保留旧版、版本号、策略选择和原依赖。先对比仅增加秋风的副本，再依次测试 AI、视频、Google、国内例外和节点筛选。Mobile/Wi-Fi 各三轮，至少 48 小时。iPhone 14 Pro Max 对照原 Lite 和 Lite 加秋风，保持亮度、信号、节点一致，Tailscale 均关闭。A/B/B/A 四天，记录锁屏六小时掉电、启动五次、访问十次首响中位数、十次可见广告、长连接异常。连续两轮延迟增加超过 15% 应复测。推送、登录、支付、误用高倍率或关键资源加载出错即暂停。

## 更新

- 手机端“设置 → 自动更新 → 配置”建议每天一次，iOS 允许后台刷新。节点订阅分开。远程更新可能覆盖本地编辑。42 份 blackmatrix7 动态引用可能先于周检更新。
- Weekly source audit 仅限可信 main，周一北京时间 09:17。首次或每月首次成功检查提示原配置复核。对照最近成功报告和 maintenance/sources.json 基线。每次发布前人工核实并刷新基线与 original_review_base，后者记录已审核位置，不代表全部采纳。上游差异只选择性移植。手动运行默认只读。超过十天缺检查需补跑，公开仓库长期无活动检查定时任务是否停用。
- 秋风 Only.Ads 固定完整 SHA。只有内容变动且模拟通过才进入候选。周检的独立写任务只推新 update/awavenue-* 并开草稿 PR。已有同类 PR 或分支不覆盖。不自动合并或打标签。保护 main，仅给可信任务创建 PR 权限。写入不可用时看只读报告；若推送成功但 PR 创建失败，人工复核已有分支。检查是否需要批准后续 CI。机器人 PR 合并前补齐文档与手机验收。
- 工作流改动先检查来源、权限和固定 Actions SHA。运行失败检查日志，先查不可达、HTML、格式、数量异常及关键域名回归。超过 20% 的异常差异人工复核。第三方输入只作数据。禁止公开私人节点、令牌、内网信息与原始日志。

## 版本和回退

update/* 分支测试。核对已有标签，建议首次通过后用 v2.0.0，补丁升级末位，新增兼容功能升级次位，破坏性修改升级主位。发布前把主文件版本和记录改成正式号，复查更新地址、已启用的个人列表指向 main，无临时 URL。只有用户确认后才合并。main 合并即可能生效，标签不能拦截发布。

在实际合并提交建立不可移动标签。归档该 SHA 生成的 manifest.json、restore.conf、验收结果和上一个恢复点。工件有保留期限，发布时另外保存，第三方原文只作私人备份。恢复配置依赖固定远程版本，提前加载确认，不能保证无网首次导入。出现问题先切换已验证旧配置并还原策略。动态上游故障时仅回退主文件可能无效，应切换已验证的固定依赖副本。经授权单独提交回退 PR 和新的补丁号，禁止强推或改旧标签。
