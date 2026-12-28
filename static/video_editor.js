(function () {
    const input = document.querySelector('#gallery-file');
    if (!input) return;

    const form = input.closest('form');
    const photoEditor = document.querySelector('#photo-editor');
    const coverInput = document.querySelector('#video-cover-file');

    if (!form || !photoEditor) return;

    let previewUrl = null;
    let coverPreviewUrl = null;
    let exportedFileReady = false;
    let exporting = false;
    let exportCancelled = false;

    const editor = document.createElement('section');
    editor.id = 'video-editor';
    editor.className = 'photo-editor';

    editor.innerHTML = `
        <div class="editor-heading">MiniTik Video Studio</div>

        <video id="video-preview"
            controls
            playsinline
            preload="metadata"
            style="width:100%;max-height:420px;background:#080808;border-radius:13px;">
        </video>

        <div id="video-information"
            style="color:#bbb;font-size:13px;margin-top:12px;">
            Select a video to begin editing.
        </div>


        <div id="minitik-video-text-studio"
             style="margin-top:14px;padding:15px;background:#181818;border-radius:12px;">
            <h3 style="margin:0 0 8px;">Text Studio</h3>
            <p style="color:#aaa;font-size:12px;margin:0 0 12px;">
                Add captions, position them on your video and choose when each one appears.
                Text will be included in the exported video.
            </p>

            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px;">
                <button type="button" id="mt-video-add-text"
                    style="flex:1;padding:11px;border:0;border-radius:9px;background:#ff0050;color:white;font-weight:bold;">
                    + Add text
                </button>
                <button type="button" id="mt-video-remove-text"
                    style="padding:11px;border:1px solid #555;border-radius:9px;background:#292929;color:white;">
                    Remove selected
                </button>
            </div>

            <div id="mt-video-text-layers"
                 style="display:flex;gap:7px;flex-wrap:wrap;margin-bottom:12px;">
            </div>

            <div id="mt-video-text-controls"
                 style="padding:12px;background:#222;border-radius:10px;">
                <label style="display:block;font-size:12px;color:#bbb;margin-bottom:6px;">
                    Text
                </label>
                <textarea id="mt-video-text-content" rows="2" maxlength="300"
                    placeholder="Write something..."
                    style="box-sizing:border-box;width:100%;padding:11px;border:1px solid #444;border-radius:8px;background:#111;color:white;resize:vertical;"></textarea>

                <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px;">
                    <label style="font-size:12px;color:#bbb;">
                        Text colour
                        <input id="mt-video-text-color" type="color" value="#ffffff"
                            style="display:block;width:100%;height:38px;margin-top:5px;">
                    </label>
                    <label style="font-size:12px;color:#bbb;">
                        Background
                        <input id="mt-video-text-bg" type="color" value="#000000"
                            style="display:block;width:100%;height:38px;margin-top:5px;">
                    </label>
                </div>

                <label style="display:flex;align-items:center;gap:8px;margin-top:12px;font-size:12px;">
                    <input id="mt-video-text-bg-enabled" type="checkbox">
                    Show text background
                </label>

                <label style="display:block;font-size:12px;color:#bbb;margin-top:14px;">
                    Text size: <strong id="mt-video-text-size-label">28</strong>
                </label>
                <input id="mt-video-text-size" type="range" min="14" max="64" value="28"
                    style="width:100%;">

                <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px;">
                    <label style="font-size:12px;color:#bbb;">
                        Font
                        <select id="mt-video-text-font"
                            style="display:block;width:100%;padding:10px;margin-top:5px;background:#111;color:white;border:1px solid #444;border-radius:8px;">
                            <option value="Arial">Modern</option>
                            <option value="Georgia">Serif</option>
                            <option value="Impact">Bold</option>
                            <option value="monospace">Typewriter</option>
                        </select>
                    </label>
                    <label style="font-size:12px;color:#bbb;">
                        Alignment
                        <select id="mt-video-text-align"
                            style="display:block;width:100%;padding:10px;margin-top:5px;background:#111;color:white;border:1px solid #444;border-radius:8px;">
                            <option value="center">Center</option>
                            <option value="left">Left</option>
                            <option value="right">Right</option>
                        </select>
                    </label>
                </div>

                <label style="display:flex;align-items:center;gap:8px;margin-top:12px;font-size:12px;">
                    <input id="mt-video-text-bold" type="checkbox" checked>
                    Bold text
                </label>

                <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:15px;">
                    <label style="font-size:12px;color:#bbb;">
                        Appears at (seconds)
                        <input id="mt-video-text-start" type="number" min="0" step="0.1" value="0"
                            style="box-sizing:border-box;width:100%;padding:10px;margin-top:5px;background:#111;color:white;border:1px solid #444;border-radius:8px;">
                    </label>
                    <label style="font-size:12px;color:#bbb;">
                        Disappears at (seconds)
                        <input id="mt-video-text-end" type="number" min="0.1" step="0.1" value="10"
                            style="box-sizing:border-box;width:100%;padding:10px;margin-top:5px;background:#111;color:white;border:1px solid #444;border-radius:8px;">
                    </label>
                </div>

                <p style="font-size:11px;color:#888;margin:10px 0 0;">
                    Drag text directly on the video preview to change its position.
                </p>
            </div>

            <p id="mt-video-text-status"
               style="font-size:12px;color:#20c997;margin:10px 0 0;">
                No text layers added yet.
            </p>
        </div>

        <style>
.minitik-trim-filmstrip{
            display:flex;
            width:100%;
            height:64px;
            overflow:hidden;
            border-radius:9px;
            background:#292929;
            gap:2px;
            margin:14px 0 8px;
        }
        .minitik-trim-filmstrip img{
            flex:1;
            min-width:0;
            height:64px;
            object-fit:cover;
            background:#383838;
        }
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
    <div id="trim-filmstrip" class="minitik-trim-filmstrip"
         aria-label="Video thumbnail timeline"></div>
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
</div>

        <div style="margin-top:14px;padding:15px;background:#181818;border-radius:12px;">
            <h3 style="margin:0 0 12px;">Playback speed</h3>

            <select id="video-speed"
                style="width:100%;padding:10px;border-radius:8px;background:#292929;color:white;">
                <option value="0.5">0.5× Slow</option>
                <option value="1" selected>1× Normal</option>
                <option value="1.5">1.5× Fast</option>
                <option value="2">2× Fast</option>
            </select>
        </div>


        <div id="minitik-audio-mixer" style="margin-top:14px;padding:15px;background:#181818;border-radius:12px;">
            <h3 style="margin:0 0 14px;">Audio Studio</h3>

            <div id="minitik-library-panel"
                 style="margin:0 0 15px;padding:12px;background:#202020;border-radius:10px;">
                <button type="button" id="minitik-library-open"
                        style="width:100%;padding:12px;border:0;border-radius:8px;background:#ff0050;color:white;font-weight:bold;">
                    Browse MiniTik sounds
                </button>
                <div id="minitik-library-content" style="display:none;margin-top:12px;">
                    <input id="minitik-library-search" type="search"
                           placeholder="Search sounds or artists..."
                           style="box-sizing:border-box;width:100%;padding:11px;border-radius:8px;border:1px solid #444;background:#111;color:white;">
                    <div id="minitik-library-categories"
                         style="display:flex;gap:7px;overflow-x:auto;padding:12px 0;">
                    </div>
                    <div id="minitik-library-results"></div>
                    <p id="minitik-library-message"
                       style="font-size:12px;color:#aaa;">Loading sounds...</p>
                </div>
            </div>


            <div style="margin-bottom:16px;">
                <label for="minitik-original-volume" style="display:block;margin-bottom:8px;">
                    Original video sound:
                    <strong id="minitik-original-volume-label">100%</strong>
                </label>
                <input id="minitik-original-volume" type="range" min="0" max="100" value="100" style="width:100%;">
            </div>

            <div style="border-top:1px solid #383838;padding-top:14px;">
                <label for="minitik-music-file" style="display:block;margin-bottom:8px;font-weight:600;">
                    Add music or sound
                </label>
                <input id="minitik-music-file" type="file" accept="audio/*" style="width:100%;">

                <p id="minitik-music-name" style="font-size:13px;color:#bbb;margin:8px 0 14px;">
                    No music selected
                </p>

                <label for="minitik-music-volume" style="display:block;margin-bottom:8px;">
                    Added music volume:
                    <strong id="minitik-music-volume-label">65%</strong>
                </label>
                <input id="minitik-music-volume" type="range" min="0" max="100" value="65" style="width:100%;">
            </div>

            <p id="minitik-audio-status" style="font-size:12px;color:#aaa;margin:12px 0 0;">
                Original sound and added music can play together.
            </p>
        </div>
<div style="margin-top:14px;padding:15px;background:#181818;border-radius:12px;">
            <h3 style="margin:0 0 12px;">Video cover</h3>

            <button type="button" id="capture-video-cover"
                style="width:100%;padding:12px;border:0;border-radius:9px;">
                Use this frame as cover
            </button>

            <p id="cover-status" style="color:#bbb;font-size:13px;">
                Pause or scrub to your preferred frame, then capture it.
            </p>

            <img id="cover-preview" alt="Selected video cover"
                style="display:none;width:100%;max-height:260px;object-fit:contain;border-radius:10px;">
        </div>

        <div style="margin-top:14px;padding:15px;background:#181818;border-radius:12px;">
            <h3 style="margin:0 0 12px;">Export edited video</h3>

            <div style="height:9px;background:#333;border-radius:10px;overflow:hidden;">
                <div id="video-export-progress"
                    style="height:100%;width:0%;background:#20c997;transition:width .15s;">
                </div>
            </div>

            <p id="video-export-status"
                style="color:#bbb;font-size:13px;margin-top:10px;">
                Your edited video will be exported when you tap Share Post.
            </p>
        </div>
    `;

    // MiniTik video editor entry button.
    const editorLauncher = document.createElement('div');
    editorLauncher.id = 'minitik-video-editor-launcher';
    editorLauncher.hidden = true;
    editorLauncher.style.cssText =
        'margin:14px 0;padding:14px;border:1px solid #343744;' +
        'border-radius:16px;background:#151923;';

    const launcherButton = document.createElement('button');
    launcherButton.type = 'button';
    launcherButton.textContent = '✂  Edit video';
    launcherButton.style.cssText =
        'width:100%;min-height:49px;border:0;border-radius:12px;' +
        'background:linear-gradient(110deg,#ff245f,#d90049);' +
        'color:white;font-size:15px;font-weight:900;';

    const launcherHint = document.createElement('p');
    launcherHint.textContent =
        'Open the full-screen studio to add text, crop, trim and edit audio.';
    launcherHint.style.cssText =
        'margin:9px 0 0;color:#aab1c2;font-size:12px;text-align:center;';

    editorLauncher.appendChild(launcherButton);
    editorLauncher.appendChild(launcherHint);

    photoEditor.insertAdjacentElement('afterend', editorLauncher);
    editorLauncher.insertAdjacentElement('afterend', editor);

    // Full-screen studio appearance.
    const fullscreenStyle = document.createElement('style');
    fullscreenStyle.id = 'minitik-fullscreen-video-studio-style';
    fullscreenStyle.textContent = `
        #minitik-video-editor-launcher button {
            cursor:pointer;
        }

        #video-editor.minitik-video-fullscreen {
            display:block !important;
            position:fixed !important;
            inset:0 !important;
            z-index:99999 !important;
            width:100% !important;
            height:100vh !important;
            height:100dvh !important;
            max-height:100vh !important;
            max-height:100dvh !important;
            box-sizing:border-box !important;
            margin:0 !important;
            padding:12px 12px 30px !important;
            overflow-x:hidden !important;
            overflow-y:auto !important;
            border:0 !important;
            border-radius:0 !important;
            background:#090b12 !important;
            color:#f5f6fb !important;
            overscroll-behavior:contain;
            -webkit-overflow-scrolling:touch;
        }

        #video-editor .minitik-studio-topbar {
            position:sticky;
            top:-12px;
            z-index:100;
            display:flex;
            align-items:center;
            justify-content:space-between;
            gap:10px;
            margin:-12px -12px 14px;
            padding:12px;
            padding-top:max(12px, env(safe-area-inset-top));
            background:rgba(9,11,18,.97);
            border-bottom:1px solid #292d3a;
        }

        #video-editor .minitik-studio-topbar button {
            min-height:40px;
            padding:8px 14px;
            border:1px solid #34394a;
            border-radius:11px;
            background:#1a1e29;
            color:white;
            font-size:13px;
            font-weight:800;
        }

        #video-editor .minitik-studio-topbar .minitik-studio-done {
            border:0;
            background:linear-gradient(110deg,#ff245f,#d90049);
        }

        #video-editor .minitik-studio-title {
            min-width:0;
            text-align:center;
            font-size:15px;
            font-weight:900;
        }

        #video-editor > .editor-heading {
            display:none !important;
        }

        #video-editor #video-preview {
            display:block;
            width:100%;
            max-height:36vh !important;
            object-fit:contain;
            background:#03040a !important;
            border-radius:13px;
        }

        #video-editor .mt-crop-workspace {
            margin:10px 0 !important;
            padding:10px !important;
        }

        #video-editor .mt-crop-canvas {
            max-height:48vh !important;
        }

        #video-editor #minitik-video-text-studio {
            margin-top:12px !important;
        }

        @media (max-width:420px) {
            #video-editor.minitik-video-fullscreen {
                padding-left:10px !important;
                padding-right:10px !important;
            }

            #video-editor .minitik-studio-topbar {
                margin-left:-10px;
                margin-right:-10px;
                padding-left:10px;
                padding-right:10px;
            }
        }
    `;
    document.head.appendChild(fullscreenStyle);

    // Keep the editor inside the upload form while presenting it full-screen.
    const studioTopbar = document.createElement('div');
    studioTopbar.className = 'minitik-studio-topbar';
    studioTopbar.innerHTML =
        '<button type="button" class="minitik-studio-back">‹ Back</button>' +
        '<div class="minitik-studio-title">MiniTik Studio</div>' +
        '<button type="button" class="minitik-studio-done">Done ✓</button>';

    editor.insertBefore(studioTopbar, editor.firstChild);

    function closeFullscreenStudio() {
        editor.classList.remove('visible', 'minitik-video-fullscreen');
    }

    function openFullscreenStudio() {
        editor.classList.add('visible', 'minitik-video-fullscreen');
    }

    launcherButton.addEventListener('click', openFullscreenStudio);
    studioTopbar.querySelector('.minitik-studio-back')
        .addEventListener('click', closeFullscreenStudio);
    studioTopbar.querySelector('.minitik-studio-done')
        .addEventListener('click', closeFullscreenStudio);

    const video = editor.querySelector('#video-preview');
    video.crossOrigin = 'anonymous';

    const videoTextLayers = [];
    let selectedVideoTextId = null;
    let nextVideoTextId = 1;

    window.minitikPostCropper = window.MiniTikCropper.attach(video, {
        getTextLayers: function () {
            return videoTextLayers;
        }
    });

    // Use the cropper's crop-aligned text preview overlay.
    const videoTextOverlay = window.minitikPostCropper.textOverlay;

    if (!videoTextOverlay) {
        throw new Error('Video text preview overlay could not be initialized.');
    }

    const trimStart = editor.querySelector('#trim-start');
    const trimEnd = editor.querySelector('#trim-end');
    const trimStartValue = editor.querySelector('#trim-start-value');
    const trimEndValue = editor.querySelector('#trim-end-value');
    const trimDuration = editor.querySelector('#trim-duration');
    const trimSelection = editor.querySelector('#trim-selection');
    const trimTotalDuration = editor.querySelector('#trim-total-duration');
    const speedControl = editor.querySelector('#video-speed');
    const information = editor.querySelector('#video-information');

    // MiniTik Video Text Studio controls.
    const textAddButton = editor.querySelector('#mt-video-add-text');
    const textRemoveButton = editor.querySelector('#mt-video-remove-text');
    const textLayerList = editor.querySelector('#mt-video-text-layers');
    const textContent = editor.querySelector('#mt-video-text-content');
    const textColor = editor.querySelector('#mt-video-text-color');
    const textBackground = editor.querySelector('#mt-video-text-bg');
    const textBackgroundEnabled = editor.querySelector('#mt-video-text-bg-enabled');
    const textSize = editor.querySelector('#mt-video-text-size');
    const textSizeLabel = editor.querySelector('#mt-video-text-size-label');
    const textFont = editor.querySelector('#mt-video-text-font');
    const textAlign = editor.querySelector('#mt-video-text-align');
    const textBold = editor.querySelector('#mt-video-text-bold');
    const textStart = editor.querySelector('#mt-video-text-start');
    const textEnd = editor.querySelector('#mt-video-text-end');
    const textStatus = editor.querySelector('#mt-video-text-status');


    const textStudio = editor.querySelector('#minitik-video-text-studio');
    if (textStudio) {
        textStudio.style.background = 'linear-gradient(155deg,#191d27,#11141b)';
        textStudio.style.border = '1px solid #343744';
        textStudio.style.borderRadius = '18px';
        textStudio.style.boxShadow = '0 12px 30px rgba(0,0,0,.22)';
        textStudio.style.padding = '16px';

        const studioHeading = textStudio.querySelector('h3');
        if (studioHeading) {
            studioHeading.style.fontSize = '19px';
            studioHeading.style.fontWeight = '900';
            studioHeading.style.letterSpacing = '-.3px';
        }

        if (textAddButton) {
            textAddButton.style.background =
                'linear-gradient(110deg,#ff245f,#e6004c)';
            textAddButton.style.boxShadow =
                '0 5px 16px rgba(255,36,95,.2)';
            textAddButton.style.minHeight = '44px';
        }

        if (textRemoveButton) {
            textRemoveButton.style.minHeight = '44px';
            textRemoveButton.style.borderRadius = '11px';
        }

        if (textLayerList) {
            textLayerList.style.gap = '8px';
            textLayerList.style.padding = '3px 0';
        }
    }
// MiniTik compact Video Text Studio tabs.
    (function () {
        const controls = editor.querySelector('#mt-video-text-controls');
        const textLabel = textContent.previousElementSibling;
        const textGrid = textColor.parentElement.parentElement;
        const backgroundToggle = textBackgroundEnabled.parentElement;
        const sizeLabel = textSize.previousElementSibling;
        const fontGrid = textFont.parentElement.parentElement;
        const boldToggle = textBold.parentElement;
        const timingGrid = textStart.parentElement.parentElement;

        const tabBar = document.createElement('div');
        tabBar.style.cssText =
            'display:grid;grid-template-columns:repeat(4,minmax(0,1fr));' +
            'gap:6px;margin:13px 0 10px;padding:5px;' +
            'border:1px solid #343744;border-radius:14px;' +
            'background:#11141b;';

        const content = document.createElement('div');
        content.style.cssText =
            'padding:14px;background:linear-gradient(160deg,#202430,#171a22);' +
            'border:1px solid #343744;border-radius:15px;' +
            'box-shadow:0 8px 24px rgba(0,0,0,.18);';

        const sections = {};
        const buttons = {};

        ['Text', 'Style', 'Timing', 'Layers'].forEach(function (name) {
            const key = name.toLowerCase();
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = name;
            button.style.cssText =
                'min-width:0;padding:11px 3px;border:1px solid #343744;' +
                'border-radius:10px;background:#20232c;color:#cbd0dc;' +
                'font-size:12px;font-weight:800;letter-spacing:.1px;' +
                'transition:background .15s,border-color .15s,color .15s;';

            const section = document.createElement('div');
            section.style.display = 'none';

            button.addEventListener('click', function () {
                Object.keys(sections).forEach(function (item) {
                    sections[item].style.display =
                        item === key ? 'grid' : 'none';
                    buttons[item].style.background =
                        item === key ? '#d90046' : '#292929';
                    buttons[item].style.color =
                        item === key ? '#fff' : '#ddd';
                    buttons[item].style.borderColor =
                        item === key ? '#ff6b91' : '#444';
                });
            });

            buttons[key] = button;
            sections[key] = section;
            tabBar.appendChild(button);
        });

        sections.text.style.gap = '8px';
        sections.style.gap = '10px';
        sections.timing.style.gap = '8px';
        sections.layers.style.gap = '8px';

        sections.text.appendChild(textLabel);
        sections.text.appendChild(textContent);

        [
            textGrid,
            backgroundToggle,
            sizeLabel,
            textSize,
            fontGrid,
            boldToggle
        ].forEach(function (node) {
            sections.style.appendChild(node);
        });

        sections.timing.appendChild(timingGrid);

        sections.layers.appendChild(textLayerList);
        sections.layers.appendChild(textStatus);

        content.appendChild(sections.text);
        content.appendChild(sections.style);
        content.appendChild(sections.timing);
        content.appendChild(sections.layers);

        controls.insertAdjacentElement('beforebegin', tabBar);
        tabBar.insertAdjacentElement('afterend', content);

        controls.remove();
        buttons.text.click();
    })();


    function selectedTextLayer() {
        return videoTextLayers.find(function (layer) {
            return layer.id === selectedVideoTextId;
        }) || null;
    }

    function textLayerIsVisible(layer) {
        const time = Number(video.currentTime) || 0;
        const hasText = String(layer.text || '').trim().length > 0;
        const isSelected = layer.id === selectedVideoTextId;
        const isWithinTime = time >= layer.start && time <= layer.end;

        // Keep the selected layer visible, even before the user types.
        return isSelected || (hasText && isWithinTime);
    }

    function updateVideoTextPreview() {
        videoTextLayers.forEach(function (layer) {
            const item = videoTextOverlay.querySelector(
                '[data-video-text-id="' + layer.id + '"]'
            );
            if (item) {
                item.style.display = textLayerIsVisible(layer) ? 'block' : 'none';
            }
        });
    }

    function renderVideoTextOverlay() {
        videoTextOverlay.textContent = '';

        videoTextLayers.forEach(function (layer) {
            const item = document.createElement('div');
            item.dataset.videoTextId = String(layer.id);
            item.textContent = layer.text || '';
            item.contentEditable = 'true';
            item.spellcheck = false;

            const dragHandle = document.createElement('span');
            dragHandle.dataset.videoTextDragHandle = 'true';
            dragHandle.contentEditable = 'false';
            dragHandle.textContent = '⠿';
            dragHandle.style.cssText =
                'position:absolute;right:-19px;top:-19px;' +
                'width:29px;height:29px;border-radius:50%;' +
                'display:flex;align-items:center;justify-content:center;' +
                'background:#20c997;color:#101010;font-size:19px;' +
                'font-weight:900;cursor:grab;touch-action:none;' +
                'user-select:none;z-index:20;';

            item.addEventListener('input', function () {
                const copy = item.cloneNode(true);
                const handle = copy.querySelector(
                    '[data-video-text-drag-handle]'
                );
                if (handle) handle.remove();

                layer.text = copy.innerText !== undefined
                    ? copy.innerText : copy.textContent;

                if (selectedVideoTextId === layer.id) {
                    textContent.value = layer.text;
                }
            });

            item.style.cssText =
                'position:absolute;left:' + layer.x + '%;top:' + layer.y +
                '%;transform:translate(-50%,-50%);max-width:88%;' +
                'white-space:pre-wrap;overflow-wrap:anywhere;' +
                'pointer-events:auto;touch-action:pan-y;cursor:text;user-select:text;' +
                'line-height:1.2;text-align:' + layer.align + ';' +
                'color:' + layer.color + ';' +
                'font-family:' + JSON.stringify(layer.font) + ';' +
                'font-size:' + Math.max(
                    12,
                    Math.min(64, videoTextOverlay.clientWidth * layer.size / 360)
                ) + 'px;' +
                'font-weight:' + (layer.bold ? '900' : '400') + ';' +
                'text-shadow:0 2px 5px #000;' +
                (layer.backgroundEnabled
                    ? 'background:' + layer.background + ';padding:5px 9px;border-radius:6px;'
                    : '');

            if (layer.id === selectedVideoTextId) {
                item.style.outline = '1px dashed #20c997';
                item.style.outlineOffset = '4px';
            }

            if (!textLayerIsVisible(layer)) {
                item.style.display = 'none';
            }

            item.appendChild(dragHandle);

            item.addEventListener('pointerdown', function (event) {
                if (event.button !== undefined && event.button !== 0) return;

                // Text remains editable. Drag only from the handle.
                if (!event.target.closest('[data-video-text-drag-handle]')) {
                    selectedVideoTextId = layer.id;
                    syncVideoTextControls();
                    renderVideoTextLayerButtons();
                    textContent.value = layer.text || '';
                    return;
                }

                event.preventDefault();
                selectedVideoTextId = layer.id;
                syncVideoTextControls();
                renderVideoTextLayerButtons();
                item.setPointerCapture(event.pointerId);

                const rect = videoTextOverlay.getBoundingClientRect();
                const move = function (moveEvent) {
                    const x = (moveEvent.clientX - rect.left) / rect.width * 100;
                    const y = (moveEvent.clientY - rect.top) / rect.height * 100;

                    layer.x = Math.max(3, Math.min(97, x));
                    layer.y = Math.max(3, Math.min(97, y));

                    item.style.left = layer.x + '%';
                    item.style.top = layer.y + '%';
                };

                const finish = function () {
                    item.removeEventListener('pointermove', move);
                    item.removeEventListener('pointerup', finish);
                    item.removeEventListener('pointercancel', finish);
                    renderVideoTextOverlay();
                };

                item.addEventListener('pointermove', move);
                item.addEventListener('pointerup', finish);
                item.addEventListener('pointercancel', finish);
            });

            videoTextOverlay.appendChild(item);
        });

        updateVideoTextPreview();
    }

    function renderVideoTextLayerButtons() {
        textLayerList.textContent = '';

        videoTextLayers.forEach(function (layer, index) {
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = 'Text ' + (index + 1);
            button.style.cssText =
                'padding:8px 12px;border:1px solid ' +
                (layer.id === selectedVideoTextId ? '#20c997' : '#555') +
                ';border-radius:8px;background:' +
                (layer.id === selectedVideoTextId ? '#174c40' : '#292929') +
                ';color:white;';

            button.addEventListener('click', function () {
                selectedVideoTextId = layer.id;
                syncVideoTextControls();
                renderVideoTextLayerButtons();
                renderVideoTextOverlay();
            });

            textLayerList.appendChild(button);
        });

        textStatus.textContent = videoTextLayers.length
            ? videoTextLayers.length + ' text layer(s). Drag selected text on the preview.'
            : 'No text layers added yet.';
    }

    function syncVideoTextControls() {
        const layer = selectedTextLayer();
        const disabled = !layer;

        [
            textContent, textColor, textBackground, textBackgroundEnabled,
            textSize, textFont, textAlign, textBold, textStart, textEnd
        ].forEach(function (control) {
            control.disabled = disabled;
        });

        textRemoveButton.disabled = disabled;
        textRemoveButton.style.opacity = disabled ? '0.45' : '1';

        if (!layer) {
            textContent.value = '';
            return;
        }

        textContent.value = layer.text;
        textColor.value = layer.color;
        textBackground.value = layer.background;
        textBackgroundEnabled.checked = layer.backgroundEnabled;
        textSize.value = layer.size;
        textSizeLabel.textContent = layer.size;
        textFont.value = layer.font;
        textAlign.value = layer.align;
        textBold.checked = layer.bold;
        textStart.value = layer.start;
        textEnd.value = layer.end;
    }

    function updateVideoTextLayerElement(layer) {
        const item = videoTextOverlay.querySelector(
            '[data-video-text-id="' + layer.id + '"]'
        );
        if (!item) return;

        const dragHandle = item.querySelector(
            '[data-video-text-drag-handle]'
        );

        let textNode = Array.prototype.find.call(
            item.childNodes,
            function (node) {
                return node.nodeType === 3;
            }
        );

        if (!textNode) {
            textNode = document.createTextNode('');
            item.insertBefore(textNode, dragHandle || null);
        }

        textNode.nodeValue = layer.text || '';

        item.style.left = layer.x + '%';
        item.style.top = layer.y + '%';
        item.style.textAlign = layer.align;
        item.style.color = layer.color;
        item.style.fontFamily = JSON.stringify(layer.font);
        item.style.fontSize = Math.max(
            12,
            Math.min(64, videoTextOverlay.clientWidth * layer.size / 360)
        ) + 'px';
        item.style.fontWeight = layer.bold ? '900' : '400';
        item.style.background = layer.backgroundEnabled
            ? layer.background : 'transparent';
        item.style.padding = layer.backgroundEnabled ? '5px 9px' : '0';
        item.style.borderRadius = layer.backgroundEnabled ? '6px' : '0';
        item.style.outline = layer.id === selectedVideoTextId
            ? '1px dashed #20c997' : 'none';
        item.style.outlineOffset = '4px';
        item.style.textShadow = '0 2px 5px #000';

        updateVideoTextPreview();
    }

    function updateSelectedVideoText() {
        const layer = selectedTextLayer();
        if (!layer) return;

        layer.text = textContent.value;
        layer.color = textColor.value;
        layer.background = textBackground.value;
        layer.backgroundEnabled = textBackgroundEnabled.checked;
        layer.size = Number(textSize.value);
        layer.font = textFont.value;
        layer.align = textAlign.value;
        layer.bold = textBold.checked;

        const duration = Number(video.duration) || 0;
        const start = Number(textStart.value);
        const end = Number(textEnd.value);

        layer.start = Number.isFinite(start)
            ? Math.max(0, Math.min(duration || start, start)) : 0;

        layer.end = Number.isFinite(end)
            ? Math.max(0, Math.min(duration || end, end)) : duration;

        textSizeLabel.textContent = layer.size;

        updateVideoTextLayerElement(layer);
    }

    textAddButton.addEventListener('click', function () {
        const duration = Number(video.duration) || 10;
        const layer = {
            id: nextVideoTextId++,
            text: '',
            x: 50,
            y: 50,
            color: '#ffffff',
            background: '#000000',
            backgroundEnabled: false,
            size: 28,
            font: 'Arial',
            align: 'center',
            bold: true,
            start: 0,
            end: duration
        };

        videoTextLayers.push(layer);
        selectedVideoTextId = layer.id;

        syncVideoTextControls();
        renderVideoTextLayerButtons();
        renderVideoTextOverlay();

        const editable = videoTextOverlay.querySelector(
            '[data-video-text-id="' + layer.id + '"]'
        );

        if (editable) {
            // Create a real editable text node before the drag handle.
            const caretNode = document.createTextNode('');
            const handle = editable.querySelector('[data-video-text-drag-handle]');
            editable.insertBefore(caretNode, handle || editable.firstChild);

            editable.setAttribute('contenteditable', 'true');
            editable.focus({preventScroll: true});

            const range = document.createRange();
            range.setStart(caretNode, 0);
            range.collapse(true);

            const selection = window.getSelection();
            selection.removeAllRanges();
            selection.addRange(range);
        }
    });

    textRemoveButton.addEventListener('click', function () {
        const index = videoTextLayers.findIndex(function (layer) {
            return layer.id === selectedVideoTextId;
        });

        if (index < 0) return;

        videoTextLayers.splice(index, 1);
        selectedVideoTextId = videoTextLayers.length
            ? videoTextLayers[videoTextLayers.length - 1].id : null;

        syncVideoTextControls();
        renderVideoTextLayerButtons();
        renderVideoTextOverlay();
    });

    [
        textContent, textColor, textBackground, textBackgroundEnabled,
        textSize, textFont, textAlign, textBold, textStart, textEnd
    ].forEach(function (control) {
        control.addEventListener('input', updateSelectedVideoText);
        control.addEventListener('change', updateSelectedVideoText);
    });

    video.addEventListener('timeupdate', updateVideoTextPreview);
    video.addEventListener('seeked', updateVideoTextPreview);
    video.addEventListener('play', updateVideoTextPreview);
    video.addEventListener('pause', updateVideoTextPreview);

    const coverButton = editor.querySelector('#capture-video-cover');
    const coverStatus = editor.querySelector('#cover-status');
    const coverPreview = editor.querySelector('#cover-preview');

    // MiniTik Audio Studio
    const originalVolume = editor.querySelector('#minitik-original-volume');
    const originalVolumeLabel = editor.querySelector('#minitik-original-volume-label');
    const musicFileInput = editor.querySelector('#minitik-music-file');
    const musicName = editor.querySelector('#minitik-music-name');
    const musicVolume = editor.querySelector('#minitik-music-volume');
    const musicVolumeLabel = editor.querySelector('#minitik-music-volume-label');
    const audioStatus = editor.querySelector('#minitik-audio-status');

    // MiniTik built-in sound browser
    const libraryOpen = editor.querySelector('#minitik-library-open');
    const libraryContent = editor.querySelector('#minitik-library-content');
    const librarySearch = editor.querySelector('#minitik-library-search');
    const libraryCategories = editor.querySelector('#minitik-library-categories');
    const libraryResults = editor.querySelector('#minitik-library-results');
    const libraryMessage = editor.querySelector('#minitik-library-message');

    let librarySounds = [];
    let activeLibraryCategory = 'All';
    let libraryPreviewAudio = new Audio();
    libraryPreviewAudio.preload = 'none';

    function stopLibraryPreview() {
        libraryPreviewAudio.pause();
        libraryPreviewAudio.removeAttribute('src');
        libraryPreviewAudio.load();
    }

    function renderLibraryCategories() {
        const categories = ['All', 'Trending', 'Afrobeats',
            'Instrumentals', 'Chill', 'Sound Effects', 'My Sounds'];

        libraryCategories.textContent = '';

        categories.forEach(function (category) {
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = category;
            button.style.cssText =
                'white-space:nowrap;padding:8px 11px;border:0;border-radius:20px;' +
                'background:' + (activeLibraryCategory === category ? '#ff0050' : '#383838') +
                ';color:white;';
            button.addEventListener('click', function () {
                activeLibraryCategory = category;
                renderLibraryCategories();
                renderLibrarySounds();
            });
            libraryCategories.appendChild(button);
        });
    }

    function renderLibrarySounds() {
        const search = librarySearch.value.trim().toLowerCase();
        libraryResults.textContent = '';

        const filtered = librarySounds.filter(function (sound) {
            const categoryMatches = activeLibraryCategory === 'All' ||
                sound.category === activeLibraryCategory;
            const textMatches =
                String(sound.title || '').toLowerCase().includes(search) ||
                String(sound.artist || '').toLowerCase().includes(search);
            return categoryMatches && textMatches;
        });

        if (!filtered.length) {
            libraryMessage.textContent = librarySounds.length
                ? 'No sounds match this search.'
                : 'No sounds have been added yet.';
            return;
        }

        libraryMessage.textContent = filtered.length + ' sound(s)';

        filtered.forEach(function (sound) {
            const card = document.createElement('div');
            card.style.cssText =
                'display:flex;align-items:center;gap:10px;padding:10px 0;' +
                'border-bottom:1px solid #383838;';

            if (sound.cover_url) {
                const cover = document.createElement('img');
                cover.src = sound.cover_url;
                cover.alt = '';
                cover.style.cssText =
                    'width:48px;height:48px;object-fit:cover;border-radius:8px;';
                card.appendChild(cover);
            }

            const details = document.createElement('div');
            details.style.cssText = 'flex:1;min-width:0;';
            const title = document.createElement('strong');
            title.textContent = sound.title || 'Untitled sound';
            title.style.display = 'block';
            const artist = document.createElement('small');
            artist.textContent = (sound.artist || 'MiniTik sound') +
                ' · ' + (sound.category || '');
            artist.style.color = '#aaa';
            details.appendChild(title);
            details.appendChild(artist);
            card.appendChild(details);

            const preview = document.createElement('button');
            preview.type = 'button';
            preview.textContent = 'Preview';
            preview.style.cssText =
                'padding:8px;border:0;border-radius:7px;background:#383838;color:white;';
            preview.addEventListener('click', function () {
                stopLibraryPreview();
                libraryPreviewAudio.src = sound.audio_url;
                libraryPreviewAudio.play().then(function () {
                    preview.textContent = 'Playing';
                }).catch(function () {
                    libraryMessage.textContent =
                        'Could not preview this sound. Check the audio file.';
                });
            });

            const use = document.createElement('button');
            use.type = 'button';
            use.textContent = 'Use';
            use.style.cssText =
                'padding:8px 11px;border:0;border-radius:7px;background:#ff0050;color:white;';
            use.addEventListener('click', function () {
                try {
                    stopLibraryPreview();

                    if (musicUrl && musicUrl.startsWith('blob:')) {
                        URL.revokeObjectURL(musicUrl);
                    }
                    musicUrl = null;

                    setupAudioGraph();
                    musicAudio.pause();
                    musicAudio.crossOrigin = 'anonymous';
                    musicAudio.src = sound.audio_url;
                    musicAudio.load();

                    musicSelected = true;
                    musicFileInput.value = '';
                    musicName.textContent = sound.title +
                        (sound.artist ? ' — ' + sound.artist : '');
                    audioStatus.textContent =
                        'MiniTik sound added. Play the video to hear it with the original audio.';

                    libraryMessage.textContent =
                        sound.title + ' added to your video.';
                } catch (error) {
                    audioStatus.textContent = error.message;
                }
            });

            card.appendChild(preview);
            card.appendChild(use);
            libraryResults.appendChild(card);
        });
    }

    async function loadMiniTikSounds() {
        libraryMessage.textContent = 'Loading sounds...';
        try {
            const response = await fetch('/api/sounds', {
                credentials: 'same-origin'
            });
            if (!response.ok) {
                throw new Error('Sound library could not be loaded.');
            }
            const data = await response.json();
            librarySounds = Array.isArray(data.sounds) ? data.sounds : [];
            renderLibraryCategories();
            renderLibrarySounds();
        } catch (error) {
            libraryMessage.textContent = error.message;
        }
    }

    libraryOpen.addEventListener('click', function () {
        const opening = libraryContent.style.display === 'none';
        libraryContent.style.display = opening ? 'block' : 'none';
        libraryOpen.textContent = opening
            ? 'Close sound library'
            : 'Browse MiniTik sounds';

        if (opening && !librarySounds.length) {
            loadMiniTikSounds();
        }
    });

    librarySearch.addEventListener('input', renderLibrarySounds);



    let audioContext = null;
    let videoAudioSource = null;
    let musicAudio = null;
    let musicAudioSource = null;
    let originalGain = null;
    let musicGain = null;
    let audioMixDestination = null;
    let musicUrl = null;
    let musicSelected = false;

    function setupAudioGraph() {
        if (audioContext) return;

        const AudioContextClass =
            window.AudioContext || window.webkitAudioContext;

        if (!AudioContextClass) {
            throw new Error('This browser does not support audio mixing.');
        }

        const context = new AudioContextClass();

        try {
            const videoSource = context.createMediaElementSource(video);
            const originalControl = context.createGain();

            const musicElement = new Audio();
            musicElement.crossOrigin = 'anonymous';
            musicElement.loop = true;
            musicElement.preload = 'auto';

            const musicSource =
                context.createMediaElementSource(musicElement);

            const musicControl = context.createGain();
            const destination = context.createMediaStreamDestination();

            originalControl.gain.value =
                Number(originalVolume.value) / 100;

            musicControl.gain.value =
                Number(musicVolume.value) / 100;

            videoSource.connect(originalControl);
            originalControl.connect(context.destination);
            originalControl.connect(destination);

            musicSource.connect(musicControl);
            musicControl.connect(context.destination);
            musicControl.connect(destination);

            audioContext = context;
            videoAudioSource = videoSource;
            originalGain = originalControl;
            musicAudio = musicElement;
            musicAudioSource = musicSource;
            musicGain = musicControl;
            audioMixDestination = destination;

        } catch (error) {
            context.close();
            throw error;
        }
    }

    originalVolume.addEventListener('input', function () {
        const value = Number(originalVolume.value);
        originalVolumeLabel.textContent = value + '%';

        if (originalGain) {
            originalGain.gain.value = value / 100;
        }
    });

    musicVolume.addEventListener('input', function () {
        const value = Number(musicVolume.value);
        musicVolumeLabel.textContent = value + '%';

        if (musicGain) {
            musicGain.gain.value = value / 100;
        }
    });

    musicFileInput.addEventListener('change', function () {
        stopLibraryPreview();
        const file = musicFileInput.files && musicFileInput.files[0];

        if (!file) return;

        if (!file.type.startsWith('audio/')) {
            musicFileInput.value = '';
            audioStatus.textContent = 'Please select a valid audio file.';
            return;
        }

        if (musicUrl) {
            URL.revokeObjectURL(musicUrl);
            musicUrl = null;
        }

        musicUrl = URL.createObjectURL(file);
        musicSelected = true;

        try {
            setupAudioGraph();
            musicAudio.src = musicUrl;
            musicAudio.load();

            musicName.textContent = file.name;
            audioStatus.textContent =
                'Music added. Play the video to hear both soundtracks.';
        } catch (error) {
            musicSelected = false;
            audioStatus.textContent = error.message;
        }
    });

    video.addEventListener('loadedmetadata', function () {
        try {
            setupAudioGraph();
        } catch (error) {
            audioStatus.textContent = error.message;
        }
    });

    video.addEventListener('play', function () {
        if (!audioContext) return;

        if (audioContext.state === 'suspended') {
            audioContext.resume().catch(function () {});
        }

        if (musicSelected && !exportedFileReady && musicAudio) {
            musicAudio.play().catch(function () {
                audioStatus.textContent =
                    'Tap play again if the added music does not start.';
            });
        }
    });

    video.addEventListener('pause', function () {
        if (musicAudio) {
            musicAudio.pause();
        }
    });


    const exportProgress = editor.querySelector('#video-export-progress');
    const exportStatus = editor.querySelector('#video-export-status');

    function formatTime(seconds) {
        if (!Number.isFinite(seconds)) return 'Unknown';

        const minutes = Math.floor(seconds / 60);
        const remaining = Math.floor(seconds % 60);

        return `${minutes}:${String(remaining).padStart(2, '0')}`;
    }

    async function buildTrimFilmstrip(url, duration) {
        const strip = editor.querySelector('#trim-filmstrip');
        if (!strip || !url || !duration) return;

        strip.innerHTML = '';

        const frameVideo = document.createElement('video');
        frameVideo.muted = true;
        frameVideo.playsInline = true;
        frameVideo.preload = 'auto';
        frameVideo.src = url;

        try {
            await new Promise((resolve, reject) => {
                if (frameVideo.readyState >= 1) {
                    resolve();
                    return;
                }

                frameVideo.addEventListener('loadedmetadata', resolve, {
                    once: true
                });
                frameVideo.addEventListener('error', reject, {
                    once: true
                });
                frameVideo.load();
            });

            const canvas = document.createElement('canvas');
            canvas.width = 160;
            canvas.height = 90;

            const context = canvas.getContext('2d');
            if (!context) return;

            const frameCount = 9;

            for (let i = 0; i < frameCount; i++) {
                const time = Math.min(
                    duration - 0.05,
                    duration * ((i + 0.5) / frameCount)
                );

                if (time < 0) continue;

                await new Promise((resolve, reject) => {
                    const timeout = setTimeout(() => {
                        reject(new Error('Thumbnail seek timed out'));
                    }, 4000);

                    frameVideo.addEventListener('seeked', () => {
                        clearTimeout(timeout);
                        resolve();
                    }, { once: true });

                    frameVideo.currentTime = time;
                });

                context.drawImage(
                    frameVideo,
                    0, 0,
                    canvas.width,
                    canvas.height
                );

                const thumbnail = document.createElement('img');
                thumbnail.alt = 'Video frame ' + (i + 1);
                thumbnail.src = canvas.toDataURL('image/jpeg', 0.7);
                strip.appendChild(thumbnail);
            }
        } catch (error) {
            console.warn('Trim thumbnails unavailable:', error);
        } finally {
            frameVideo.removeAttribute('src');
            frameVideo.load();
        }
    }

    function updateTrimDisplay() {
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

    function validateTrim(changed) {
        const duration = Number(video.duration);

        if (Number(trimStart.value) >= Number(trimEnd.value)) {
            if (changed === 'start') {
                trimStart.value = Math.max(
                    0,
                    Number(trimEnd.value) - 0.1
                );
            } else {
                trimEnd.value = Math.min(
                    duration,
                    Number(trimStart.value) + 0.1
                );
            }
        }

        updateTrimDisplay();
    }

    trimStart.addEventListener('input', function () {
        validateTrim('start');

        if (video.readyState >= 1) {
            video.currentTime = Number(trimStart.value);
        }
    });

    trimEnd.addEventListener('input', function () {
        validateTrim('end');

        const selectedEnd = Number(trimEnd.value);

        if (video.readyState >= 1 &&
            video.currentTime > selectedEnd) {
            video.currentTime = selectedEnd;
        }
    });

    // Keep preview playback inside the selected trim section.
    video.addEventListener('play', function () {
        if (exporting) return;

        const start = Number(trimStart.value);
        const end = Number(trimEnd.value);

        if (video.currentTime < start ||
            video.currentTime >= end) {
            video.currentTime = start;
        }
    });

    video.addEventListener('timeupdate', function () {
        if (exporting || video.paused) return;

        const end = Number(trimEnd.value);

        if (video.currentTime >= end) {
            video.pause();
            video.currentTime = end;
        }
    });

    speedControl.addEventListener('change', function () {
        video.playbackRate = Number(speedControl.value);
    });

    coverButton.addEventListener('click', function () {
        if (!video.videoWidth || video.readyState < 2 || !coverInput) {
            coverStatus.textContent = 'Wait until the video is ready.';
            return;
        }

        video.pause();
        coverButton.disabled = true;
        coverStatus.textContent = 'Capturing cover...';

        const canvas = document.createElement('canvas');
        const scale = Math.min(
            1,
            1280 / video.videoWidth,
            1280 / video.videoHeight
        );

        canvas.width = Math.round(video.videoWidth * scale);
        canvas.height = Math.round(video.videoHeight * scale);

        const context = canvas.getContext('2d');
        context.drawImage(video, 0, 0, canvas.width, canvas.height);

        canvas.toBlob(function (blob) {
            coverButton.disabled = false;

            if (!blob) {
                coverStatus.textContent =
                    'Could not capture this frame. Try again.';
                return;
            }

            const coverFile = new File(
                [blob],
                'minitik-cover.jpg',
                { type: 'image/jpeg' }
            );

            const transfer = new DataTransfer();
            transfer.items.add(coverFile);
            coverInput.files = transfer.files;

            if (coverPreviewUrl) {
                URL.revokeObjectURL(coverPreviewUrl);
            }

            coverPreviewUrl = URL.createObjectURL(blob);
            coverPreview.src = coverPreviewUrl;
            coverPreview.style.display = 'block';

            coverStatus.textContent = 'Cover selected successfully.';
        }, 'image/jpeg', 0.88);
    });

    function clearPreview() {
        stopLibraryPreview();
        video.pause();

        if (musicAudio) {
            musicAudio.pause();
            musicAudio.removeAttribute('src');
            musicAudio.load();
        }

        if (musicUrl) {
            URL.revokeObjectURL(musicUrl);
            musicUrl = null;
        }

        musicSelected = false;
        musicFileInput.value = '';
        musicName.textContent = 'No music selected';
        audioStatus.textContent =
            'Original sound and added music can play together.';
        video.removeAttribute('src');
        video.load();

        if (previewUrl) {
            URL.revokeObjectURL(previewUrl);
            previewUrl = null;
        }

        if (coverPreviewUrl) {
            URL.revokeObjectURL(coverPreviewUrl);
            coverPreviewUrl = null;
        }

        coverPreview.removeAttribute('src');
        coverPreview.style.display = 'none';

        videoTextLayers.length = 0;
        selectedVideoTextId = null;
        syncVideoTextControls();
        renderVideoTextLayerButtons();
        renderVideoTextOverlay();

        closeFullscreenStudio();
        editorLauncher.hidden = true;
    }

    function getRecorderMimeType() {
        if (!window.MediaRecorder) return '';

        const formats = [
            'video/webm;codecs=vp9,opus',
            'video/webm;codecs=vp8,opus',
            'video/webm'
        ];

        for (const format of formats) {
            if (MediaRecorder.isTypeSupported(format)) {
                return format;
            }
        }

        return '';
    }

    function waitForSeek(targetTime) {
        return new Promise(function (resolve, reject) {
            if (Math.abs(video.currentTime - targetTime) < 0.05) {
                resolve();
                return;
            }

            const timeout = setTimeout(function () {
                video.removeEventListener('seeked', onSeeked);
                reject(new Error('Video seeking timed out.'));
            }, 10000);

            function onSeeked() {
                clearTimeout(timeout);
                resolve();
            }

            video.addEventListener('seeked', onSeeked, { once: true });
            video.currentTime = targetTime;
        });
    }

    async function exportVideo() {
        if (exporting) return;

        const originalFile = input.files && input.files[0];

        if (!originalFile || !originalFile.type.startsWith('video/')) {
            return;
        }

        if (!window.MediaRecorder ||
            typeof video.captureStream !== 'function') {
            throw new Error(
                'Your browser does not support video export. ' +
                'Try the latest Chrome browser.'
            );
        }

        const mimeType = getRecorderMimeType();

        if (!mimeType) {
            throw new Error(
                'Your browser does not support a compatible WebM recording format.'
            );
        }

        const start = Number(trimStart.value);
        const end = Number(trimEnd.value);
        const speed = Number(speedControl.value);

        if (end <= start || end > video.duration + 0.1) {
            throw new Error('Please select a valid video section.');
        }

        exporting = true;
        exportCancelled = false;
        exportedFileReady = false;

        video.pause();
        coverButton.disabled = true;

        exportProgress.style.width = '0%';
        exportStatus.textContent = 'Preparing video export...';

        let recorder;
        let stream;
        let chunks = [];
        let animationFrame = null;

        try {
            video.playbackRate = speed;

            await waitForSeek(start);

        setupAudioGraph();

        if (audioContext.state === 'suspended') {
            await audioContext.resume();
        }

        stream = window.minitikPostCropper.startCapture();

        // Replace captured audio with the combined Audio Studio mix.
        stream.getAudioTracks().forEach(function (track) {
            stream.removeTrack(track);
        });

        const mixedAudioTrack =
            audioMixDestination.stream.getAudioTracks()[0];

        if (mixedAudioTrack) {
            stream.addTrack(mixedAudioTrack);
        } else {
            throw new Error('Could not create the combined audio track.');
        }

            if (!stream.getVideoTracks().length) {
                throw new Error('Could not capture the video stream.');
            }

            recorder = new MediaRecorder(stream, {
                mimeType: mimeType
            });

            recorder.ondataavailable = function (event) {
                if (event.data && event.data.size > 0) {
                    chunks.push(event.data);
                }
            };

            const recordingFinished = new Promise(function (resolve, reject) {
                recorder.onstop = resolve;
                recorder.onerror = function () {
                    reject(new Error('The browser could not record this video.'));
                };
            });

            recorder.start(1000);

            exportStatus.textContent =
                'Exporting video. Keep this page open...';

            function checkProgress() {
                if (exportCancelled || recorder.state !== 'recording') {
                    return;
                }

                const progress = Math.min(
                    100,
                    Math.max(0, ((video.currentTime - start) / (end - start)) * 100)
                );

                exportProgress.style.width = progress + '%';

                exportStatus.textContent =
                    `Exporting video: ${Math.round(progress)}%`;

                if (video.currentTime >= end || video.ended) {
                    video.pause();

                    if (recorder.state === 'recording') {
                        recorder.stop();
                    }

                    return;
                }

                animationFrame = requestAnimationFrame(checkProgress);
            }

            const playback = video.play();

            if (playback && typeof playback.then === 'function') {
                await playback;
            }

            animationFrame = requestAnimationFrame(checkProgress);

            await new Promise(function (resolve, reject) {
                const check = setInterval(function () {
                    if (exportCancelled) {
                        clearInterval(check);
                        reject(new Error('Export cancelled.'));
                        return;
                    }

                    if (recorder.state !== 'recording') {
                        clearInterval(check);
                        resolve();
                        return;
                    }

                    if (video.currentTime >= end || video.ended) {
                        clearInterval(check);
                        video.pause();

                        if (recorder.state === 'recording') {
                            recorder.stop();
                        }

                        resolve();
                    }
                }, 100);
            });

            await recordingFinished;

            if (animationFrame !== null) {
                cancelAnimationFrame(animationFrame);
            }

            video.pause();

            if (!chunks.length) {
                throw new Error('The exported video is empty.');
            }

            const blob = new Blob(chunks, {
                type: recorder.mimeType || mimeType
            });

            if (!blob.size) {
                throw new Error('The exported video is empty.');
            }

            const exportedVideo = new File(
                [blob],
                'minitik_edited_video.webm',
                {
                    type: 'video/webm',
                    lastModified: Date.now()
                }
            );

            const transfer = new DataTransfer();
            transfer.items.add(exportedVideo);
            input.files = transfer.files;

            exportedFileReady = true;

            exportProgress.style.width = '100%';
            exportStatus.textContent =
                `Export complete. ${(exportedVideo.size / (1024 * 1024)).toFixed(1)} MB`;

            information.textContent =
                'Edited video ready for upload.';

            video.src = URL.createObjectURL(blob);
            video.load();

        } catch (error) {
            if (animationFrame !== null) {
                cancelAnimationFrame(animationFrame);
            }

            video.pause();

            if (musicAudio) {
                musicAudio.pause();
            }

            if (recorder && recorder.state === 'recording') {
                recorder.stop();
            }

            throw error;

        } finally {
            if (musicAudio) {
                musicAudio.pause();
            }

            if (stream) {
                stream.getTracks().forEach(function (track) {
                    track.stop();
                });
            }
            window.minitikPostCropper.stopCapture();

            exporting = false;
            coverButton.disabled = false;
        }
    }

    input.addEventListener('change', function () {
        exportedFileReady = false;
        clearPreview();

        videoTextLayers.length = 0;
        selectedVideoTextId = null;
        syncVideoTextControls();
        renderVideoTextLayerButtons();
        renderVideoTextOverlay();

        const file = input.files && input.files[0];

        if (!file || !file.type.startsWith('video/')) {
            return;
        }

        previewUrl = URL.createObjectURL(file);
        video.src = previewUrl;

        closeFullscreenStudio();
        editorLauncher.hidden = false;

        information.textContent = 'Reading video information...';
        exportStatus.textContent =
            'Your edited video will be exported when you tap Share Post.';
        exportProgress.style.width = '0%';

        video.onloadedmetadata = function () {
            trimStart.min = 0;
            trimStart.max = video.duration;
            trimStart.value = 0;

            trimEnd.min = 0;
            trimEnd.max = video.duration;
            trimEnd.value = video.duration;

            video.currentTime = 0;
            video.playbackRate = Number(speedControl.value);

            updateTrimDisplay();

            buildTrimFilmstrip(previewUrl, video.duration);

            information.textContent =
                `Duration: ${formatTime(video.duration)} | ` +
                `Resolution: ${video.videoWidth} × ${video.videoHeight} | ` +
                `Size: ${(file.size / (1024 * 1024)).toFixed(1)} MB`;
        };

        video.onerror = function () {
            information.textContent =
                'This video could not be previewed by your browser.';
        };
    });

    form.addEventListener('submit', async function (event) {
        const file = input.files && input.files[0];

        if (!file || !file.type.startsWith('video/')) {
            return;
        }

        if (exportedFileReady) {
            return;
        }

        event.preventDefault();

        if (exporting) return;

        try {
            await exportVideo();

            if (exportedFileReady) {
                form.requestSubmit();
            }

        } catch (error) {
            exportStatus.textContent =
                'Export failed: ' + error.message;

            exportStatus.style.color = '#ff7777';

            exportProgress.style.width = '0%';

            console.error('MiniTik video export error:', error);

        }
    });

    window.addEventListener('beforeunload', clearPreview);
})();
