(() => {
    'use strict';

    const input = document.getElementById('mt-media');
    const openButton = document.getElementById('mt-camera-open');
    const closeButton = document.getElementById('mt-camera-close');
    const switchButton = document.getElementById('mt-camera-switch');
    const photoButton = document.getElementById('mt-camera-photo');
    const recordButton = document.getElementById('mt-camera-record');
    const cameraPanel = document.getElementById('mt-camera-panel');
    const cameraVideo = document.getElementById('mt-camera-preview');
    const cameraStatus = document.getElementById('mt-camera-status');
    const captureCanvas = document.getElementById('mt-camera-canvas');

    if (!input || !openButton) return;

    let stream = null;
    let recorder = null;
    let chunks = [];
    let facing = 'environment';
    let recording = false;
    let startedAt = 0;

    function status(message) {
        cameraStatus.textContent = message;
    }

    function stopCamera() {
        if (stream) {
            stream.getTracks().forEach(track => track.stop());
            stream = null;
        }
        cameraVideo.srcObject = null;
        cameraPanel.style.display = 'none';
    }

    async function startCamera() {
        if (!navigator.mediaDevices ||
            !navigator.mediaDevices.getUserMedia) {
            throw new Error(
                'Camera access is unavailable. Open MiniTik through localhost or HTTPS in a supported browser.'
            );
        }

        stopCamera();

        stream = await navigator.mediaDevices.getUserMedia({
            audio: true,
            video: {
                facingMode: { ideal: facing },
                width: { ideal: 1280 },
                height: { ideal: 720 }
            }
        });

        cameraVideo.srcObject = stream;
        cameraPanel.style.display = 'block';
        await cameraVideo.play();
        status('Camera ready. Capture a photo or record a video.');
    }

    function putFileIntoStudio(file) {
        const transfer = new DataTransfer();
        transfer.items.add(file);
        input.files = transfer.files;
        input.dispatchEvent(new Event('change', { bubbles: true }));
        stopCamera();
        status('Captured media added to your post preview.');
    }

    openButton.addEventListener('click', async () => {
        try {
            await startCamera();
        } catch (error) {
            status(error.message || 'Could not open the camera.');
        }
    });

    closeButton.addEventListener('click', () => {
        if (recording && recorder && recorder.state !== 'inactive') {
            recorder.stop();
        }
        stopCamera();
        status('Camera closed.');
    });

    switchButton.addEventListener('click', async () => {
        if (recording) {
            status('Stop recording before switching cameras.');
            return;
        }

        facing = facing === 'environment' ? 'user' : 'environment';

        try {
            await startCamera();
        } catch (error) {
            status(error.message || 'Could not switch camera.');
        }
    });

    photoButton.addEventListener('click', () => {
        if (!stream || !cameraVideo.videoWidth) {
            status('Wait for the camera preview to load.');
            return;
        }

        captureCanvas.width = cameraVideo.videoWidth;
        captureCanvas.height = cameraVideo.videoHeight;

        const context = captureCanvas.getContext('2d');
        context.drawImage(
            cameraVideo,
            0,
            0,
            captureCanvas.width,
            captureCanvas.height
        );

        captureCanvas.toBlob(blob => {
            if (!blob) {
                status('Photo capture failed. Please try again.');
                return;
            }

            const file = new File(
                [blob],
                'minitik_camera_photo.jpg',
                { type: 'image/jpeg' }
            );

            putFileIntoStudio(file);
        }, 'image/jpeg', 0.92);
    });

    recordButton.addEventListener('click', () => {
        if (!stream) {
            status('Open the camera first.');
            return;
        }

        if (recording && recorder) {
            recorder.stop();
            return;
        }

        if (!window.MediaRecorder) {
            status('Video recording is not supported by this browser.');
            return;
        }

        const formats = [
            'video/webm;codecs=vp8,opus',
            'video/webm;codecs=vp9,opus',
            'video/webm'
        ];

        const mimeType = formats.find(type =>
            MediaRecorder.isTypeSupported(type)
        );

        try {
            chunks = [];
            recorder = new MediaRecorder(
                stream,
                mimeType ? { mimeType } : undefined
            );

            recorder.ondataavailable = event => {
                if (event.data && event.data.size) {
                    chunks.push(event.data);
                }
            };

            recorder.onerror = () => {
                recording = false;
                recordButton.textContent = 'Start recording';
                status('Recording failed. Please try again.');
            };

            recorder.onstop = () => {
                recording = false;
                recordButton.textContent = 'Start recording';

                const type = recorder.mimeType || 'video/webm';
                const blob = new Blob(chunks, { type });

                if (!blob.size) {
                    status('No video was recorded.');
                    return;
                }

                if (blob.size > 49 * 1024 * 1024) {
                    status('Recording exceeds the 50 MB upload limit. Record a shorter clip.');
                    return;
                }

                const file = new File(
                    [blob],
                    'minitik_camera_video.webm',
                    { type }
                );

                putFileIntoStudio(file);
            };

            recorder.start(500);
            recording = true;
            startedAt = Date.now();
            recordButton.textContent = 'Stop recording';
            status('Recording in progress. Tap Stop recording when finished.');
        } catch (error) {
            status(error.message || 'Could not start video recording.');
        }
    });

    window.addEventListener('beforeunload', stopCamera);
})();
