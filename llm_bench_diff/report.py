"""Standalone HTML scorecard + side-by-side diff generator."""

from __future__ import annotations

import difflib
import html
from datetime import datetime, timezone

from .runners import RunResult


def _render_diff_lines(baseline: str, candidate: str) -> str:
    """Render unified-style colored diff lines between baseline and candidate."""
    base_lines = baseline.splitlines()
    cand_lines = candidate.splitlines()
    diff = list(difflib.ndiff(base_lines, cand_lines))
    rows: list[str] = []
    for line in diff:
        escaped = html.escape(line)
        if line.startswith("+ "):
            rows.append(f'<div class="diff-line diff-add">{escaped}</div>')
        elif line.startswith("- "):
            rows.append(f'<div class="diff-line diff-del">{escaped}</div>')
        elif line.startswith("? "):
            continue
        else:
            rows.append(f'<div class="diff-line diff-eq">{escaped}</div>')
    return "\n".join(rows)


def generate_html_report(prompt: str, results: list[RunResult]) -> str:
    """Generate a self-contained dark-mode HTML scorecard."""
    baseline_output = results[0].output if results else ""
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    cards_html: list[str] = []
    table_rows: list[str] = []

    for idx, res in enumerate(results):
        label = html.escape(res.target.label)
        if res.error:
            status_badge = '<span class="badge badge-err">ERROR</span>'
        elif res.validation is None:
            status_badge = '<span class="badge badge-neutral">RAW</span>'
        elif res.validation.valid:
            status_badge = '<span class="badge badge-ok">SCHEMA PASS</span>'
        else:
            status_badge = f'<span class="badge badge-err" title="{html.escape(res.validation.error or "")}">SCHEMA FAIL</span>'

        table_rows.append(
            f"""<tr>
              <td><strong>{label}</strong>{" <span class='tag-base'>baseline</span>" if idx == 0 else ""}</td>
              <td>{status_badge}</td>
              <td>{res.latency_ms:.1f} ms</td>
              <td>{res.input_tokens} / {res.output_tokens}</td>
              <td>${res.cost_usd:.6f}</td>
            </tr>"""
        )

        if res.error:
            body_html = f'<div class="err-box">{html.escape(res.error)}</div>'
        elif idx == 0:
            body_html = f'<pre class="code-box">{html.escape(res.output)}</pre>'
        else:
            body_html = f'<div class="diff-box">{_render_diff_lines(baseline_output, res.output)}</div>'

        val_note = ""
        if res.validation and not res.validation.valid and res.validation.error:
            val_note = f'<div class="val-err">{html.escape(res.validation.error)}</div>'

        cards_html.append(
            f"""<section class="card">
              <div class="card-head">
                <div>
                  <h2>{label}</h2>
                  <span class="meta">{res.latency_ms:.1f} ms &middot; {res.input_tokens + res.output_tokens} tok &middot; ${res.cost_usd:.6f}</span>
                </div>
                {status_badge}
              </div>
              {val_note}
              {body_html}
            </section>"""
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>llm-bench-diff Scorecard</title>
  <style>
    :root {{
      --bg: #0b0e14;
      --panel: #131822;
      --border: #232b3b;
      --text: #e6edf3;
      --muted: #8b949e;
      --ok: #2ea043;
      --err: #f85149;
      --accent: #58a6ff;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 28px;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    .wrap {{ max-width: 1200px; margin: 0 auto; }}
    header {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 20px; }}
    h1 {{ margin: 0; font-size: 1.5rem; }}
    .ts {{ color: var(--muted); font-size: 0.85rem; }}
    .prompt-box {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
      margin-bottom: 20px;
      white-space: pre-wrap;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.88rem;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      margin-bottom: 24px;
    }}
    th, td {{ padding: 10px 14px; text-align: left; border-bottom: 1px solid var(--border); font-size: 0.9rem; }}
    th {{ color: var(--muted); font-weight: 600; background: #0f141d; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 16px; }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
    }}
    .card-head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 12px; }}
    .card-head h2 {{ margin: 0; font-size: 1rem; }}
    .meta {{ color: var(--muted); font-size: 0.8rem; }}
    .badge {{
      padding: 3px 8px;
      border-radius: 999px;
      font-size: 0.72rem;
      font-weight: 700;
      letter-spacing: 0.03em;
    }}
    .badge-ok {{ background: rgba(46, 160, 67, 0.2); color: #7ee787; border: 1px solid rgba(46, 160, 67, 0.5); }}
    .badge-err {{ background: rgba(248, 81, 73, 0.2); color: #ffa198; border: 1px solid rgba(248, 81, 73, 0.5); }}
    .badge-neutral {{ background: rgba(88, 166, 255, 0.15); color: #a5d6ff; border: 1px solid rgba(88, 166, 255, 0.4); }}
    .tag-base {{ font-size: 0.72rem; color: var(--accent); border: 1px solid var(--accent); border-radius: 4px; padding: 1px 5px; margin-left: 6px; }}
    .code-box, .diff-box {{
      margin: 0;
      background: #090c10;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      overflow-x: auto;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.82rem;
    }}
    .diff-line {{ white-space: pre-wrap; padding: 1px 4px; border-radius: 3px; }}
    .diff-add {{ background: rgba(46, 160, 67, 0.22); color: #aff5b4; }}
    .diff-del {{ background: rgba(248, 81, 73, 0.22); color: #ffdcd7; }}
    .diff-eq {{ color: #c9d1d9; }}
    .val-err, .err-box {{
      background: rgba(248, 81, 73, 0.14);
      border: 1px solid rgba(248, 81, 73, 0.4);
      color: #ffa198;
      padding: 8px 10px;
      border-radius: 6px;
      font-size: 0.82rem;
      margin-bottom: 10px;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>llm-bench-diff Scorecard</h1>
      <span class="ts">Generated {generated_at}</span>
    </header>
    <div class="prompt-box"><strong>Prompt:</strong>\n{html.escape(prompt)}</div>
    <table>
      <thead>
        <tr>
          <th>Target</th>
          <th>Status</th>
          <th>Latency</th>
          <th>Tokens (in / out)</th>
          <th>Est. Cost</th>
        </tr>
      </thead>
      <tbody>
        {"".join(table_rows)}
      </tbody>
    </table>
    <div class="grid">
      {"".join(cards_html)}
    </div>
  </div>
</body>
</html>
"""
