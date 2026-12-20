# 分支 fix/yr-free-review-1221（免费层复盘，基于 5a9e107，未提交）

- 来源：云天明 0.16.0 三天评测。任务说明与回执在 `/Users/yichen-mini/socialbatchapi/work/yuntianming-review-1221/free-tier-brief.md`、`free/`、`free/p1/`。
- 代理：免费层与 local_ext 改为遵守 HTTPS_PROXY/HTTP_PROXY/NO_PROXY（不读系统代理），`YICHEN_RESEARCH_PROXY=off` 恢复直连。白名单与逐跳策略照旧先行，代理下本地 DNS 能解析时仍拦内网地址。连接失败写入 `network` 字段与 `network_unreachable` 警告。
- analyze-comments 直接读 `comments` 的 JSON（免费/付费同结构），免费 Reddit 仍限非商用。
- yt-dlp：识别当前 Python 目录、VIRTUAL_ENV、`python -m yt_dlp` 和 `YICHEN_RESEARCH_YTDLP`。缺工具报 `yt_dlp_missing`，YouTube 人机验证报 `public_login_required`，详情加 `platform_bot_check`。
- doctor：写明抽测范围（实测 x/93 格）、每行未测能力与红灯原因，视频号未授权索引时标“未抽测”，公众号改抽热榜。新增 `--probe search`，并显示代理与 yt-dlp 来源（不输出本机路径）。
- LinkedIn：默认搜索结果标 `linkedin_jobs_default` 与 `result_kind=job_posting`。
- 索引关闭时保留平台原码（如微博 `public_login_required`），文案写明 `--allow-source anysearch`。拦截原因区分 opt_in、redirect、strict、no_index。
- 热榜：用户请求 limit>30 失败时按 20 重取一次（限流不重试），条数不足标 `limit_capped`。B站评论 HTTP 412 改报 `public_read_limited` 并附建议。详情 412 仍降级到 UAPI，即 777fc27 的设计。
- 链接类型：账号链接查作品/评论、B站作品链接查账号，在发请求前返回 `wrong_link_type`。router `_NO_AUTO_CHARGE` 与 gap_review `_RESTRICTED` 已加该码。
- 小红书 xsec_token、微博登录、视频号分享链接的报错改为写明缺什么、去哪拿。
- 验证：`test_offline.py` 918 项通过（基线 881），网络尝试 0 次；`package_skill.py --check` 一致。新增用例见 tests/test_{proxy_environment,comment_envelope_input,ytdlp_detection,free_review_1221}.py。
- 未改：版本号、CHANGELOG、付费层文件。README 与 SKILL.md 只补了免费层段落，主会话合并时注意同文件冲突。

# Yichen Research 0.16.0

- 文字稿提示 `needs_transcript_budget` 时沿用原清单补填单条预算，重新询价后再确认整单。TinyFish 单次搜索必须另行接受潜在扣费。
- 发布前用 `python3 -IB scripts/check_public_contract.py` 联网核价，只做匿名询价。复审状态见 [安全说明](SECURITY.md)。
- TinySearch 统一支持 16 平台 posts，先筛关键词。TinyFetch 校验同一作品的域名及路径，过滤状态、重复文案和无关页面。回归样本在 tests/golden/tinyfish.json。
- 抖音资料不再提供免费直查。保留匿名 AnySearch。自备密钥的 TinySearch 只查社媒作品，TinyFetch 另须授权，只读本次候选。禁止在商业模式、平台直连或关闭索引时使用。
- 仅发布社媒 Skill 和内置 CLI。免费层不启动浏览器，不提供本地视频帧识别或语音转写。抖音文字稿走已授权的官方来源或经用户确认的付费补查。
- [中文使用说明](README.zh-CN.md)和[英文说明](README.md)提供安装方法、查询示例和费用边界。
- 免费层辅助服务、发送字段与授权方式可运行 `sources` 检查。`--tier free --platform-only` 限定平台直连，客户交付加 `--commercial` 并单独核实使用权。
- 证据导出和补查合并保留用途限制。新增来源时核对目标主机、重定向和贡献归因，运行 `python3 -IB scripts/test_offline.py`。
- 本版统一 16 个平台与 9 类需求。[社媒层架构约定](docs/architecture.md)定义产品、来源、预算、恢复与逐项交付的边界。
- 搜账号、合集、热榜分别用 `search --search-type accounts`、`collection`、`hot`。旧计划接口未确认交付类型时停止。
- 免费结果先交付，缺失项经授权后依次使用 `--review-gaps`、`--quote-gaps`、`--fill-gaps`。视频转写以显式单条预算和整单上限为准。
- 通过 `matrix` 查看候选路径。平台开放状态与实测交付需分开核对，参考[验证说明](docs/verification.md)。
- 付费查询先核价、确认范围并设置预算。响应中断后沿用原密钥与状态目录查原单，参阅[订单恢复](skills/yichen-research/references/agent-data-spec.md#order-recovery)。
- 修改源码后先运行 `python3 -IB scripts/package_skill.py --sync-skill`，然后运行 `python3 -IB scripts/package_skill.py --check` 和 `python3 -IB scripts/test_offline.py`。
- 本版支持 Python 3.9 及以上。通过 `python3 -IB skills/yichen-research/scripts/run.py --version` 复核内置命令行版本。
