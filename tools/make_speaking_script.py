"""Build the CourseFlow report speaking script in the DSC8011 'breath marks'
phone-scroll layout: 390 × 820 pt pages, large type, pause marks, slide cues.

Outputs:
    report/CourseFlow-Report-Speaking-Script.html
    report/CourseFlow-Report-Speaking-Script.pdf  (rendered with Edge)
"""
from __future__ import annotations

import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report"

PAGES = [
    dict(
        slide=1, part="1/2", time="0:00–0:45", title="The seat that should not exist",
        cue_cn="继续滑动手机，不切换 PPT", cue_en="KEEP SLIDE 1  /  SCROLL ONLY",
        body=[
            "Imagine registration opens at nine in the morning. {/}",
            "Two students open the same course page. {/}",
            "Both see one seat left. {/}",
            "Both click enrol. {/}",
            "Both receive a confirmation. {//}",
            "",
            "That is the failure this project is built to prevent. {//}",
            "",
            "CourseFlow is a relational course-registration system {/}",
            "for students, faculty, and the registrar. {//}",
            "Not a catalogue demo. {/}",
            "A system that has to be correct {/}",
            "when a few hundred people click at once. {//}",
        ],
    ),
    dict(
        slide=1, part="2/2", time="0:45–1:30", title="The seat that should not exist",
        cue_cn="停顿，切换到 PPT 第 2 页", cue_en="NEXT SLIDE 2  /  THEN CONTINUE",
        body=[
            "At Northfield University, {/}",
            "the demo term has fifty-two open sections, {/}",
            "two thousand one hundred and seventy-three seats, {/}",
            "and thirteen students waiting. {//}",
            "",
            "The interesting part is not the page. {/}",
            "It is the decision behind it. {//}",
            "",
            "This talk follows that decision: {/}",
            "the data model, {/} the transaction, {/} the index plan, {/}",
            "and the evidence. {//}",
        ],
    ),
    dict(
        slide=2, part="1/2", time="1:30–2:30", title="One schema, ten relations",
        cue_cn="继续滑动手机，不切换 PPT", cue_en="KEEP SLIDE 2  /  SCROLL ONLY",
        body=[
            "CourseFlow has three tiers. {/}",
            "A dependency-free browser client, {/}",
            "a Python service, {/}",
            "and SQLite at the bottom. {//}",
            "",
            "The client owns presentation and role-specific navigation. {/}",
            "It never decides eligibility. {//}",
            "",
            "The service owns authorization, prerequisites, {/}",
            "timetable conflicts, credit limits, and transactions. {//}",
            "",
            "The database owns the facts. {/}",
            "Ten strict tables. {/} Foreign keys, check constraints, unique keys, {/}",
            "and triggers. {//}",
            "",
            "Departments own users and courses. {/}",
            "Courses have prerequisites. {/}",
            "Terms and instructors own offerings. {/}",
            "Offerings have meetings and enrollments. {//}",
        ],
    ),
    dict(
        slide=2, part="2/2", time="2:30–3:15", title="One schema, ten relations",
        cue_cn="停顿，切换到 PPT 第 3 页", cue_en="NEXT SLIDE 3  /  THEN CONTINUE",
        body=[
            "The one deliberate denormalisation {/}",
            "is the seat counter on offerings. {//}",
            "",
            "The enrollment ledger is the truth. {/}",
            "The counter is a cached aggregate. {//}",
            "It is written in the same transaction {/}",
            "and reconciled by the test suite. {//}",
            "",
            "Three views keep the read queries small. {/}",
            "Four triggers protect capacity {/}",
            "and write the audit trail. {//}",
            "",
            "That is the shape. {/}",
            "Now the decision. {//}",
        ],
    ),
    dict(
        slide=3, part="1/2", time="3:15–4:15", title="The transaction that keeps its promise",
        cue_cn="继续滑动手机，不切换 PPT", cue_en="KEEP SLIDE 3  /  SCROLL ONLY",
        body=[
            "Registration starts with a write lock. {/}",
            "BEGIN IMMEDIATE. {//}",
            "",
            "Before anything changes, {/}",
            "the service checks the term window, {/}",
            "the section status, {/} duplicates, {/} prerequisites, {/}",
            "the eighteen-credit ceiling, {/}",
            "and timetable overlap. {//}",
            "",
            "Then it reads the seat count. {/}",
            "If a seat is free, {/} it inserts the enrollment, {/}",
            "and increments the counter {/}",
            "with one conditional update. {//}",
            "",
            "WHERE enrolled_count is less than capacity. {//}",
            "",
            "If that update touches zero rows, {/}",
            "the transaction rolls back. {/}",
            "No seat. {/} No partial record. {//}",
        ],
    ),
    dict(
        slide=3, part="2/2", time="4:15–5:15", title="The transaction that keeps its promise",
        cue_cn="停顿，切换到 PPT 第 4 页", cue_en="NEXT SLIDE 4  /  THEN CONTINUE",
        body=[
            "Three independent guards make overselling impossible. {/}",
            "The conditional update, {/}",
            "a CHECK constraint, {/}",
            "and a BEFORE INSERT trigger. {//}",
            "",
            "The unique key on student and offering {/}",
            "blocks a double click. {//}",
            "",
            "If the section is full, {/}",
            "the same transaction writes a waitlisted row {/}",
            "instead of enrolling. {//}",
            "",
            "On a drop, the counter goes down, {/}",
            "and the earliest eligible student is promoted. {//}",
            "Eligibility is rechecked, {/}",
            "because a schedule can change while you wait. {//}",
        ],
    ),
    dict(
        slide=4, part="1/2", time="5:15–6:30", title="Index the workload, not the columns",
        cue_cn="继续滑动手机，不切换 PPT", cue_en="KEEP SLIDE 4  /  SCROLL ONLY",
        body=[
            "The test set is deterministic. {/}",
            "Seed five thousand and three. {//}",
            "",
            "Small: ten thousand five hundred and sixty-three rows. {/}",
            "Medium: one hundred and three thousand. {/}",
            "Large: four hundred and eleven thousand, {/}",
            "nine hundred and seventy-four. {//}",
            "",
            "The large database has three hundred and thirty-seven thousand {/}",
            "enrollment rows. {//}",
            "",
            "Same SQL, two schemas. {/}",
            "One with only primary and unique keys. {/}",
            "One with fourteen additional indexes. {//}",
            "",
            "Automatic indexing is off. {/}",
            "One warm-up, five timed runs, median reported. {//}",
        ],
    ),
    dict(
        slide=4, part="2/3", time="6:30–7:15", title="Index the workload, not the columns",
        cue_cn="继续滑动手机，不切换 PPT", cue_en="KEEP SLIDE 4  /  SCROLL ONLY",
        body=[
            "Selective queries become flat. {//}",
            "",
            "Student schedule: {/}",
            "zero point five four milliseconds down to zero point zero three one. {/}",
            "Seventeen times. {//}",
            "",
            "Catalogue waitlist probe: {/}",
            "one hundred and thirteen milliseconds down to zero point zero five five. {/}",
            "Two thousand and sixty times. {//}",
            "",
            "Waitlist pressure: six hundred and forty-nine times. {/}",
            "Audit timeline: two hundred and eighty-nine times. {//}",
            "",
            "Two controls stay honest. {/}",
            "Instructor workload: no change. {/}",
            "Active enrollment: zero point four three times. {/}",
            "The unique key already served it. {//}",
        ],
    ),
    dict(
        slide=4, part="3/3", time="7:15–7:50", title="Index the workload, not the columns",
        cue_cn="停顿，切换到 PPT 第 5 页", cue_en="NEXT SLIDE 5  /  THEN CONTINUE",
        body=[
            "And one index made things worse before it made them better. {//}",
            "",
            "The planner chose a requested-at index {/}",
            "for department demand, {/}",
            "and the query dropped to zero point four one times. {//}",
            "",
            "We replaced it with a partial index. {/}",
            "The planner could then use the covering offering index, {/}",
            "and department demand recovered to two point eight three times. {//}",
            "",
            "That is the lesson. {/}",
            "Index the predicate, not just the columns. {//}",
        ],
    ),
    dict(
        slide=5, part="1/1", time="7:50–9:15", title="A registration desk that explains itself",
        cue_cn="停顿，切换到 PPT 第 6 页", cue_en="NEXT SLIDE 6  /  THEN CONTINUE",
        body=[
            "The student workspace is one page. {/}",
            "Plan, catalogue, schedule, transcript. {//}",
            "",
            "The catalogue is relevance-ranked. {/}",
            "Eligible open sections first. {/}",
            "Every row shows seats, meetings, prerequisites, {/}",
            "and the exact action. {//}",
            "",
            "The drawer explains why. {//}",
            "Prerequisite met. {/} Time conflict. {/} Credit ceiling. {/}",
            "Or already enrolled. {//}",
            "",
            "The registrar sees the same ledger from above. {/}",
            "Fifty-two sections. {/} Eighty-three point five percent fill. {/}",
            "Thirteen waitlisted. {/} Velocity, pressure, audit. {//}",
            "",
            "The demo is live. {/}",
            "Sign in as Maya Chen. {/}",
            "The numbers are computed, not hard-coded. {//}",
        ],
    ),
    dict(
        slide=6, part="1/1", time="9:15–10:30", title="What the evidence changes",
        cue_cn="结束，致谢", cue_en="END  /  THANK YOU",
        body=[
            "Six hundred and forty concurrent requests. {/}",
            "Thirty-two threads. Twenty rounds. {/}",
            "Zero oversold. Zero errors. Twenty out of twenty promotions. {//}",
            "",
            "The trade-off is latency. {/}",
            "SQLite serialises writers, {/}",
            "so the p95 waits one point seven seconds {/}",
            "in a thirty-two-way burst. {//}",
            "",
            "Correctness is not performance. {/}",
            "The counter is exact because the transaction makes it exact. {/}",
            "The queries are fast because each index was matched to a workload. {//}",
            "",
            "The system is reproducible. {/}",
            "Nine tests. {/} Eight benchmark queries. {/} One seed. {//}",
            "",
            "CourseFlow is not a production registrar yet. {/}",
            "It is a small, correct core {/}",
            "with a measured path to one. {//}",
            "",
            "Thank you. {//}",
        ],
    ),
]


def render_body(lines: list[str]) -> str:
    out = []
    for line in lines:
        if not line.strip():
            out.append('<div class="gap"></div>')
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
    <div class="slide">SLIDE {page['slide']}</div>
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
<title>CourseFlow — Report Speaking Script (breath &amp; page-turn version)</title>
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
  .body {{
    position: relative; margin-top: 7pt; height: 575pt;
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
    html_path = OUT / "CourseFlow-Report-Speaking-Script.html"
    html_path.write_text(document, encoding="utf-8")
    print(f"Wrote {html_path}")


if __name__ == "__main__":
    main()

