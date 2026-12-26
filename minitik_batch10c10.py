from pathlib import Path
from datetime import datetime
import shutil
import sys
import re

ROOT = Path.cwd()
FILES = [
    "static/story_photo_editor.js",
    "static/video_editor.js",
    "templates/story_studio.html",
    "templates/upload.html",
]
BACKUP = ROOT / "backups" / (
    "dual_video_crop_studio_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)

originals = {}
for name in FILES:
    path = ROOT / name
    if not path.is_file():
        print("ERROR: Missing file:", name)
        sys.exit(1)
    originals[name] = path.read_text(encoding="utf-8")

BACKUP.mkdir(parents=True, exist_ok=True)
for name in FILES:
    destination = BACKUP / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / name, destination)

HELPER = r"""
(() => {
    'use strict';

    if (window.MiniTikCropper) return;

    function attach(video, options = {}) {
        if (!video) throw new Error('Cropper video element was not found.');

        const panel = document.createElement('section');
        panel.className = 'mt-crop-workspace';
        panel.innerHTML = `
            <style>
                .mt-crop-workspace {
                    margin:16px 0;
                    padding:15px;
                    border:1px solid rgba(139,92,246,.28);
                    border-radius:18px;
                    background:linear-gradient(145deg,#151629,#0b1020);
                    color:#f4f4ff;
                    font-family:inherit;
                }
                .mt-crop-title {
                    display:flex;justify-content:space-between;
                    align-items:center;gap:10px;margin-bottom:10px;
                    font-size:13px;font-weight:900;
                }
                .mt-crop-title small {
                    color:#67e8f9;font-size:9px;letter-spacing:1px;
                }
                .mt-crop-canvas {
                    display:block;width:100%;height:auto;
                    max-height:55vh;object-fit:contain;
                    border-radius:12px;background:#03040a;
                    touch-action:none;cursor:grab;
                }
                .mt-crop-canvas:active {cursor:grabbing}
                .mt-crop-presets {
                    display:grid;grid-template-columns:repeat(4,minmax(0,1fr));
                    gap:7px;margin:12px 0;
                }
                .mt-crop-presets button {
                    min-width:0;padding:10px 5px;border-radius:10px;
                    border:1px solid rgba(148,163,184,.2);
                    background:#202337;color:#dfe4f5;
                    font-size:11px;font-weight:800;
                }
                .mt-crop-presets button.active {
                    border-color:#a78bfa;
                    background:linear-gradient(110deg,#6d28d9,#4338ca);
                    color:white;
                }
                .mt-crop-zoom {
                    display:flex;align-items:center;gap:12px;
                    color:#aeb5c9;font-size:11px;
                }
                .mt-crop-zoom input {flex:1;min-width:0;accent-color:#a78bfa}
                .mt-crop-help {
                    margin:10px 0 0;color:#8791aa;
                    font-size:10px;line-height:1.5;
                }
                @media(max-width:420px) {
                    .mt-crop-workspace {padding:11px}
                    .mt-crop-presets {gap:5px}
                    .mt-crop-presets button {font-size:10px;padding:9px 2px}
                }
            </style>
            <div class="mt-crop-title">
                <span>FRAME &amp; CROP</span>
                <small>MINITIK STUDIO</small>
            </div>
            <canvas class="mt-crop-canvas" width="900" height="540"></canvas>
            <div class="mt-crop-presets">
                <button type="button" data-ratio="9:16">9:16</button>
                <button type="button" data-ratio="1:1">1:1</button>
                <button type="button" data-ratio="16:9">16:9</button>
                <button type="button" data-ratio="original" class="active">Original</button>
            </div>
            <label class="mt-crop-zoom">
                <span>Crop size</span>
                <input type="range" min="50" max="100" value="100">
                <strong>100%</strong>
            </label>
            <p class="mt-crop-help">
                Bright area = kept video. Shaded area = removed.
                Drag the bright frame to reposition your crop.
            </p>
        `;

        video.insertAdjacentElement('afterend', panel);

        const canvas = panel.querySelector('canvas');
        const ctx = canvas.getContext('2d');
        const zoom = panel.querySelector('input[type="range"]');
        const zoomLabel = panel.querySelector('.mt-crop-zoom strong');
        const presetButtons = [...panel.querySelectorAll('[data-ratio]')];

        let ratioName = 'original';
        let crop = null;
        let baseCrop = null;
        let dragging = false;
        let dragOffset = {x:0,y:0};
        let animationFrame = null;
        let captureCanvas = null;
        let captureStream = null;

        function sourceSize() {
            return {
                width: video.videoWidth || 0,
                height: video.videoHeight || 0
            };
        }

        function getRatio() {
            const size = sourceSize();
            if (ratioName === 'original') {
                return size.width && size.height
                    ? size.width / size.height : 16 / 9;
            }
            const parts = ratioName.split(':').map(Number);
            return parts[0] / parts[1];
        }

        function makeBaseCrop() {
            const size = sourceSize();
            if (!size.width || !size.height) return null;

            const ratio = getRatio();
            let width = size.width;
            let height = size.height;

            if (width / height > ratio) {
                width = height * ratio;
            } else {
                height = width / ratio;
            }

            return {
                x:(size.width-width)/2,
                y:(size.height-height)/2,
                w:width,
                h:height
            };
        }

        function clampCrop() {
            if (!crop) return;
            const size = sourceSize();
            crop.w = Math.min(crop.w,size.width);
            crop.h = Math.min(crop.h,size.height);
            crop.x = Math.max(0,Math.min(size.width-crop.w,crop.x));
            crop.y = Math.max(0,Math.min(size.height-crop.h,crop.y));
        }

        function resetCrop() {
            baseCrop = makeBaseCrop();
            crop = baseCrop ? {...baseCrop} : null;
            zoom.value = 100;
            zoomLabel.textContent = '100%';
            drawPreview();
        }

        function imagePlacement() {
            const size = sourceSize();
            const scale = Math.min(
                canvas.width / size.width,
                canvas.height / size.height
            );
            const width = size.width * scale;
            const height = size.height * scale;
            return {
                x:(canvas.width-width)/2,
                y:(canvas.height-height)/2,
                width,height,scale
            };
        }

        function drawPreview() {
            ctx.clearRect(0,0,canvas.width,canvas.height);
            ctx.fillStyle = '#03040a';
            ctx.fillRect(0,0,canvas.width,canvas.height);

            const size = sourceSize();
            if (!size.width || !size.height || !crop) {
                ctx.fillStyle = '#aeb5c9';
                ctx.font = 'bold 20px sans-serif';
                ctx.textAlign = 'center';
                ctx.fillText('Select a video to begin cropping',
                    canvas.width/2,canvas.height/2);
                return;
            }

            const p = imagePlacement();
            ctx.drawImage(video,p.x,p.y,p.width,p.height);

            const x = p.x + crop.x*p.scale;
            const y = p.y + crop.y*p.scale;
            const w = crop.w*p.scale;
            const h = crop.h*p.scale;

            ctx.fillStyle = 'rgba(1,4,15,.68)';
            ctx.fillRect(p.x,p.y,p.width,p.height);

            ctx.save();
            ctx.beginPath();
            ctx.rect(x,y,w,h);
            ctx.clip();
            ctx.drawImage(video,p.x,p.y,p.width,p.height);
            ctx.restore();

            ctx.strokeStyle = '#a78bfa';
            ctx.lineWidth = 4;
            ctx.strokeRect(x,y,w,h);

            ctx.strokeStyle = 'rgba(103,232,249,.8)';
            ctx.lineWidth = 1;
            ctx.strokeRect(x+5,y+5,Math.max(0,w-10),Math.max(0,h-10));
        }

        function pointFromEvent(event) {
            const rect = canvas.getBoundingClientRect();
            return {
                x:(event.clientX-rect.left)*canvas.width/rect.width,
                y:(event.clientY-rect.top)*canvas.height/rect.height
            };
        }

        function cropDisplayRect() {
            if (!crop) return null;
            const p = imagePlacement();
            return {
                x:p.x+crop.x*p.scale,
                y:p.y+crop.y*p.scale,
                w:crop.w*p.scale,
                h:crop.h*p.scale,
                scale:p.scale
            };
        }

        canvas.addEventListener('pointerdown', event => {
            if (!crop || !video.videoWidth) return;
            const point = pointFromEvent(event);
            const rect = cropDisplayRect();
            if (
                point.x < rect.x || point.x > rect.x+rect.w ||
                point.y < rect.y || point.y > rect.y+rect.h
            ) return;

            dragging = true;
            dragOffset = {
                x:point.x-rect.x,
                y:point.y-rect.y
            };
            canvas.setPointerCapture(event.pointerId);
        });

        canvas.addEventListener('pointermove', event => {
            if (!dragging || !crop) return;
            const point = pointFromEvent(event);
            const p = imagePlacement();
            crop.x = (point.x-dragOffset.x-p.x)/p.scale;
            crop.y = (point.y-dragOffset.y-p.y)/p.scale;
            clampCrop();
            drawPreview();
        });

        function stopDragging() { dragging = false; }
        canvas.addEventListener('pointerup',stopDragging);
        canvas.addEventListener('pointercancel',stopDragging);
        canvas.addEventListener('lostpointercapture',stopDragging);

        presetButtons.forEach(button => {
            button.addEventListener('click',() => {
                ratioName = button.dataset.ratio;
                presetButtons.forEach(item =>
                    item.classList.toggle('active',item===button)
                );
                resetCrop();
            });
        });

        zoom.addEventListener('input',() => {
            if (!baseCrop) return;
            const factor = Number(zoom.value)/100;
            const centerX = crop.x+crop.w/2;
            const centerY = crop.y+crop.h/2;
            crop.w = baseCrop.w*factor;
            crop.h = baseCrop.h*factor;
            crop.x = centerX-crop.w/2;
            crop.y = centerY-crop.h/2;
            clampCrop();
            zoomLabel.textContent = zoom.value+'%';
            drawPreview();
        });

        video.addEventListener('loadedmetadata',resetCrop);
        video.addEventListener('loadeddata',drawPreview);
        video.addEventListener('seeked',drawPreview);
        video.addEventListener('timeupdate',drawPreview);
        video.addEventListener('play',() => {
            if (animationFrame !== null) return;
            const render = () => {
                drawPreview();
                if (!video.paused && !video.ended) {
                    animationFrame = requestAnimationFrame(render);
                } else {
                    animationFrame = null;
                }
            };
            animationFrame = requestAnimationFrame(render);
        });
        video.addEventListener('pause',drawPreview);

        function outputDimensions() {
            const ratio = crop.w/crop.h;
            if (ratio >= 1) {
                return {width:1920,height:Math.max(1,Math.round(1920/ratio))};
            }
            return {width:Math.max(1,Math.round(1920*ratio)),height:1920};
        }

        function drawExportFrame() {
            if (!captureCanvas || !crop || !video.videoWidth) return;
            const output = captureCanvas.getContext('2d');
            output.save();

            try {
                output.clearRect(0,0,captureCanvas.width,captureCanvas.height);
                output.filter = window.getComputedStyle(video).filter || 'none';
                output.drawImage(
                    video,
                    crop.x,crop.y,crop.w,crop.h,
                    0,0,captureCanvas.width,captureCanvas.height
                );
            } finally {
                output.restore();
            }

            if (options.overlaySelector) {
                const overlay = document.querySelector(options.overlaySelector);
                const caption = overlay && !overlay.hidden
                    ? overlay.textContent.trim() : '';
                if (caption) {
                    output.save();
                    output.fillStyle = '#ffffff';
                    output.textAlign = 'center';
                    output.textBaseline = 'bottom';
                    output.font = '900 54px sans-serif';
                    output.shadowColor = '#000000';
                    output.shadowBlur = 12;
                    output.shadowOffsetY = 3;
                    const maxWidth = captureCanvas.width*.86;
                    const words = caption.split(/\s+/);
                    const lines = [];
                    let line = '';
                    words.forEach(word => {
                        const test = line ? line+' '+word : word;
                        if (output.measureText(test).width > maxWidth && line) {
                            lines.push(line);
                            line = word;
                        } else line = test;
                    });
                    if (line) lines.push(line);
                    lines.slice(-3).forEach((text,index) => {
                        output.fillText(
                            text,
                            captureCanvas.width/2,
                            captureCanvas.height*.88 -
                                (lines.slice(-3).length-1-index)*62,
                            maxWidth
                        );
                    });
                    output.restore();
                }
            }
        }

        function startCapture() {
            if (!crop || !video.videoWidth) {
                throw new Error('Wait for the video preview before exporting.');
            }
            stopCapture();

            const dimensions = outputDimensions();
            captureCanvas = document.createElement('canvas');
            captureCanvas.width = dimensions.width;
            captureCanvas.height = dimensions.height;

            drawExportFrame();
            captureStream = captureCanvas.captureStream(30);

            const render = () => {
                drawExportFrame();
                animationFrame = requestAnimationFrame(render);
            };
            animationFrame = requestAnimationFrame(render);

            return captureStream;
        }

        function stopCapture() {
            if (animationFrame !== null) {
                cancelAnimationFrame(animationFrame);
                animationFrame = null;
            }
            if (captureStream) {
                captureStream.getTracks().forEach(track => track.stop());
                captureStream = null;
            }
            captureCanvas = null;
        }

        return {
            startCapture,
            stopCapture,
            redraw:drawPreview,
            getCrop:() => crop ? {...crop} : null
        };
    }

    window.MiniTikCropper = {attach};
})();
"""

def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise RuntimeError(
            f"{label}: expected exactly one anchor, found {count}"
        )
    return source.replace(old,new,1)

try:
    # 1. Shared crop engine.
    helper_path = ROOT / "static" / "minitik_video_cropper.js"
    if helper_path.exists():
        raise RuntimeError(
            "static/minitik_video_cropper.js already exists; refusing to overwrite it."
        )
    helper_path.write_text(HELPER,encoding="utf-8")

    # 2. Load shared crop engine before both editors.
    story_template = originals["templates/story_studio.html"]
    story_template = replace_once(
        story_template,
        '<script src="{{ url_for(\'static\', filename=\'story_photo_editor.js\') }}"></script>',
        '<script src="{{ url_for(\'static\', filename=\'minitik_video_cropper.js\') }}"></script>\n'
        '<script src="{{ url_for(\'static\', filename=\'story_photo_editor.js\') }}"></script>',
        "Story Studio script include"
    )

    upload_template = originals["templates/upload.html"]
    upload_template = replace_once(
        upload_template,
        '<script src="{{ url_for(\'static\', filename=\'video_editor.js\') }}"></script>',
        '<script src="{{ url_for(\'static\', filename=\'minitik_video_cropper.js\') }}"></script>\n'
        '<script src="{{ url_for(\'static\', filename=\'video_editor.js\') }}"></script>',
        "Normal editor script include"
    )

    # 3. Attach the crop workspace to Story Studio.
    story_js = originals["static/story_photo_editor.js"]
    story_js = replace_once(
        story_js,
        "const ctx = canvas.getContext('2d');",
        "const ctx = canvas.getContext('2d');\n"
        "    const videoCropper = window.MiniTikCropper.attach(video, {\n"
        "        overlaySelector: '#video-text-overlay'\n"
        "    });",
        "Story Studio cropper initialization"
    )

    # 4. Replace Story Studio's original-video upload with real crop export.
    story_start = story_js.find(
        "document.getElementById('publish-video-story').addEventListener('click', async () => {"
    )
    story_end = story_js.rfind("\n})();")
    if story_start < 0 or story_end <= story_start:
        raise RuntimeError("Story video publishing handler could not be located.")

    story_handler = r"""
    document.getElementById('publish-video-story').addEventListener('click', async () => {
        const file = picker.files && picker.files[0];
        const button = document.getElementById('publish-video-story');
        const output = document.getElementById('video-publish-status');
        const token = document.querySelector('meta[name="csrf-token"]')?.content;

        const isVideo = file && (
            file.type.startsWith('video/') ||
            /\.(mp4|mov|avi|webm)$/i.test(file.name)
        );

        if (!isVideo) {
            output.textContent = 'Select a supported video first.';
            return;
        }
        if (!token) {
            output.textContent = 'Security token missing. Refresh the page.';
            return;
        }
        if (!window.MediaRecorder ||
            typeof video.captureStream !== 'function') {
            output.textContent = 'This browser cannot export edited video. Try an updated Chrome browser.';
            return;
        }

        const mimeType = [
            'video/webm;codecs=vp9,opus',
            'video/webm;codecs=vp8,opus',
            'video/webm'
        ].find(type => MediaRecorder.isTypeSupported(type));

        if (!mimeType) {
            output.textContent = 'This browser does not support video export.';
            return;
        }

        button.disabled = true;
        output.textContent = 'Preparing cropped video...';

        let cropStream = null;
        let audioStream = null;
        let recordingStream = null;
        let recorder = null;
        const chunks = [];

        try {
            video.pause();
            video.currentTime = 0;

            if (video.readyState < 2) {
                await new Promise((resolve,reject) => {
                    video.addEventListener('loadeddata',resolve,{once:true});
                    video.addEventListener('error',() =>
                        reject(new Error('The video could not be decoded.')),
                        {once:true}
                    );
                });
            }

            cropStream = videoCropper.startCapture();
            audioStream = video.captureStream();

            const audioTracks = audioStream.getAudioTracks();
            audioTracks.forEach(track => {
                track.enabled = !videoMute.checked;
            });

            recordingStream = new MediaStream([
                ...cropStream.getVideoTracks(),
                ...audioTracks
            ]);

            recorder = new MediaRecorder(recordingStream,{mimeType});
            recorder.ondataavailable = event => {
                if (event.data && event.data.size) chunks.push(event.data);
            };

            const stopped = new Promise((resolve,reject) => {
                recorder.onstop = resolve;
                recorder.onerror = () =>
                    reject(new Error('The browser could not record the edited video.'));
            });

            recorder.start(1000);
            output.textContent = 'Exporting your cropped video...';

            await video.play();

            await new Promise((resolve,reject) => {
                const onEnded = () => {
                    cleanup();
                    resolve();
                };
                const onError = () => {
                    cleanup();
                    reject(new Error('Video playback failed during export.'));
                };
                const cleanup = () => {
                    video.removeEventListener('ended',onEnded);
                    video.removeEventListener('error',onError);
                };
                video.addEventListener('ended',onEnded,{once:true});
                video.addEventListener('error',onError,{once:true});
            });

            if (recorder.state === 'recording') recorder.stop();
            await stopped;

            const blob = new Blob(chunks,{type:recorder.mimeType || mimeType});
            if (!blob.size) throw new Error('The exported video is empty.');

            const editedFile = new File(
                [blob],
                'minitik_story_cropped.webm',
                {type:'video/webm',lastModified:Date.now()}
            );

            if (editedFile.size > 50*1024*1024) {
                throw new Error('The edited video exceeds the 50 MB upload limit.');
            }

            const data = new FormData();
            data.append('story',editedFile,editedFile.name);

            output.textContent = 'Uploading your edited video story...';

            const response = await fetch('/story/studio/publish',{
                method:'POST',
                headers:{'X-CSRFToken':token},
                body:data,
                credentials:'same-origin'
            });

            const result = await response.json();
            if (!response.ok || !result.success) {
                throw new Error(result.error || 'Video publishing failed.');
            }

            output.textContent = result.message;
            button.textContent = 'Published successfully';

            if (result.redirect) {
                window.location.href = result.redirect;
                return;
            }
        } catch (error) {
            output.textContent = 'Export failed: ' + error.message;
            button.disabled = false;
        } finally {
            video.pause();
            videoCropper.stopCapture();

            if (audioStream) {
                audioStream.getTracks().forEach(track => track.stop());
            }
            if (cropStream) {
                cropStream.getTracks().forEach(track => track.stop());
            }
            if (recordingStream) {
                recordingStream.getTracks().forEach(track => track.stop());
            }
            if (recorder && recorder.state === 'recording') recorder.stop();
        }
    });
"""
    story_js = story_js[:story_start] + story_handler + story_js[story_end:]

    # 5. Attach the same crop workspace to the normal post editor.
    video_js = originals["static/video_editor.js"]
    video_insert_anchor = "photoEditor.insertAdjacentElement('afterend', editor);"
    video_js = replace_once(
        video_js,
        video_insert_anchor,
        video_insert_anchor + "\n"
        "    window.minitikPostCropper = window.MiniTikCropper.attach(\n"
        "        editor.querySelector('#video-preview')\n"
        "    );",
        "Normal editor cropper initialization"
    )

    # 6. Use cropped canvas video while retaining the existing audio mixer.
    video_js = replace_once(
        video_js,
        "stream = video.captureStream();",
        "stream = window.minitikPostCropper.startCapture();",
        "Normal editor export video stream"
    )

    # Stop crop rendering after export, including on errors.
    video_js = replace_once(
        video_js,
        "if (stream) {\n                stream.getTracks().forEach(function (track) {\n                    track.stop();\n                });\n            }",
        "if (stream) {\n"
        "                stream.getTracks().forEach(function (track) {\n"
        "                    track.stop();\n"
        "                });\n"
        "            }\n"
        "            window.minitikPostCropper.stopCapture();",
        "Normal editor export cleanup"
    )

    # 7. Write all updated files.
    updates = {
        "templates/story_studio.html": story_template,
        "templates/upload.html": upload_template,
        "static/story_photo_editor.js": story_js,
        "static/video_editor.js": video_js,
    }

    for name, content in updates.items():
        (ROOT / name).write_text(content,encoding="utf-8")

    # 8. Verify essential integration points.
    checks = [
        ("shared crop engine", helper_path.is_file()),
        ("Story Studio crop workspace", "videoCropper = window.MiniTikCropper.attach" in story_js),
        ("Story Studio edited export", "minitik_story_cropped.webm" in story_js),
        ("Story Studio crop cleanup", "videoCropper.stopCapture()" in story_js),
        ("Normal editor crop workspace", "window.minitikPostCropper = window.MiniTikCropper.attach" in video_js),
        ("Normal editor cropped export", "stream = window.minitikPostCropper.startCapture()" in video_js),
        ("Normal editor crop cleanup", "window.minitikPostCropper.stopCapture()" in video_js),
        ("Story template helper include", "minitik_video_cropper.js" in story_template),
        ("Upload template helper include", "minitik_video_cropper.js" in upload_template),
        ("Normal audio mixer retained", "audioMixDestination.stream.getAudioTracks()[0]" in video_js),
    ]

    failed = [label for label, passed in checks if not passed]
    for label, passed in checks:
        print(("PASS: " if passed else "FAIL: ") + label)

    if failed:
        raise RuntimeError("Verification failed: " + ", ".join(failed))

    print()
    print("BATCH 10C10 APPLIED SUCCESSFULLY")
    print("Backup:", BACKUP)

except Exception as exc:
    print()
    print("ERROR: Batch 10C10 failed:",exc)
    print("Restoring original files...")

    for name, content in originals.items():
        (ROOT / name).write_text(content,encoding="utf-8")

    helper_path = ROOT / "static" / "minitik_video_cropper.js"
    if helper_path.exists():
        helper_path.unlink()

    print("Original project files restored.")
    print("Backup retained:",BACKUP)
    sys.exit(1)
