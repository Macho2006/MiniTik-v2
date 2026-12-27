(function () {
    'use strict';

    const forms = [
        document.getElementById('gallery-form'),
        document.getElementById('camera-form')
    ].filter(Boolean);

    if (!forms.length) return;

    let progressWindow = null;
    let progressWindowReady = false;
    let pendingHandoff = null;
    let readyTimer = null;

    function restoreButton(form, button) {
        if (!button) return;

        button.disabled = false;
        button.textContent = button.dataset.originalText || 'Share Post';
    }

    function openProgressWindow() {
        if (progressWindow && !progressWindow.closed) {
            return progressWindow;
        }

        progressWindowReady = false;

        progressWindow = window.open(
            'about:blank',
            'minitikUploadProgress',
            'popup=yes,width=390,height=480,resizable=yes,scrollbars=yes'
        );

        if (!progressWindow) {
            return null;
        }

        // Immediately replace the browser's blank screen with a branded
        // loading screen while the real progress page is being requested.
        try {
            progressWindow.document.open();
            progressWindow.document.write(
                '<!doctype html><html><head>' +
                '<meta name="viewport" content="width=device-width,initial-scale=1">' +
                '<title>MiniTik Upload</title>' +
                '<style>' +
                'body{margin:0;min-height:100vh;display:grid;place-items:center;' +
                'background:#10131c;color:white;font-family:Arial,sans-serif}' +
                '.card{text-align:center;padding:28px;max-width:300px}' +
                '.dot{width:38px;height:38px;border:4px solid #444;' +
                'border-top-color:#00e5df;border-radius:50%;' +
                'margin:0 auto 20px;animation:spin .8s linear infinite}' +
                'h2{font-size:21px;margin:0 0 10px}' +
                'p{color:#b9c1ce;line-height:1.5;font-size:14px}' +
                '@keyframes spin{to{transform:rotate(360deg)}}' +
                '</style></head><body><div class="card">' +
                '<div class="dot"></div><h2>MiniTik</h2>' +
                '<p>Preparing your upload window…</p>' +
                '</div></body></html>'
            );
            progressWindow.document.close();

            progressWindow.location.replace('/upload/progress');
        } catch (error) {
            try {
                progressWindow.close();
            } catch (closeError) {}

            progressWindow = null;
            return null;
        }

        return progressWindow;
    }

    function sendHandoff() {
        if (!pendingHandoff || !progressWindowReady) return;

        if (!progressWindow || progressWindow.closed) {
            const pending = pendingHandoff;
            pendingHandoff = null;

            if (readyTimer) {
                clearTimeout(readyTimer);
                readyTimer = null;
            }

            restoreButton(pending.form, pending.button);
            alert(
                'The upload window was closed before the media could be transferred. Please tap Share Post again.'
            );
            return;
        }

        const pending = pendingHandoff;

        try {
            progressWindow.postMessage(
                {
                    type: 'MINITIK_START_POST_UPLOAD',
                    payload: pending.payload
                },
                window.location.origin
            );

            pendingHandoff = null;

            if (readyTimer) {
                clearTimeout(readyTimer);
                readyTimer = null;
            }

            // The progress window now owns the upload request.
            window.location.assign('/');
        } catch (error) {
            pendingHandoff = null;

            if (readyTimer) {
                clearTimeout(readyTimer);
                readyTimer = null;
            }

            restoreButton(pending.form, pending.button);

            alert(
                'MiniTik could not transfer the selected media to the upload window. Please try again.'
            );
        }
    }

    window.addEventListener('message', function (event) {
        if (event.origin !== window.location.origin) return;

        if (!progressWindow || event.source !== progressWindow) return;

        if (
            !event.data ||
            event.data.type !== 'MINITIK_UPLOAD_WINDOW_READY'
        ) {
            return;
        }

        progressWindowReady = true;
        sendHandoff();
    });

    forms.forEach(function (form) {
        let bypassNextSubmit = false;

        form.addEventListener('submit', function (event) {
            // Used only if the popup cannot complete the handoff.
            if (bypassNextSubmit) {
                bypassNextSubmit = false;
                return;
            }

            // Open synchronously during the user's original tap.
            // The photo/video editors may still be processing.
            if (!progressWindow || progressWindow.closed) {
                openProgressWindow();
            }

            // Popup blocked: preserve the original normal form upload.
            if (!progressWindow) {
                return;
            }

            // Photo/video editors prevent the first submit while preparing
            // edited media. Let them finish before collecting the file.
            if (event.defaultPrevented) {
                return;
            }

            // This is the final submit after any editor processing.
            event.preventDefault();

            if (pendingHandoff) return;

            const fileInput = form.querySelector('input[name="video"]');
            const coverInput = form.querySelector('input[name="cover"]');
            const captionInput = form.querySelector('[name="caption"]');
            const filterInput = form.querySelector('[name="filter"]');
            const csrfInput = form.querySelector('[name="csrf_token"]');

            const file = fileInput && fileInput.files
                ? fileInput.files[0]
                : null;

            const cover = coverInput && coverInput.files
                ? coverInput.files[0]
                : null;

            const csrfToken = csrfInput ? csrfInput.value : '';

            if (!file || !csrfToken) {
                restoreButton(form, event.submitter);
                alert('Select a photo or video before sharing.');
                return;
            }

            const button = event.submitter ||
                form.querySelector('button[type="submit"], input[type="submit"]');

            if (button) {
                if (!button.dataset.originalText) {
                    button.dataset.originalText =
                        button.textContent.trim() || 'Share Post';
                }

                button.disabled = true;
                button.textContent = 'Uploading…';
            }

            pendingHandoff = {
                form: form,
                button: button,
                payload: {
                    file: file,
                    cover: cover || null,
                    caption: captionInput ? captionInput.value : '',
                    filter: filterInput ? filterInput.value : 'None',
                    csrfToken: csrfToken
                }
            };

            if (progressWindowReady) {
                sendHandoff();
                return;
            }

            // Wait briefly for the progress page to finish loading.
            readyTimer = setTimeout(function () {
                if (!pendingHandoff) return;

                const pending = pendingHandoff;
                pendingHandoff = null;
                readyTimer = null;

                restoreButton(pending.form, pending.button);

                if (progressWindow && !progressWindow.closed) {
                    progressWindow.close();
                }

                progressWindow = null;
                progressWindowReady = false;

                // Resume the existing form submission as a fallback.
                bypassNextSubmit = true;

                if (pending.button) {
                    form.requestSubmit(pending.button);
                } else {
                    form.requestSubmit();
                }
            }, 15000);
        });
    });
})();
