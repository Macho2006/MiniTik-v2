from pathlib import Path
import shutil
import time

main_path = Path("main.py")
admin_path = Path("templates/admin.html")
js_path = Path("static/video_editor.js")

for path in (main_path, admin_path, js_path):
    if not path.exists():
        raise SystemExit(f"STOP: Missing file: {path}")

main = main_path.read_text()
admin = admin_path.read_text()
js = js_path.read_text()

# Verify every insertion point before changing anything.
checks = [
    (main, '    # Performance indexes for frequently used app actions',
     "database insertion point"),
    (main, "    return render_template('admin.html', users=users, videos=videos, tickets=tickets)",
     "admin render line"),
    (main, "@app.route('/admin/ban/<username>', methods=['POST'])",
     "admin route insertion point"),
    (admin, '<h3>Users</h3>', "admin template users heading"),
    (js, '<h3 style="margin:0 0 14px;">Audio Studio</h3>',
     "Audio Studio heading"),
    (js, "    const audioStatus = editor.querySelector('#minitik-audio-status');",
     "Audio Studio JavaScript insertion point"),
    (js, "            const musicElement = new Audio();",
     "music audio element"),
    (js, "        if (musicUrl) {\n            URL.revokeObjectURL(musicUrl);",
     "music file handler"),
]

for content, marker, description in checks:
    if marker not in content:
        raise SystemExit(f"STOP: Could not find {description}. No files changed.")

stamp = str(int(time.time()))
for path in (main_path, admin_path, js_path):
    shutil.copy2(path, Path(str(path) + ".before_sound_library_" + stamp))

# 1. Database table.
database_sql = """    # MiniTik built-in sound library
    c.execute('''CREATE TABLE IF NOT EXISTS sound_library(
        id SERIAL PRIMARY KEY,
        title TEXT NOT NULL,
        artist TEXT DEFAULT '',
        category TEXT NOT NULL,
        audio_url TEXT NOT NULL,
        cover_url TEXT DEFAULT '',
        duration REAL DEFAULT 0,
        is_active BOOLEAN DEFAULT TRUE,
        added_by TEXT DEFAULT '',
        created_at REAL
    )''')

"""
main = main.replace(
    '    # Performance indexes for frequently used app actions',
    database_sql + '    # Performance indexes for frequently used app actions',
    1
)

# 2. Admin dashboard loads sound records.
old_render = "    return render_template('admin.html', users=users, videos=videos, tickets=tickets)"
new_render = """    c.execute("SELECT * FROM sound_library ORDER BY created_at DESC, id DESC")
    sounds = c.fetchall()
    conn.close()
    return render_template(
        'admin.html',
        users=users,
        videos=videos,
        tickets=tickets,
        sounds=sounds
    )"""

# Avoid closing the connection twice.
main = main.replace(
    "    c.execute(\"SELECT * FROM support_tickets ORDER BY timestamp DESC\")\n"
    "    tickets = c.fetchall()\n"
    "    conn.close()\n"
    + old_render,
    "    c.execute(\"SELECT * FROM support_tickets ORDER BY timestamp DESC\")\n"
    "    tickets = c.fetchall()\n"
    + new_render,
    1
)

# 3. Admin upload, activate/deactivate, and public library API.
sound_routes = r'''
# ===== MINITIK SOUND LIBRARY =====
@app.route('/admin/sounds/add', methods=['POST'])
@login_required
def admin_add_sound():
    if not current_user.is_admin:
        return "Access Denied", 403

    try:
        validate_csrf(request.form.get('csrf_token', ''))

        title = request.form.get('title', '').strip()
        artist = request.form.get('artist', '').strip()
        category = request.form.get('category', '').strip()
        audio_file = request.files.get('audio')
        cover_file = request.files.get('cover')

        allowed_audio = {'mp3', 'wav', 'ogg', 'm4a', 'aac', 'webm'}

        if not title or not category:
            raise ValueError("Sound title and category are required.")

        if not audio_file or not audio_file.filename:
            raise ValueError("Choose an audio file.")

        if '.' not in audio_file.filename:
            raise ValueError("Audio file must have a valid extension.")

        extension = audio_file.filename.rsplit('.', 1)[1].lower()
        if extension not in allowed_audio:
            raise ValueError("Supported audio: MP3, WAV, OGG, M4A, AAC or WEBM.")

        upload_result = cloudinary.uploader.upload(
            audio_file,
            resource_type="video",
            folder="minitik_sounds",
            use_filename=True,
            unique_filename=True
        )
        audio_url = upload_result.get('secure_url')
        if not audio_url:
            raise ValueError("Cloudinary did not return an audio URL.")

        cover_url = ''
        if cover_file and cover_file.filename:
            cover_result = cloudinary.uploader.upload(
                cover_file,
                resource_type="image",
                folder="minitik_sound_covers"
            )
            cover_url = cover_result.get('secure_url', '')

        duration = upload_result.get('duration') or 0

        conn = get_db()
        c = conn.cursor()
        c.execute("""
            INSERT INTO sound_library
            (title, artist, category, audio_url, cover_url,
             duration, is_active, added_by, created_at)
            VALUES (%s,%s,%s,%s,%s,%s,TRUE,%s,%s)
        """, (
            title, artist, category, audio_url, cover_url,
            duration, current_user.username, time.time()
        ))
        conn.commit()
        conn.close()

        flash("Sound added to the MiniTik library.")
    except Exception as e:
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
        print(
            f"MINITIK SOUND UPLOAD ERROR: {type(e).__name__}: {e}",
            flush=True
        )
        flash(f"Sound upload failed: {e}")

    return redirect('/admin')


@app.route('/admin/sounds/<int:sound_id>/toggle', methods=['POST'])
@login_required
def admin_toggle_sound(sound_id):
    if not current_user.is_admin:
        return "Access Denied", 403

    try:
        validate_csrf(request.form.get('csrf_token', ''))
        conn = get_db()
        c = conn.cursor()
        c.execute("""
            UPDATE sound_library
            SET is_active = NOT is_active
            WHERE id = %s
        """, (sound_id,))
        conn.commit()
        conn.close()
        flash("Sound visibility updated.")
    except Exception as e:
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
        flash(f"Could not update sound: {e}")

    return redirect('/admin')


@app.route('/api/sounds')
@login_required
def api_sound_library():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT id, title, artist, category, audio_url,
               cover_url, duration
        FROM sound_library
        WHERE is_active = TRUE
        ORDER BY created_at DESC, id DESC
    """)
    sounds = c.fetchall()
    conn.close()
    return jsonify({"sounds": sounds})


# ===== END MINITIK SOUND LIBRARY =====

'''

main = main.replace(
    "@app.route('/admin/ban/<username>', methods=['POST'])",
    sound_routes + "@app.route('/admin/ban/<username>', methods=['POST'])",
    1
)

# 4. Admin dashboard sound upload and management section.
admin_section = r'''
<h3 style="margin-top:30px;color:#ff0050;">MiniTik Sound Library</h3>
<p>Add original or properly licensed tracks for everyone to use in the video editor.</p>

<form method="POST" action="/admin/sounds/add"
      enctype="multipart/form-data"
      style="background:#181818;padding:16px;border-radius:12px;margin:15px 0;">
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">

    <label>Sound title</label>
    <input name="title" required maxlength="120"
           placeholder="e.g. Afrobeat Bounce"
           style="display:block;width:100%;padding:11px;margin:7px 0 12px;">

    <label>Artist / creator</label>
    <input name="artist" maxlength="120"
           placeholder="Artist or creator name"
           style="display:block;width:100%;padding:11px;margin:7px 0 12px;">

    <label>Category</label>
    <select name="category" required
            style="display:block;width:100%;padding:11px;margin:7px 0 12px;">
        <option value="Trending">Trending</option>
        <option value="Afrobeats">Afrobeats</option>
        <option value="Instrumentals">Instrumentals</option>
        <option value="Chill">Chill</option>
        <option value="Sound Effects">Sound Effects</option>
        <option value="My Sounds">My Sounds</option>
    </select>

    <label>Audio file</label>
    <input type="file" name="audio"
           accept=".mp3,.wav,.ogg,.m4a,.aac,.webm,audio/*"
           required style="display:block;width:100%;margin:8px 0 14px;">

    <label>Optional cover image</label>
    <input type="file" name="cover" accept="image/*"
           style="display:block;width:100%;margin:8px 0 14px;">

    <button type="submit"
            style="background:#ff0050;color:white;border:0;padding:12px 18px;border-radius:8px;font-weight:bold;">
        Add sound to library
    </button>
</form>

<h4>Uploaded sounds</h4>
<table>
<tr><th>Title</th><th>Artist</th><th>Category</th><th>Status</th><th>Action</th></tr>
{% for s in sounds %}
<tr>
    <td>{{ s.title }}</td>
    <td>{{ s.artist }}</td>
    <td>{{ s.category }}</td>
    <td>{{ 'Active' if s.is_active else 'Hidden' }}</td>
    <td>
        <form method="POST" action="/admin/sounds/{{ s.id }}/toggle">
            <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
            <button class="btn" type="submit">
                {{ 'Hide' if s.is_active else 'Activate' }}
            </button>
        </form>
    </td>
</tr>
{% else %}
<tr><td colspan="5">No sounds have been uploaded yet.</td></tr>
{% endfor %}
</table>

'''

admin = admin.replace(
    '<h3>Users</h3>',
    admin_section + '<h3>Users</h3>',
    1
)

# 5. Add the sound browser to the Audio Studio interface.
library_html = r'''
            <div id="minitik-library-panel"
                 style="margin:0 0 15px;padding:12px;background:#202020;border-radius:10px;">
                <button type="button" id="minitik-library-open"
                        style="width:100%;padding:12px;border:0;border-radius:8px;background:#ff0050;color:white;font-weight:bold;">
                    Browse MiniTik sounds
                </button>
                <div id="minitik-library-content" style="display:none;margin-top:12px;">
                    <input id="minitik-library-search" type="search"
                           placeholder="Search sounds or artists..."
                           style="box-sizing:border-box;width:100%;padding:11px;border-radius:8px;border:1px solid #444;background:#111;color:white;">
                    <div id="minitik-library-categories"
                         style="display:flex;gap:7px;overflow-x:auto;padding:12px 0;">
                    </div>
                    <div id="minitik-library-results"></div>
                    <p id="minitik-library-message"
                       style="font-size:12px;color:#aaa;">Loading sounds...</p>
                </div>
            </div>
'''

js = js.replace(
    '<h3 style="margin:0 0 14px;">Audio Studio</h3>',
    '<h3 style="margin:0 0 14px;">Audio Studio</h3>\n' + library_html,
    1
)

# 6. Sound browser logic. It uses a separate preview player so previews
# do not interfere with the editor's audio-mixing player.
library_js = r'''
    // MiniTik built-in sound browser
    const libraryOpen = editor.querySelector('#minitik-library-open');
    const libraryContent = editor.querySelector('#minitik-library-content');
    const librarySearch = editor.querySelector('#minitik-library-search');
    const libraryCategories = editor.querySelector('#minitik-library-categories');
    const libraryResults = editor.querySelector('#minitik-library-results');
    const libraryMessage = editor.querySelector('#minitik-library-message');

    let librarySounds = [];
    let activeLibraryCategory = 'All';
    let libraryPreviewAudio = new Audio();
    libraryPreviewAudio.preload = 'none';

    function stopLibraryPreview() {
        libraryPreviewAudio.pause();
        libraryPreviewAudio.removeAttribute('src');
        libraryPreviewAudio.load();
    }

    function renderLibraryCategories() {
        const categories = ['All', 'Trending', 'Afrobeats',
            'Instrumentals', 'Chill', 'Sound Effects', 'My Sounds'];

        libraryCategories.textContent = '';

        categories.forEach(function (category) {
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = category;
            button.style.cssText =
                'white-space:nowrap;padding:8px 11px;border:0;border-radius:20px;' +
                'background:' + (activeLibraryCategory === category ? '#ff0050' : '#383838') +
                ';color:white;';
            button.addEventListener('click', function () {
                activeLibraryCategory = category;
                renderLibraryCategories();
                renderLibrarySounds();
            });
            libraryCategories.appendChild(button);
        });
    }

    function renderLibrarySounds() {
        const search = librarySearch.value.trim().toLowerCase();
        libraryResults.textContent = '';

        const filtered = librarySounds.filter(function (sound) {
            const categoryMatches = activeLibraryCategory === 'All' ||
                sound.category === activeLibraryCategory;
            const textMatches =
                String(sound.title || '').toLowerCase().includes(search) ||
                String(sound.artist || '').toLowerCase().includes(search);
            return categoryMatches && textMatches;
        });

        if (!filtered.length) {
            libraryMessage.textContent = librarySounds.length
                ? 'No sounds match this search.'
                : 'No sounds have been added yet.';
            return;
        }

        libraryMessage.textContent = filtered.length + ' sound(s)';

        filtered.forEach(function (sound) {
            const card = document.createElement('div');
            card.style.cssText =
                'display:flex;align-items:center;gap:10px;padding:10px 0;' +
                'border-bottom:1px solid #383838;';

            if (sound.cover_url) {
                const cover = document.createElement('img');
                cover.src = sound.cover_url;
                cover.alt = '';
                cover.style.cssText =
                    'width:48px;height:48px;object-fit:cover;border-radius:8px;';
                card.appendChild(cover);
            }

            const details = document.createElement('div');
            details.style.cssText = 'flex:1;min-width:0;';
            const title = document.createElement('strong');
            title.textContent = sound.title || 'Untitled sound';
            title.style.display = 'block';
            const artist = document.createElement('small');
            artist.textContent = (sound.artist || 'MiniTik sound') +
                ' · ' + (sound.category || '');
            artist.style.color = '#aaa';
            details.appendChild(title);
            details.appendChild(artist);
            card.appendChild(details);

            const preview = document.createElement('button');
            preview.type = 'button';
            preview.textContent = 'Preview';
            preview.style.cssText =
                'padding:8px;border:0;border-radius:7px;background:#383838;color:white;';
            preview.addEventListener('click', function () {
                stopLibraryPreview();
                libraryPreviewAudio.src = sound.audio_url;
                libraryPreviewAudio.play().then(function () {
                    preview.textContent = 'Playing';
                }).catch(function () {
                    libraryMessage.textContent =
                        'Could not preview this sound. Check the audio file.';
                });
            });

            const use = document.createElement('button');
            use.type = 'button';
            use.textContent = 'Use';
            use.style.cssText =
                'padding:8px 11px;border:0;border-radius:7px;background:#ff0050;color:white;';
            use.addEventListener('click', function () {
                try {
                    stopLibraryPreview();

                    if (musicUrl && musicUrl.startsWith('blob:')) {
                        URL.revokeObjectURL(musicUrl);
                    }
                    musicUrl = null;

                    setupAudioGraph();
                    musicAudio.pause();
                    musicAudio.crossOrigin = 'anonymous';
                    musicAudio.src = sound.audio_url;
                    musicAudio.load();

                    musicSelected = true;
                    musicFileInput.value = '';
                    musicName.textContent = sound.title +
                        (sound.artist ? ' — ' + sound.artist : '');
                    audioStatus.textContent =
                        'MiniTik sound added. Play the video to hear it with the original audio.';

                    libraryMessage.textContent =
                        sound.title + ' added to your video.';
                } catch (error) {
                    audioStatus.textContent = error.message;
                }
            });

            card.appendChild(preview);
            card.appendChild(use);
            libraryResults.appendChild(card);
        });
    }

    async function loadMiniTikSounds() {
        libraryMessage.textContent = 'Loading sounds...';
        try {
            const response = await fetch('/api/sounds', {
                credentials: 'same-origin'
            });
            if (!response.ok) {
                throw new Error('Sound library could not be loaded.');
            }
            const data = await response.json();
            librarySounds = Array.isArray(data.sounds) ? data.sounds : [];
            renderLibraryCategories();
            renderLibrarySounds();
        } catch (error) {
            libraryMessage.textContent = error.message;
        }
    }

    libraryOpen.addEventListener('click', function () {
        const opening = libraryContent.style.display === 'none';
        libraryContent.style.display = opening ? 'block' : 'none';
        libraryOpen.textContent = opening
            ? 'Close sound library'
            : 'Browse MiniTik sounds';

        if (opening && !librarySounds.length) {
            loadMiniTikSounds();
        }
    });

    librarySearch.addEventListener('input', renderLibrarySounds);

'''

js = js.replace(
    "    const audioStatus = editor.querySelector('#minitik-audio-status');",
    "    const audioStatus = editor.querySelector('#minitik-audio-status');\n" + library_js,
    1
)

# Set CORS mode before connecting remote audio to the Web Audio graph.
js = js.replace(
    "            const musicElement = new Audio();\n            musicElement.loop = true;",
    "            const musicElement = new Audio();\n"
    "            musicElement.crossOrigin = 'anonymous';\n"
    "            musicElement.loop = true;",
    1
)

# When choosing a local file, stop any library preview and clean up
# only a previous local object URL.
js = js.replace(
    "    musicFileInput.addEventListener('change', function () {\n"
    "        const file = musicFileInput.files && musicFileInput.files[0];",
    "    musicFileInput.addEventListener('change', function () {\n"
    "        stopLibraryPreview();\n"
    "        const file = musicFileInput.files && musicFileInput.files[0];",
    1
)

# Stop the separate preview when the editor preview is cleared.
js = js.replace(
    "    function clearPreview() {\n        video.pause();",
    "    function clearPreview() {\n"
    "        stopLibraryPreview();\n"
    "        video.pause();",
    1
)

# Write changes only after all transformations have succeeded.
main_path.write_text(main)
admin_path.write_text(admin)
js_path.write_text(js)

print("PATCH APPLIED")
print("Backups created with suffix:", ".before_sound_library_" + stamp)
print("Added sound_library database table.")
print("Added admin sound upload and visibility controls.")
print("Added /api/sounds endpoint.")
print("Added MiniTik sound browser to Audio Studio.")
