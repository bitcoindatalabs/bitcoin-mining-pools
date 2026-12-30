#!/usr/bin/env python3
"""Build-time static SEO generator for Bitcoin Mining Pools (runs in GitHub Actions).

Copies ./dashboard into OUT_DIR, pre-renders static crawlable profile pages for
active mining pools (/pools/<slug>/index.html), injects a crawlable Top-25 Active
Pools summary section into index.html, and writes an up-to-date sitemap.xml.

Generated HTML is ONLY written to OUT_DIR (never committed to Git).
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path

BASE_URL = "https://bitcoindatalabs.org/bitcoin-mining-pools"
ORG = {
    "@type": "Organization",
    "@id": "https://bitcoindatalabs.org/#organization",
    "name": "Bitcoin Data Labs",
    "url": "https://bitcoindatalabs.org/",
}


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "pool"


def fmt_int(v) -> str:
    try:
        return f"{int(round(float(v))):,}"
    except Exception:
        return "—"


def fmt_pct(v) -> str:
    try:
        return f"{float(v):.2f}%"
    except Exception:
        return "—"


def render_pool_page(name: str, slug: str, info: dict, rank: int, active_pools: list[tuple[str, str, dict]], total_active: int, as_of: str) -> str:
    share = fmt_pct(info.get("last_month_share_pct", 0))
    blocks = fmt_int(info.get("lifetime_blocks", 0))
    first_seen = html.escape(str(info.get("first_seen_date") or "—"))
    last_seen = html.escape(str(info.get("last_seen_date") or "—"))
    first_blk = fmt_int(info.get("first_block_mined"))
    last_blk = fmt_int(info.get("last_block_mined"))
    link = str(info.get("link") or "").strip()
    esc_name = html.escape(name)
    url = f"{BASE_URL}/pools/{slug}/"
    title = f"{name} Bitcoin Mining Pool — Hashrate Share ({share}), Blocks & Profile | Bitcoin Data Labs"
    desc = (
        f"{name} holds {share} of recent 30-day Bitcoin hashrate (rank #{rank} of {total_active} active pools) "
        f"with {blocks} lifetime blocks mined through {last_seen}. Open-source chain attribution by Bitcoin Data Labs."
    )

    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": f"{url}#webpage",
                "url": url,
                "name": title,
                "description": desc,
                "dateModified": as_of,
                "isPartOf": {"@type": "WebSite", "name": "Bitcoin Mining Pools | Bitcoin Data Labs", "url": f"{BASE_URL}/"},
                "publisher": ORG,
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Bitcoin Data Labs", "item": "https://bitcoindatalabs.org/"},
                    {"@type": "ListItem", "position": 2, "name": "Bitcoin Mining Pools", "item": f"{BASE_URL}/"},
                    {"@type": "ListItem", "position": 3, "name": name, "item": url},
                ],
            },
            {
                "@type": "Dataset",
                "name": f"{name} Bitcoin Mining Pool Attribution Data",
                "description": desc,
                "url": url,
                "license": "https://creativecommons.org/licenses/by/4.0/",
                "creator": ORG,
            },
        ],
    }

    peers_html = "\n".join(
        f'          <tr><td>#{i}</td><td><a href="../{html.escape(s)}/">{html.escape(n)}</a></td>'
        f'<td>{fmt_pct(d.get("last_month_share_pct", 0))}</td><td>{fmt_int(d.get("lifetime_blocks", 0))}</td></tr>'
        for i, (n, s, d) in enumerate(active_pools[:15], 1)
    )

    ext_link_html = (
        f'<a class="btn-secondary" href="{html.escape(link)}" target="_blank" rel="noopener noreferrer">Official Pool Website &nearr;</a>'
        if link.startswith(("http://", "https://")) else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(desc)}">
  <link rel="canonical" href="{url}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(desc)}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="https://bitcoindatalabs.org/screenshots/live/mining-pools.jpg">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" type="image/png" href="https://bitcoindatalabs.org/favicon.png">
  <script type="application/ld+json">
{json.dumps(ld, indent=2, ensure_ascii=False)}
  </script>
  <style>
    :root {{ --bg:#0d1117; --card:#161b22; --border:#30363d; --text:#e6edf3; --muted:#8b949e; --accent:#f7931a; }}
    body {{ margin:0; font-family:Inter,system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); line-height:1.6; }}
    .wrap {{ max-width:960px; margin:0 auto; padding:2rem 1.25rem 4rem; }}
    .crumb {{ font-size:.875rem; color:var(--muted); margin-bottom:1.25rem; }}
    .crumb a {{ color:var(--muted); text-decoration:none; }}
    .crumb a:hover {{ color:var(--accent); }}
    h1 {{ font-size:clamp(1.75rem,3vw,2.4rem); margin:0 0 .5rem; }}
    .lead {{ color:var(--muted); font-size:1.05rem; margin:0 0 1.5rem; max-width:72ch; }}
    .kpi-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(175px,1fr)); gap:1rem; margin:1.5rem 0 2rem; }}
    .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:1rem 1.15rem; }}
    .kpi-label {{ font-size:.78rem; text-transform:uppercase; letter-spacing:.05em; color:var(--muted); }}
    .kpi-val {{ font-size:1.6rem; font-weight:700; color:var(--text); margin-top:.25rem; }}
    .kpi-val.accent {{ color:var(--accent); }}
    .actions {{ display:flex; flex-wrap:wrap; gap:.75rem; margin:1.5rem 0 2rem; }}
    .btn-primary, .btn-secondary {{ display:inline-block; padding:.6rem 1.1rem; border-radius:8px; text-decoration:none; font-weight:600; font-size:.92rem; }}
    .btn-primary {{ background:var(--accent); color:#0d1117; }}
    .btn-secondary {{ background:var(--card); color:var(--text); border:1px solid var(--border); }}
    .card {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:1.25rem; margin-bottom:1.5rem; }}
    table {{ width:100%; border-collapse:collapse; font-size:.92rem; }}
    th, td {{ text-align:left; padding:.55rem .6rem; border-bottom:1px solid var(--border); }}
    th {{ color:var(--muted); font-weight:600; }}
    td a {{ color:var(--text); text-decoration:none; }}
    td a:hover {{ color:var(--accent); }}
    .meta-note {{ font-size:.85rem; color:var(--muted); margin-top:2rem; }}
  </style>
</head>
<body>
  <main class="wrap">
    <nav class="crumb" aria-label="Breadcrumb">
      <a href="https://bitcoindatalabs.org/">Bitcoin Data Labs</a> &rsaquo;
      <a href="../../">Bitcoin Mining Pools</a> &rsaquo;
      <span>{esc_name}</span>
    </nav>

    <h1>{esc_name} — Bitcoin Mining Pool Profile</h1>
    <p class="lead">{html.escape(desc)}</p>

    <div class="kpi-grid">
      <div class="kpi"><div class="kpi-label">30-Day Hashrate Share</div><div class="kpi-val accent">{share}</div></div>
      <div class="kpi"><div class="kpi-label">Active Pool Rank</div><div class="kpi-val">#{rank} / {total_active}</div></div>
      <div class="kpi"><div class="kpi-label">Lifetime Blocks Mined</div><div class="kpi-val">{blocks}</div></div>
      <div class="kpi"><div class="kpi-label">First Seen &rarr; Latest</div><div class="kpi-val" style="font-size:1.05rem;">{first_seen} &rarr; {last_seen}</div></div>
    </div>

    <div class="actions">
      <a class="btn-primary" href="../../">Open Interactive Mining Pool Dashboard</a>
      {ext_link_html}
      <a class="btn-secondary" href="https://bitcoindatalabs.org/deep-dives/analyses/2026-11-who-sets-mempool-policy/">Mempool Policy Study (arXiv:2611.39760)</a>
    </div>

    <section class="card">
      <h2>On-Chain Block Attribution Summary</h2>
      <table>
        <tbody>
          <tr><th>Pool Name</th><td>{esc_name}</td></tr>
          <tr><th>30-Day Market Share</th><td>{share}</td></tr>
          <tr><th>Lifetime Attributed Blocks</th><td>{blocks}</td></tr>
          <tr><th>First Attributed Block</th><td>#{first_blk} ({first_seen})</td></tr>
          <tr><th>Most Recent Attributed Block</th><td>#{last_blk} ({last_seen})</td></tr>
          <tr><th>Data Cutoff</th><td>{html.escape(as_of)} (CC BY 4.0, Source: Bitcoin Data Labs)</td></tr>
        </tbody>
      </table>
    </section>

    <section class="card">
      <h2>Top Active Bitcoin Mining Pools (30-Day Share)</h2>
      <table>
        <thead><tr><th>Rank</th><th>Pool</th><th>30-Day Share</th><th>Lifetime Blocks</th></tr></thead>
        <tbody>
{peers_html}
        </tbody>
      </table>
    </section>

    <p class="meta-note">
      Attribution derived directly from Bitcoin coinbase tags and payout addresses via open-source pipelines at
      <a href="https://github.com/bitcoindatalabs/bitcoin-mining-pools" style="color:var(--accent);">github.com/bitcoindatalabs/bitcoin-mining-pools</a>.
      Explore <a href="https://bitcoindatalabs.org/research.html" style="color:var(--accent);">Bitcoin Data Labs Research</a>.
    </p>
  </main>
</body>
</html>
"""


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]
    src_dash = repo_root / "dashboard"
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else repo_root / "_site"

    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(src_dash, out_dir)

    metrics_path = src_dash / "data" / "pool_metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))

    all_dates = [str(v.get("last_seen_date") or "") for v in metrics.values() if isinstance(v, dict) and v.get("last_seen_date")]
    as_of = max(all_dates) if all_dates else dt.date.today().isoformat()
    as_of_dt = dt.date.fromisoformat(as_of[:10])
    cutoff = (as_of_dt - dt.timedelta(days=90)).isoformat()

    active_raw = [
        (name, slugify(name), info)
        for name, info in metrics.items()
        if isinstance(info, dict)
        and (info.get("lifetime_blocks") or 0) > 0
        and str(info.get("last_seen_date") or "") >= cutoff
    ]
    active_raw.sort(key=lambda x: (float(x[2].get("last_month_share_pct") or 0), int(x[2].get("lifetime_blocks") or 0)), reverse=True)

    seen_slugs: set[str] = set()
    active_pools: list[tuple[str, str, dict]] = []
    for name, slug, info in active_raw:
        if slug in seen_slugs:
            continue
        seen_slugs.add(slug)
        active_pools.append((name, slug, info))

    pools_dir = out_dir / "pools"
    pools_dir.mkdir(parents=True, exist_ok=True)
    for rank, (name, slug, info) in enumerate(active_pools, 1):
        pdir = pools_dir / slug
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "index.html").write_text(
            render_pool_page(name, slug, info, rank, active_pools, len(active_pools), as_of),
            encoding="utf-8",
        )

    idx_path = out_dir / "index.html"
    idx_html = idx_path.read_text(encoding="utf-8")
    top3_share = sum(float(x[2].get("last_month_share_pct") or 0) for x in active_pools[:3])
    hhi = sum((float(x[2].get("last_month_share_pct") or 0)) ** 2 for x in active_pools)
    rows_html = "\n".join(
        f'      <tr><td>#{i}</td><td><a href="pools/{html.escape(slug)}/">{html.escape(name)}</a></td>'
        f'<td>{fmt_pct(info.get("last_month_share_pct", 0))}</td><td>{fmt_int(info.get("lifetime_blocks", 0))}</td>'
        f'<td>{html.escape(str(info.get("last_seen_date") or ""))}</td></tr>'
        for i, (name, slug, info) in enumerate(active_pools, 1)
    )
    seo_block = f"""
  <section id="active-mining-pools-directory" aria-label="Active Bitcoin Mining Pools Directory" style="max-width:1200px;margin:2.5rem auto;padding:1.5rem;border-top:1px solid rgba(255,255,255,0.1);">
    <h2 style="font-size:1.35rem;margin-bottom:.5rem;">Active Bitcoin Mining Pools Directory (as of {html.escape(as_of)})</h2>
    <p style="opacity:.8;margin-bottom:1rem;font-size:.92rem;">
      {len(active_pools)} active pools attributed on-chain in the last 90 days. Top-3 combined 30-day share: <strong>{top3_share:.2f}%</strong> &middot; Active HHI: <strong>{hhi:,.0f}</strong>. Select any pool for its dedicated attribution profile.
    </p>
    <div style="overflow-x:auto;">
      <table style="width:100%;border-collapse:collapse;font-size:.9rem;">
        <thead><tr style="text-align:left;border-bottom:1px solid rgba(255,255,255,0.15);"><th style="padding:.45rem;">Rank</th><th style="padding:.45rem;">Mining Pool</th><th style="padding:.45rem;">30-Day Share</th><th style="padding:.45rem;">Lifetime Blocks</th><th style="padding:.45rem;">Latest Block Date</th></tr></thead>
        <tbody>
{rows_html}
        </tbody>
      </table>
    </div>
  </section>
"""
    if "active-mining-pools-directory" not in idx_html:
        idx_html = re.sub(r"(</body>)", lambda m: seo_block + m.group(1), idx_html, count=1, flags=re.I)
        idx_path.write_text(idx_html, encoding="utf-8")

    sm_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        f'  <url><loc>{BASE_URL}/</loc><lastmod>{as_of}</lastmod></url>',
    ]
    for _, slug, _ in active_pools:
        sm_lines.append(f'  <url><loc>{BASE_URL}/pools/{slug}/</loc><lastmod>{as_of}</lastmod></url>')
    sm_lines.append("</urlset>\n")
    (out_dir / "sitemap.xml").write_text("\n".join(sm_lines), encoding="utf-8")
    print(f"Built bitcoin-mining-pools SEO site into {out_dir}: {len(active_pools)} active pool pages (as_of={as_of})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
