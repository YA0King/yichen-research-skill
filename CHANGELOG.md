# Yichen Research 0.17.0

## What changed

- **Paid planning speaks the product names.** `plan --goal search_posts` (and `account_posts`, `post`) now plans the matching product instead of reporting it unsupported. Unknown goals fail locally before anything is shared. When the service declines a product, such as LinkedIn account search, you see its reason and the platforms that do support it.
- **Page billing is visible.** A request shorter than a page still costs a whole page. Plans and quotes now say so. Where the service delivers the whole paid page, results report `delivers_up_to`; otherwise they show `same_price_up_to`, the size you can request at no extra cost.
- **Proxy environments work.** The free tier honors `HTTPS_PROXY`, `HTTP_PROXY` and `NO_PROXY` with `http://` proxy URLs. Host allowlists and per-hop checks still run first; with a proxy, the proxy resolves names (see [SECURITY.md](SECURITY.md)). Set `YICHEN_RESEARCH_PROXY=off` to connect directly. Network failures now name the host and the proxy state instead of looking like an index outage.
- `analyze-comments` reads the CLI's own `comments` JSON from the free and paid tiers.
- yt-dlp is found in the active Python or virtual environment, or through `YICHEN_RESEARCH_YTDLP`. A missing yt-dlp and a YouTube bot check are reported separately.
- `doctor` lists the capabilities it probed and skipped, and why a cell is red. `--probe search` checks keyword search on all 16 platforms.
- LinkedIn's default results are labeled as job postings. Account and post links used with the wrong command are rejected before any request. Over-limit trending requests retry at 20 and report `limit_capped`. Login-wall errors say what is missing and where to get it.
- Comments sorted `popular` follow each platform's own order, not like counts. Includes the Bilibili comment ID and paid image gallery fixes merged after 0.16.0.

## 中文说明

付费规划直接认九类能力名，`--goal search_posts` 不再被当成不支持；写错的目标在本地报错、不发请求；服务端拒绝时给出原因和可用平台。不足一页也按整页收费，询价会写明；服务端交付整页时显示 `delivers_up_to`。免费层遵守代理环境变量（只接受 `http://` 代理地址，安全取舍见 SECURITY.md），`YICHEN_RESEARCH_PROXY=off` 让 CLI 自身请求直连。`analyze-comments` 能直接分析自家 `comments` 输出。yt-dlp 识别虚拟环境。doctor 写明抽测范围。LinkedIn 默认结果标为职位，链接类型用错会提前提示，热榜超量自动按 20 条重取，登录墙报错写明缺什么。AnySearch 等外部来源仍须手动开启。官网价格保持不变。

## Installation

```sh
npx skills add mcncarl/yichen-research-skill
```

After installation, ask your agent to run the bundled `scripts/run.py --version` and verify 0.17.0. See the [English](README.md) and [Chinese](README.zh-CN.md) guides.
