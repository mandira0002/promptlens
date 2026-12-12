"""Record the PromptLens demo walkthrough.

Needs the API on localhost:8765 with runs 1-3 (edge-basics, extraction-json, grounded-qa; Pi + gpt-4o-mini),
`pip install playwright && playwright install ffmpeg`, and Google Chrome. Usage: python record_demo.py OUT_DIR
Then: ffmpeg -i OUT_DIR/*.webm -c:v libx264 -crf 26 -pix_fmt yuv420p promptlens-demo.mp4
"""
import sys, time
from playwright.sync_api import sync_playwright

OUT = sys.argv[1]
BASE = "http://localhost:8765"

CAPTION_JS = """
(text) => {
  let b = document.getElementById('pl-cap');
  if (!b) {
    b = document.createElement('div'); b.id = 'pl-cap';
    Object.assign(b.style, {position:'fixed', left:'0', right:'0', bottom:'0', zIndex:99999,
      background:'rgba(15,23,42,0.92)', color:'#fff', font:'600 22px -apple-system,Segoe UI,Roboto,sans-serif',
      padding:'18px 36px', textAlign:'center', lineHeight:'1.35', transition:'opacity .3s'});
    document.body.appendChild(b);
  }
  b.style.opacity = 0; setTimeout(() => { b.innerHTML = text; b.style.opacity = 1; }, 150);
}
"""
HIGHLIGHT_JS = """
(sel) => {
  document.querySelectorAll('.pl-hl').forEach(e => { e.style.outline=''; e.classList.remove('pl-hl'); });
  const els = typeof sel === 'string' ? [...document.querySelectorAll(sel)] : sel;
  els.forEach(e => { e.classList.add('pl-hl'); e.style.outline='4px solid #f97316'; e.style.outlineOffset='3px';
                     e.style.borderRadius='10px'; });
}
"""

CARD = """
<html><body style="margin:0;height:100vh;display:flex;flex-direction:column;justify-content:center;align-items:center;
background:#0f172a;color:#fff;font-family:-apple-system,Segoe UI,Roboto,sans-serif;text-align:center">
<div style="font-size:64px;font-weight:800;letter-spacing:-1px">{title}</div>
<div style="font-size:28px;color:#cbd5e1;margin-top:18px;max-width:1000px;line-height:1.4">{sub}</div>
</body></html>
"""


def scene(page, caption, secs, scroll_to=None, highlight=None):
    if scroll_to:
        page.locator(scroll_to).first.scroll_into_view_if_needed()
        page.evaluate("(s) => document.querySelector(s).scrollIntoView({behavior:'smooth', block:'center'})", scroll_to)
        time.sleep(0.8)
    if highlight:
        page.evaluate(HIGHLIGHT_JS, highlight)
    page.evaluate(CAPTION_JS, caption)
    time.sleep(secs)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 1280, "height": 720},
                              record_video_dir=OUT, record_video_size={"width": 1280, "height": 720})
    page = ctx.new_page()

    page.set_content(CARD.format(title="PromptLens",
                                 sub="Cloud vs Raspberry Pi LLM benchmark<br>gpt-4o-mini in the cloud &nbsp;vs&nbsp; "
                                     "qwen2.5:0.5b on a 1 GB Raspberry Pi 3B+"))
    time.sleep(6)

    page.goto(f"{BASE}/dashboard?run_id=2", wait_until="networkidle")
    time.sleep(1)
    scene(page, "Same 20 prompts, two models: a tiny model on a Raspberry Pi and a cloud model. "
                "PromptLens scores every answer automatically.", 9, highlight="table:first-of-type tr:nth-child(2), "
                "table:first-of-type tr:nth-child(3)")
    scene(page, "Quality: on this JSON-extraction suite the cloud model gets 20/20, the Pi model 10/20.", 8,
          scroll_to=".card:nth-child(1)", highlight=".grid .card:nth-child(1)")
    scene(page, "Speed: the Pi takes ~11 s per answer; the cloud answers in under 1 s (p50 and p95 latency).", 8,
          highlight=".grid .card:nth-child(2)")
    scene(page, "Cost: the Pi is free per prompt and private. The cloud costs about 2 cents per 1,000 prompts.", 8,
          scroll_to=".grid .card:nth-child(4)", highlight=".grid .card:nth-child(4)")
    scene(page, "Hardware: while it thinks, PromptLens reads the Pi's temperature and memory over SSH. "
                "It climbs past 80 °C, where the Pi slows itself down.", 10, scroll_to=".grid .card:nth-child(5)",
          highlight=".grid .card:nth-child(5)")

    page.goto(f"{BASE}/dashboard?run_id=1", wait_until="networkidle")
    time.sleep(1)
    page.evaluate("""() => {
      const tables = document.querySelectorAll('table');
      const t = tables[tables.length - 1];
      [...t.querySelectorAll('tr')].slice(1).forEach(r => {
        if (!r.textContent.includes('eight days')) r.style.display = 'none';
        else { r.style.background = '#fff7ed'; r.style.outline = '3px solid #f97316'; }
      });
      t.previousElementSibling.textContent = 'Per-case results: one question, both models';
      document.body.style.paddingBottom = '500px';
      t.scrollIntoView({block: 'center'});
    }""")
    time.sleep(1)
    page.evaluate(CAPTION_JS, "Every answer is kept. Asked “Does a week have eight days?”, "
                              "the Pi model said <b>Yes</b>. The cloud model said <b>No</b>.")
    time.sleep(10)

    page.goto(f"{BASE}/dashboard?run_id=3", wait_until="networkidle")
    time.sleep(1)
    scene(page, "Best fit for the Pi: answering from a given passage. 0.93 vs 1.00, at $0 and with no data "
                "leaving the device.", 9, highlight="table:first-of-type tr:nth-child(2)")

    page.set_content(CARD.format(title="github.com/mandira0002/promptlens",
                                 sub="FastAPI · PostgreSQL · Ollama · Plotly · Docker Compose · GitHub Actions"))
    time.sleep(6)
    video = page.video
    ctx.close()
    browser.close()
    print(video.path())
