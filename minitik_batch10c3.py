from pathlib import Path
from datetime import datetime
import shutil
import sys
import py_compile

MAIN = Path("main.py")
TEMPLATE = Path("templates/index.html")

if not MAIN.exists() or not TEMPLATE.exists():
    print("ERROR: Required project files were not found.")
    sys.exit(1)

main_text = MAIN.read_text(encoding="utf-8")
template_text = TEMPLATE.read_text(encoding="utf-8")

route_start = main_text.find("@app.route('/trending')")
route_end = main_text.find("@app.route('/saved')", route_start)

if route_start < 0 or route_end < 0:
    print("ERROR: Trending route boundaries did not match.")
    sys.exit(1)

css_anchor = "/* Shared bottom navigation is provided by base.html. */"
html_anchor = """</div>
{% endif %}

{% if tab == 'hashtag' %}"""

if template_text.count(css_anchor) != 1:
    print("ERROR: Expected CSS insertion point was not unique.")
    sys.exit(1)

if template_text.count(html_anchor) != 1:
    print("ERROR: Expected HTML insertion point was not unique.")
    sys.exit(1)

backup_dir = Path("backups") / (
    "batch10c3_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=False)

shutil.copy2(MAIN, backup_dir / "main.py")
shutil.copy2(TEMPLATE, backup_dir / "index.html")

new_route = r'''@app.route('/trending')
def trending():
    sort = (request.args.get('sort') or 'popular').strip().lower()

    # Only these predefined SQL order clauses are permitted.
    sort_options = {
        'popular': 'v.likes DESC, v.timestamp DESC',
        'recent': 'v.timestamp DESC NULLS LAST, v.id DESC',
        'discussed': 'comment_count DESC, v.likes DESC, v.timestamp DESC'
    }

    if sort not in sort_options:
        sort = 'popular'

    current_id = (
        str(current_user.id)
        if current_user.is_authenticated else None
    )

    current_username = (
        current_user.username
        if current_user.is_authenticated else ''
    )

    conn = None

    try:
        conn = get_db()
        c = conn.cursor()

        # Trending videos retain the existing two-way block protection.
        c.execute("""
            SELECT
                v.*,
                u.profile_pic,
                u.verified,
                (
                    SELECT COUNT(*)
                    FROM comments
                    WHERE video_id = v.id
                ) AS comment_count
            FROM videos v
            JOIN users u ON u.username = v.username
            WHERE NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocked_id
                WHERE b.blocker_id = %s
                  AND bu.username = v.username
            )
            AND NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocker_id
                WHERE b.blocked_id = %s
                  AND bu.username = v.username
            )
            ORDER BY
        """ + sort_options[sort] + """
            LIMIT 20
        """, (current_id, current_id))

        videos = c.fetchall()

        # Popular hashtags, excluding content from blocked accounts.
        c.execute("""
            SELECT
                h.tag,
                COUNT(DISTINCT v.id) AS video_count
            FROM hashtags h
            JOIN post_hashtags ph
                ON ph.hashtag_id = h.id
            JOIN videos v
                ON v.id = ph.content_id
            JOIN users u
                ON u.username = v.username
            WHERE ph.content_type = 'video'
            AND NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocked_id
                WHERE b.blocker_id = %s
                  AND bu.username = v.username
            )
            AND NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocker_id
                WHERE b.blocked_id = %s
                  AND bu.username = v.username
            )
            GROUP BY h.tag
            ORDER BY video_count DESC, h.tag ASC
            LIMIT 8
        """, (current_id, current_id))

        popular_tags = c.fetchall()

        # Suggested creators exclude the current account and
        # accounts blocked in either direction.
        c.execute("""
            SELECT
                u.username,
                u.profile_pic,
                u.verified,
                u.bio,
                u.followers
            FROM users u
            WHERE u.username <> %s
            AND NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocked_id
                WHERE b.blocker_id = %s
                  AND bu.username = u.username
            )
            AND NOT EXISTS (
                SELECT 1
                FROM blocks b
                JOIN users bu ON bu.id = b.blocker_id
                WHERE b.blocked_id = %s
                  AND bu.username = u.username
            )
            ORDER BY u.verified DESC, u.followers DESC, u.username ASC
            LIMIT 8
        """, (current_username, current_id, current_id))

        suggested_creators = c.fetchall()

        liked_video_ids = []
        following = []
        saved_video_ids = []

        if current_user.is_authenticated:
            c.execute(
                "SELECT video_id FROM likes WHERE username=%s",
                (current_username,)
            )
            liked_video_ids = [
                r['video_id'] for r in c.fetchall()
            ]

            c.execute(
                "SELECT following FROM following WHERE follower=%s",
                (current_username,)
            )
            following = [
                r['following'] for r in c.fetchall()
            ]

            c.execute("""
                SELECT content_id
                FROM saved_posts
                WHERE user_id=%s AND content_type='video'
            """, (current_id,))
            saved_video_ids = [
                r['content_id'] for r in c.fetchall()
            ]

        return render_template(
            'index.html',
            videos=videos,
            following=following,
            liked_video_ids=liked_video_ids,
            saved_video_ids=saved_video_ids,
            popular_tags=popular_tags,
            suggested_creators=suggested_creators,
            trending_sort=sort,
            tab='trending'
        )

    finally:
        if conn:
            conn.close()


'''

new_css = r'''
/* ===== MINITIK BATCH 10C3: TRENDING DISCOVERY ===== */
.trending-discovery {
    position: fixed;
    z-index: 998;
    top: calc(105px + env(safe-area-inset-top));
    left: 12px;
    width: calc(100% - 24px);
    max-width: 680px;
    pointer-events: none;
    box-sizing: border-box;
}

.trending-sort {
    display: flex;
    align-items: center;
    gap: 7px;
    overflow-x: auto;
    scrollbar-width: none;
    padding: 3px 1px 7px;
    pointer-events: auto;
}

.trending-sort::-webkit-scrollbar,
.trending-tag-list::-webkit-scrollbar,
.trending-creator-list::-webkit-scrollbar {
    display: none;
}

.trending-sort a {
    flex: 0 0 auto;
    padding: 8px 13px;
    border: 1px solid rgba(255,255,255,.19);
    border-radius: 30px;
    color: #f0efff;
    background: rgba(12,13,25,.78);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    text-decoration: none;
    font-size: 12px;
    font-weight: 750;
    transition: background .18s ease, border-color .18s ease;
}

.trending-sort a.active {
    color: white;
    border-color: rgba(160,128,255,.8);
    background: linear-gradient(110deg, #6845d8, #4430a0);
}

.trending-explore {
    width: fit-content;
    max-width: 100%;
    pointer-events: auto;
}

.trending-explore summary {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 8px 13px;
    border: 1px solid rgba(255,255,255,.16);
    border-radius: 24px;
    color: white;
    background: rgba(12,13,25,.78);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    font-size: 12px;
    font-weight: 750;
    cursor: pointer;
    list-style: none;
}

.trending-explore summary::-webkit-details-marker {
    display: none;
}

.trending-explore[open] summary {
    border-color: rgba(160,128,255,.65);
}

.trending-explore-panel {
    width: min(580px, calc(100vw - 24px));
    max-height: 230px;
    overflow-y: auto;
    margin-top: 8px;
    padding: 13px;
    border: 1px solid rgba(151,111,255,.27);
    border-radius: 17px;
    background: rgba(10,12,25,.96);
    box-shadow: 0 14px 35px rgba(0,0,0,.38);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    box-sizing: border-box;
}

.trending-panel-heading {
    margin: 2px 0 9px;
    color: #c7c4dc;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: .8px;
    text-transform: uppercase;
}

.trending-tag-list,
.trending-creator-list {
    display: flex;
    gap: 8px;
    overflow-x: auto;
    scrollbar-width: none;
    padding-bottom: 5px;
}

.trending-tag-chip {
    flex: 0 0 auto;
    padding: 8px 11px;
    border: 1px solid rgba(151,111,255,.25);
    border-radius: 22px;
    color: #e6ddff;
    background: rgba(126,91,255,.13);
    text-decoration: none;
    font-size: 12px;
    font-weight: 700;
}

.trending-tag-chip small {
    display: block;
    margin-top: 3px;
    color: #9fa5bd;
    font-size: 10px;
    font-weight: 500;
}

.trending-creator {
    flex: 0 0 90px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 5px;
    padding: 8px 4px;
    border: 1px solid rgba(255,255,255,.09);
    border-radius: 13px;
    color: white;
    background: rgba(255,255,255,.045);
    text-decoration: none;
    text-align: center;
    overflow: hidden;
}

.trending-creator img {
    width: 39px;
    height: 39px;
    border-radius: 50%;
    object-fit: cover;
    border: 2px solid rgba(155,125,255,.8);
}

.trending-creator-name {
    max-width: 82px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: 10px;
    font-weight: 750;
}

.trending-creator-meta {
    color: #a8acc0;
    font-size: 9px;
}

.trending-discovery-empty {
    color: #9fa5bd;
    font-size: 12px;
    padding: 5px 0 10px;
}

@media (max-width: 600px) {
    .trending-discovery {
        top: calc(105px + env(safe-area-inset-top));
        left: 9px;
        width: calc(100% - 18px);
    }

    .trending-sort a {
        padding: 7px 11px;
        font-size: 11px;
    }

    .trending-explore-panel {
        max-height: 205px;
    }
}
/* ===== END BATCH 10C3 TRENDING DISCOVERY ===== */

'''

new_html = r'''
{% if tab == 'trending' %}
<section class="trending-discovery" aria-label="Trending discovery">
    <nav class="trending-sort" aria-label="Sort trending videos">
        <a href="{{ url_for('trending', sort='popular') }}"
           class="{{ 'active' if trending_sort == 'popular' else '' }}">
            Popular
        </a>
        <a href="{{ url_for('trending', sort='recent') }}"
           class="{{ 'active' if trending_sort == 'recent' else '' }}">
            Recent
        </a>
        <a href="{{ url_for('trending', sort='discussed') }}"
           class="{{ 'active' if trending_sort == 'discussed' else '' }}">
            Most discussed
        </a>
    </nav>

    <details class="trending-explore">
        <summary>✦ Explore topics &amp; creators</summary>
        <div class="trending-explore-panel">
            <h3 class="trending-panel-heading">Popular hashtags</h3>

            {% if popular_tags %}
            <div class="trending-tag-list">
                {% for tag in popular_tags %}
                <a class="trending-tag-chip"
                   href="/hashtag/{{ tag.tag }}">
                    #{{ tag.tag }}
                    <small>{{ tag.video_count }} videos</small>
                </a>
                {% endfor %}
            </div>
            {% else %}
            <div class="trending-discovery-empty">
                Hashtags will appear as creators publish videos.
            </div>
            {% endif %}

            <h3 class="trending-panel-heading" style="margin-top:13px">
                Suggested creators
            </h3>

            {% if suggested_creators %}
            <div class="trending-creator-list">
                {% for creator in suggested_creators %}
                <a class="trending-creator"
                   href="/profile/{{ creator.username }}">
                    <img
                        src="{{ creator.profile_pic or 'https://i.imgur.com/8Km9tLL.png' }}"
                        alt=""
                        loading="lazy"
                    >
                    <span class="trending-creator-name">
                        @{{ creator.username }}
                        {% if creator.verified %}✓{% endif %}
                    </span>
                    <span class="trending-creator-meta">
                        {{ creator.followers or 0 }} followers
                    </span>
                </a>
                {% endfor %}
            </div>
            {% else %}
            <div class="trending-discovery-empty">
                No creator suggestions available yet.
            </div>
            {% endif %}
        </div>
    </details>
</section>
{% endif %}

'''

try:
    updated_main = (
        main_text[:route_start]
        + new_route
        + main_text[route_end:]
    )

    updated_template = template_text.replace(
        css_anchor,
        new_css + css_anchor,
        1
    )

    updated_template = updated_template.replace(
        html_anchor,
        """</div>
{% endif %}

""" + new_html + """{% if tab == 'hashtag' %}""",
        1
    )

    MAIN.write_text(updated_main, encoding="utf-8")
    TEMPLATE.write_text(updated_template, encoding="utf-8")

    py_compile.compile("main.py", doraise=True)

    print()
    print("BATCH 10C3 APPLIED SUCCESSFULLY")
    print("Trending sorting: popular / recent / discussed")
    print("Popular hashtag discovery: added")
    print("Suggested creator discovery: added")
    print("Block filtering: retained for videos, tags and creators")
    print("Existing video feed and playback markup: preserved")
    print("Python syntax: verified")
    print("Backup folder:", backup_dir)

except Exception as exc:
    shutil.copy2(backup_dir / "main.py", MAIN)
    shutil.copy2(backup_dir / "index.html", TEMPLATE)

    print()
    print("ERROR: Batch 10C3 failed.")
    print("Original files restored from:", backup_dir)
    print("Reason:", exc)
    sys.exit(1)
