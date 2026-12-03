"""Build the CourseFlow report speaking script in the DSC8011 'breath marks'
phone-scroll layout: 390 × 820 pt pages, large type, pause marks, slide cues.

Outputs:
    report/CourseFlow-Demo-Script.html
    report/CourseFlow-Demo-Script.pdf  (rendered with Edge)
"""
from __future__ import annotations

import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report"

from demo_pages import PAGES


def render_body(lines: list[str]) -> str:
    out = []
    for line in lines:
        if not line.strip():
            out.append('<div class="gap"></div>')
            continue
        if line.startswith("ACTION:"):
            out.append(
                f'<div class="act"><span class="act-label">动作（不要念）</span> '
                f'{html.escape(line[7:].strip())}</div>'
            )
            continue
        text = html.escape(line)
        # Keep the breath mark attached to the preceding word so it never
        # becomes an orphan punctuation mark on its own line.
        text = text.replace(" {//}", '&nbsp;<span class="pause">//</span>')
        text = text.replace(" {/}", '&nbsp;<span class="pause">/</span>')
        text = text.replace("{//}", '<span class="pause">//</span>')
        text = text.replace("{/}", '<span class="pause">/</span>')
        out.append(f'<div class="line">{text}</div>')
    return "\n".join(out)


def main():
    pages_html = []
    for index, page in enumerate(PAGES, start=1):
        pages_html.append(f"""
<section class="page">
  <div class="brand">COURSE 5003&nbsp; / &nbsp;Shi Chendi</div>
  <div class="slide-row">
    <div class="slide">SCREEN {page['slide']}</div>
    <div class="timing">{page['time']} &nbsp;|&nbsp; {page['part']}</div>
  </div>
  <div class="title">{html.escape(page['title'])}</div>
  <div class="legend"><span class="pause">/</span> 短停顿 &nbsp; <span class="pause">//</span> 句末停顿 &nbsp; 空行：稍长停顿</div>
  <div class="body">{render_body(page['body'])}</div>
  <div class="cue">
    <div class="cue-cn">{html.escape(page['cue_cn'])}</div>
    <div class="cue-en">{html.escape(page['cue_en'])}</div>
  </div>
  <div class="pageno">{index}</div>
</section>""")

    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>CourseFlow — Live Demo Speaking Script (breath &amp; page-turn version)</title>
<style>
  @page {{ size: 390pt 820pt; margin: 0; }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; background: #fbfbf7; }}
  body {{ font-family: "Segoe UI", "Arial", sans-serif; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  .page {{
    position: relative; width: 390pt; height: 820pt; overflow: hidden;
    background: #fbfbf7; padding: 20pt 22pt 46pt 22pt;
    page-break-after: always; break-after: page;
  }}
  .page:last-child {{ page-break-after: auto; break-after: auto; }}
  .brand {{
    font-size: 8.2pt; font-weight: 700; letter-spacing: .35pt;
    color: #3a555e;
  }}
  .slide-row {{ display: flex; align-items: baseline; justify-content: space-between; margin-top: 4pt; }}
  .slide {{
    font-size: 24pt; line-height: 1; font-weight: 800; letter-spacing: -.5pt;
    color: #0d5f63;
  }}
  .timing {{ font-size: 8.4pt; color: #5f7075; letter-spacing: .1pt; white-space: nowrap; }}
  .title {{
    margin-top: 5pt; font-size: 11.6pt; line-height: 1.22; font-weight: 700;
    color: #1b2c2b; letter-spacing: -.1pt;
  }}
  .legend {{
    margin-top: 7pt; padding: 5pt 7pt; border-radius: 6pt;
    background: #e9f4f1; color: #2d5c5e; font-size: 7.8pt; line-height: 1.2;
  }}
  .act {{
    margin: 5pt 0 4pt 0; padding: 4pt 7pt 3pt 7pt;
    background: #fdf3e2; border-left: 2.4pt solid #c97a1a; border-radius: 3pt;
    color: #7a4a12; font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
    font-size: 8.4pt; line-height: 1.32;
  }}
  .act-label {{ font-weight: 700; letter-spacing: .2pt; margin-right: 3pt; color: #a25f11; }}
  .act::after {{ content: "↓ 读"; float: right; color: #0d5f63; font-weight: 700; font-size: 7.8pt; }}
  .body {{
    position: relative; margin-top: 5pt; height: 545pt;
    overflow: hidden; font-size: 17.1pt; line-height: 1.36; color: #1b2c2b;
    letter-spacing: -.05pt;
  }}
  .line {{ margin: 0; }}
  .gap {{ height: 8.5pt; }}
  .pause {{ color: #b9531b; font-weight: 600; padding: 0 1pt; }}
  .cue {{
    position: absolute; left: 22pt; right: 22pt; bottom: 22pt;
    background: #e9f4f1; border-radius: 6pt; padding: 7pt 9pt 6pt 9pt;
  }}
  .cue-cn {{ font-size: 8.2pt; color: #0d5f63; line-height: 1.2; }}
  .cue-en {{ margin-top: 2pt; font-size: 7.4pt; font-weight: 700; letter-spacing: .7pt; color: #0d5f63; text-transform: uppercase; }}
  .pageno {{ position: absolute; right: 10pt; bottom: 5pt; font-size: 7.2pt; color: #5f7075; }}
  @media screen {{
    body {{ width: 390pt; margin: 0 auto; padding: 18pt 0; background: #d9dedb; }}
    .page {{ margin: 0 auto 18pt auto; box-shadow: 0 2pt 8pt rgba(0,0,0,.12); }}
  }}
</style>
</head>
<body>
{''.join(pages_html)}
</body>
</html>"""
    html_path = OUT / "CourseFlow-Demo-Script.html"
    document = document.replace(
        "</body>",
        """<script>
const requested = new URLSearchParams(location.search).get('page');
if (requested) {
  document.querySelectorAll('.page').forEach((page, index) => {
    if (index + 1 !== Number(requested)) page.style.display = 'none';
  });
  document.body.style.cssText = 'width:390pt;margin:0;padding:0;background:#fbfbf7';
}
</script>
</body>""",
    )
    html_path.write_text(document, encoding="utf-8")
    print(f"Wrote {html_path}")


if __name__ == "__main__":
    main()

