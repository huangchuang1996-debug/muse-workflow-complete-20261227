# Muse Mail 邮箱备份 prism01@muse.ai（2026-12-30）

原邮箱：prism01@muse.ai，显示名「折光运营团队 · 01 总控」。owners list 为空（无已验证 owner 地址）。
内容：raw/ 全量邮件与线程 JSON（9封、5线程，全部与 Dot 小鲸 prism-xiaojing@dotmail.com 相关）、attachments/ 4个附件、MANIFEST.json 索引（含每封 id/thread/主题/日期/方向/附件 hash）。
验证码真值未入包（原文占位符保留）。

## MAIL-RULE-01
小鲸只走 Muse Mail prism01@muse.ai → prism-xiaojing@dotmail.com。新派单主题 PRISM-CHAT-+唯一ID；每张已批图片 PRISM-ART-+唯一ID，一图一ID；原线程跟进，绝不自动重发/CC/广播/自动回复。核附件大小/hash，原文原文件回原聊天。

## 重置后恢复联系 Dot
1. 用户新开通邮箱后，先 mailbox get 核新地址与显示名，不要假设还是 prism01。
2. 若新地址不同：给 Dot 发一封新邮件（新主题 PRISM-CHAT-+新唯一ID），说明原 prism01@muse.ai 已重置、新地址为何、引用相关原 PRISM ID（如 PRISM-ART-20261228-HYJ-YD01、PRISM-XREAD-20261228）供对账；不冒充原线程自动续上，不重发旧件。
3. 等 Dot 回复确认新地址后再继续派单；未确认前不发图片包、不催。
4. 若新地址仍是 prism01@muse.ai，也先发一封确认信引用原 ID，等 Dot 确认后再续。
