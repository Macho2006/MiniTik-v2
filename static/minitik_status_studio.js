(() => {
    'use strict';

    const form = document.querySelector('#gallery-form');
    const input = document.querySelector('#gallery-file');
    const photoEditor = document.querySelector('#photo-editor');
    const videoEditor = document.querySelector('#video-editor');

    if (!form || !input || !photoEditor || !videoEditor) {
        console.warn('MiniTik Status Studio: required editor elements missing.');
        return;
    }

    if (window.MiniTikStatusStudio) return;

    const photoStage = document.querySelector('#photo-stage');
    const videoPreview = document.querySelector('#video-preview');
    const photoText = document.querySelector('#mt-photo-text-panel');
    const videoText = document.querySelector('#minitik-video-text-studio');

    if (!photoStage || !videoPreview) {
        console.warn('MiniTik Status Studio: media previews missing.');
        return;
    }

    const style = document.createElement('style');
    style.id = 'minitik-status-studio-style';
    style.textContent = `
        .mt-status-workspace {
            width:100%;
            margin:12px 0;
            color:#fff;
        }
        .mt-status-preview {
            position:relative;
            width:100%;
            min-height:260px;
            max-height:70vh;
            display:flex;
            align-items:center;
            justify-content:center;
            overflow:hidden;
            background:#050505;
            border:1px solid rgba(255,255,255,.12);
            border-radius:20px;
        }
        .mt-status-preview #photo-stage {
            width:100%;
            max-height:70vh;
            min-height:240px;
            margin:0;
            padding:0;
            border:0;
            border-radius:0;
            background:#050505;
        }
        .mt-status-preview #photo-preview {
            max-height:68vh;
            object-fit:contain;
        }
        .mt-status-trim {
            width:100%;
            box-sizing:border-box;
            margin:0 0 9px;
            padding:10px 12px;
            border:1px solid rgba(255,255,255,.16);
            border-radius:13px;
            background:#17141f;
            color:#fff;
        }
        .mt-status-trim .minitik-trim-panel {
            margin:0 !important;
            padding:0 !important;
            border:0 !important;
            background:transparent !important;
        }
        .mt-status-trim input[type="range"] {
            width:100%;
        }
        .mt-status-preview #video-preview {
            display:block;
            width:100%;
            max-height:70vh !important;
            object-fit:contain;
            border-radius:0 !important;
        }
        .mt-status-toolbar {
            display:flex;
            gap:8px;
            overflow-x:auto;
            padding:12px 2px;
            scrollbar-width:none;
        }
        .mt-status-toolbar::-webkit-scrollbar {display:none;}
        .mt-status-tool {
            flex:0 0 auto;
            min-width:67px;
            min-height:58px;
            padding:8px 10px;
            border:1px solid #383344;
            border-radius:13px;
            background:#1a1822;
            color:#fff;
            font-size:11px;
            font-weight:800;
        }
        .mt-status-tool.active {
            background:#7138c8;
            border-color:#a78bfa;
        }
        .mt-status-tool span {
            display:block;
            font-size:19px;
            margin-bottom:3px;
        }
        .mt-status-drawer {
            display:none;
            max-height:34vh;
            overflow-y:auto;
            padding:12px;
            margin:0 0 12px;
            border:1px solid #393044;
            border-radius:15px;
            background:#17141f;
        }
        .mt-status-drawer.active {display:block;}
        .mt-status-drawer > * {max-width:100%;}
        .mt-status-drawer .mt-crop-workspace {
            margin:0 !important;
            padding:10px !important;
        }
        .mt-status-drawer .photo-stage {
            margin:0;
        }
        .mt-status-drawer .editor-control {
            margin:10px 0;
        }
        .mt-status-drawer input[type="range"] {
            width:100%;
        }
        .mt-status-bottom {
            padding:12px;
            border:1px solid #393044;
            border-radius:17px;
            background:#17141f;
        }
        .mt-status-bottom textarea {
            width:100%;
            min-height:66px !important;
            box-sizing:border-box;
            resize:vertical;
            border:1px solid #494253;
            border-radius:12px;
            background:#0e0d13;
            color:white;
            padding:12px;
            font-size:14px;
        }
        .mt-status-bottom button[type="submit"] {
            display:block;
            width:100%;
            min-height:49px;
            margin-top:10px;
            border:0;
            border-radius:13px;
            background:linear-gradient(100deg,#7138c8,#ff2868);
            color:#fff;
            font-size:15px;
            font-weight:900;
        }
        .mt-status-add-media {
            width:100%;
            min-height:43px;
            margin:8px 0;
            border:1px solid #55416f;
            border-radius:12px;
            background:#211a2d;
            color:#fff;
            font-weight:800;
        }
        .mt-status-workspace [hidden] {display:none !important;}
        .mt-status-camera {
            border-radius:17px;
            overflow:hidden;
        }
        @media(max-width:480px) {
            .mt-status-preview {
                min-height:250px;
                max-height:65vh;
                border-radius:15px;
            }
            .mt-status-drawer {max-height:32vh;}
            .mt-status-bottom {padding:10px;}
        }
    `;
    document.head.appendChild(style);

    const workspace = document.createElement('section');
    workspace.className = 'mt-status-workspace';
    workspace.id = 'minitik-status-workspace';

    const trimArea = document.createElement('section');
    trimArea.className = 'mt-status-trim';
    trimArea.hidden = true;

    const trimPanel = videoEditor.querySelector('.minitik-trim-panel');
    if (trimPanel) trimArea.appendChild(trimPanel);

    const previewArea = document.createElement('div');
    previewArea.className = 'mt-status-preview';

    const toolbar = document.createElement('div');
    toolbar.className = 'mt-status-toolbar';

    const drawer = document.createElement('div');
    drawer.className = 'mt-status-drawer';
    drawer.id = 'mt-status-drawer';

    const bottom = document.createElement('div');
    bottom.className = 'mt-status-bottom';

    const addMedia = document.createElement('button');
    addMedia.type = 'button';
    addMedia.className = 'mt-status-add-media';
    addMedia.textContent = '＋ Choose photo or video';
    addMedia.addEventListener('click', () => input.click());

    workspace.append(trimArea, previewArea, addMedia, toolbar, drawer, bottom);

    // Keep the original preview elements and their inner canvas structures.
    form.insertBefore(workspace, photoEditor);
    previewArea.appendChild(photoStage);
    previewArea.appendChild(videoPreview);

    // Keep the original file input and hidden upload fields in the form.
    input.style.display = 'none';
    const fileLabel = form.querySelector('label');
    if (fileLabel) fileLabel.style.display = 'none';

    // Collect the original editing controls into compact tool drawers.
    const groups = [];

    function makeGroup(name, nodes) {
        const panel = document.createElement('div');
        panel.className = 'mt-status-tool-panel';
        panel.dataset.tool = name;

        let moved = false;
        nodes.forEach(node => {
            if (node && node.isConnected) {
                panel.appendChild(node);
                moved = true;
            }
        });

        if (!moved) return null;
        drawer.appendChild(panel);
        groups.push({name, panel});
        return panel;
    }

    makeGroup('Filters', [
        photoEditor.querySelector('.filter-list')
    ]);

    makeGroup('Adjust', [
        ...photoEditor.querySelectorAll('.editor-control')
    ]);

    makeGroup('Crop', [
        photoEditor.querySelector('.editor-actions'),
        videoEditor.querySelector('.mt-crop-workspace')
    ]);

    makeGroup('Text', [
        photoText,
        videoText
    ]);

    makeGroup('Speed', [
        document.querySelector('#video-speed')?.parentElement
    ]);

    makeGroup('Audio', [
        document.querySelector('#minitik-audio-mixer')
    ]);

    makeGroup('Cover', [
        document.querySelector('#capture-video-cover')?.parentElement
    ]);

    makeGroup('Export', [
        document.querySelector('#video-export-progress')?.parentElement
    ]);

    // Keep the photo/video editor containers available to existing JS,
    // but hide their now-empty outer shells.
    photoEditor.style.display = 'none';
    videoEditor.style.display = 'none';

    // Move the original caption and submit button into the bottom dock.
    const caption = form.querySelector('textarea[name="caption"]');
    const submit = form.querySelector('button[type="submit"]');

    if (caption) bottom.appendChild(caption);
    if (submit) {
        submit.textContent = 'Share Post';
        bottom.appendChild(submit);
    }

    // Build the compact editing toolbar.
    const icons = {
        Filters: '◐',
        Adjust: '☼',
        Crop: '▣',
        Text: 'T',
        Speed: '↗',
        Audio: '♫',
        Cover: '▧',
        Export: '⇧'
    };

    const buttons = [];

    function currentMode() {
        const file = input.files && input.files[0];
        return file && file.type.startsWith('video/') ? 'video' : 'photo';
    }

    function allowedForMode(name, mode) {
        if (mode === 'photo') {
            return ['Filters', 'Adjust', 'Crop', 'Text'].includes(name);
        }
        return ['Crop', 'Text', 'Speed', 'Audio', 'Cover', 'Export'].includes(name);
    }

    function setMode() {
        const mode = currentMode();

        photoStage.hidden = mode !== 'photo';
        videoPreview.hidden = mode !== 'video';

        trimArea.hidden = mode !== 'video' ||
            !(input.files && input.files[0]) || !trimPanel;

        groups.forEach(group => {
            group.panel.hidden = !allowedForMode(group.name, mode);
        });

        buttons.forEach(item => {
            item.button.hidden = !allowedForMode(item.name, mode);
        });

        closeDrawer();
    }

    function closeDrawer() {
        drawer.classList.remove('active');
        drawer.querySelectorAll('.mt-status-tool-panel').forEach(panel => {
            panel.style.display = 'none';
        });
        buttons.forEach(item => item.button.classList.remove('active'));
    }

    groups.forEach(group => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'mt-status-tool';
        button.innerHTML = '<span>' + icons[group.name] + '</span>' + group.name;

        button.addEventListener('click', () => {
            const alreadyOpen =
                drawer.classList.contains('active') &&
                group.panel.style.display !== 'none';

            closeDrawer();

            if (!alreadyOpen) {
                drawer.classList.add('active');
                group.panel.style.display = 'block';
                button.classList.add('active');
            }
        });

        toolbar.appendChild(button);
        buttons.push({name:group.name, button});
        group.panel.style.display = 'none';
    });

    // Show a useful starting state before a file is selected.
    const emptyMessage = document.createElement('div');
    emptyMessage.id = 'mt-status-empty';
    emptyMessage.textContent = 'Choose a photo or video to start editing.';
    emptyMessage.style.cssText =
        'padding:30px 16px;text-align:center;color:#aaa;font-size:13px;';
    previewArea.appendChild(emptyMessage);

    function updateSelection() {
        const file = input.files && input.files[0];
        emptyMessage.hidden = !!file;
        addMedia.textContent = file ? '＋ Change media' : '＋ Choose photo or video';
        setMode();
    }

    input.addEventListener('change', () => {
        setTimeout(updateSelection, 0);
    });

    // Keep the camera workflow available with the same compact visual style.
    const cameraPreview = document.querySelector('#camera-preview');
    const cameraControls = document.querySelector('#camera-controls');
    const cameraForm = document.querySelector('#camera-form');

    if (cameraPreview) cameraPreview.classList.add('mt-status-camera');
    if (cameraControls) {
        cameraControls.style.display = 'flex';
        cameraControls.style.flexWrap = 'wrap';
        cameraControls.style.gap = '8px';
    }
    if (cameraForm) {
        cameraForm.querySelectorAll('textarea').forEach(el => {
            el.style.minHeight = '65px';
        });
        const cameraSubmit = cameraForm.querySelector('button[type="submit"]');
        if (cameraSubmit) cameraSubmit.textContent = 'Share Post';
    }

    updateSelection();

    window.MiniTikStatusStudio = {
        close: closeDrawer,
        refresh: updateSelection
    };
})();
