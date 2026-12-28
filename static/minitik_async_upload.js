(function () {
    'use strict';

    const forms = [
        document.getElementById('gallery-form'),
        document.getElementById('camera-form')
    ].filter(Boolean);

    if (!forms.length) return;

    let activeRequest = null;
    let activeOverlay = null;

    function createProgressOverlay() {
        const overlay = document.createElement('div');

        overlay.id = 'minitik-upload-overlay';

        overlay.style.cssText = `
            position:fixed;
            inset:0;
            z-index:999999;
            display:flex;
            align-items:center;
            justify-content:center;
            padding:20px;
            background:rgba(0,0,0,.88);
            color:white;
            font-family:Arial,sans-serif;
        `;

        overlay.innerHTML = `
            <section style="
                width:100%;
                max-width:460px;
                box-sizing:border-box;
                padding:26px;
                border:1px solid rgba(255,255,255,.14);
                border-radius:20px;
                background:#151822;
                box-shadow:0 15px 60px rgba(0,0,0,.4);
            ">
                <h2 id="mt-upload-title"
                    style="margin:0 0 12px;font-size:23px;">
                    Preparing your post…
                </h2>

                <p id="mt-upload-message"
                   style="color:#c5cbd8;line-height:1.6;">
                    Preparing your media for upload.
                </p>

                <div style="
                    height:11px;
                    overflow:hidden;
                    border-radius:20px;
                    background:#303440;
                    margin:24px 0 12px;
                ">
                    <div id="mt-upload-fill"
                         style="
                            width:0%;
                            height:100%;
                            border-radius:20px;
                            background:linear-gradient(90deg,#00e5df,#ff2868);
                            transition:width .15s;
                         ">
                    </div>
                </div>

                <strong id="mt-upload-percent">0%</strong>

                <p id="mt-upload-note"
                   style="color:#aab1c0;font-size:13px;line-height:1.5;">
                    Please keep MiniTik open until publishing finishes.
                </p>

                <button id="mt-upload-close"
                        type="button"
                        hidden
                        style="
                            width:100%;
                            padding:13px;
                            margin-top:14px;
                            border:0;
                            border-radius:12px;
                            background:#ff2868;
                            color:white;
                            font-weight:800;
                        ">
                    Return to MiniTik
                </button>
            </section>
        `;

        document.body.appendChild(overlay);

        activeOverlay = overlay;

        return overlay;
    }

    function setProgress(overlay, value) {
        const safe = Math.max(0, Math.min(100, Math.round(value)));

        overlay.querySelector('#mt-upload-fill').style.width =
            safe + '%';

        overlay.querySelector('#mt-upload-percent').textContent =
            safe + '%';
    }

    function showError(overlay, message, form, button) {
        overlay.querySelector('#mt-upload-title').textContent =
            'Upload could not be completed';

        overlay.querySelector('#mt-upload-message').textContent =
            message;

        overlay.querySelector('#mt-upload-note').textContent =
            'Your post has not been confirmed as published. Your selected media is still on this page.';

        const close = overlay.querySelector('#mt-upload-close');

        close.hidden = false;
        close.textContent = 'Close and try again';

        close.onclick = function () {
            overlay.remove();
            activeOverlay = null;
            activeRequest = null;

            if (button) {
                button.disabled = false;
                button.textContent =
                    button.dataset.originalText || 'Share Post';
            }
        };
    }

    function startUpload(form, button) {
        if (activeRequest) return;

        const fileInput = form.querySelector('input[name="video"]');
        const csrfInput = form.querySelector('input[name="csrf_token"]');

        const file = fileInput && fileInput.files
            ? fileInput.files[0]
            : null;

        const token = csrfInput ? csrfInput.value : '';

        if (!file) {
            alert('Please select a photo or video first.');
            return;
        }

        if (!token) {
            alert('Your security token is missing. Refresh the page and try again.');
            return;
        }

        if (button) {
            if (!button.dataset.originalText) {
                button.dataset.originalText =
                    button.textContent.trim() || 'Share Post';
            }

            button.disabled = true;
            button.textContent = 'Uploading…';
        }

        const overlay = createProgressOverlay();

        const title = overlay.querySelector('#mt-upload-title');
        const message = overlay.querySelector('#mt-upload-message');
        const note = overlay.querySelector('#mt-upload-note');

        title.textContent = 'Uploading your post…';
        message.textContent =
            'Sending your photo or video directly to MiniTik.';

        const formData = new FormData(form);

        const xhr = new XMLHttpRequest();

        activeRequest = xhr;

        xhr.open('POST', '/api/upload_post_async', true);

        xhr.setRequestHeader('X-CSRFToken', token);

        xhr.upload.addEventListener('progress', function (event) {
            if (!event.lengthComputable) {
                message.textContent = 'Uploading your media…';
                return;
            }

            const progress = (event.loaded / event.total) * 100;

            setProgress(overlay, progress);

            if (progress >= 100) {
                title.textContent = 'Processing your post…';

                message.textContent =
                    'Your media has been transferred. MiniTik is saving your post.';

                note.textContent =
                    'Please wait for the publishing confirmation.';
            } else {
                message.textContent =
                    'Uploading your media…';
            }
        });

        xhr.onload = function () {
            let result = {};

            try {
                result = JSON.parse(xhr.responseText || '{}');
            } catch (error) {}

            if (
                xhr.status >= 200 &&
                xhr.status < 300 &&
                result.success
            ) {
                setProgress(overlay, 100);

                title.textContent = 'Post published!';

                message.textContent =
                    result.message || 'Your post is now on MiniTik.';

                note.textContent =
                    'Returning to your feed…';

                activeRequest = null;

                setTimeout(function () {
                    window.location.assign('/');
                }, 1200);

                return;
            }

            let errorMessage = result.error ||
                'The server could not publish your post.';

            if (xhr.status === 413) {
                errorMessage =
                    'This media file exceeds the server upload size limit. Please try a smaller file.';
            }

            showError(overlay, errorMessage, form, button);
        };

        xhr.onerror = function () {
            showError(
                overlay,
                'A network error interrupted the upload. Check your connection and try again.',
                form,
                button
            );
        };

        xhr.onabort = function () {
            showError(
                overlay,
                'The upload was interrupted. You can try again.',
                form,
                button
            );
        };

        xhr.send(formData);
    }

    forms.forEach(function (form) {
        form.addEventListener('submit', function (event) {
            // Let the existing photo and video editors finish first.
            if (event.defaultPrevented) return;

            event.preventDefault();

            if (activeRequest) return;

            const button = event.submitter ||
                form.querySelector('button[type="submit"]');

            startUpload(form, button);
        });
    });

})();
