(() => {
    const picker = document.getElementById('story-source');
    const editor = document.getElementById('photo-editor');
    const video = document.getElementById('story-video-preview');
    const canvas = document.getElementById('photo-canvas');
    const ctx = canvas.getContext('2d');
    const videoCropper = window.MiniTikCropper.attach(video, {
        overlaySelector: '#video-text-overlay'
    });

    const filterInput = document.getElementById('photo-filter');
    const brightnessInput = document.getElementById('photo-brightness');
    const textInput = document.getElementById('photo-text');
    const status = document.getElementById('photo-export-status');

    let image = null;
    let rotation = 0;
    let crop = 'original';
    let brightness = 100;
    let filter = 'none';
    let overlayText = '';
    let objectUrl = null;

    function render() {
        if (!image) return;

        const sideways = Math.abs(rotation % 180) === 90;
        const rotatedWidth = sideways ? image.height : image.width;
        const rotatedHeight = sideways ? image.width : image.height;

        let width = rotatedWidth;
        let height = rotatedHeight;

        if (crop === 'portrait') {
            const ratio = 9 / 16;
            if (width / height > ratio) width = height * ratio;
            else height = width / ratio;
        } else if (crop === 'square') {
            width = height = Math.min(width, height);
        }

        const scale = Math.min(1, 2560 / Math.max(width, height));
        width = Math.max(1, Math.round(width * scale));
        height = Math.max(1, Math.round(height * scale));

        canvas.width = width;
        canvas.height = height;

        ctx.save();
        ctx.translate(width / 2, height / 2);
        ctx.rotate(rotation * Math.PI / 180);

        let effect = `brightness(${brightness}%)`;
        if (filter === 'grayscale') effect += ' grayscale(1)';
        if (filter === 'sepia') effect += ' sepia(1)';
        if (filter === 'vintage') effect += ' sepia(.55) contrast(1.12)';

        ctx.filter = effect;
        ctx.drawImage(
            image,
            -image.width * scale / 2,
            -image.height * scale / 2,
            image.width * scale,
            image.height * scale
        );
        ctx.restore();
        ctx.filter = 'none';

        if (overlayText.trim()) {
            const fontSize = Math.max(22, Math.round(width * 0.055));
            ctx.font = `bold ${fontSize}px sans-serif`;
            ctx.textAlign = 'center';
            ctx.textBaseline = 'bottom';
            ctx.lineWidth = Math.max(3, fontSize * 0.12);
            ctx.strokeStyle = 'rgba(0,0,0,.8)';
            ctx.fillStyle = '#fff';

            const maxWidth = width * .88;
            const words = overlayText.trim().split(/\s+/);
            const lines = [];
            let line = '';

            for (const word of words) {
                const test = line ? line + ' ' + word : word;
                if (ctx.measureText(test).width > maxWidth && line) {
                    lines.push(line);
                    line = word;
                } else {
                    line = test;
                }
            }
            if (line) lines.push(line);

            const lineHeight = fontSize * 1.25;
            let y = height - fontSize * .6;
            for (let i = lines.length - 1; i >= 0; i--) {
                ctx.strokeText(lines[i], width / 2, y, maxWidth);
                ctx.fillText(lines[i], width / 2, y, maxWidth);
                y -= lineHeight;
            }
        }

        status.textContent = 'Preview updated. Export when you are satisfied.';
        window.storyStudioExportedImage = null;
    }

    picker.addEventListener('change', () => {
        const file = picker.files && picker.files[0];
        if (!file) return;

        if (objectUrl) URL.revokeObjectURL(objectUrl);
        objectUrl = URL.createObjectURL(file);

        editor.hidden = true;
        document.getElementById('story-video-review').hidden = true;
        document.getElementById('story-final-review').hidden = true;

        video.style.display = 'none';
        video.pause();
        video.removeAttribute('src');
        video.load();

        image = null;
        window.storyStudioExportedImage = null;

        const isVideoFile =
            file.type.startsWith('video/') ||
            /\.(mp4|mov|avi|webm)$/i.test(file.name);

        const isImageFile =
            file.type.startsWith('image/') ||
            /\.(jpg|jpeg|png|gif)$/i.test(file.name);

        if (isImageFile && !isVideoFile) {
            const nextImage = new Image();
            nextImage.onload = () => {
                image = nextImage;
                rotation = 0;
                crop = 'original';
                brightness = 100;
                filter = 'none';
                overlayText = '';

                filterInput.value = 'none';
                brightnessInput.value = '100';
                textInput.value = '';

                editor.hidden = false;
                render();
            };
            nextImage.onerror = () => {
                status.textContent = 'Could not open this image.';
                editor.hidden = false;
            };
            nextImage.src = objectUrl;
        } else if (isVideoFile) {
            video.src = objectUrl;
            video.style.display = 'block';
            videoFilter.value = 'none';
            videoBrightness.value = '100';
            videoSpeed.value = '1';
            videoMute.checked = false;
            videoOverlayInput.value = '';
            updateVideoPreview();
            document.getElementById('story-video-review').hidden = false;
            video.load();
        } else {
            status.textContent = 'Please select an image or video.';
        }
    });

    // These controls change the local preview only, not the uploaded original.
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

    document.querySelectorAll('[data-crop]').forEach(button => {
        button.addEventListener('click', () => {
            crop = button.dataset.crop;
            render();
        });
    });

    document.getElementById('rotate-left').addEventListener('click', () => {
        rotation = (rotation + 270) % 360;
        render();
    });

    document.getElementById('rotate-right').addEventListener('click', () => {
        rotation = (rotation + 90) % 360;
        render();
    });

    filterInput.addEventListener('change', () => {
        filter = filterInput.value;
        render();
    });

    brightnessInput.addEventListener('input', () => {
        brightness = Number(brightnessInput.value);
        render();
    });

    textInput.addEventListener('input', () => {
        overlayText = textInput.value;
        render();
    });

    document.getElementById('export-photo').addEventListener('click', () => {
        if (!image) return;

        status.textContent = 'Exporting edited photo...';

        canvas.toBlob(blob => {
            if (!blob) {
                status.textContent = 'Photo export failed. Please try again.';
                return;
            }

            const file = new File(
                [blob],
                'minitik-story-edited.jpg',
                { type: 'image/jpeg', lastModified: Date.now() }
            );

            window.storyStudioExportedImage = file;
            const review = document.getElementById('story-final-review');
            const finalImage = document.getElementById('story-final-image');
            finalImage.src = URL.createObjectURL(file);
            review.hidden = false;
            status.textContent =
                `Edited photo exported (${Math.round(blob.size / 1024)} KB). Review before publishing.`;
        }, 'image/jpeg', 0.92);
    });

    document.getElementById('publish-edited-story').addEventListener('click', async () => {
        const file = window.storyStudioExportedImage;
        const button = document.getElementById('publish-edited-story');
        const output = document.getElementById('story-publish-status');
        const token = document.querySelector('meta[name="csrf-token"]')?.content;

        if (!file) {
            output.textContent = 'Export your edited photo first.';
            return;
        }

        if (!token) {
            output.textContent = 'Security token missing. Refresh the page.';
            return;
        }

        button.disabled = true;
        output.textContent = 'Publishing your edited story...';

        try {
            const data = new FormData();
            data.append('story', file, file.name);

            const response = await fetch('/story/studio/publish', {
                method: 'POST',
                headers: { 'X-CSRFToken': token },
                body: data,
                credentials: 'same-origin'
            });

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(result.error || 'Publishing failed.');
            }

            output.textContent = result.message;
            button.textContent = 'Published successfully';

            if (result.redirect) {
                window.location.href = result.redirect;
                return;
            }
        } catch (error) {
            output.textContent = error.message;
            button.disabled = false;
        }
    });


    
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

})();
