from pathlib import Path
import shutil
import time

path = Path("static/video_editor.js")

if not path.exists():
    raise SystemExit("STOP: video_editor.js not found.")

source = path.read_text()

heading = '<h3 style="margin:0 0 14px;">Trim video</h3>'
pos = source.find(heading)

if pos < 0:
    raise SystemExit("STOP: Trim heading not found.")

start = source.rfind("<div style=", 0, pos)
paragraph_end = source.find("</p>", pos)

if start < 0 or paragraph_end < 0:
    raise SystemExit("STOP: Could not locate trim section.")

end = source.find("</div>", paragraph_end)

if end < 0:
    raise SystemExit("STOP: Trim section ending not found.")

end += len("</div>")

new_section = '''<style>
.minitik-trim-panel{margin-top:18px;padding:15px;background:#181818;border-radius:12px;}
.minitik-trim-track{position:relative;height:46px;margin:18px 2px 10px;background:#343434;border-radius:9px;}
.minitik-trim-selected{position:absolute;top:0;bottom:0;left:0;width:100%;background:rgba(32,201,151,.24);border-left:3px solid #20c997;border-right:3px solid #20c997;border-radius:7px;pointer-events:none;}
.minitik-trim-range{position:absolute;left:0;top:0;width:100%;height:46px;margin:0;background:none;appearance:none;-webkit-appearance:none;pointer-events:none;}
.minitik-trim-range::-webkit-slider-runnable-track{height:46px;background:transparent;}
.minitik-trim-range::-moz-range-track{height:46px;background:transparent;}
.minitik-trim-range::-webkit-slider-thumb{-webkit-appearance:none;appearance:none;width:17px;height:46px;border:3px solid #fff;border-radius:7px;background:#20c997;box-shadow:0 1px 5px #000;pointer-events:auto;cursor:ew-resize;}
.minitik-trim-range::-moz-range-thumb{width:11px;height:40px;border:3px solid #fff;border-radius:7px;background:#20c997;box-shadow:0 1px 5px #000;pointer-events:auto;cursor:ew-resize;}
.minitik-trim-times{display:flex;justify-content:space-between;gap:10px;color:#aaa;font-size:12px;}
.minitik-trim-values{display:flex;justify-content:space-between;gap:12px;margin-top:14px;font-size:13px;}
.minitik-trim-values span:last-child{text-align:right;color:#20c997;}
</style>
<div class="minitik-trim-panel">
    <h3 style="margin:0 0 8px;">Trim video</h3>
    <p style="margin:0;color:#aaa;font-size:12px;">Drag either handle to choose the part you want to keep.</p>
    <div class="minitik-trim-track">
        <div id="trim-selection" class="minitik-trim-selected"></div>
        <input id="trim-start" class="minitik-trim-range" type="range" min="0" max="0" value="0" step="0.1" aria-label="Trim start">
        <input id="trim-end" class="minitik-trim-range" type="range" min="0" max="0" value="0" step="0.1" aria-label="Trim end">
    </div>
    <div class="minitik-trim-times">
        <span>0:00</span>
        <span id="trim-total-duration">0:00</span>
    </div>
    <div class="minitik-trim-values">
        <span>START: <strong id="trim-start-value">0:00</strong></span>
        <span>END: <strong id="trim-end-value">0:00</strong></span>
    </div>
    <p id="trim-duration" style="color:#20c997;font-size:13px;margin:12px 0 0;">Selected duration: 0:00</p>
</div>'''

updated = source[:start] + new_section + source[end:]

old_refs = """    const trimDuration = editor.querySelector('#trim-duration');
    const speedControl = editor.querySelector('#video-speed');"""

new_refs = """    const trimDuration = editor.querySelector('#trim-duration');
    const trimSelection = editor.querySelector('#trim-selection');
    const trimTotalDuration = editor.querySelector('#trim-total-duration');
    const speedControl = editor.querySelector('#video-speed');"""

if old_refs not in updated:
    raise SystemExit("STOP: Trim references not found.")

updated = updated.replace(old_refs, new_refs, 1)

function_start = updated.find("    function updateTrimDisplay() {")
function_end = updated.find(
    "    function validateTrim(changed) {",
    function_start
)

if function_start < 0 or function_end < 0:
    raise SystemExit("STOP: Trim display function not found.")

new_function = """    function updateTrimDisplay() {
        const start = Number(trimStart.value);
        const end = Number(trimEnd.value);
        const duration = Number(video.duration) || 0;

        const left = duration ? (start / duration) * 100 : 0;
        const width = duration ? ((end - start) / duration) * 100 : 0;

        trimStartValue.textContent = formatTime(start);
        trimEndValue.textContent = formatTime(end);

        trimDuration.textContent =
            `Selected duration: ${formatTime(Math.max(0, end - start))}`;

        trimTotalDuration.textContent = formatTime(duration);

        trimSelection.style.left =
            Math.max(0, Math.min(100, left)) + '%';

        trimSelection.style.width =
            Math.max(0, Math.min(100, width)) + '%';
    }

"""

updated = updated[:function_start] + new_function + updated[function_end:]

if "trimTotalDuration.textContent = formatTime(duration);" not in updated:
    raise SystemExit("STOP: Timeline duration update missing.")

backup = path.with_name(
    "video_editor_before_tiktok_timeline_" + str(int(time.time())) + ".js"
)

shutil.copy2(path, backup)
path.write_text(updated)

print("SUCCESS: TikTok-style timeline installed.")
print("Backup created:", backup)
