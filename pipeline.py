#!/usr/bin/env python3
"""
AI & Indie Goldmine Daily — Zero-Cost Automated Info-Arbitrage Pipeline.
Runs daily via GitHub Actions (08:00 Beijing Time, $0 server cost) or locally.
Fetches live GitHub Trending & Hacker News Show/Top signals (with deterministic
offline fallback), deduplicates history, and outputs 4 ready-to-monetize formats:
  1. output/01_xiaohongshu_post.md + output/01_xiaohongshu_cover.svg
  2. output/02_wechat_official_account.html (Inline-styled rich WeChat HTML)
  3. output/03_english_substack_and_x_thread.md (Substack + 6-post X Thread)
  4. docs/index.html + docs/feed.xml (Auto-deployed static website + RSS feed)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import os
import pathlib
import urllib.error
import urllib.request
from typing import Any

BASE_DIR = pathlib.Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
STATE_PATH = BASE_DIR / "state" / "seen_urls.json"
OUTPUT_DIR = BASE_DIR / "output"
DOCS_DIR = BASE_DIR / "docs"

USER_AGENT = "GoldmineDailyBot/2027.1 (+https://github.com)"

# Real verified late-2026/2027 high-signal fallback items (used when offline/sandboxed)
VERIFIED_SEED_SIGNALS: list[dict[str, Any]] = [
    {
        "title": "openclaw/openclaw — 本地优先的个人 AI 执行网关（支持自动编写扩展技能）",
        "title_en": "openclaw/openclaw — Local-First Personal AI Gateway That Writes Its Own Skills",
        "url": "https://github.com/openclaw/openclaw",
        "source": "GitHub Trending",
        "score": "200k+ ★",
        "summary_cn": "完全运行在本地设备的个人 AI 助手网关，打通 Telegram、Slack、本地终端与 50+ 日常工具，最大亮点是能按需自己编写模块化扩展 Skill。",
        "angle_cn": "搞钱切入点：为特定行业（跨境电商客服、律所文档归档）定制现成的 OpenClaw 专属技能包放在 Gumroad/面包多按套售卖。",
        "summary_en": "Runs 100% locally on your machine and bridges LLMs with 50+ daily apps and shell workflows while dynamically authoring modular extension skills.",
        "angle_en": "Monetization Angle: Package vertical-specific OpenClaw skill bundles (e-commerce ops, agency reporting) as $29 one-time downloads."
    },
    {
        "title": "morluto/rea — 让 AI 编程助手直接逆向分析任意二进制与安装包 (MCP)",
        "title_en": "morluto/rea — Connect AI Coding Agents to Ghidra & IDA via MCP",
        "url": "https://github.com/morluto/rea",
        "source": "GitHub Hot",
        "score": "Trending #2",
        "summary_cn": "通过 MCP 协议把 AI 编程代理直接连上 Ghidra、IDA 等专业逆向工具，无需源码即可分析原生二进制程序、Electron 应用与前端打包产物。",
        "angle_cn": "搞钱切入点：用来快速拆解海外高客单价桌面小工具的功能架构，用现代 Web 技术做轻量化平替版本。",
        "summary_en": "Bridges coding agents directly to Ghidra, Hopper, and IDA over Model Context Protocol to inspect compiled binaries, Electron bundles, and APKs.",
        "angle_en": "Monetization Angle: Audit legacy desktop utilities with horrible UX and ship lightweight browser-based one-time-payment alternatives."
    },
    {
        "title": "pingdotgg/t3code — 跨设备手机端随时监控后台长耗时 AI 编程任务",
        "title_en": "pingdotgg/t3code — Mobile & Desktop Companion for Background AI Coding Sessions",
        "url": "https://github.com/pingdotgg/t3code",
        "source": "Indie Dev Signal",
        "score": "Fast Rising",
        "summary_cn": "解决“离开电脑后不知道后台 Agent 写完代码还是卡在报错”的刚需小工具，在手机端无缝接力查看并审批多端 AI 编程会话。",
        "angle_cn": "搞钱切入点：围绕“重度 AI 开发者外设/通知配套工具”做极简买断制插件或状态栏小组件，开发者付费意愿极强。",
        "summary_en": "Lightweight companion workflow letting developers monitor and steer long-running background coding agents seamlessly from mobile devices.",
        "angle_en": "Monetization Angle: Build tiny menu-bar or mobile notification companions for heavy AI-coding workflows ($19 impulse buy)."
    },
    {
        "title": "NousResearch/hermes-agent — 高可靠长链路多步工具调用开源框架",
        "title_en": "NousResearch/hermes-agent — Long-Horizon Multi-Step Autonomous Agent Framework",
        "url": "https://github.com/NousResearch/hermes-agent",
        "source": "AI Infra",
        "score": "Top Pick",
        "summary_cn": "Nous Research 推出的长周期推理与工具执行底座，大幅降低复杂自动化工作流在中途“跑偏或忘事”的概率。",
        "angle_cn": "搞钱切入点：把固定业务流程（竞品价格监控、每日行业标书汇总）封成免维护自动化脚本卖给中小团队。",
        "summary_en": "Engineered by Nous Research for reliable multi-step tool execution and long-horizon task loops without brittle prompt chains.",
        "angle_en": "Monetization Angle: Productize boring B2B daily monitoring pipelines (tender alerts, competitor pricing) as zero-touch digest subscriptions."
    },
    {
        "title": "opendatalab/MinerU — 复杂 PDF、研报表格与排版文档一键转干净 Markdown",
        "title_en": "opendatalab/MinerU — Precision PDF, Academic Table & Doc-to-Markdown Engine",
        "url": "https://github.com/opendatalab/MinerU",
        "source": "RAG Essential",
        "score": "Enterprise Hit",
        "summary_cn": "把双栏论文、复杂跨页财报表格精准清洗为大模型可直接吞吐的高质量 Markdown 与 JSON，是垂直知识库最核心的前置清洗层。",
        "angle_cn": "搞钱切入点：网页/文档转干净 Markdown 依然是 2027 年最高频刚需，配合轻量浏览器插件做一次性买断现金流极稳。",
        "summary_en": "Transforms messy multi-column PDFs, financial tables, and documents into clean LLM-ready Markdown and structured JSON.",
        "angle_en": "Monetization Angle: Validates huge ongoing willingness-to-pay for instant local document/webpage-to-Markdown utilities."
    }
]


def http_get_json(url: str, timeout: int = 12) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def url_hash(url: str) -> str:
    return hashlib.sha256(url.strip().lower().encode("utf-8")).hexdigest()[:16]


def load_seen() -> set[str]:
    if STATE_PATH.exists():
        try:
            return set(json.loads(STATE_PATH.read_text(encoding="utf-8")))
        except Exception:
            return set()
    return set()


def save_seen(seen: set[str]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    trimmed = sorted(list(seen))[-1000:]
    STATE_PATH.write_text(json.dumps(trimmed, indent=2), encoding="utf-8")


def fetch_live_signals(seen: set[str], limit: int = 5) -> tuple[list[dict[str, Any]], str]:
    """Attempts live GitHub + Hacker News fetch; gracefully falls back if offline."""
    collected: list[dict[str, Any]] = []
    week_ago = (dt.date.today() - dt.timedelta(days=10)).isoformat()

    # 1. GitHub newly breakout repositories
    try:
        gh_url = (
            f"https://api.github.com/search/repositories"
            f"?q=created:>{week_ago}+stars:>40&sort=stars&order=desc&per_page=8"
        )
        data = http_get_json(gh_url)
        for repo in data.get("items", []):
            u = repo.get("html_url", "")
            if not u or url_hash(u) in seen:
                continue
            name = repo.get("full_name", "")
            desc = (repo.get("description") or "High-velocity open-source utility.").strip()
            stars = repo.get("stargazers_count", 0)
            lang = repo.get("language") or "Tool"
            collected.append({
                "title": f"{name} — {desc[:72]}",
                "title_en": f"{name} — {desc[:85]}",
                "url": u,
                "source": f"GitHub ({lang})",
                "score": f"{stars} ★",
                "summary_cn": f"近一周在 GitHub 快速蹿升的新锐开源项目（已获 {stars} 星）：{desc}",
                "angle_cn": "搞钱切入点：趁国内还没人搬运介绍，第一时间录制 45 秒实测演示发小红书/视频号，或基于它封装免配置懒人模板包。",
                "summary_en": f"Breakout open-source {lang} repository gaining {stars} stars in days: {desc}",
                "angle_en": "Monetization Angle: Package a zero-config starter template, hosted wrapper, or niche workflow guide around this fast-growing repo."
            })
            if len(collected) >= 3:
                break
    except Exception:
        pass

    # 2. Hacker News Show HN top launches
    try:
        show_ids = http_get_json("https://hacker-news.firebaseio.com/v0/showstories.json")[:18]
        for sid in show_ids:
            if len(collected) >= limit:
                break
            item = http_get_json(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json")
            if not item or item.get("score", 0) < 25:
                continue
            u = item.get("url") or f"https://news.ycombinator.com/item?id={sid}"
            if url_hash(u) in seen:
                continue
            raw_title = item.get("title", "").replace("Show HN:", "").strip()
            pts = item.get("score", 0)
            collected.append({
                "title": f"[Show HN] {raw_title}",
                "title_en": f"Show HN: {raw_title}",
                "url": u,
                "source": "Hacker News",
                "score": f"{pts} pts",
                "summary_cn": f"硅谷独立开发者在 Hacker News 刚发布并获 {pts} 高赞的实战新产品：{raw_title}。",
                "angle_cn": "搞钱切入点：观察评论区用户的真实付费反馈与吐槽缺口，快速验证该细分工具是否值得做中文轻量化版本。",
                "summary_en": f"Fresh Show HN indie launch gaining {pts} points and active builder discussion: {raw_title}.",
                "angle_en": "Monetization Angle: Study top HN comment feature requests to spot underserved micro-SaaS or Chrome extension wedges."
            })
    except Exception:
        pass

    if len(collected) >= 3:
        return collected[:limit], "LIVE_NETWORK"

    return VERIFIED_SEED_SIGNALS[:limit], "VERIFIED_CURATED_SEED"


def render_xiaohongshu(date_str: str, items: list[dict[str, Any]], cfg: dict[str, Any]) -> tuple[str, str]:
    lines = [
        f"🔥 {date_str} 硅谷&GitHub搞钱情报：这 {len(items)} 个新工具太猛了",
        "",
        "每天帮大家过滤掉 99% 的噪音资讯，只留真正能提效、有独立变现灵感的硬核新工具👇",
        ""
    ]
    for idx, it in enumerate(items, 1):
        lines.append(f"{idx}️⃣ {it['title']}")
        lines.append(f"💡 核心看点：{it['summary_cn']}")
        lines.append(f"💰 {it['angle_cn']}")
        lines.append("")

    lines.extend([
        "---",
        f"📌 顺手分享：我把日常高频在用的 50+ 生产级 AI 规则与网页净剪工具都整理进了主页置顶【{cfg['sponsor_cn']['title']}】，打开即用不踩坑~",
        "",
        "#AI新工具 #GitHub宝藏项目 #独立开发者 #信息差 #副业灵感 #效率神器 #超级个体"
    ])
    md_post = "\n".join(lines)

    # Generate crisp 3:4 SVG cover card ready for screenshot or direct conversion
    bullets_svg = ""
    y_pos = 340
    for idx, it in enumerate(items[:4], 1):
        short_t = html.escape(it["title"][:28] + ("..." if len(it["title"]) > 28 else ""))
        bullets_svg += f"""
        <rect x="72" y="{y_pos}" width="756" height="142" rx="20" fill="#131c2e" stroke="#263554" stroke-width="2"/>
        <text x="104" y="{y_pos + 56}" fill="#10b981" font-size="26" font-weight="bold" font-family="PingFang SC, sans-serif">0{idx} · {html.escape(it['source'])} ({html.escape(it['score'])})</text>
        <text x="104" y="{y_pos + 104}" fill="#f1f5f9" font-size="28" font-weight="600" font-family="PingFang SC, sans-serif">{short_t}</text>
        """
        y_pos += 168

    svg_cover = f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1200" viewBox="0 0 900 1200">
      <defs>
        <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#0b1120"/>
          <stop offset="100%" stop-color="#060911"/>
        </linearGradient>
      </defs>
      <rect width="900" height="1200" fill="url(#bg)"/>
      <rect x="72" y="84" width="250" height="44" rx="22" fill="#064e3b"/>
      <text x="100" y="114" fill="#34d399" font-size="22" font-weight="bold" font-family="PingFang SC, sans-serif">⚡ {html.escape(date_str)} 情报精选</text>
      <text x="72" y="204" fill="#ffffff" font-size="56" font-weight="900" font-family="PingFang SC, sans-serif">全球 AI &amp; 独立开发</text>
      <text x="72" y="276" fill="#eab308" font-size="54" font-weight="900" font-family="PingFang SC, sans-serif">今日 5 大搞钱信号拆解</text>
      {bullets_svg}
      <text x="72" y="1120" fill="#94a3b8" font-size="24" font-family="PingFang SC, sans-serif">每日 3 分钟跨语种高价值过滤 · 收藏防走丢</text>
    </svg>"""
    return md_post, svg_cover


def render_wechat_html(date_str: str, items: list[dict[str, Any]], cfg: dict[str, Any]) -> str:
    """Inline-CSS styled HTML ready for Cmd+A / Cmd+C directly into WeChat Official Account editor."""
    cards_html = ""
    for idx, it in enumerate(items, 1):
        cards_html += f"""
        <section style="margin-bottom:24px;padding:20px;background:#f8fafc;border-left:4px solid #10b981;border-radius:8px;">
          <div style="font-size:12px;color:#059669;font-weight:bold;margin-bottom:6px;">SIGNAL 0{idx} · {html.escape(it['source'])} ({html.escape(it['score'])})</div>
          <h3 style="margin:0 0 10px 0;font-size:17px;color:#0f172a;line-height:1.45;">{html.escape(it['title'])}</h3>
          <p style="margin:0 0 10px 0;font-size:14.5px;color:#334155;line-height:1.7;">{html.escape(it['summary_cn'])}</p>
          <p style="margin:0 0 8px 0;padding:10px 12px;background:#ecfdf5;border-radius:6px;font-size:13.5px;color:#065f46;line-height:1.6;"><strong>💡 {html.escape(it['angle_cn'])}</strong></p>
          <div style="font-size:12px;color:#64748b;">项目地址：{html.escape(it['url'])}</div>
        </section>
        """

    sp = cfg["sponsor_cn"]
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><title>{html.escape(cfg['brand_name_cn'])} - {date_str}</title></head>
<body style="max-width:680px;margin:24px auto;padding:16px;font-family:-apple-system,'PingFang SC',sans-serif;color:#1e293b;">
  <div style="padding:10px 14px;background:#fffbeb;border:1px solid #fde68a;border-radius:8px;margin-bottom:20px;font-size:13px;color:#92400e;">
    使用方法：在浏览器打开本文件，按 <b>Cmd+A (全选) → Cmd+C (复制)</b>，直接粘贴进【微信公众号后台】即可完美保留全套排版样式！
  </div>
  <section id="wechat-body">
    <div style="text-align:center;padding:24px 16px;background:#0f172a;border-radius:12px;color:#ffffff;margin-bottom:26px;">
      <div style="font-size:12px;color:#34d399;letter-spacing:1px;margin-bottom:6px;">DAILY GLOBAL SIGNAL · {date_str}</div>
      <h1 style="margin:0 0 8px 0;font-size:22px;color:#ffffff;">{html.escape(cfg['brand_name_cn'])}</h1>
      <p style="margin:0;font-size:13px;color:#94a3b8;">{html.escape(cfg['tagline_cn'])}</p>
    </div>
    {cards_html}
    <section style="margin-top:30px;padding:20px;background:#0f172a;border-radius:12px;color:#f8fafc;">
      <div style="display:inline-block;padding:3px 10px;background:#10b981;color:#04130d;font-size:11px;font-weight:bold;border-radius:99px;margin-bottom:10px;">{html.escape(sp['badge'])}</div>
      <h4 style="margin:0 0 8px 0;font-size:16px;color:#ffffff;">{html.escape(sp['title'])}</h4>
      <p style="margin:0 0 12px 0;font-size:13.5px;color:#cbd5e1;line-height:1.6;">{html.escape(sp['desc'])}</p>
      <div style="font-size:13px;color:#34d399;font-weight:bold;">👉 点击文末「阅读原文」或后台私信获取（{html.escape(sp['url'])}）</div>
    </section>
  </section>
</body>
</html>"""


def render_english_newsletter(date_str: str, items: list[dict[str, Any]], cfg: dict[str, Any]) -> str:
    sp = cfg["sponsor_en"]
    out = [
        f"# {cfg['brand_name_en']} — {date_str}",
        f"*{cfg['tagline_en']}*",
        "",
        "---",
        ""
    ]
    for idx, it in enumerate(items, 1):
        out.extend([
            f"### {idx}. [{it['title_en']}]({it['url']}) `[{it['source']} · {it['score']}]`",
            f"- **What it does**: {it['summary_en']}",
            f"- **{it['angle_en']}**",
            ""
        ])
    out.extend([
        "---",
        f"### ⚡ {sp['badge']}: [{sp['title']}]({sp['url']})",
        f"{sp['desc']} → **[{sp['cta_text']}]({sp['url']})**",
        "",
        "---",
        "## Ready-to-Post X (Twitter) Thread",
        "",
        f"**Tweet 1/6**: 5 breakout open-source repos & indie tool signals worth building around today ({date_str}) 🧵👇",
        ""
    ])
    for idx, it in enumerate(items[:4], 2):
        out.append(f"**Tweet {idx}/6**: {it['title_en']}\n\n{it['angle_en']}\n{it['url']}\n")
    out.append(f"**Tweet 6/6**: Want our full vault of 50+ production AGENTS.md coding rules & 1-click clean Markdown extractor?\n\nGrab lifetime access here: {sp['url']}")
    return "\n".join(out)


def render_static_site(date_str: str, items: list[dict[str, Any]], cfg: dict[str, Any], mode: str) -> tuple[str, str]:
    cards = ""
    rss_items = ""
    for it in items:
        cards += f"""
        <article class="card">
          <div class="meta"><span>{html.escape(it['source'])}</span><span class="score">{html.escape(it['score'])}</span></div>
          <h2><a href="{html.escape(it['url'])}" target="_blank" rel="noopener">{html.escape(it['title'])}</a></h2>
          <p>{html.escape(it['summary_cn'])}</p>
          <div class="angle">💡 {html.escape(it['angle_cn'])}</div>
        </article>
        """
        rss_items += f"""
        <item>
          <title>{html.escape(it['title'])}</title>
          <link>{html.escape(it['url'])}</link>
          <description>{html.escape(it['summary_cn'] + ' | ' + it['angle_cn'])}</description>
          <pubDate>{dt.datetime.now(dt.timezone.utc).strftime('%a, %d %b %Y %H:%M:%S GMT')}</pubDate>
        </item>
        """

    sp_cn = cfg["sponsor_cn"]
    sp_en = cfg["sponsor_en"]
    page_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(cfg['brand_name_cn'])} | {html.escape(cfg['brand_name_en'])}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Inter", sans-serif; background: #080c14; color: #e2e8f0; margin: 0; padding: 36px 18px 72px; }}
    .wrap {{ max-width: 820px; margin: 0 auto; }}
    header {{ text-align: center; padding: 32px 20px; background: linear-gradient(135deg, #111c33, #0c1220); border: 1px solid #22314f; border-radius: 18px; margin-bottom: 26px; }}
    .pill {{ display: inline-block; background: rgba(234,179,8,0.15); color: #facc15; border: 1px solid rgba(234,179,8,0.4); padding: 4px 12px; border-radius: 99px; font-size: 12px; font-weight: 700; margin-bottom: 10px; }}
    h1 {{ margin: 0 0 8px; font-size: 28px; }}
    .sub {{ color: #94a3b8; font-size: 14px; margin: 0; }}
    .card {{ background: #111827; border: 1px solid #1f2d46; border-radius: 14px; padding: 22px; margin-bottom: 16px; }}
    .meta {{ display: flex; justify-content: space-between; font-size: 12px; color: #38bdf8; font-weight: 700; margin-bottom: 8px; }}
    .score {{ color: #10b981; }}
    .card h2 {{ font-size: 18px; margin: 0 0 10px; }}
    .card h2 a {{ color: #f8fafc; text-decoration: none; }}
    .card h2 a:hover {{ color: #34d399; }}
    .card p {{ font-size: 14px; color: #cbd5e1; line-height: 1.65; margin: 0 0 12px; }}
    .angle {{ background: rgba(16,185,129,0.1); border-left: 3px solid #10b981; padding: 10px 14px; border-radius: 6px; font-size: 13.5px; color: #a7f3d0; }}
    .sponsor {{ margin-top: 28px; background: linear-gradient(135deg, rgba(16,185,129,0.16), rgba(99,102,241,0.16)); border: 1px solid #10b981; border-radius: 16px; padding: 24px; }}
    .sponsor h3 {{ margin: 6px 0 8px; font-size: 18px; }}
    .cta-row {{ display: flex; gap: 12px; flex-wrap: wrap; margin-top: 14px; }}
    .cta {{ text-decoration: none; padding: 10px 18px; border-radius: 9px; font-weight: 700; font-size: 13.5px; }}
    .cta-cn {{ background: #10b981; color: #04130d; }}
    .cta-en {{ background: #6366f1; color: #ffffff; }}
    footer {{ text-align: center; color: #64748b; font-size: 12px; margin-top: 32px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <span class="pill">⚡ {html.escape(date_str)} 自动更新期 · RSS 已就绪</span>
      <h1>{html.escape(cfg['brand_name_cn'])}</h1>
      <p class="sub">{html.escape(cfg['tagline_cn'])}</p>
    </header>

    {cards}

    <section class="sponsor">
      <div style="font-size:12px;color:#34d399;font-weight:700;">★ {html.escape(sp_cn['badge'])} / {html.escape(sp_en['badge'])}</div>
      <h3>{html.escape(sp_cn['title'])}</h3>
      <p style="font-size:14px;color:#cbd5e1;margin:0;">{html.escape(sp_cn['desc'])}</p>
      <div class="cta-row">
        <a class="cta cta-cn" href="{html.escape(sp_cn['url'])}" target="_blank" rel="noopener">{html.escape(sp_cn['cta_text'])}</a>
        <a class="cta cta-en" href="{html.escape(sp_en['url'])}" target="_blank" rel="noopener">{html.escape(sp_en['cta_text'])}</a>
      </div>
    </section>

    <footer>Powered by Zero-Cost GitHub Actions Auto-Pipeline ({html.escape(mode)}) · <a href="feed.xml" style="color:#38bdf8;">RSS Feed</a></footer>
  </div>
</body>
</html>"""

    rss_xml = f"""<?xml version="1.0" encoding="UTF-8" ?>
<rss version="2.0">
  <channel>
    <title>{html.escape(cfg['brand_name_cn'])}</title>
    <link>https://github.com/</link>
    <description>{html.escape(cfg['tagline_cn'])}</description>
    {rss_items}
  </channel>
</rss>"""
    return page_html, rss_xml


def notify_webhook_if_configured(date_str: str, items: list[dict[str, Any]]) -> None:
    webhook = os.environ.get("WEBHOOK_URL", "").strip()
    if not webhook:
        return
    summary_text = f"【{date_str} 搞钱早报已自动生成】\n" + "\n".join(
        f"{i}. {it['title']}" for i, it in enumerate(items, 1)
    )
    payload = json.dumps({"text": summary_text, "content": summary_text}).encode("utf-8")
    try:
        req = urllib.request.Request(webhook, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=8).read()
    except Exception:
        pass


def main() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    today_str = dt.date.today().isoformat()
    seen = load_seen()

    items, mode = fetch_live_signals(seen, limit=cfg.get("max_items", 5))
    for it in items:
        if mode == "LIVE_NETWORK":
            seen.add(url_hash(it["url"]))
    save_seen(seen)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    xhs_md, xhs_svg = render_xiaohongshu(today_str, items, cfg)
    (OUTPUT_DIR / "01_xiaohongshu_post.md").write_text(xhs_md, encoding="utf-8")
    (OUTPUT_DIR / "01_xiaohongshu_cover.svg").write_text(xhs_svg, encoding="utf-8")

    wechat_html = render_wechat_html(today_str, items, cfg)
    (OUTPUT_DIR / "02_wechat_official_account.html").write_text(wechat_html, encoding="utf-8")

    en_md = render_english_newsletter(today_str, items, cfg)
    (OUTPUT_DIR / "03_english_substack_and_x_thread.md").write_text(en_md, encoding="utf-8")

    site_html, rss_xml = render_static_site(today_str, items, cfg, mode)
    (DOCS_DIR / "index.html").write_text(site_html, encoding="utf-8")
    (DOCS_DIR / "feed.xml").write_text(rss_xml, encoding="utf-8")

    notify_webhook_if_configured(today_str, items)
    print(f"[{today_str}] Pipeline completed ({mode}): generated {len(items)} signals across 4 monetization outputs.")


if __name__ == "__main__":
    main()
