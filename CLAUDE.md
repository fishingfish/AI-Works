# AI-Works 维护约定

个人 Shadowrocket 配置源自 LingJingMaster/Shadowrocket-Rules。以 MAINTENANCE.md 的维护流程为准。

- 收到同步请求先审查上游差异和周检报告。在 update/* 分支选择性移植，不整库合并。原仓库文件为 Shadowrocket.conf，本仓库保持 Shadowrocket_fish.conf 与正式 main 更新地址。汇报采纳和拒绝项，未经确认不合并、不发布、不改 main。
- 保持 21 个常用组，Custom 非空时启用第 22 组。GitHub、GitLab 和 Google.list 直接跟随节点选择（默认新加坡）。AI 默认美国，家宽含住宅、星链，游戏单列。美国普通节点只收明确 1 倍。保留原首选名、国内 DoH 和高倍率隔离。
- AI 和 YouTube 专用接口先于通用 Google 规则。翻译走流媒体，Telegram 归社交。不要恢复独立谷歌、油管、电报、台湾、券商、汇丰或香港银行组和已删除的列表。
- 保留自有 Custom.list、Netflix.list、Facebook.list、qrcode.png 及原有署名。AdvertisingLite 双表和固定 SHA 的秋风纯广告共用广告组。Custom 在广告之后。禁用 MITM 和 URL 重写。国内测试主机只有在业务验证后才能转为正式例外。
- 修改配置后运行 python3 scripts/check.py，必须输出 OK。按维护文档运行路由和回退验收。每次改动同步 README 末尾修改记录、CHANGELOG 和相关测试，区分机器检查与实机检查。
- LICENSE 必须保留原作者 Ling_Jing 版权及 MIT 条款。保留 LingJingMaster、blackmatrix7、iab0x00、秋风署名。仅在线引用第三方列表，不重新发布整库，不提交订阅、令牌、私网日志或服务商模块。

- 只改 maintenance/Shadowrocket_fish.conf.in，再运行 python3 scripts/render.py。iOS 文件不要包含说明、未启用候选、测试数据或无效占位。
- APNs 默认 DIRECT，保留手选。ApplePush.list 位于微软共享域和 Apple 之前，不把所有 TCP 5223 或 443 流量当作推送。
