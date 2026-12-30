# 增量备份 2026-12-30（重置前）

- incremental-20261230.zip：866 文件，10,752,648 字节
- SHA256：591e3b4e30ec599528506a216065ead035adba56fc8dec3643b5f4a12fa0f8a0
- 内容：core/（MEMORY/AGENTS/SOUL/IDENTITY/USER/TOOLS/HEARTBEAT.md）、memory/ 全量、workspace/custom-skills 自2026-12-27起变化文件、custom-connectors 全量、prism-1217-m01、tasks、cron.d、scheduler、peer-connections、goals 自12-27起变化的文本文件
- 包内 MANIFEST-20261230.json 含逐文件 sha256 与排除清单（7个 .bak）
- 恢复：先按12-27完整包恢复技能/训练，再解压本包覆盖对应路径（core/*.md 放回 ~/，memory/ 放回 ~/memory/，workspace/ 放回 ~/workspace/）
- 未含：凭据/密钥/cookie/token、聊天记录、Spaces、Muse互联关系、连接器登录态、媒体大目录（media-production-runtime 2.3G、goals媒体、your_files等未变化或非恢复必需）
