(function () {
    const input = document.querySelector('#gallery-file');

    if (!input) return;

    const form = input.closest('form');
    let previewUrl = null;

    const editor = document.createElement('section');
    editor.id = 'video-editor';
    editor.className = 'photo-editor';

    editor.innerHTML = `
        <div class="editor-heading">MiniTik Video Editor</div>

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
    `;

    const photoEditor = document.querySelector('#photo-editor');
    photoEditor.insertAdjacentElement('afterend', editor);

    const video = editor.querySelector('#video-preview');
    const trimControls = document.createElement('div');
    trimControls.id = 'video-trim-controls';

    trimControls.innerHTML = `
        <div style="margin-top:18px;padding:15px;background:#181818;border-radius:12px;">
            <h3 style="margin:0 0 14px;">Trim video</h3>

            <label>Start time: <span id="trim-start-value">0:00</span></label>
            <input id="trim-start" type="range" min="0" max="0" value="0" step="0.1" style="width:100%;">

            <label>End time: <span id="trim-end-value">0:00</span></label>
            <input id="trim-end" type="range" min="0" max="0" value="0" step="0.1" style="width:100%;">

            <p id="trim-duration" style="color:#bbb;font-size:13px;">
                Selected duration: 0:00
            </p>
        </div>

        <div style="margin-top:14px;padding:15px;background:#181818;border-radius:12px;">
            <h3 style="margin:0 0 12px;">Playback speed</h3>
            <select id="video-speed" style="width:100%;padding:10px;border-radius:8px;background:#292929;color:white;">
                <option value="0.5">0.5× Slow</option>
                <option value="1" selected>1× Normal</option>
                <option value="1.5">1.5×</option>
                <option value="2">2× Fast</option>
            </select>
        </div>
    `;

    editor.appendChild(trimControls);
    const coverSection = document.createElement('div');
    coverSection.style.cssText =
        'margin-top:14px;padding:15px;background:#181818;border-radius:12px;';

    coverSection.innerHTML = `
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
    `;

    editor.appendChild(coverSection);

    const coverInput = document.querySelector('#video-cover-file');
    const coverButton = editor.querySelector('#capture-video-cover');
    const coverStatus = editor.querySelector('#cover-status');
    const coverPreview = editor.querySelector('#cover-preview');
    let coverPreviewUrl = null;

    coverButton.addEventListener('click', function () {
        if (!video.videoWidth || video.readyState < 2 || !coverInput) {
            coverStatus.textContent = 'Wait until the video is ready.';
            return;
        }

        video.pause();
        coverButton.disabled = true;
        coverStatus.textContent = 'Capturing cover...';

        const canvas = document.createElement('canvas');
        const scale = Math.min(1, 1280 / video.videoWidth, 1280 / video.videoHeight);

        canvas.width = Math.round(video.videoWidth * scale);
        canvas.height = Math.round(video.videoHeight * scale);

        const context = canvas.getContext('2d');
        context.drawImage(video, 0, 0, canvas.width, canvas.height);

        canvas.toBlob(function (blob) {
            coverButton.disabled = false;

            if (!blob) {
                coverStatus.textContent = 'Could not capture this frame. Try again.';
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


    const trimStart = editor.querySelector('#trim-start');
    const trimEnd = editor.querySelector('#trim-end');
    const trimStartValue = editor.querySelector('#trim-start-value');
    const trimEndValue = editor.querySelector('#trim-end-value');
    const trimDuration = editor.querySelector('#trim-duration');
    const speedControl = editor.querySelector('#video-speed');
    const information = editor.querySelector('#video-information');
    function updateTrimDisplay() {
        const start = Number(trimStart.value);
        const end = Number(trimEnd.value);

        trimStartValue.textContent = formatTime(start);
        trimEndValue.textContent = formatTime(end);

        trimDuration.textContent =
            `Selected duration: ${formatTime(Math.max(0, end - start))}`;
    }

    function validateTrim(changed) {
        if (Number(trimStart.value) >= Number(trimEnd.value)) {
            if (changed === 'start') {
                trimStart.value = Math.max(0, Number(trimEnd.value) - 0.1);
            } else {
                trimEnd.value = Math.min(
                    Number(trimEnd.max),
                    Number(trimStart.value) + 0.1
                );
            }
        }

        updateTrimDisplay();
    }

    trimStart.addEventListener('input', function () {
        validateTrim('start');
        video.currentTime = Number(trimStart.value);
    });

    trimEnd.addEventListener('input', function () {
        validateTrim('end');
    });

    speedControl.addEventListener('change', function () {
        video.playbackRate = Number(speedControl.value);
    });
    function formatTime(seconds) {
        if (!Number.isFinite(seconds)) return 'Unknown';

        const minutes = Math.floor(seconds / 60);
        const remaining = Math.floor(seconds % 60);

        return `${minutes}:${String(remaining).padStart(2, '0')}`;
    }

    function clearPreview() {
        video.pause();
        video.removeAttribute('src');
        video.load();

        if (previewUrl) {
            URL.revokeObjectURL(previewUrl);
            previewUrl = null;
        }

        editor.classList.remove('visible');
    }

    input.addEventListener('change', function () {
        const file = input.files && input.files[0];

        clearPreview();

        if (!file || !file.type.startsWith('video/')) {
            return;
        }

        previewUrl = URL.createObjectURL(file);
        video.src = previewUrl;

        editor.classList.add('visible');
        information.textContent = 'Reading video information...';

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

    window.addEventListener('beforeunload', clearPreview);

})();
