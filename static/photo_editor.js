(function () {
    const input = document.querySelector('#gallery-file');
    const editor = document.querySelector('#photo-editor');
    const preview = document.querySelector('#photo-preview');

    if (!input || !editor || !preview) {
        console.warn('MiniTik photo editor: required elements not found.');
        return;
    }

    let sourceImage = null;
    let rotation = 0;
    let cropMode = 'manual';
    const cropFrame = document.querySelector('#crop-frame');
    const photoCanvas = document.querySelector('.photo-canvas');
    let cropRect = { x: 0.1, y: 0.1, width: 0.8, height: 0.8 };
    let dragState = null;
    let selectedFilter = 'original';
    let processing = false;
    let readyToSubmit = false;

    const presets = {
        original: 'none',
        cinematic: 'contrast(115%) saturate(115%) sepia(12%)',
        golden: 'sepia(22%) saturate(135%) brightness(108%)',
        noir: 'grayscale(100%) contrast(125%)',
        vivid: 'saturate(165%) contrast(112%)',
        dream: 'brightness(112%) saturate(82%) contrast(90%)'
    };

    const brightness = document.querySelector('#photo-brightness');
    const contrast = document.querySelector('#photo-contrast');
    const saturation = document.querySelector('#photo-saturation');
    const filterValue = document.querySelector('#photo-filter-value');
    const editedValue = document.querySelector('#photo-edited');

    function updateCropFrame() {
        cropFrame.style.left = (cropRect.x * 100) + '%';
        cropFrame.style.top = (cropRect.y * 100) + '%';
        cropFrame.style.width = (cropRect.width * 100) + '%';
        cropFrame.style.height = (cropRect.height * 100) + '%';
    }

    function setupCropDragging() {
        cropFrame.addEventListener('pointerdown', function (event) {
            if (!sourceImage) return;

            event.preventDefault();
            event.stopPropagation();

            const bounds = photoCanvas.getBoundingClientRect();
            const handle = event.target.closest('.crop-handle');
            let mode = handle ? handle.className.split(' ').find(name =>
                ['top-left', 'top-right', 'bottom-left', 'bottom-right'].includes(name)
            ) : 'move';

            const angle = ((rotation % 360) + 360) % 360;
            const handleMaps = {
                90: {
                    'top-left': 'bottom-left',
                    'top-right': 'top-left',
                    'bottom-left': 'bottom-right',
                    'bottom-right': 'top-right'
                },
                180: {
                    'top-left': 'bottom-right',
                    'top-right': 'bottom-left',
                    'bottom-left': 'top-right',
                    'bottom-right': 'top-left'
                },
                270: {
                    'top-left': 'top-right',
                    'top-right': 'bottom-right',
                    'bottom-left': 'top-left',
                    'bottom-right': 'bottom-left'
                }
            };

            if (mode !== 'move') {
                mode = handleMaps[angle]?.[mode] || mode;
            }

            dragState = {
                mode: mode,
                startX: event.clientX,
                startY: event.clientY,
                original: { ...cropRect },
                bounds: bounds,
            canvasWidth: photoCanvas.offsetWidth,
            canvasHeight: photoCanvas.offsetHeight
            };

            cropFrame.setPointerCapture(event.pointerId);
        });

        cropFrame.addEventListener('pointermove', function (event) {
            if (!dragState) return;

            event.preventDefault();

            const screenX = event.clientX - dragState.startX;
            const screenY = event.clientY - dragState.startY;
            const angle = ((rotation % 360) + 360) % 360;

            let localX = screenX;
            let localY = screenY;

            if (angle === 90) {
                localX = screenY;
                localY = -screenX;
            } else if (angle === 180) {
                localX = -screenX;
                localY = -screenY;
            } else if (angle === 270) {
                localX = -screenY;
                localY = screenX;
            }

            const dx = localX / dragState.canvasWidth;
            const dy = localY / dragState.canvasHeight;
            const start = dragState.original;
            const minSize = 0.12;

            if (dragState.mode === 'move') {
                cropRect.x = Math.max(0, Math.min(1 - start.width, start.x + dx));
                cropRect.y = Math.max(0, Math.min(1 - start.height, start.y + dy));
            } else {
                let left = start.x;
                let top = start.y;
                let right = start.x + start.width;
                let bottom = start.y + start.height;

                if (dragState.mode.includes('left')) left = Math.max(0, Math.min(right - minSize, left + dx));
                if (dragState.mode.includes('right')) right = Math.min(1, Math.max(left + minSize, right + dx));
                if (dragState.mode.includes('top')) top = Math.max(0, Math.min(bottom - minSize, top + dy));
                if (dragState.mode.includes('bottom')) bottom = Math.min(1, Math.max(top + minSize, bottom + dy));

                cropRect = {
                    x: left,
                    y: top,
                    width: right - left,
                    height: bottom - top
                };
            }

            updateCropFrame();
        });

        function stopDragging() {
            dragState = null;
        }

        cropFrame.addEventListener('pointerup', stopDragging);
        cropFrame.addEventListener('pointercancel', stopDragging);
    }

    setupCropDragging();

    function combinedFilter() {
        return [
            presets[selectedFilter],
            `brightness(${brightness.value}%)`,
            `contrast(${contrast.value}%)`,
            `saturate(${saturation.value}%)`
        ].filter(value => value !== 'none').join(' ');
    }

    function updatePreview() {
        preview.style.filter = combinedFilter();
        photoCanvas.style.transform = `rotate(${rotation}deg)`;
        filterValue.value = selectedFilter;
        document.querySelector('#brightness-value').textContent = brightness.value + '%';
        document.querySelector('#contrast-value').textContent = contrast.value + '%';
        document.querySelector('#saturation-value').textContent = saturation.value + '%';
    }

    input.addEventListener('change', function () {
        const file = input.files[0];
        if (!file || !file.type.startsWith('image/')) {
            editor.classList.remove('visible');
            sourceImage = null;
            return;
        }

        const url = URL.createObjectURL(file);
        const image = new Image();

        image.onload = function () {
            sourceImage = image;
            preview.src = url;
            preview.style.display = 'block';
            editor.classList.add('visible');
            rotation = 0;
            cropMode = 'manual';
            cropRect = { x: 0.1, y: 0.1, width: 0.8, height: 0.8 };
            cropFrame.classList.add('active');
            updateCropFrame();
            selectedFilter = 'original';
            brightness.value = 100;
            contrast.value = 100;
            saturation.value = 100;
            updatePreview();
        };

        image.onerror = function () {
            URL.revokeObjectURL(url);
            alert('Could not open this photo. Please choose another.');
        };

        image.src = url;
    });

    document.querySelectorAll('.filter-option').forEach(button => {
        button.addEventListener('click', function () {
            selectedFilter = this.dataset.filter;
            document.querySelectorAll('.filter-option').forEach(item => item.classList.remove('active'));
            this.classList.add('active');
            updatePreview();
        });
    });

    [brightness, contrast, saturation].forEach(slider => {
        slider.addEventListener('input', updatePreview);
    });

    document.querySelector('#rotate-photo').addEventListener('click', function () {
        rotation = (rotation + 90) % 360;
        updatePreview();
    });

    function setPresetCrop(aspectRatio, mode) {
        if (!sourceImage) return;

        const imageRatio = sourceImage.naturalWidth / sourceImage.naturalHeight;
        let cropWidth, cropHeight;

        if (imageRatio >= aspectRatio) {
            cropHeight = 0.8;
            cropWidth = cropHeight * aspectRatio / imageRatio;
        } else {
            cropWidth = 0.8;
            cropHeight = cropWidth * imageRatio / aspectRatio;
        }

        cropRect = {
            x: (1 - cropWidth) / 2,
            y: (1 - cropHeight) / 2,
            width: cropWidth,
            height: cropHeight
        };

        cropMode = mode;
        updateCropFrame();
    }

    document.querySelector('#crop-square').addEventListener('click', function () {
        setPresetCrop(1, 'square');
    });

    document.querySelector('#crop-portrait').addEventListener('click', function () {
        setPresetCrop(4 / 5, 'portrait');
    });

    document.querySelector('#reset-photo').addEventListener('click', function () {
        rotation = 0;
        cropMode = 'original';
        cropRect = { x: 0, y: 0, width: 1, height: 1 };
        selectedFilter = 'original';
        brightness.value = 100;
        contrast.value = 100;
        saturation.value = 100;

        preview.style.aspectRatio = '';
        preview.style.objectFit = 'contain';

        updateCropFrame();

        document.querySelectorAll('.filter-option').forEach(item => {
            item.classList.toggle('active', item.dataset.filter === 'original');
        });

        updatePreview();
    });

    async function exportEditedPhoto() {
        const width = sourceImage.naturalWidth;
        const height = sourceImage.naturalHeight;

        const sx = Math.max(0, Math.round(cropRect.x * width));
        const sy = Math.max(0, Math.round(cropRect.y * height));
        const cropWidth = Math.min(width - sx, Math.round(cropRect.width * width));
        const cropHeight = Math.min(height - sy, Math.round(cropRect.height * height));

        if (cropWidth < 2 || cropHeight < 2) {
            throw new Error('Please select a larger crop area.');
        }

        const swapped = rotation % 180 !== 0;
        const canvas = document.createElement('canvas');
        canvas.width = swapped ? cropHeight : cropWidth;
        canvas.height = swapped ? cropWidth : cropHeight;

        const ctx = canvas.getContext('2d');
        ctx.filter = combinedFilter();
        ctx.translate(canvas.width / 2, canvas.height / 2);
        ctx.rotate(rotation * Math.PI / 180);

        ctx.drawImage(
            sourceImage,
            sx, sy, cropWidth, cropHeight,
            -cropWidth / 2, -cropHeight / 2, cropWidth, cropHeight
        );

        const blob = await new Promise(resolve =>
            canvas.toBlob(resolve, 'image/jpeg', 0.92)
        );

        if (!blob) throw new Error('Photo processing failed.');

        const editedFile = new File([blob], 'minitik_edited.jpg', {
            type: 'image/jpeg'
        });

        const transfer = new DataTransfer();
        transfer.items.add(editedFile);
        input.files = transfer.files;
        editedValue.value = '1';
    }

    const form = input.closest('form');

    form.addEventListener('submit', async function (event) {
        if (!sourceImage || readyToSubmit) return;

        event.preventDefault();
        if (processing) return;

        processing = true;

        try {
            await exportEditedPhoto();
            readyToSubmit = true;
            form.requestSubmit();
        } catch (error) {
            alert(error.message || 'Could not edit this photo.');
        } finally {
            processing = false;
        }
    });
})();
