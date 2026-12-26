from pathlib import Path
import shutil
import re
import sys

main = Path("main.py")
profile = Path("templates/profile.html")
viewer = Path("templates/view_story.html")
js = Path("static/story_photo_editor.js")

files = [main, profile, viewer, js]

for f in files:
    if not f.exists():
        sys.exit(f"STOP: Missing file: {f}")

m, p, v, j = [f.read_text() for f in files]


def replace_regex_once(source, pattern, replacement, label):
    result, count = re.subn(
        pattern,
        lambda match: replacement,
        source,
        count=1,
        flags=re.S
    )
    if count != 1:
        sys.exit(f"STOP: {label}: expected 1 match, found {count}")
    return result


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"STOP: {label}: expected 1 match, found {count}")
    return source.replace(old, new, 1)


# 1. Story Studio success response
m = replace_regex_once(
    m,
    r"return jsonify\(\{\s*'success': True,\s*'message': 'Your edited story has been published!'\s*\}\)",
    """flash('Story updated successfully!')
        return jsonify({
            'success': True,
            'message': 'Story updated successfully!',
            'redirect': url_for('profile', username=current_user.username)
        })""",
    "Studio success response"
)

# 2. Regular story upload redirect
m = replace_once(
    m,
    """            flash('Story posted!')
            return redirect('/')""",
    """            flash('Story updated successfully!')
            return redirect(url_for('profile', username=current_user.username))""",
    "Regular story redirect"
)

# 3. Add active story status to profile route
anchor = "    # Check whether the current user has blocked this profile"

query = """    story_cutoff = time.time() - (24 * 60 * 60)
    viewer_id = str(current_user.id) if current_user.is_authenticated else None

    c.execute(\"\"\"
        SELECT s.id,
               EXISTS (
                   SELECT 1
                   FROM story_views sv
                   WHERE sv.story_id = s.id
                   AND sv.viewer_id = %s
               ) AS viewed
        FROM stories s
        WHERE s.username = %s
        AND s.timestamp > %s
        ORDER BY s.timestamp DESC
    \"\"\", (viewer_id, username, story_cutoff))

    active_stories = c.fetchall()
    has_active_stories = bool(active_stories)
    latest_story_id = active_stories[0]['id'] if active_stories else None
    has_unviewed_stories = any(
        not bool(story['viewed']) for story in active_stories
    )

"""

m = replace_once(m, anchor, query + anchor, "Profile story query")

# 4. Pass story information to profile template
m = replace_once(
    m,
    "        current_user=current_username # FIXED TYPO: was currennt_user",
    """        current_user=current_username,
        has_active_stories=has_active_stories,
        latest_story_id=latest_story_id,
        has_unviewed_stories=has_unviewed_stories""",
    "Profile template arguments"
)

# 5. Record story views
tracking_pattern = (
    r"(        if not story:\s*"
    r"flash\('This story is unavailable or has expired\.'\)\s*"
    r"return redirect\('/'\)\s*)"
)

tracking_code = """\\1
        c.execute(\"\"\"
            INSERT INTO story_views (story_id, viewer_id)
            VALUES (%s, %s)
            ON CONFLICT (story_id, viewer_id) DO NOTHING
        \"\"\", (story_id, str(current_user.id)))

        conn.commit()
"""

m = replace_regex_once(
    m,
    tracking_pattern,
    tracking_code,
    "Story view tracking"
)

# 6. Profile story ring CSS
p = replace_once(
    p,
    ".pfp{width:100px;height:100px;border-radius:50%;object-fit:cover;border:3px solid #fe2c55}",
    """.pfp{width:100px;height:100px;border-radius:50%;object-fit:cover;border:0;display:block}
.profile-avatar-wrap{position:relative;display:inline-block}
.story-ring{display:inline-flex;padding:4px;border-radius:50%;text-decoration:none}
.story-ring.unviewed{background:linear-gradient(135deg,#ff2d78,#fe2c55)}
.story-ring.viewed{background:#777}""",
    "Profile CSS"
)

# 7. Replace profile avatar block
avatar_pattern = (
    r'    <div style="position:relative;display:inline-block">\s*'
    r'<img src="\{\{ user\.profile_pic \}\}" class="pfp">\s*'
    r'\{% if current_user == user\.username %\}\s*'
    r'<a href="/settings".*?</a>\s*'
    r'\{% endif %\}\s*</div>'
)

avatar_replacement = """    <div class="profile-avatar-wrap">
        {% if has_active_stories %}
            <a href="{{ url_for('view_story', story_id=latest_story_id) }}"
               class="story-ring {% if has_unviewed_stories %}unviewed{% else %}viewed{% endif %}">
                <img src="{{ user.profile_pic }}" class="pfp">
            </a>
        {% else %}
            <img src="{{ user.profile_pic }}" class="pfp">
        {% endif %}
        {% if current_user == user.username %}
            <a href="/settings" style="position:absolute;bottom:0;right:0;background:#25f4ee;border-radius:50%;width:25px;height:25px;display:flex;align-items:center;justify-content:center;color:#000;text-decoration:none;font-weight:bold">+</a>
        {% endif %}
    </div>"""

p = replace_regex_once(
    p, avatar_pattern, avatar_replacement, "Profile avatar block"
)

# 8. Fix story viewer close link
v = replace_once(
    v,
    '<a href="/stories" class="close">×</a>',
    """<a href="{{ url_for('profile', username=story.username) }}" class="close">×</a>""",
    "Viewer close link"
)

# 9. Redirect after Story Studio publishing
j = replace_once(
    j,
    """            output.textContent = result.message;
            button.textContent = 'Published successfully';""",
    """            output.textContent = result.message;
            button.textContent = 'Published successfully';

            if (result.redirect) {
                window.location.href = result.redirect;
                return;
            }""",
    "Frontend redirect"
)

# 10. Check all backup names before writing
backups = [
    (main, Path("main_before_profile_story_ring.py")),
    (profile, Path("templates/profile_before_story_ring.html")),
    (viewer, Path("templates/view_story_before_view_tracking.html")),
    (js, Path("static/story_photo_editor_before_profile_redirect.js"))
]

for original, backup in backups:
    if backup.exists():
        sys.exit(f"STOP: Backup already exists: {backup}")

# 11. Create backups
for original, backup in backups:
    shutil.copy2(original, backup)

# 12. Save updated files
main.write_text(m)
profile.write_text(p)
viewer.write_text(v)
js.write_text(j)

print("PATCH APPLIED")
print("Four backups created.")
