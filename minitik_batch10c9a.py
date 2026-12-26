from pathlib import Path
from datetime import datetime
import shutil
import sys

ROOT = Path.cwd()
HTML = ROOT / "templates/story_studio.html"
JS = ROOT / "static/story_photo_editor.js"

if not HTML.exists() or not JS.exists():
    sys.exit("ERROR: Story Studio files not found.")

html = HTML.read_text()
js = JS.read_text()

old_video = """    <section id="story-video-review" class="editor-section" hidden>
        <strong>Final video story preview</strong>
        <video id="story-video-preview" class="studio-preview"
               controls playsinline></video>

        <button type="button" id="publish-video-story"
                class="export-photo">
            Publish video story
        </button>

        <p id="video-publish-status" class="studio-note"
           aria-live="polite"></p>
    </section>"""

new_video = """    <section id="story-video-review" class="video-studio" hidden>
        <div class="video-studio-heading">
            <div>
                <span class="studio-eyebrow">MINITIK CREATOR TOOLS</span>
                <h2>Video editor</h2>
                <p>Shape your story and review it before publishing.</p>
            </div>
            <span class="video-live-pill"><i></i> EDIT MODE</span>
        </div>

        <div class="video-preview-shell">
            <div class="video-preview-top">
                <span><i class="preview-dot"></i> PREVIEW</span>
                <span class="preview-format">VERTICAL STORY</span>
            </div>
            <div class="video-preview-stage">
                <video id="story-video-preview" class="studio-preview"
                       controls playsinline></video>
                <div id="video-text-overlay" class="video-text-overlay"
                     hidden></div>
            </div>
            <p class="preview-hint">
                Preview adjustments help you review your video. They are not
                yet applied to the exported file.
            </p>
        </div>

        <div class="video-tools-heading">
            <div>
                <span class="studio-eyebrow">MAKE IT YOURS</span>
                <h3>Preview adjustments</h3>
            </div>
            <span class="tools-caption">LIVE PREVIEW</span>
        </div>

        <div class="video-control-grid">
            <label class="video-control-card">
                <span class="control-label">Visual filter</span>
                <select id="video-filter" class="video-control-input">
                    <option value="none">Original</option>
                    <option value="grayscale">Mono</option>
                    <option value="sepia">Warm</option>
                    <option value="contrast">Contrast</option>
                    <option value="vivid">Vivid</option>
                </select>
            </label>

            <label class="video-control-card">
                <span class="control-label">
                    Brightness <output id="video-brightness-value">100%</output>
                </span>
                <input id="video-brightness" class="video-range"
                       type="range" min="50" max="150" value="100">
            </label>

            <label class="video-control-card">
                <span class="control-label">Playback speed</span>
                <select id="video-speed" class="video-control-input">
                    <option value="0.5">0.5× Slow</option>
                    <option value="0.75">0.75×</option>
                    <option value="1" selected>1× Normal</option>
                    <option value="1.25">1.25×</option>
                    <option value="1.5">1.5×</option>
                    <option value="2">2× Fast</option>
                </select>
            </label>

            <label class="video-control-card video-mute-card">
                <span>
                    <span class="control-label">Preview sound</span>
                    <small>Mute video playback</small>
                </span>
                <input id="video-mute" type="checkbox">
            </label>

            <label class="video-control-card video-text-card">
                <span class="control-label">Story text overlay</span>
                <input id="video-overlay-input" class="video-control-input"
                       type="text" maxlength="80"
                       placeholder="Add a short message...">
            </label>
        </div>

        <div class="video-action-row">
            <button type="button" id="reset-video-preview"
                    class="video-reset-button">Reset preview</button>
            <span class="video-original-note">
                Original video remains unchanged
            </span>
        </div>

        <button type="button" id="publish-video-story"
                class="export-photo video-publish-button">
            <span>Publish original video</span>
            <span aria-hidden="true">↗</span>
        </button>

        <p id="video-publish-status" class="studio-note"
           aria-live="polite"></p>
    </section>"""

if old_video not in html:
    sys.exit("ERROR: Existing video section did not match. No files changed.")

css = r"""
/* MiniTik Creator Studio modern interface */
.story-studio {
    max-width: 760px;
    padding: 24px 16px 110px;
    background:
        radial-gradient(ellipse at 50% -18%, rgba(124,58,237,.16), transparent 48%),
        #080910;
}
.studio-header {
    padding: 8px 2px 18px;
    border-bottom: 1px solid rgba(148,163,184,.13);
}
.studio-header h1 {
    font-size: 21px;
    font-weight: 850;
    letter-spacing: -.6px;
}
.studio-header > span {
    color: #a78bfa;
    font-size: 11px;
    font-weight: 900;
    letter-spacing: 1.5px;
}
.studio-back {
    padding: 9px 12px;
    border: 1px solid rgba(148,163,184,.18);
    border-radius: 12px;
    background: rgba(255,255,255,.035);
}
.studio-select {
    position: relative;
    overflow: hidden;
    padding: 27px 18px;
    border: 1px dashed rgba(167,139,250,.55);
    border-radius: 20px;
    background: linear-gradient(135deg,rgba(124,58,237,.13),rgba(34,211,238,.045));
    box-shadow: inset 0 1px rgba(255,255,255,.045);
}
.studio-select strong { font-size: 16px; }
.studio-select p { margin: 7px 0 0; color: #a5acc0; font-size: 13px; }
.editor-section {
    padding: 17px;
    border: 1px solid rgba(148,163,184,.14);
    border-radius: 17px;
    background: linear-gradient(145deg,#151725,#10121d);
    box-shadow: 0 12px 35px rgba(0,0,0,.18);
}
.editor-tools button, #photo-filter, #photo-text {
    border: 1px solid rgba(148,163,184,.2);
    border-radius: 11px;
    background: #202337;
    color: #f7f7ff;
}
.export-photo {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 12px;
    border: 0;
    border-radius: 14px;
    background: linear-gradient(100deg,#7c3aed,#5b5cf0 55%,#0891b2);
    color: #fff;
    box-shadow: 0 9px 25px rgba(109,40,217,.24);
    cursor: pointer;
    transition: transform .18s ease, filter .18s ease, opacity .18s ease;
}
.export-photo:active { transform: scale(.985); }
.export-photo:disabled { opacity: .55; cursor: wait; }

.video-studio[hidden] { display:none; }
.video-studio {
    margin-top: 22px;
    padding: 18px;
    border: 1px solid rgba(167,139,250,.2);
    border-radius: 23px;
    background:
        radial-gradient(ellipse at 100% 0%,rgba(8,145,178,.09),transparent 38%),
        linear-gradient(150deg,#141626,#0d101a 72%);
    box-shadow: 0 22px 60px rgba(0,0,0,.3);
}
.video-studio-heading, .video-tools-heading, .video-action-row,
.video-preview-top, .control-label {
    display:flex;
    align-items:center;
    justify-content:space-between;
    gap:12px;
}
.video-studio-heading { margin-bottom:17px; align-items:flex-start; }
.video-studio-heading h2 {
    margin:5px 0 4px;
    font-size:23px;
    letter-spacing:-.7px;
}
.video-studio-heading p {
    margin:0;
    color:#9ca3b8;
    font-size:12px;
    line-height:1.5;
}
.studio-eyebrow {
    color:#a78bfa;
    font-size:9px;
    font-weight:900;
    letter-spacing:1.6px;
}
.video-live-pill {
    display:flex;
    align-items:center;
    gap:7px;
    padding:7px 10px;
    border:1px solid rgba(34,211,238,.2);
    border-radius:30px;
    background:rgba(8,145,178,.1);
    color:#67e8f9;
    font-size:9px;
    font-weight:850;
    letter-spacing:.8px;
    white-space:nowrap;
}
.video-live-pill i, .preview-dot {
    width:7px;
    height:7px;
    display:inline-block;
    border-radius:50%;
    background:#22d3ee;
    box-shadow:0 0 10px rgba(34,211,238,.7);
}
.video-preview-shell {
    padding:10px;
    border:1px solid rgba(148,163,184,.15);
    border-radius:18px;
    background:#090b13;
}
.video-preview-top {
    padding:4px 4px 10px;
    color:#aeb5c9;
    font-size:9px;
    font-weight:900;
    letter-spacing:1px;
}
.video-preview-top > span:first-child {
    display:flex;
    align-items:center;
    gap:8px;
}
.preview-format { color:#7c849b; }
.video-preview-stage {
    position:relative;
    overflow:hidden;
    min-height:190px;
    border-radius:13px;
    background:
        radial-gradient(ellipse at 50% 40%,rgba(124,58,237,.13),transparent 60%),
        #03040a;
}
.video-preview-stage .studio-preview {
    display:none;
    width:100%;
    max-height:58dvh;
    min-height:190px;
    margin:0;
    border-radius:13px;
    object-fit:contain;
}
.video-text-overlay {
    position:absolute;
    left:7%;
    right:7%;
    bottom:15%;
    z-index:2;
    color:#fff;
    text-align:center;
    font-size:clamp(18px,5vw,30px);
    font-weight:900;
    line-height:1.2;
    overflow-wrap:anywhere;
    white-space:pre-wrap;
    text-shadow:0 2px 5px #000,0 3px 16px #000;
    pointer-events:none;
}
.video-text-overlay[hidden] { display:none; }
.preview-hint {
    margin:10px 4px 2px;
    color:#788197;
    font-size:10px;
    line-height:1.5;
}
.video-tools-heading { margin:22px 1px 12px; }
.video-tools-heading h3 { margin:4px 0 0; font-size:16px; }
.tools-caption {
    color:#7c849b;
    font-size:9px;
    font-weight:800;
    letter-spacing:1px;
}
.video-control-grid {
    display:grid;
    grid-template-columns:repeat(2,minmax(0,1fr));
    gap:10px;
}
.video-control-card {
    display:flex;
    flex-direction:column;
    justify-content:center;
    gap:12px;
    min-width:0;
    min-height:82px;
    padding:13px;
    border:1px solid rgba(148,163,184,.13);
    border-radius:15px;
    background:rgba(255,255,255,.035);
}
.control-label {
    color:#e6e8f2;
    font-size:11px;
    font-weight:750;
}
.control-label output {
    color:#67e8f9;
    font-variant-numeric:tabular-nums;
}
.video-control-input {
    width:100%;
    min-width:0;
    padding:11px 10px;
    border:1px solid rgba(148,163,184,.2);
    border-radius:10px;
    outline:none;
    background:#1b1e2e;
    color:#f8fafc;
    font-size:12px;
}
.video-control-input:focus {
    border-color:#8b5cf6;
    box-shadow:0 0 0 3px rgba(139,92,246,.13);
}
.video-range { width:100%; accent-color:#8b5cf6; }
.video-mute-card { flex-direction:row; align-items:center; }
.video-mute-card small {
    display:block;
    margin-top:5px;
    color:#7f879c;
    font-size:10px;
}
.video-mute-card input {
    width:19px;
    height:19px;
    accent-color:#8b5cf6;
}
.video-text-card { grid-column:1/-1; }
.video-action-row { margin:13px 2px 0; }
.video-reset-button {
    padding:9px 12px;
    border:1px solid rgba(167,139,250,.28);
    border-radius:10px;
    background:rgba(124,58,237,.1);
    color:#c4b5fd;
    font-size:11px;
    font-weight:750;
}
.video-original-note {
    color:#788197;
    font-size:9px;
    text-align:right;
}
.video-publish-button { margin-top:17px; min-height:50px; }
#video-publish-status { min-height:18px; }
@media (max-width:430px) {
    .video-studio { padding:14px; border-radius:19px; }
    .video-control-grid { gap:8px; }
    .video-control-card { padding:11px; }
    .video-studio-heading h2 { font-size:21px; }
}
"""

if "</style>" not in html:
    sys.exit("ERROR: CSS insertion point missing. No files changed.")

new_html = html.replace(old_video, new_video, 1)
new_html = new_html.replace("</style>", css + "\n</style>", 1)

js_anchor = "    document.querySelectorAll('[data-crop]').forEach(button => {"
js_add = """    // These controls change the local preview only, not the uploaded original.
    const videoFilter = document.getElementById('video-filter');
    const videoBrightness = document.getElementById('video-brightness');
    const videoBrightnessValue = document.getElementById('video-brightness-value');
    const videoSpeed = document.getElementById('video-speed');
    const videoMute = document.getElementById('video-mute');
    const videoOverlayInput = document.getElementById('video-overlay-input');
    const videoOverlay = document.getElementById('video-text-overlay');

    function updateVideoPreview() {
        if (!videoFilter || !videoBrightness) return;

        const effects = {
            none: 'none',
            grayscale: 'grayscale(1)',
            sepia: 'sepia(1)',
            contrast: 'contrast(1.25) saturate(.9)',
            vivid: 'saturate(1.45) contrast(1.08)'
        };

        video.style.filter =
            `brightness(${videoBrightness.value}%) ${effects[videoFilter.value] || 'none'}`;

        video.playbackRate = Number(videoSpeed.value || 1);
        video.muted = videoMute.checked;
        videoBrightnessValue.textContent = `${videoBrightness.value}%`;

        const caption = videoOverlayInput.value.trim();
        videoOverlay.textContent = caption;
        videoOverlay.hidden = !caption;
    }

    [videoFilter, videoBrightness, videoSpeed, videoMute, videoOverlayInput]
        .forEach(control => {
            if (!control) return;
            control.addEventListener('input', updateVideoPreview);
            control.addEventListener('change', updateVideoPreview);
        });

    document.getElementById('reset-video-preview').addEventListener('click', () => {
        videoFilter.value = 'none';
        videoBrightness.value = '100';
        videoSpeed.value = '1';
        videoMute.checked = false;
        videoOverlayInput.value = '';
        updateVideoPreview();
        document.getElementById('video-publish-status').textContent =
            'Preview settings have been reset.';
    });

"""

if js_anchor not in js:
    sys.exit("ERROR: JavaScript insertion point missing. No files changed.")

new_js = js.replace(js_anchor, js_add + js_anchor, 1)

reset_anchor = "            video.src = objectUrl;\n            video.style.display = 'block';"
reset_new = """            video.src = objectUrl;
            video.style.display = 'block';
            videoFilter.value = 'none';
            videoBrightness.value = '100';
            videoSpeed.value = '1';
            videoMute.checked = false;
            videoOverlayInput.value = '';
            updateVideoPreview();"""

if reset_anchor not in new_js:
    sys.exit("ERROR: Video selection anchor missing. No files changed.")

new_js = new_js.replace(reset_anchor, reset_new, 1)

backup = ROOT / "backups" / (
    "story_studio_modernize_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup.mkdir(parents=True, exist_ok=False)
shutil.copy2(HTML, backup / HTML.name)
shutil.copy2(JS, backup / JS.name)

try:
    HTML.write_text(new_html)
    JS.write_text(new_js)
except Exception as exc:
    shutil.copy2(backup / HTML.name, HTML)
    shutil.copy2(backup / JS.name, JS)
    sys.exit("ERROR: Patch failed; originals restored: " + str(exc))

checks = {
    "modern video workspace": 'class="video-studio"' in new_html,
    "video filter": 'id="video-filter"' in new_html,
    "video brightness": 'id="video-brightness"' in new_html,
    "video speed": 'id="video-speed"' in new_html,
    "video mute": 'id="video-mute"' in new_html,
    "video text overlay": 'id="video-overlay-input"' in new_html,
    "reset preview": "reset-video-preview').addEventListener" in new_js,
    "video publish button preserved": 'id="publish-video-story"' in new_html,
    "video publish handler preserved": "publish-video-story').addEventListener" in new_js,
    "photo editor preserved": 'id="photo-editor"' in new_html and 'id="publish-edited-story"' in new_html,
    "preview-only disclosure": "Preview adjustments help you review your video" in new_html
}

print("========== BATCH 10C9A VERIFICATION ==========")
print("Backup:", backup)
for name, passed in checks.items():
    print(("PASS: " if passed else "FAIL: ") + name)

if not all(checks.values()):
    shutil.copy2(backup / HTML.name, HTML)
    shutil.copy2(backup / JS.name, JS)
    sys.exit("Verification failed. Original files restored.")

print("BATCH 10C9A APPLIED SUCCESSFULLY")
