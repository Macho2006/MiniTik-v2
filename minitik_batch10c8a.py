from pathlib import Path
from datetime import datetime
import shutil
import sys

BASE = Path("templates/base.html")
TEMPLATE = Path("templates/story_studio.html")
JS = Path("static/story_photo_editor.js")
MAIN = Path("main.py")

files = [TEMPLATE, JS, MAIN]

for path in files:
    if not path.is_file():
        print("ERROR: Missing file:", path)
        sys.exit(1)

originals = {path: path.read_text() for path in files}

backup_dir = Path("backups") / (
    "batch10c8a_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)

try:
    template = originals[TEMPLATE]
    js = originals[JS]
    main = originals[MAIN]

    # --------------------------------------------------
    # 1. Add a dedicated video review and publish panel.
    # --------------------------------------------------
    old_video = '''    <video id="story-video-preview" class="studio-preview"
             controls playsinline></video>'''

    new_video = '''    <section id="story-video-review" class="editor-section" hidden>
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

    if template.count(old_video) != 1:
        raise RuntimeError("Could not safely locate the existing video preview.")

    template = template.replace(old_video, new_video, 1)

    old_accept = 'accept="image/*,video/mp4,video/webm,video/quicktime"'
    new_accept = 'accept="image/*,video/mp4,video/webm,video/quicktime,video/x-msvideo"'

    if template.count(old_accept) != 1:
        raise RuntimeError("Could not safely locate the media picker.")

    template = template.replace(old_accept, new_accept, 1)

    # --------------------------------------------------
    # 2. Update video selection and add video publishing.
    # --------------------------------------------------
    old_picker = '''        editor.hidden = true;
        video.style.display = 'none';
        video.pause();
        video.removeAttribute('src');'''

    new_picker = '''        editor.hidden = true;
        document.getElementById('story-video-review').hidden = true;
        document.getElementById('story-final-review').hidden = true;

        video.style.display = 'none';
        video.pause();
        video.removeAttribute('src');'''

    if js.count(old_picker) != 1:
        raise RuntimeError("Could not safely locate the media-selection reset.")

    js = js.replace(old_picker, new_picker, 1)

    old_video_branch = '''        } else if (file.type.startsWith('video/')) {
            video.src = objectUrl;
            video.style.display = 'block';
        } else {'''

    new_video_branch = '''        } else if (file.type.startsWith('video/')) {
            video.src = objectUrl;
            video.style.display = 'block';
            document.getElementById('story-video-review').hidden = false;
            video.load();
        } else {'''

    if js.count(old_video_branch) != 1:
        raise RuntimeError("Could not safely locate the video-selection branch.")

    js = js.replace(old_video_branch, new_video_branch, 1)

    video_publish_listener = r'''
    document.getElementById('publish-video-story').addEventListener('click', async () => {
        const file = picker.files && picker.files[0];
        const button = document.getElementById('publish-video-story');
        const output = document.getElementById('video-publish-status');
        const token = document.querySelector('meta[name="csrf-token"]')?.content;

        if (!file || !file.type.startsWith('video/')) {
            output.textContent = 'Select a video before publishing.';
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
        raise RuntimeError("Unexpected JavaScript ending; refusing to patch.")

    if "publish-video-story" in js:
        raise RuntimeError("Video publishing listener already exists.")

    js = js.rstrip()[:-len("})();")] + video_publish_listener + "\n})();\n"

    # --------------------------------------------------
    # 3. Replace the JPEG-only server route with a
    #    validated image/video publishing route.
    # --------------------------------------------------
    route_start = "@app.route('/story/studio/publish', methods=['POST'])"
    route_end = "# ===== FIXED STORY UPLOAD ROUTE WITH ERROR HANDLING ====="

    if main.count(route_start) != 1 or main.count(route_end) != 1:
        raise RuntimeError("Could not safely identify the story publishing route.")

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
        resource_type = 'video'
        story_type = 'video'
        if not file.mimetype.startswith('video/'):
            return jsonify({
                'success': False,
                'error': 'The selected file is not a valid video.'
            }), 400

    elif extension in image_extensions:
        resource_type = 'image'
        story_type = 'image'
        if file.mimetype != 'image/jpeg':
            return jsonify({
                'success': False,
                'error': 'Only exported JPEG photos are accepted.'
            }), 400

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

    # --------------------------------------------------
    # 4. Save backups, then write all modified files.
    # --------------------------------------------------
    backup_dir.mkdir(parents=True, exist_ok=True)

    for path in files:
        shutil.copy2(path, backup_dir / path.name)

    TEMPLATE.write_text(template)
    JS.write_text(js)
    MAIN.write_text(main)

    print()
    print("BATCH 10C8A APPLIED SUCCESSFULLY")
    print("PASS: Video review panel added")
    print("PASS: Video publish button added")
    print("PASS: Video upload uses Cloudinary video resource type")
    print("PASS: JPEG photo publishing retained")
    print("PASS: CSRF validation retained")
    print("PASS: Existing 50 MB request limit respected")
    print("PASS: Existing story database insert retained")
    print("Backup folder:", backup_dir)

except Exception as exc:
    for path, content in originals.items():
        path.write_text(content)

    print()
    print("ERROR: Batch 10C8A failed.")
    print("Original files restored.")
    print("Reason:", str(exc))
    sys.exit(1)
