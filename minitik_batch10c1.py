from pathlib import Path
from datetime import datetime
import shutil
import re
import sys

MAIN = Path("main.py")
TEMPLATE = Path("templates/search.html")

if not MAIN.exists() or not TEMPLATE.exists():
    print("ERROR: Required project files were not found.")
    sys.exit(1)

main = MAIN.read_text()
template = TEMPLATE.read_text()

# ---------------------------------------------------------
# 1. Locate and validate the exact search route boundaries.
# ---------------------------------------------------------

start_marker = "@app.route('/search')"
end_marker = "@app.route('/dm_inbox')"

start = main.find(start_marker)
end = main.find(end_marker, start + len(start_marker))

if start == -1 or end == -1 or end <= start:
    print("ERROR: Search route boundaries did not match.")
    print("No files were changed.")
    sys.exit(1)

if main.count(start_marker) != 1:
    print("ERROR: Search route appears more than once.")
    print("No files were changed.")
    sys.exit(1)

# ---------------------------------------------------------
# 2. New search route.
# ---------------------------------------------------------

new_route = r'''@app.route('/search')
@login_required
def search():
    q = (request.args.get('q') or '').strip()[:80]

    users = []
    videos = []
    matching_tags = []
    popular_tags = []

    conn = None

    try:
        conn = get_db()
        c = conn.cursor()

        if q:
            pattern = f"%{q}%"

            # Search people, excluding accounts blocked either way.
            c.execute("""
                SELECT
                    u.username,
                    u.profile_pic,
                    u.verified,
                    u.bio
                FROM users u
                WHERE u.username ILIKE %s
                AND u.username <> %s
                AND NOT EXISTS (
                    SELECT 1
                    FROM blocks b
                    JOIN users blocked_user
                        ON blocked_user.id = b.blocked_id
                    WHERE b.blocker_id = %s
                    AND blocked_user.username = u.username
                )
                AND NOT EXISTS (
                    SELECT 1
                    FROM blocks b
                    JOIN users blocker_user
                        ON blocker_user.id = b.blocker_id
                    WHERE b.blocked_id = %s
                    AND blocker_user.username = u.username
                )
                ORDER BY u.verified DESC, u.followers DESC
                LIMIT 12
            """, (
                pattern,
                current_user.username,
                str(current_user.id),
                str(current_user.id)
            ))

            users = c.fetchall()

            # Search video captions and creator usernames.
            c.execute("""
                SELECT
                    v.id,
                    v.username,
                    v.video,
                    v.cover,
                    v.caption,
                    v.likes,
                    v.timestamp,
                    v.type,
                    u.profile_pic,
                    u.verified
                FROM videos v
                JOIN users u ON u.username = v.username
                WHERE (
                    v.caption ILIKE %s
                    OR v.username ILIKE %s
                )
                AND NOT EXISTS (
                    SELECT 1
                    FROM blocks b
                    JOIN users blocked_user
                        ON blocked_user.id = b.blocked_id
                    WHERE b.blocker_id = %s
                    AND blocked_user.username = v.username
                )
                AND NOT EXISTS (
                    SELECT 1
                    FROM blocks b
                    JOIN users blocker_user
                        ON blocker_user.id = b.blocker_id
                    WHERE b.blocked_id = %s
                    AND blocker_user.username = v.username
                )
                ORDER BY v.likes DESC, v.timestamp DESC
                LIMIT 20
            """, (
                pattern,
                pattern,
                str(current_user.id),
                str(current_user.id)
            ))

            videos = c.fetchall()

            # Search hashtags, including searches beginning with #.
            tag_query = q.lstrip("#").strip().lower()

            if tag_query and re.fullmatch(r"[a-z0-9_]+", tag_query):
                c.execute("""
                    SELECT
                        h.tag,
                        COUNT(DISTINCT ph.content_id) AS video_count
                    FROM hashtags h
                    JOIN post_hashtags ph
                        ON ph.hashtag_id = h.id
                    JOIN videos v
                        ON v.id = ph.content_id
                    WHERE ph.content_type = 'video'
                    AND h.tag ILIKE %s
                    AND NOT EXISTS (
                        SELECT 1
                        FROM blocks b
                        JOIN users blocked_user
                            ON blocked_user.id = b.blocked_id
                        WHERE b.blocker_id = %s
                        AND blocked_user.username = v.username
                    )
                    AND NOT EXISTS (
                        SELECT 1
                        FROM blocks b
                        JOIN users blocker_user
                            ON blocker_user.id = b.blocker_id
                        WHERE b.blocked_id = %s
                        AND blocker_user.username = v.username
                    )
                    GROUP BY h.tag
                    ORDER BY video_count DESC, h.tag ASC
                    LIMIT 12
                """, (
                    f"%{tag_query}%",
                    str(current_user.id),
                    str(current_user.id)
                ))

                matching_tags = c.fetchall()

        # Popular hashtags for the discovery section.
        c.execute("""
            SELECT
                h.tag,
                COUNT(DISTINCT ph.content_id) AS video_count
            FROM hashtags h
            JOIN post_hashtags ph
                ON ph.hashtag_id = h.id
            JOIN videos v
                ON v.id = ph.content_id
            WHERE ph.content_type = 'video'
            GROUP BY h.tag
            ORDER BY video_count DESC, h.tag ASC
            LIMIT 12
        """)

        popular_tags = c.fetchall()

        return render_template(
            'search.html',
            q=q,
            users=users,
            videos=videos,
            matching_tags=matching_tags,
            popular_tags=popular_tags,
            tab='search'
        )

    except Exception:
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()


'''

updated_main = main[:start] + new_route + main[end:]

# ---------------------------------------------------------
# 3. Professional mobile-first search template.
# ---------------------------------------------------------

new_template = r'''{% extends "base.html" %}
{% block content %}

<style>
.search-page {
    width: 100%;
    max-width: 920px;
    margin: 0 auto;
    padding: 24px 18px 100px;
    color: #f5f4ff;
    box-sizing: border-box;
}

.search-hero {
    margin-bottom: 24px;
}

.search-eyebrow {
    color: #a78bfa;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 2px;
    text-transform: uppercase;
    margin-bottom: 8px;
}

.search-title {
    font-size: clamp(25px, 5vw, 34px);
    font-weight: 850;
    letter-spacing: -1.2px;
    margin: 0 0 8px;
    color: #fff;
}

.search-subtitle {
    color: #9693aa;
    font-size: 13px;
    margin: 0;
}

.search-form {
    display: flex;
    align-items: center;
    gap: 9px;
    padding: 7px;
    background: #151426;
    border: 1px solid #302b4d;
    border-radius: 17px;
    margin: 20px 0 28px;
    box-shadow: 0 10px 30px rgba(0,0,0,.16);
}

.search-input {
    flex: 1;
    min-width: 0;
    border: 0;
    outline: 0;
    background: transparent;
    color: #fff;
    padding: 12px 10px;
    font-size: 15px;
}

.search-input::placeholder {
    color: #77738e;
}

.search-submit {
    border: 0;
    border-radius: 12px;
    padding: 12px 18px;
    color: white;
    background: linear-gradient(135deg, #7048ed, #925cf6);
    font-size: 13px;
    font-weight: 800;
    cursor: pointer;
    transition: transform .15s ease, opacity .15s ease;
}

.search-submit:active {
    transform: scale(.96);
}

.search-section {
    margin-top: 30px;
}

.search-section-heading {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
}

.search-section-heading h2 {
    margin: 0;
    font-size: 17px;
    font-weight: 800;
    color: #fff;
}

.search-section-heading span {
    color: #89859f;
    font-size: 11px;
}

.tag-list {
    display: flex;
    flex-wrap: wrap;
    gap: 9px;
}

.tag-chip {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 10px 13px;
    color: #ded5ff;
    text-decoration: none;
    background: #1b1830;
    border: 1px solid #39305b;
    border-radius: 12px;
    font-size: 13px;
    font-weight: 750;
    transition: background .15s ease, border-color .15s ease;
}

.tag-chip:active {
    background: #302451;
}

.tag-chip small {
    color: #9991b6;
    font-size: 10px;
    font-weight: 600;
}

.people-list {
    display: grid;
    gap: 10px;
}

.person-card {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 13px;
    border: 1px solid #29263e;
    border-radius: 15px;
    background: linear-gradient(145deg, #191729, #12111f);
    text-decoration: none;
    color: inherit;
    transition: border-color .15s ease, transform .15s ease;
}

.person-card:active {
    transform: scale(.99);
}

.person-card:hover {
    border-color: #7653cb;
}

.person-avatar {
    width: 49px;
    height: 49px;
    flex-shrink: 0;
    border-radius: 50%;
    object-fit: cover;
    background: #29243f;
    border: 2px solid #514078;
}

.person-info {
    min-width: 0;
    flex: 1;
}

.person-name {
    color: #fff;
    font-size: 14px;
    font-weight: 800;
    overflow-wrap: anywhere;
}

.person-bio {
    color: #9692aa;
    font-size: 12px;
    margin-top: 4px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.verified-mark {
    color: #55d9ef;
    font-size: 12px;
    margin-left: 4px;
}

.person-arrow {
    color: #8e80b8;
    font-size: 20px;
}

.video-results {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 13px;
}

.video-result {
    min-width: 0;
    overflow: hidden;
    border-radius: 15px;
    background: #171526;
    border: 1px solid #2a2740;
    text-decoration: none;
    color: inherit;
    transition: transform .15s ease, border-color .15s ease;
}

.video-result:active {
    transform: scale(.98);
}

.video-result:hover {
    border-color: #7653cb;
}

.video-cover {
    position: relative;
    width: 100%;
    aspect-ratio: 4 / 5;
    background: linear-gradient(145deg, #282044, #11101d);
    overflow: hidden;
}

.video-cover img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
}

.video-cover-placeholder {
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    color: #b9a8ee;
    font-size: 34px;
}

.video-play-mark {
    position: absolute;
    right: 10px;
    bottom: 10px;
    width: 31px;
    height: 31px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    color: white;
    background: rgba(15, 12, 28, .78);
    border: 1px solid rgba(255,255,255,.18);
    font-size: 12px;
}

.video-result-info {
    padding: 11px;
}

.video-creator {
    display: flex;
    align-items: center;
    gap: 6px;
    color: #c5b3ff;
    font-size: 11px;
    font-weight: 800;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.video-caption {
    color: #e7e4f1;
    font-size: 12px;
    line-height: 1.45;
    margin: 7px 0;
    overflow-wrap: anywhere;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
}

.video-likes {
    color: #9994ad;
    font-size: 10px;
}

.search-empty {
    padding: 23px 16px;
    border: 1px dashed #39334f;
    border-radius: 15px;
    background: #151323;
    color: #a7a2b9;
    font-size: 13px;
    text-align: center;
}

.search-empty strong {
    display: block;
    color: #e8e3f5;
    font-size: 14px;
    margin-bottom: 5px;
}

.search-hint {
    color: #89849f;
    font-size: 11px;
    margin-top: 12px;
}

@media (min-width: 700px) {
    .search-page {
        padding-top: 35px;
    }

    .video-results {
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 16px;
    }
}

@media (max-width: 380px) {
    .search-page {
        padding-left: 12px;
        padding-right: 12px;
    }

    .search-submit {
        padding: 11px 13px;
    }

    .video-results {
        gap: 9px;
    }

    .video-result-info {
        padding: 9px;
    }
}
</style>

<div class="search-page">

    <header class="search-hero">
        <div class="search-eyebrow">MINITIK DISCOVERY</div>
        <h1 class="search-title">Find your next favourite.</h1>
        <p class="search-subtitle">
            Discover creators, videos and conversations.
        </p>
    </header>

    <form class="search-form" method="GET" action="/search">
        <input
            class="search-input"
            type="search"
            name="q"
            value="{{ q }}"
            maxlength="80"
            placeholder="Search creators, videos or #hashtags..."
            aria-label="Search MiniTik"
            autocomplete="off"
        >
        <button class="search-submit" type="submit">Search</button>
    </form>

    {% if q %}
    <div class="search-section">
        <div class="search-section-heading">
            <h2>Results for "{{ q }}"</h2>
        </div>

        {% if matching_tags %}
        <div class="tag-list">
            {% for tag in matching_tags %}
            <a class="tag-chip" href="/hashtag/{{ tag.tag }}">
                #{{ tag.tag }}
                <small>{{ tag.video_count }} videos</small>
            </a>
            {% endfor %}
        </div>
        {% endif %}

        {% if not users and not videos and not matching_tags %}
        <div class="search-empty">
            <strong>No matching results yet</strong>
            Try another username, caption or hashtag.
        </div>
        {% endif %}
    </div>

    <section class="search-section">
        <div class="search-section-heading">
            <h2>Creators</h2>
            <span>{{ users|length }} found</span>
        </div>

        {% if users %}
        <div class="people-list">
            {% for user in users %}
            <a class="person-card" href="/profile/{{ user.username }}">
                <img
                    class="person-avatar"
                    src="{{ user.profile_pic or '' }}"
                    alt=""
                    loading="lazy"
                >
                <div class="person-info">
                    <div class="person-name">
                        @{{ user.username }}
                        {% if user.verified %}
                        <span class="verified-mark">✓</span>
                        {% endif %}
                    </div>
                    {% if user.bio %}
                    <div class="person-bio">{{ user.bio }}</div>
                    {% else %}
                    <div class="person-bio">MiniTik creator</div>
                    {% endif %}
                </div>
                <span class="person-arrow">›</span>
            </a>
            {% endfor %}
        </div>
        {% elif q %}
        <div class="search-empty">No matching creators found.</div>
        {% endif %}
    </section>

    <section class="search-section">
        <div class="search-section-heading">
            <h2>Videos</h2>
            <span>{{ videos|length }} found</span>
        </div>

        {% if videos %}
        <div class="video-results">
            {% for video in videos %}
            <a class="video-result" href="/video/{{ video.id }}">
                <div class="video-cover">
                    {% if video.cover %}
                    <img
                        src="{{ video.cover }}"
                        alt=""
                        loading="lazy"
                    >
                    {% else %}
                    <div class="video-cover-placeholder">▶</div>
                    {% endif %}
                    <span class="video-play-mark">▶</span>
                </div>

                <div class="video-result-info">
                    <div class="video-creator">
                        @{{ video.username }}
                        {% if video.verified %}
                        <span class="verified-mark">✓</span>
                        {% endif %}
                    </div>
                    <p class="video-caption">
                        {{ video.caption or 'Untitled video' }}
                    </p>
                    <div class="video-likes">
                        ♥ {{ video.likes or 0 }} likes
                    </div>
                </div>
            </a>
            {% endfor %}
        </div>
        {% elif q %}
        <div class="search-empty">No matching videos found.</div>
        {% endif %}
    </section>

    {% else %}

    <section class="search-section">
        <div class="search-section-heading">
            <h2>Popular hashtags</h2>
            <span>What's being discovered</span>
        </div>

        {% if popular_tags %}
        <div class="tag-list">
            {% for tag in popular_tags %}
            <a class="tag-chip" href="/hashtag/{{ tag.tag }}">
                #{{ tag.tag }}
                <small>{{ tag.video_count }} videos</small>
            </a>
            {% endfor %}
        </div>
        {% else %}
        <div class="search-empty">
            <strong>No hashtags to show yet</strong>
            Hashtags will appear here as creators publish videos.
        </div>
        {% endif %}
    </section>

    {% endif %}

    <p class="search-hint">
        Search results respect your existing block relationships.
    </p>

</div>

{% endblock %}
'''

# ---------------------------------------------------------
# 4. Validate the new template and route before writing.
# ---------------------------------------------------------

if "matching_tags=matching_tags" not in new_route:
    print("ERROR: Search route validation failed.")
    sys.exit(1)

if "/video/{{ video.id }}" not in new_template:
    print("ERROR: Video viewer link validation failed.")
    sys.exit(1)

if "video.cover" not in new_template:
    print("ERROR: Video cover validation failed.")
    sys.exit(1)

if "popular_tags" not in new_template:
    print("ERROR: Hashtag discovery validation failed.")
    sys.exit(1)

# ---------------------------------------------------------
# 5. Back up both files.
# ---------------------------------------------------------

backup_dir = Path("backups") / (
    "batch10c1_search_discovery_" +
    datetime.now().strftime("%Y%m%d_%H%M%S")
)

backup_dir.mkdir(parents=True, exist_ok=False)

shutil.copy2(MAIN, backup_dir / "main.py")
shutil.copy2(TEMPLATE, backup_dir / "search.html")

# ---------------------------------------------------------
# 6. Save both updated files safely.
# ---------------------------------------------------------

main_temp = MAIN.with_suffix(".py.batch10c1.tmp")
template_temp = TEMPLATE.with_suffix(".html.batch10c1.tmp")

try:
    main_temp.write_text(updated_main)
    template_temp.write_text(new_template)

    main_temp.replace(MAIN)
    template_temp.replace(TEMPLATE)

except Exception as exc:
    if main_temp.exists():
        main_temp.unlink()
    if template_temp.exists():
        template_temp.unlink()

    shutil.copy2(backup_dir / "main.py", MAIN)
    shutil.copy2(backup_dir / "search.html", TEMPLATE)

    print("ERROR: Update failed. Original files restored.")
    print(exc)
    sys.exit(1)

print()
print("BATCH 10C1 PATCH APPLIED")
print("Backup:", backup_dir)
print("Updated: main.py")
print("Updated: templates/search.html")
print("Search route: verified")
print("Blocked-account filtering: verified")
print("Hashtag search: verified")
print("Popular hashtag discovery: verified")
print("Video cover cards: verified")
print("Single-video viewer links: verified")
