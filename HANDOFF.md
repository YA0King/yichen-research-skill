# Yichen Research 0.17.0

- 本版按云天明 0.16.0 三天评测（2026-12-18 至 12-20）修付费和免费两层。复盘与询价回执留在维护者本机，不随仓库发布。
- 付费：`plan --goal` 接受九类能力名（`search_posts`→`search`、`account_posts`→`posts`、`post`→`content`），未知名在本地报错、不发请求。服务端拒绝时保留原因和替代平台。`plan` 给 `page_billing`，`quote` 给 `same_price_up_to`，服务端返回 `delivers_up_to` 时说明按整页交付。
- 代理：免费层与 local_ext 遵守 `HTTPS_PROXY`/`HTTP_PROXY`/`NO_PROXY`（只接受 `http://` 代理地址，按标准库规则读变量，局域网地址直连），`YICHEN_RESEARCH_PROXY=off` 强制直连。经代理时由代理解析域名，取舍写在 SECURITY.md。白名单与逐跳检查先行，连接失败写 `network` 与 `network_unreachable`。
- `analyze-comments` 直接读 `comments` JSON（免费、付费同结构），也读 CSV 和 plan-status。yt-dlp 识别解释器目录、虚拟环境、`-m yt_dlp` 与 `YICHEN_RESEARCH_YTDLP`，缺工具与 YouTube 人机验证分开报。
- doctor 写明抽测格、未测格和红灯原因，`--probe search` 抽测关键词搜索。LinkedIn 默认结果标为职位。账号与作品链接混用在发请求前返回 `wrong_link_type`。热榜超量失败按 20 条重取并标 `limit_capped`。
- AnySearch、Nitter、TinyFish 等外部来源仍须显式 `--allow-source` 或同意扣费，默认不启用（逸尘 2026-12-21 定）。
- 修改源码后先运行 `python3 -IB scripts/package_skill.py --sync-skill`，再运行 `--check` 和 `python3 -IB scripts/test_offline.py`。本版支持 Python 3.9 及以上，用 `python3 -IB skills/yichen-research/scripts/run.py --version` 复核。
- 发布前用 `python3 -IB scripts/check_public_contract.py` 联网核价，只做匿名询价。复审状态见 [安全说明](SECURITY.md)。
- 付费查询先核价、确认范围并设置预算。响应中断后沿用原密钥与状态目录查原单，见[订单恢复](skills/yichen-research/references/agent-data-spec.md#order-recovery)。
- 免费结果先交付，缺失项经授权后依次使用 `--review-gaps`、`--quote-gaps`、`--fill-gaps`。视频转写以显式单条预算和整单上限为准。
- 免费层辅助服务、发送字段与授权方式用 `sources` 检查。`--tier free --platform-only` 限平台直连，客户交付加 `--commercial` 并单独核实使用权。
- TinySearch 和 TinyFetch 仅在用户同意潜在扣费并自备密钥时使用，禁止在商业模式、平台直连或关闭索引时使用。
- 社媒层架构约定见 [docs/architecture.md](docs/architecture.md)。平台开放状态与实测交付分开核对，见[验证说明](docs/verification.md)。
