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
            renderTextStudio();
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


    // MINITIK PHOTO TEXT STUDIO
    const textLayers = [];
    let activeTextId = null;
    let textDrag = null;
    let nextTextId = 1;

    const textOverlay = document.createElement('div');
    textOverlay.id = 'mt-photo-text-overlay';
    textOverlay.style.cssText =
        'position:absolute;inset:0;z-index:6;pointer-events:none;' +
        'overflow:visible;';

    photoCanvas.appendChild(textOverlay);

    const textPanel = document.createElement('section');
    textPanel.id = 'mt-photo-text-panel';
    textPanel.style.cssText =
        'margin:16px 0;padding:14px;border:1px solid #49365f;' +
        'border-radius:14px;background:#171421;color:#fff;';

    textPanel.innerHTML = `
        <div style="font-weight:900;font-size:15px;margin-bottom:10px;">
            ✍️ Text Studio
        </div>

        <button type="button" id="mt-photo-add-text"
            style="padding:10px 14px;border:0;border-radius:9px;
            background:#7c3aed;color:white;font-weight:800;">
            + Add text
        </button>

        <div style="margin-top:12px;">
            <label for="mt-photo-text-content">Your text</label>
            <textarea id="mt-photo-text-content" rows="2"
                placeholder="Write something on your photo..."
                style="width:100%;box-sizing:border-box;padding:10px;
                border-radius:9px;background:#252333;color:white;
                border:1px solid #514966;"></textarea>
        </div>

        <div style="display:grid;grid-template-columns:1fr 1fr;
            gap:12px;margin-top:12px;">
            <label style="font-size:12px;">
                Text color
                <input id="mt-photo-text-color" type="color"
                    value="#ffffff" style="display:block;width:100%;height:38px;">
            </label>

            <label style="font-size:12px;">
                Background color
                <input id="mt-photo-text-bg" type="color"
                    value="#000000" style="display:block;width:100%;height:38px;">
            </label>
        </div>

        <label style="display:flex;gap:8px;align-items:center;
            margin-top:10px;font-size:12px;">
            <input type="checkbox" id="mt-photo-text-background">
            Add background behind text
        </label>

        <div style="margin-top:12px;">
            <label for="mt-photo-text-size">
                Text size <span id="mt-photo-text-size-value">7%</span>
            </label>
            <input id="mt-photo-text-size" type="range"
                min="3" max="14" value="7" style="width:100%;">
        </div>

        <div style="margin-top:12px;">
            <label for="mt-photo-text-align">Alignment</label>
            <select id="mt-photo-text-align"
                style="width:100%;padding:10px;border-radius:9px;">
                <option value="center">Center</option>
                <option value="left">Left</option>
                <option value="right">Right</option>
            </select>
        </div>

        <div style="margin-top:12px;">
            <label for="mt-photo-text-layer">Text layers</label>
            <select id="mt-photo-text-layer"
                style="width:100%;padding:10px;border-radius:9px;">
                <option value="">No text layers</option>
            </select>
        </div>

        <button type="button" id="mt-photo-remove-text"
            style="margin-top:12px;padding:9px 12px;border:1px solid #a33;
            border-radius:9px;background:#351b25;color:#fff;">
            Remove selected text
        </button>

        <p style="font-size:11px;color:#aaa;line-height:1.5;">
            Drag the text directly on your photo to position it.
            Your text will be permanently included in the exported image.
        </p>
    `;

    const photoStage = document.querySelector('#photo-stage');
    photoStage.insertAdjacentElement('afterend', textPanel);

    const textContent = textPanel.querySelector('#mt-photo-text-content');
    const textColor = textPanel.querySelector('#mt-photo-text-color');
    const textBg = textPanel.querySelector('#mt-photo-text-bg');
    const textBackground = textPanel.querySelector('#mt-photo-text-background');
    const textSize = textPanel.querySelector('#mt-photo-text-size');
    const textSizeValue = textPanel.querySelector('#mt-photo-text-size-value');
    const textAlign = textPanel.querySelector('#mt-photo-text-align');
    const textLayerSelect = textPanel.querySelector('#mt-photo-text-layer');

    // MiniTik compact Photo Text Studio tabs.
    (function () {
        const addButton = textPanel.querySelector('#mt-photo-add-text');
        const textBox = textContent.parentElement;
        const styleGrid = textColor.parentElement.parentElement;
        const backgroundToggle = textBackground.parentElement;
        const sizeBox = textSize.parentElement;
        const alignBox = textAlign.parentElement;
        const layersBox = textLayerSelect.parentElement;
        const removeButton = textPanel.querySelector('#mt-photo-remove-text');
        const helpText = removeButton.nextElementSibling;

        const tabBar = document.createElement('div');
        tabBar.style.cssText =
            'display:grid;grid-template-columns:repeat(3,minmax(0,1fr));' +
            'gap:7px;margin:12px 0 9px;';

        const content = document.createElement('div');
        content.style.cssText =
            'padding:11px;background:#211d2d;border:1px solid #40364f;' +
            'border-radius:11px;';

        const sections = {};
        const buttons = {};

        ['Text', 'Style', 'Layers'].forEach(function (name) {
            const key = name.toLowerCase();
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = name;
            button.style.cssText =
                'padding:10px 5px;border:1px solid #514966;' +
                'border-radius:9px;background:#252333;color:#ddd;' +
                'font-size:12px;font-weight:800;';

            const section = document.createElement('div');
            section.style.display = 'none';

            button.addEventListener('click', function () {
                Object.keys(sections).forEach(function (item) {
                    sections[item].style.display =
                        item === key ? 'grid' : 'none';
                    buttons[item].style.background =
                        item === key ? '#7137c8' : '#252333';
                    buttons[item].style.color =
                        item === key ? '#fff' : '#ddd';
                    buttons[item].style.borderColor =
                        item === key ? '#a78bfa' : '#514966';
                });
            });

            buttons[key] = button;
            sections[key] = section;
            tabBar.appendChild(button);
        });

        sections.text.style.gap = '8px';
        sections.style.style.gap = '10px';
        sections.layers.style.gap = '9px';

        sections.text.appendChild(textBox);

        [
            styleGrid,
            backgroundToggle,
            sizeBox,
            alignBox
        ].forEach(function (node) {
            sections.style.appendChild(node);
        });

        [
            layersBox,
            removeButton,
            helpText
        ].forEach(function (node) {
            if (node) sections.layers.appendChild(node);
        });

        content.appendChild(sections.text);
        content.appendChild(sections.style);
        content.appendChild(sections.layers);

        addButton.insertAdjacentElement('afterend', tabBar);
        tabBar.insertAdjacentElement('afterend', content);

        buttons.text.click();
    })();


    function activeTextLayer() {
        return textLayers.find(layer => layer.id === activeTextId) || null;
    }

    function updateTextControls() {
        const layer = activeTextLayer();
        const disabled = !layer;

        [
            textContent, textColor, textBg, textBackground,
            textSize, textAlign
        ].forEach(control => {
            control.disabled = disabled;
        });

        if (!layer) {
            textContent.value = '';
            return;
        }

        textContent.value = layer.text;
        textColor.value = layer.color;
        textBg.value = layer.backgroundColor;
        textBackground.checked = layer.background;
        textSize.value = layer.size;
        textSizeValue.textContent = layer.size + '%';
        textAlign.value = layer.align;
    }

    function renderTextStudio() {
        textOverlay.innerHTML = '';

        textLayers.forEach(layer => {
            const item = document.createElement('div');
            item.className = 'mt-photo-text-layer';
            item.dataset.textId = String(layer.id);
            item.textContent = layer.text || '';
            item.contentEditable = 'true';
            item.spellcheck = false;

            const dragHandle = document.createElement('span');
            dragHandle.dataset.textDragHandle = 'true';
            dragHandle.contentEditable = 'false';
            dragHandle.textContent = '⠿';
            dragHandle.style.cssText =
                'position:absolute;right:-19px;top:-19px;' +
                'width:29px;height:29px;border-radius:50%;' +
                'display:flex;align-items:center;justify-content:center;' +
                'background:#7138c8;color:#fff;font-size:19px;' +
                'font-weight:900;cursor:grab;touch-action:none;' +
                'user-select:none;z-index:20;';

            item.addEventListener('input', () => {
                const copy = item.cloneNode(true);
                const handle = copy.querySelector('[data-text-drag-handle]');
                if (handle) handle.remove();

                layer.text = copy.innerText !== undefined
                    ? copy.innerText : copy.textContent;

                if (activeTextId === layer.id) {
                    textContent.value = layer.text;
                }
            });

            const left = cropRect.x + layer.x * cropRect.width;
            const top = cropRect.y + layer.y * cropRect.height;

            item.style.cssText =
                'position:absolute;left:' + (left * 100) + '%;' +
                'top:' + (top * 100) + '%;' +
                'transform:translate(-50%,-50%);' +
                'max-width:' + (cropRect.width * 86) + '%;' +
                'white-space:pre-wrap;overflow-wrap:anywhere;' +
                'font-size:clamp(12px,' + (layer.size * 0.65) + 'vw,42px);' +
                'font-weight:900;line-height:1.15;' +
                'text-align:' + layer.align + ';' +
                'color:' + layer.color + ';' +
                'text-shadow:0 2px 5px #000;' +
                'background:' + (layer.background
                    ? layer.backgroundColor + 'cc' : 'transparent') + ';' +
                'padding:' + (layer.background ? '7px 10px' : '2px') + ';' +
                'border-radius:6px;pointer-events:auto;touch-action:pan-y;' +
                'cursor:text;user-select:text;' +
                (layer.id === activeTextId
                    ? 'outline:2px dashed #a78bfa;outline-offset:4px;'
                    : '');

            item.style.minWidth = '35px';
            item.style.minHeight = '24px';
            item.appendChild(dragHandle);
            textOverlay.appendChild(item);
        });

        textLayerSelect.innerHTML = '';

        if (!textLayers.length) {
            const option = document.createElement('option');
            option.value = '';
            option.textContent = 'No text layers';
            textLayerSelect.appendChild(option);
        } else {
            textLayers.forEach((layer, index) => {
                const option = document.createElement('option');
                option.value = String(layer.id);
                option.textContent = 'Text ' + (index + 1) +
                    ': ' + (layer.text.slice(0, 22) || 'Empty');
                textLayerSelect.appendChild(option);
            });
            textLayerSelect.value = String(activeTextId);
        }

        updateTextControls();
    }

    function updateActiveText(property, value) {
        const layer = activeTextLayer();
        if (!layer) return;

        layer[property] = value;
        renderTextStudio();
    }

    textPanel.querySelector('#mt-photo-add-text').addEventListener('click', () => {
        const layer = {
            id: nextTextId++,
            text: '',
            x: 0.5,
            y: 0.5,
            size: 7,
            color: '#ffffff',
            backgroundColor: '#000000',
            background: false,
            align: 'center'
        };

        textLayers.push(layer);
        activeTextId = layer.id;
        renderTextStudio();

        const editable = textOverlay.querySelector(
            '[data-text-id="' + layer.id + '"]'
        );

        if (editable) {
            // Create a real editable text node before the drag handle.
            const caretNode = document.createTextNode('');
            const handle = editable.querySelector('[data-text-drag-handle]');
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

    textContent.addEventListener('input', () =>
        updateActiveText('text', textContent.value)
    );

    textColor.addEventListener('input', () =>
        updateActiveText('color', textColor.value)
    );

    textBg.addEventListener('input', () =>
        updateActiveText('backgroundColor', textBg.value)
    );

    textBackground.addEventListener('change', () =>
        updateActiveText('background', textBackground.checked)
    );

    textSize.addEventListener('input', () => {
        textSizeValue.textContent = textSize.value + '%';
        updateActiveText('size', Number(textSize.value));
    });

    textAlign.addEventListener('change', () =>
        updateActiveText('align', textAlign.value)
    );

    textLayerSelect.addEventListener('change', () => {
        activeTextId = Number(textLayerSelect.value) || null;
        renderTextStudio();
    });

    textPanel.querySelector('#mt-photo-remove-text').addEventListener('click', () => {
        const index = textLayers.findIndex(layer => layer.id === activeTextId);
        if (index < 0) return;

        textLayers.splice(index, 1);
        activeTextId = textLayers.length
            ? textLayers[Math.max(0, index - 1)].id : null;
        renderTextStudio();
    });

    textOverlay.addEventListener('pointerdown', event => {
        const item = event.target.closest('.mt-photo-text-layer');
        if (!item) return;

        const layer = textLayers.find(
            entry => entry.id === Number(item.dataset.textId)
        );
        if (!layer) return;

        activeTextId = layer.id;

        // Tapping the text selects it for typing.
        // Only the separate handle starts dragging.
        if (!event.target.closest('[data-text-drag-handle]')) {
            textContent.value = layer.text || '';
            return;
        }

        event.preventDefault();

        const bounds = photoCanvas.getBoundingClientRect();
        textDrag = {
            id: layer.id,
            startX: event.clientX,
            startY: event.clientY,
            originalX: layer.x,
            originalY: layer.y,
            width: bounds.width,
            height: bounds.height
        };

        textOverlay.setPointerCapture(event.pointerId);

        textLayers.forEach(entry => {
            const element = textOverlay.querySelector(
                '[data-text-id="' + entry.id + '"]'
            );

            if (element) {
                element.style.outline = entry.id === activeTextId
                    ? '2px dashed #a78bfa'
                    : 'none';
            }
        });
    });

    textOverlay.addEventListener('pointermove', event => {
        if (!textDrag) return;

        const layer = textLayers.find(entry => entry.id === textDrag.id);
        if (!layer) return;

        const dx = (event.clientX - textDrag.startX) /
            Math.max(1, textDrag.width * cropRect.width);
        const dy = (event.clientY - textDrag.startY) /
            Math.max(1, textDrag.height * cropRect.height);

        layer.x = Math.max(0.04, Math.min(0.96, textDrag.originalX + dx));
        layer.y = Math.max(0.04, Math.min(0.96, textDrag.originalY + dy));

        const item = textOverlay.querySelector(
            '[data-text-id="' + textDrag.id + '"]'
        );

        if (item) {
            item.style.left =
                ((cropRect.x + layer.x * cropRect.width) * 100) + '%';
            item.style.top =
                ((cropRect.y + layer.y * cropRect.height) * 100) + '%';
        }
    });

    function stopTextDragging() {
        if (!textDrag) return;
        textDrag = null;
        renderTextStudio();
    }

    textOverlay.addEventListener('pointerup', stopTextDragging);
    textOverlay.addEventListener('pointercancel', stopTextDragging);

    function drawPhotoText(ctx, outputWidth, outputHeight, cropWidth, cropHeight) {
        textLayers.forEach(layer => {
            const value = (layer.text || '').trim();
            if (!value) return;

            const fontSize = Math.max(12, cropHeight * layer.size / 100);
            const maxWidth = cropWidth * 0.86;
            const lineHeight = fontSize * 1.2;

            ctx.save();
            ctx.font = '900 ' + fontSize + 'px sans-serif';
            ctx.textAlign = layer.align;
            ctx.textBaseline = 'middle';

            const words = value.split(/\s+/);
            const lines = [];
            let line = '';

            words.forEach(word => {
                const candidate = line ? line + ' ' + word : word;

                if (line && ctx.measureText(candidate).width > maxWidth) {
                    lines.push(line);
                    line = word;
                } else {
                    line = candidate;
                }
            });

            if (line) lines.push(line);

            const centerX = layer.x * cropWidth - cropWidth / 2;
            const centerY = layer.y * cropHeight - cropHeight / 2;
            const totalHeight = lines.length * lineHeight;

            let textX = centerX;
            if (layer.align === 'left') {
                textX -= maxWidth / 2;
            } else if (layer.align === 'right') {
                textX += maxWidth / 2;
            }

            if (layer.background) {
                const widths = lines.map(text => ctx.measureText(text).width);
                const boxWidth = Math.min(maxWidth, Math.max(...widths)) + fontSize * 0.5;
                const boxX = layer.align === 'left'
                    ? textX - fontSize * 0.25
                    : layer.align === 'right'
                        ? textX - boxWidth + fontSize * 0.25
                        : textX - boxWidth / 2;

                ctx.fillStyle = layer.backgroundColor + 'cc';
                ctx.fillRect(
                    boxX,
                    centerY - totalHeight / 2 - fontSize * 0.2,
                    boxWidth,
                    totalHeight + fontSize * 0.4
                );
            }

            ctx.fillStyle = layer.color;
            ctx.shadowColor = '#000000';
            ctx.shadowBlur = fontSize * 0.12;
            ctx.shadowOffsetY = fontSize * 0.04;

            lines.forEach((text, index) => {
                ctx.fillText(
                    text,
                    textX,
                    centerY - totalHeight / 2 + lineHeight * (index + 0.5),
                    maxWidth
                );
            });

            ctx.restore();
        });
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
            textLayers.length = 0;
            activeTextId = null;
            nextTextId = 1;
            renderTextStudio();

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
        renderTextStudio();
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
        renderTextStudio();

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

        ctx.filter = 'none';
        drawPhotoText(ctx, canvas.width, canvas.height, cropWidth, cropHeight);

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
