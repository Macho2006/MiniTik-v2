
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

        // Text preview is aligned to the visible crop rectangle.
        const previewFrame = document.createElement('div');
        previewFrame.className = 'mt-crop-preview-frame';
        previewFrame.style.cssText =
            'position:relative;width:100%;line-height:0;overflow:hidden;border-radius:12px;';

        canvas.parentNode.insertBefore(previewFrame, canvas);
        previewFrame.appendChild(canvas);

        const textOverlay = document.createElement('div');
        textOverlay.className = 'mt-crop-text-overlay';
        textOverlay.style.cssText =
            'position:absolute;display:none;overflow:hidden;' +
            'pointer-events:none;z-index:5;';

        previewFrame.appendChild(textOverlay);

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
                syncTextOverlay();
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
            syncTextOverlay();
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

        function syncTextOverlay() {
            const rect = cropDisplayRect();

            if (!rect || !canvas.width || !canvas.height) {
                textOverlay.style.display = 'none';
                return;
            }

            textOverlay.style.display = 'block';
            textOverlay.style.left = (rect.x / canvas.width * 100) + '%';
            textOverlay.style.top = (rect.y / canvas.height * 100) + '%';
            textOverlay.style.width = (rect.w / canvas.width * 100) + '%';
            textOverlay.style.height = (rect.h / canvas.height * 100) + '%';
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
            const ratio = crop.w / crop.h;
            const maxDimension = 1280;

            if (ratio >= 1) {
                return {
                    width: maxDimension,
                    height: Math.max(1, Math.round(maxDimension / ratio))
                };
            }

            return {
                width: Math.max(1, Math.round(maxDimension * ratio)),
                height: maxDimension
            };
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

            // Burn active MiniTik Text Studio layers into this frame.
            if (typeof options.getTextLayers === 'function') {
                const layers = options.getTextLayers() || [];

                layers.forEach(function (layer) {
                    const currentTime = Number(video.currentTime) || 0;

                    if (
                        !String(layer.text || '').trim() ||
                        currentTime < Number(layer.start || 0) ||
                        currentTime > Number(layer.end || 0)
                    ) {
                        return;
                    }

                    output.save();

                    const fontSize = Math.max(
                        12,
                        Number(layer.size || 28) *
                        captureCanvas.width / 360
                    );

                    const maxWidth = captureCanvas.width * 0.88;
                    const padding = Math.max(5, fontSize * 0.22);
                    const lineHeight = fontSize * 1.2;

                    output.font =
                        (layer.bold ? '900 ' : '400 ') +
                        fontSize + 'px ' +
                        (layer.font || 'Arial');

                    output.textAlign = layer.align || 'center';
                    output.textBaseline = 'middle';
                    output.fillStyle = layer.color || '#ffffff';
                    output.shadowColor = 'rgba(0,0,0,.8)';
                    output.shadowBlur = Math.max(3, fontSize * 0.12);
                    output.shadowOffsetY = Math.max(1, fontSize * 0.04);

                    const words = String(layer.text).split(/\s+/);
                    const lines = [];
                    let line = '';

                    words.forEach(function (word) {
                        const test = line ? line + ' ' + word : word;

                        if (output.measureText(test).width > maxWidth && line) {
                            lines.push(line);
                            line = word;
                        } else {
                            line = test;
                        }
                    });

                    if (line) lines.push(line);

                    const visibleLines = lines.slice(0, 8);
                    const centerX = captureCanvas.width *
                        Math.max(0.03, Math.min(0.97, Number(layer.x) / 100));

                    const centerY = captureCanvas.height *
                        Math.max(0.03, Math.min(0.97, Number(layer.y) / 100));

                    const totalHeight = visibleLines.length * lineHeight;
                    const firstY = centerY - totalHeight / 2 + lineHeight / 2;

                    visibleLines.forEach(function (text, index) {
                        const y = firstY + index * lineHeight;
                        const metrics = output.measureText(text);
                        let x = centerX;

                        if (output.textAlign === 'left') {
                            x = Math.max(
                                padding,
                                Math.min(captureCanvas.width - metrics.width - padding, centerX)
                            );
                        } else if (output.textAlign === 'right') {
                            x = Math.max(
                                metrics.width + padding,
                                Math.min(captureCanvas.width - padding, centerX)
                            );
                        }

                        if (layer.backgroundEnabled) {
                            const textWidth = Math.min(maxWidth, metrics.width);
                            let left = x - textWidth / 2;

                            if (output.textAlign === 'left') left = x;
                            if (output.textAlign === 'right') left = x - textWidth;

                            output.save();
                            output.shadowBlur = 0;
                            output.fillStyle = layer.background || '#000000';
                            output.fillRect(
                                left - padding,
                                y - lineHeight / 2,
                                textWidth + padding * 2,
                                lineHeight
                            );
                            output.restore();
                        }

                        output.fillText(text, x, y, maxWidth);
                    });

                    output.restore();
                });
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
            captureStream = captureCanvas.captureStream(24);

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
            getCrop:() => crop ? {...crop} : null,
            textOverlay
        };
    }

    window.MiniTikCropper = {attach};
})();
