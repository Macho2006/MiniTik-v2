from pathlib import Path
from datetime import datetime
import shutil
import re
import sys

TEMPLATE = Path("templates/story_studio.html")
JS = Path("static/story_photo_editor.js")
MAIN = Path("main.py")

FILES = [TEMPLATE, JS, MAIN]

for path in FILES:
    if not path.is_file():
        print("ERROR: Missing file:", path)
        sys.exit(1)

originals = {path: path.read_text() for path in FILES}

try:
    template = originals[TEMPLATE]
    js = originals[JS]
    main = originals[MAIN]

    # 1. Add the dedicated video review panel.
    video_pattern = (
        r'(?m)^[ \t]*<video id="story-video-preview" '
        r'class="studio-preview"\s*'
        r'\n[ \t]*controls playsinline></video>'
    )

    video_replacement = '''    <section id="story-video-review" class="editor-section" hidden>
        <strong>Final video story preview</strong>
        <video id="story-video-preview" class="studio-preview"
               controls playsinline></video>

        <button type="button" id="publish-video-story"
                class="export-photo">
            Publish video story
        </button>

        <p id="video-publish-status" class="studio-note"
           aria-live="polite"></p>
    </section>'''

    template, count = re.subn(
        video_pattern, video_replacement, template, count=1
    )
    if count != 1:
        raise RuntimeError("Video preview element was not found exactly once.")

    old_accept = (
        'accept="image/*,video/mp4,video/webm,video/quicktime"'
    )
    new_accept = (
        'accept="image/*,video/mp4,video/webm,video/quicktime,video/x-msvideo"'
    )

    if template.count(old_accept) != 1:
        raise RuntimeError("Media picker accept attribute did not match.")

    template = template.replace(old_accept, new_accept, 1)

    # 2. Reset the video review when a new file is selected.
    old_reset = '''        editor.hidden = true;
        video.style.display = 'none';
        video.pause();
        video.removeAttribute('src');'''

    new_reset = '''        editor.hidden = true;
        document.getElementById('story-video-review').hidden = true;
        document.getElementById('story-final-review').hidden = true;

        video.style.display = 'none';
        video.pause();
        video.removeAttribute('src');
        video.load();'''

    if js.count(old_reset) != 1:
        raise RuntimeError("Media reset section did not match.")

    js = js.replace(old_reset, new_reset, 1)

    # 3. Detect videos by MIME type or filename extension.
    old_branch = '''        if (file.type.startsWith('image/')) {
            const nextImage = new Image();'''

    new_branch = '''        const isVideoFile =
            file.type.startsWith('video/') ||
            /\\.(mp4|mov|avi|webm)$/i.test(file.name);

        const isImageFile =
            file.type.startsWith('image/') ||
            /\\.(jpg|jpeg|png|gif)$/i.test(file.name);

        if (isImageFile && !isVideoFile) {
            const nextImage = new Image();'''

    if js.count(old_branch) != 1:
        raise RuntimeError("Image selection branch did not match.")

    js = js.replace(old_branch, new_branch, 1)

    old_video_branch = '''        } else if (file.type.startsWith('video/')) {
            video.src = objectUrl;
            video.style.display = 'block';'''

    new_video_branch = '''        } else if (isVideoFile) {
            video.src = objectUrl;
            video.style.display = 'block';
            document.getElementById('story-video-review').hidden = false;
            video.load();'''

    if js.count(old_video_branch) != 1:
        raise RuntimeError("Video selection branch did not match.")

    js = js.replace(old_video_branch, new_video_branch, 1)

    # 4. Add the video publishing listener.
    if "publish-video-story" in js:
        raise RuntimeError("Video publishing listener already exists.")

    listener = r'''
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

        if (file.size > 50 * 1024 * 1024) {
            output.textContent = 'Video exceeds the 50 MB upload limit.';
            return;
        }

        button.disabled = true;
        output.textContent = 'Uploading your video story...';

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
                throw new Error(result.error || 'Video publishing failed.');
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
'''

    if not js.rstrip().endswith('})();'):
        raise RuntimeError("Unexpected JavaScript ending.")

    js = js.rstrip()[:-len('})();')] + listener + '\n})();\n'

    # 5. Replace only the Story Studio publishing route.
    route_start = "@app.route('/story/studio/publish', methods=['POST'])"
    route_end = "# ===== FIXED STORY UPLOAD ROUTE WITH ERROR HANDLING ====="

    if main.count(route_start) != 1 or main.count(route_end) != 1:
        raise RuntimeError("Could not safely identify the publishing route.")

    start = main.index(route_start)
    end = main.index(route_end, start)

    new_route = '''@app.route('/story/studio/publish', methods=['POST'])
@login_required
def story_studio_publish():
    try:
        validate_csrf(request.headers.get('X-CSRFToken', ''))
    except Exception:
        return jsonify({
            'success': False,
            'error': 'Security token invalid. Refresh and try again.'
        }), 400

    file = request.files.get('story')

    if not file or not file.filename:
        return jsonify({
            'success': False,
            'error': 'Select a photo or video first.'
        }), 400

    if not allowed_file(file.filename):
        return jsonify({
            'success': False,
            'error': 'Unsupported story file type.'
        }), 400

    extension = file.filename.rsplit('.', 1)[1].lower()
    video_extensions = {'mp4', 'mov', 'avi', 'webm'}
    image_extensions = {'jpg', 'jpeg'}

    if extension in video_extensions:
        if file.mimetype and not file.mimetype.startswith('video/'):
            return jsonify({
                'success': False,
                'error': 'The selected file does not have a valid video type.'
            }), 400

        resource_type = 'video'
        story_type = 'video'

    elif extension in image_extensions:
        if file.mimetype != 'image/jpeg':
            return jsonify({
                'success': False,
                'error': 'Only exported JPEG photos are accepted.'
            }), 400

        resource_type = 'image'
        story_type = 'image'

    else:
        return jsonify({
            'success': False,
            'error': 'Unsupported story format.'
        }), 400

    try:
        result = cloudinary.uploader.upload(
            file,
            resource_type=resource_type,
            folder='minitik_stories',
            quality='auto',
            fetch_format='auto'
        )

        conn = get_db()
        try:
            c = conn.cursor()
            c.execute(
                "INSERT INTO stories (username, video, timestamp, type) "
                "VALUES (%s,%s,%s,%s)",
                (
                    current_user.username,
                    result['secure_url'],
                    time.time(),
                    story_type
                )
            )
            conn.commit()
        finally:
            conn.close()

        message = (
            'Video story published successfully!'
            if story_type == 'video'
            else 'Photo story published successfully!'
        )

        flash(message)

        return jsonify({
            'success': True,
            'message': message,
            'redirect': url_for(
                'profile',
                username=current_user.username
            )
        })

    except Exception as e:
        print(
            f"STORY STUDIO PUBLISH ERROR: {type(e).__name__}: {e}",
            flush=True
        )
        return jsonify({
            'success': False,
            'error': 'Publishing failed. Please try again.'
        }), 500


'''

    main = main[:start] + new_route + main[end:]

    # 6. Verify the configured upload limit before writing.
    if "app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024" not in main:
        raise RuntimeError("Expected 50 MB upload limit was not found.")

    # 7. Back up all files before changing them.
    backup_dir = Path("backups") / (
        "batch10c8a_fix_" + datetime.now().strftime("%Y%m%d_%H%M%S")
    )
    backup_dir.mkdir(parents=True, exist_ok=True)

    for path in FILES:
        shutil.copy2(path, backup_dir / path.name)

    TEMPLATE.write_text(template)
    JS.write_text(js)
    MAIN.write_text(main)

    print()
    print("BATCH 10C8A CORRECTED PATCH APPLIED")
    print("PASS: Video review panel added")
    print("PASS: Video preview and selection handling updated")
    print("PASS: Video publishing listener added")
    print("PASS: JPEG photo publishing retained")
    print("PASS: CSRF validation retained")
    print("PASS: 50 MB upload limit verified")
    print("Backup folder:", backup_dir)

except Exception as exc:
    for path, content in originals.items():
        path.write_text(content)

    print()
    print("ERROR: Corrected batch failed.")
    print("Original target files restored.")
    print("Reason:", str(exc))
    sys.exit(1)
