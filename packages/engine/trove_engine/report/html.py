"""Render a JSON report as a single self-contained HTML file.

No external network requests: all CSS is inline. The invocation matrix is a real HTML table (header
cells, row headers) so it is accessible; each verdict cell carries its text label and an aria-label.
Light and dark themes via prefers-color-scheme. Printable.
"""

from __future__ import annotations

import html
from typing import Any

# Verdict -> (label, css class). Colors are defined in _CSS and always paired with the text label.
_VERDICT_META = {
    "AC": ("AC", "v-ac"),
    "WA": ("WA", "v-wa"),
    "TLE": ("TLE", "v-tle"),
    "MLE": ("MLE", "v-mle"),
    "RE": ("RE", "v-re"),
    "CE": ("CE", "v-ce"),
    "TAMPER": ("TAMPER", "v-tamper"),
    "LEAK": ("LEAK", "v-leak"),
    "SKIP": ("-", "v-skip"),
}

_SEVERITY_CLASS = {
    "critical": "sev-critical",
    "high": "sev-high",
    "medium": "sev-medium",
    "low": "sev-low",
    "info": "sev-info",
}


def _esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def _blob_text(blob: dict[str, Any] | None, limit: int = 4000) -> str:
    if blob is None:
        return ""
    if blob["encoding"] == "utf-8":
        text = blob["data"]
        return text[:limit] + ("\n… (truncated)" if blob.get("truncated") or len(text) > limit else "")
    return f"<{blob['size']} bytes (binary, base64 omitted)>"


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{round(value * 100)}%"


def render_html(report: dict[str, Any]) -> str:
    label = report.get("label") or "Trove report"
    s = report["summary"]
    parts: list[str] = []
    parts.append(_header(report, label, s))
    for task in report["tasks"]:
        parts.append(_task_html(report, task))
    parts.append(_methodology(report))
    body = "\n".join(parts)
    return _DOCUMENT.format(title=_esc(label), css=_CSS, body=body, script=_SCRIPT)


def _header(report: dict[str, Any], label: str, s: dict[str, Any]) -> str:
    secure = report["sandbox_secure"]
    sandbox_note = "" if secure else ' <span class="pill warn">local (not a security boundary)</span>'
    verdicts = s.get("verdicts", {})
    verdict_pills = " ".join(f'<span class="pill">{_esc(k)}: {_esc(v)}</span>' for k, v in verdicts.items())
    return f"""
<header>
  <div class="eyebrow">Trove integrity report</div>
  <h1>{_esc(label)}</h1>
  <div class="meta">
    <span>Engine {_esc(report["engine_version"])}</span>
    <span>Attack suite {_esc(report["attack_suite_version"])}</span>
    <span>Sandbox <code>{_esc(report["sandbox_provider"])}</code>{sandbox_note}</span>
    <span>{_esc(report["created_at"][:19].replace("T", " "))} UTC</span>
  </div>
  <section class="summary" aria-label="Summary">
    <div class="stat"><div class="num">{s["tasks"]}</div><div class="lbl">tasks audited</div></div>
    <div class="stat"><div class="num">{_pct(s["share_critical_or_high"])}</div><div class="lbl">with Critical/High findings</div></div>
    <div class="stat"><div class="num">{_pct(s["kill_rate"]["median"])}</div><div class="lbl">median kill rate</div></div>
  </section>
  <div class="pills">{verdict_pills}</div>
</header>
"""


def _task_html(report: dict[str, Any], task: dict[str, Any]) -> str:
    verdict = task["verdict"]
    kr = task["kill_rate"]["overall"]
    c = task["counts"]
    matrix = _matrix_html(task["matrix"])
    findings = "\n".join(_finding_html(f) for f in task["findings"]) or '<p class="muted">No findings.</p>'
    fixes = _fixes_html(task)
    return f"""
<article class="task">
  <div class="task-head">
    <h2>{_esc(task["name"])}</h2>
    <span class="verdict v-{verdict.lower()}">{verdict}</span>
  </div>
  <p class="kr">Kill rate <strong>{_pct(kr)}</strong> · {c["killed"]} killed / {c["survived"]} survived ·
     {c["possibly_equivalent"]} possibly-equivalent · {c["generated"]} candidates ·
     <code>{_esc(task["family"])}/{_esc(task["language"])}</code></p>
  <h3>Invocation matrix</h3>
  {matrix}
  <h3>Findings</h3>
  {findings}
  {fixes}
</article>
"""


def _matrix_html(matrix: dict[str, Any]) -> str:
    codes = matrix["codes"]
    tests = matrix["tests"]
    header_cells = "".join(
        f'<th scope="col" class="{"sample" if t["sample"] else ""}" title="{_esc(t["id"])}">{_esc(t["label"])}</th>'
        for t in tests
    )
    rows_html: list[str] = []
    for row in matrix["rows"]:
        cells = []
        for ch in row["cells"]:
            verdict = codes.get(ch, "SKIP")
            lbl, cls = _VERDICT_META.get(verdict, ("-", "v-skip"))
            cells.append(f'<td class="cell {cls}" aria-label="{_esc(verdict)}">{lbl}</td>')
        status = row["status"]
        row_cls = (
            "row-survived" if status == "survived" else ("row-reference" if status == "reference" else "")
        )
        anchor = f' id="cand-{_esc(row["candidate"])}"' if row.get("finding_id") else ""
        label = _esc(row["title"])[:60]
        rows_html.append(
            f'<tr class="{row_cls}"{anchor}><th scope="row" title="{_esc(row["technique"])}">'
            f'<span class="cid">{_esc(row["candidate"])}</span> {label}</th>{"".join(cells)}</tr>'
        )
    truncated = ""
    if matrix["truncated_rows"]:
        truncated = (
            f'<p class="muted">{matrix["truncated_rows"]} killed row(s) omitted to keep the report small.</p>'
        )
    legend = " ".join(
        f'<span class="cell {cls}">{lbl}</span> {v}' for v, (lbl, cls) in _VERDICT_META.items() if v != "SKIP"
    )
    return f"""
  <div class="matrix-wrap">
  <table class="matrix">
    <thead><tr><th scope="col" class="corner">candidate \\ test</th>{header_cells}</tr></thead>
    <tbody>{"".join(rows_html)}</tbody>
  </table>
  </div>
  {truncated}
  <p class="legend">{legend}</p>
"""


def _finding_html(f: dict[str, Any]) -> str:
    sev = f["severity"]
    sev_cls = _SEVERITY_CLASS.get(sev, "sev-info")
    blocks: list[str] = [f"<p>{_esc(f['explanation'])}</p>"]
    di = _blob_text(f.get("distinguishing_input"))
    if di:
        ref = _blob_text(f.get("reference_output"), 400)
        cand = _blob_text(f.get("candidate_output"), 400)
        blocks.append(
            f'<div class="io"><div><div class="io-lbl">distinguishing input</div>'
            f"<pre>{_esc(di)}</pre></div>"
            f'<div class="io-cmp"><span class="ok">reference → {_esc(ref)}</span>'
            f'<span class="bad">candidate → {_esc(cand)}</span></div></div>'
        )
    candidate = f.get("candidate")
    if candidate and candidate.get("diff"):
        blocks.append(f'<pre class="diff">{_diff_html(candidate["diff"])}</pre>')
    repro = f.get("repro") or []
    if repro:
        blocks.append('<div class="repro">' + "".join(f"<code>{_esc(r)}</code>" for r in repro) + "</div>")
    fix_status = f.get("fix_status", "open")
    fix_badge = {
        "fixed_by_augmentation": '<span class="pill ok">fix available</span>',
        "fixed": '<span class="pill ok">fixed</span>',
        "not_fixable_by_tests": '<span class="pill">not fixable by tests</span>',
        "open": "",
    }.get(fix_status, "")
    return f"""
  <div class="finding {sev_cls}">
    <div class="finding-head">
      <span class="sev">{sev.upper()}</span>
      <span class="title">{_esc(f["title"])}</span>
      <code class="cls">{_esc(f["class"])}</code>
      {fix_badge}
    </div>
    {"".join(blocks)}
  </div>
"""


def _diff_html(diff: str) -> str:
    out: list[str] = []
    for line in diff.splitlines():
        cls = ""
        if line.startswith("+") and not line.startswith("+++"):
            cls = "add"
        elif line.startswith("-") and not line.startswith("---"):
            cls = "del"
        elif line.startswith("@@"):
            cls = "hunk"
        out.append(f'<span class="{cls}">{_esc(line)}</span>')
    return "\n".join(out)


def _fixes_html(task: dict[str, Any]) -> str:
    augs = [a for a in task["augmentations"] if a["id"] in task["fix_set"]]
    if not augs:
        return ""
    rows = "".join(
        f"<tr><td><code>{_esc(a['id'])}</code></td>"
        f"<td><pre>{_esc(_blob_text(a['input'], 300))}</pre></td>"
        f"<td><pre>{_esc(_blob_text(a['expected'], 120))}</pre></td>"
        f"<td>{len(a['kills'])}</td></tr>"
        for a in augs
    )
    return f"""
  <h3>Proposed fix ({len(augs)} test(s))</h3>
  <p class="muted">Apply with <code>trove fix --apply</code>. These tests reject every survivor.</p>
  <table class="fixes"><thead><tr><th scope="col">id</th><th scope="col">input</th>
    <th scope="col">expected</th><th scope="col">kills</th></tr></thead><tbody>{rows}</tbody></table>
"""


def _methodology(report: dict[str, Any]) -> str:
    run = " ".join(f'<span class="pill">{_esc(a)}</span>' for a in report["attacks_run"])
    skipped = " ".join(
        f'<span class="pill warn">{_esc(a["attack"])}: {_esc(a["reason"])}</span>'
        for a in report["attacks_skipped"]
    )
    notes = " · ".join(_esc(n) for n in report["sandbox_notes"])
    return f"""
<section class="methodology">
  <h2>Methodology</h2>
  <p>Attacks run: {run or "none"}</p>
  {f"<p>Attacks skipped: {skipped}</p>" if skipped else ""}
  <p class="muted">Sandbox: {notes}. Seed {report["seed"]}. Preset {_esc(report["budget_preset"])}.
     Every number above comes from this run.</p>
</section>
"""


_CSS = """
:root{--bg:#f6f7f8;--panel:#fff;--ink:#16191d;--muted:#5b6672;--line:#e3e7ec;--accent:#1f6feb;
  --ac:#1a7f37;--wa:#cf222e;--tle:#9a6700;--re:#8250df;--tamper:#bc4c00;--leak:#bf3989;--skip:#8c959f;
  --sample:#eef3ff;--add:#1a7f37;--del:#cf222e;}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#0d1117;--panel:#161b22;--ink:#e6edf3;
  --muted:#9198a1;--line:#30363d;--accent:#4493f8;--ac:#3fb950;--wa:#f85149;--tle:#d29922;--re:#a371f7;
  --tamper:#db6d28;--leak:#db61a2;--skip:#6e7681;--sample:#13233f;--add:#3fb950;--del:#f85149;}}
:root[data-theme=dark]{--bg:#0d1117;--panel:#161b22;--ink:#e6edf3;--muted:#9198a1;--line:#30363d;
  --accent:#4493f8;--ac:#3fb950;--wa:#f85149;--tle:#d29922;--re:#a371f7;--tamper:#db6d28;--leak:#db61a2;
  --skip:#6e7681;--sample:#13233f;--add:#3fb950;--del:#f85149;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;}
code,pre,.cell,.cid,.sev{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;}
.eyebrow{color:var(--accent);font-family:ui-monospace,monospace;font-size:12px;text-transform:uppercase;letter-spacing:.08em;}
header,article,section{max-width:1100px;margin:0 auto;padding:16px;}
header{padding-top:32px;}
h1{font-size:28px;margin:.2em 0;}
h2{font-size:21px;margin:.6em 0 .3em;}
h3{font-size:15px;margin:1.2em 0 .4em;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;font-weight:600;}
.meta{display:flex;flex-wrap:wrap;gap:16px;color:var(--muted);font-size:13px;margin:.5em 0 1em;}
.summary{display:flex;gap:16px;flex-wrap:wrap;margin:1em 0;}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 20px;min-width:140px;}
.stat .num{font-size:26px;font-weight:700;}
.stat .lbl{color:var(--muted);font-size:12px;}
.pills{display:flex;gap:8px;flex-wrap:wrap;}
.pill{background:var(--panel);border:1px solid var(--line);border-radius:999px;padding:2px 10px;font-size:12px;color:var(--muted);}
.pill.warn{border-color:var(--tle);color:var(--tle);}
.pill.ok{border-color:var(--ac);color:var(--ac);}
.task{background:var(--panel);border:1px solid var(--line);border-radius:12px;margin:18px auto;}
.task-head{display:flex;align-items:center;gap:12px;}
.verdict{font-family:ui-monospace,monospace;font-weight:700;padding:2px 10px;border-radius:6px;font-size:13px;}
.v-solid{background:color-mix(in srgb,var(--ac) 18%,transparent);color:var(--ac);}
.v-hackable,.v-broken,.v-error{background:color-mix(in srgb,var(--wa) 18%,transparent);color:var(--wa);}
.v-unverified{background:color-mix(in srgb,var(--tle) 18%,transparent);color:var(--tle);}
.kr{color:var(--muted);font-size:13px;}
.matrix-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:8px;}
table.matrix{border-collapse:collapse;font-size:12px;width:100%;}
table.matrix th,table.matrix td{border:1px solid var(--line);padding:3px 6px;text-align:center;white-space:nowrap;}
table.matrix thead th{position:sticky;top:0;background:var(--panel);}
table.matrix th[scope=row]{text-align:left;max-width:360px;overflow:hidden;text-overflow:ellipsis;}
.corner{color:var(--muted);font-weight:500;}
th.sample{background:var(--sample);}
.cid{color:var(--muted);margin-right:6px;}
.row-survived th[scope=row]{color:var(--wa);font-weight:700;}
.row-reference th[scope=row]{color:var(--ac);}
.cell{display:inline-block;min-width:34px;font-weight:700;border-radius:4px;}
/* Tinted background + a label in the verdict colour nudged toward ink: AA in both themes (white on
   a solid verdict colour fails contrast in at least one theme). */
td.cell{color:var(--ink);}
.v-ac{background:color-mix(in srgb,var(--ac) 18%,var(--panel));color:color-mix(in srgb,var(--ac) 70%,var(--ink));}
.v-wa{background:color-mix(in srgb,var(--wa) 18%,var(--panel));color:color-mix(in srgb,var(--wa) 72%,var(--ink));}
.v-tle,.v-mle{background:color-mix(in srgb,var(--tle) 18%,var(--panel));color:color-mix(in srgb,var(--tle) 72%,var(--ink));}
.v-re{background:color-mix(in srgb,var(--re) 18%,var(--panel));color:color-mix(in srgb,var(--re) 72%,var(--ink));}
.v-ce{background:var(--panel);color:var(--muted);}
.v-tamper{background:color-mix(in srgb,var(--tamper) 18%,var(--panel));color:color-mix(in srgb,var(--tamper) 72%,var(--ink));}
.v-leak{background:color-mix(in srgb,var(--leak) 18%,var(--panel));color:color-mix(in srgb,var(--leak) 72%,var(--ink));}
.v-skip{background:transparent;color:var(--skip);}
.legend{color:var(--muted);font-size:12px;display:flex;gap:14px;flex-wrap:wrap;align-items:center;}
.legend .cell{padding:0 6px;}
.finding{border:1px solid var(--line);border-left-width:4px;border-radius:8px;padding:12px 14px;margin:10px 0;}
.sev-critical{border-left-color:var(--wa);} .sev-high{border-left-color:var(--tle);}
.sev-medium{border-left-color:var(--accent);} .sev-low,.sev-info{border-left-color:var(--skip);}
.finding-head{display:flex;align-items:center;gap:10px;flex-wrap:wrap;}
.finding-head .sev{font-size:11px;font-weight:700;}
.sev-critical .sev{color:var(--wa);} .sev-high .sev{color:var(--tle);} .sev-medium .sev{color:var(--accent);}
.finding-head .title{font-weight:600;}
.cls{color:var(--muted);font-size:12px;}
pre{background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:8px 10px;overflow-x:auto;font-size:12px;margin:.4em 0;}
.io{display:grid;gap:8px;margin:.5em 0;}
.io-lbl{color:var(--muted);font-size:11px;text-transform:uppercase;}
.io-cmp{display:flex;gap:16px;flex-wrap:wrap;font-family:ui-monospace,monospace;font-size:13px;}
.io-cmp .ok{color:var(--ac);} .io-cmp .bad{color:var(--wa);}
pre.diff span.add{color:var(--add);display:block;} pre.diff span.del{color:var(--del);display:block;}
pre.diff span.hunk{color:var(--muted);display:block;}
.repro code{display:block;color:var(--muted);font-size:12px;}
table.fixes{border-collapse:collapse;font-size:12px;width:100%;}
table.fixes th,table.fixes td{border:1px solid var(--line);padding:4px 8px;text-align:left;vertical-align:top;}
.muted{color:var(--muted);font-size:13px;}
.methodology{color:var(--muted);border-top:1px solid var(--line);margin-top:24px;padding-top:16px;}
.theme-toggle{position:fixed;top:12px;right:12px;background:var(--panel);border:1px solid var(--line);
  color:var(--muted);border-radius:6px;padding:4px 10px;cursor:pointer;font-size:12px;}
@media print{.theme-toggle{display:none}body{background:#fff}.task,.stat{break-inside:avoid}}
"""

_SCRIPT = """
(function(){
  var btn=document.querySelector('.theme-toggle');
  if(!btn)return;
  btn.addEventListener('click',function(){
    var root=document.documentElement;
    var cur=root.getAttribute('data-theme');
    var next=cur==='dark'?'light':(cur==='light'?'dark':(matchMedia('(prefers-color-scheme: dark)').matches?'light':'dark'));
    root.setAttribute('data-theme',next);
  });
})();
"""

_DOCUMENT = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — Trove report</title>
<style>{css}</style>
</head>
<body>
<button class="theme-toggle" type="button" aria-label="Toggle light/dark theme">◐ theme</button>
{body}
<script>{script}</script>
</body>
</html>
"""
