from pathlib import Path
from datetime import datetime
import shutil
import sys

ROOT = Path.cwd()
TEMPLATE = ROOT / "templates" / "profile.html"

if not TEMPLATE.exists():
    print("ERROR: templates/profile.html was not found.")
    sys.exit(1)

old = TEMPLATE.read_text()

required = [
    "{% extends \"base.html\" %}",
    "creator-tools",
    "report_profile",
    "/follow/{{ user.username }}",
    "/block/{{ user.username }}",
    "showTab"
]

missing = [item for item in required if item not in old]
if missing:
    print("SAFETY STOP: The profile template differs from the expected version.")
    print("Missing checks:", missing)
    print("No files were changed.")
    sys.exit(1)

backup_dir = ROOT / "backups" / (
    "batch10a_profile_redesign_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=True)
shutil.copy2(TEMPLATE, backup_dir / "profile.html")

new_template = r'''{% extends "base.html" %}
{% block title %}{{ user.username }} | MiniTik{% endblock %}

{% block content %}
<style>
.profile-page {
    --profile-bg: #080a12;
    --profile-panel: #111522;
    --profile-panel-soft: #171c2b;
    --profile-border: rgba(155, 164, 205, .15);
    --profile-muted: #929ab1;
    --profile-text: #f4f5ff;
    --profile-violet: #9270ff;
    --profile-cyan: #48dce8;
    max-width: 760px;
    margin: 0 auto;
    padding: 12px 12px 30px;
    color: var(--profile-text);
}

.profile-page * {
    box-sizing: border-box;
}

.profile-header {
    text-align: center;
    padding: 24px 14px 20px;
    background:
        radial-gradient(ellipse at 50% 0%, rgba(116, 83, 255, .16), transparent 65%),
        linear-gradient(160deg, #111626, #0b0e18 75%);
    border: 1px solid var(--profile-border);
    border-radius: 22px;
    overflow: hidden;
}

.profile-avatar-wrap {
    position: relative;
    display: inline-flex;
    padding: 4px;
    border-radius: 50%;
    background: linear-gradient(145deg, #7657ff, #35d6e8);
}

.profile-avatar-wrap.no-story {
    background: linear-gradient(145deg, #343b54, #202638);
}

.story-ring {
    display: inline-flex;
    padding: 4px;
    border-radius: 50%;
    text-decoration: none;
}

.story-ring.unviewed {
    background: linear-gradient(135deg, #a477ff, #48dce8);
}

.story-ring.viewed {
    background: #4a5062;
}

.pfp {
    width: 104px;
    height: 104px;
    display: block;
    border-radius: 50%;
    object-fit: cover;
    border: 3px solid #101421;
    background: #202638;
}

.profile-edit-dot {
    position: absolute;
    right: 0;
    bottom: 3px;
    width: 31px;
    height: 31px;
    display: grid;
    place-items: center;
    border-radius: 50%;
    background: linear-gradient(135deg, #a184ff, #6b55e9);
    color: #fff;
    border: 3px solid #101421;
    font-size: 18px;
    font-weight: 800;
}

.profile-username {
    margin: 14px 0 3px;
    font-size: 23px;
    font-weight: 800;
    letter-spacing: -.5px;
    overflow-wrap: anywhere;
}

.profile-verified {
    color: var(--profile-cyan);
    font-size: 15px;
    margin-left: 4px;
}

.profile-handle {
    color: var(--profile-muted);
    font-size: 13px;
}

.profile-stats {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    margin: 22px 0 17px;
}

.profile-stat {
    padding: 12px 5px;
    border: 1px solid var(--profile-border);
    border-radius: 14px;
    background: rgba(255,255,255,.025);
    color: var(--profile-muted);
    font-size: 12px;
}

.profile-stat strong {
    display: block;
    color: var(--profile-text);
    font-size: 19px;
    font-weight: 800;
    margin-bottom: 3px;
}

.profile-bio {
    max-width: 520px;
    margin: 12px auto 0;
    color: #c3c9da;
    font-size: 13px;
    line-height: 1.65;
    overflow-wrap: anywhere;
}

.profile-actions {
    display: flex;
    justify-content: center;
    align-items: center;
    flex-wrap: wrap;
    gap: 9px;
    margin: 17px 0 5px;
}

.profile-btn {
    min-height: 40px;
    display: inline-flex;
    justify-content: center;
    align-items: center;
    gap: 7px;
    padding: 10px 16px;
    border: 1px solid var(--profile-border);
    border-radius: 12px;
    background: var(--profile-panel-soft);
    color: #f4f5ff;
    font-size: 12px;
    font-weight: 750;
    text-decoration: none;
    cursor: pointer;
    transition: transform .16s ease, border-color .16s ease,
                background .16s ease, opacity .16s ease;
}

.profile-btn:active {
    transform: scale(.96);
}

.profile-btn:focus-visible,
.profile-tab:focus-visible {
    outline: 2px solid var(--profile-cyan);
    outline-offset: 3px;
}

.profile-btn.primary {
    color: #fff;
    border-color: transparent;
    background: linear-gradient(115deg, #7658ed, #9a6fff);
    box-shadow: 0 5px 18px rgba(126, 91, 239, .2);
}

.profile-btn.secondary {
    background: rgba(72, 220, 232, .08);
    border-color: rgba(72, 220, 232, .25);
    color: #8cecf2;
}

.profile-btn.danger {
    background: rgba(255, 75, 111, .09);
    border-color: rgba(255, 75, 111, .25);
    color: #ff91a9;
}

.profile-btn.admin {
    background: linear-gradient(120deg, #30265d, #49347c);
    border-color: #7661bd;
    color: #eee8ff;
}

.profile-btn:disabled {
    opacity: .55;
    cursor: not-allowed;
}

.profile-form {
    display: inline-flex;
    margin: 0;
}

.creator-tools {
    margin: 22px 0 0;
    padding: 17px;
    text-align: left;
    border: 1px solid var(--profile-border);
    border-radius: 17px;
    background: rgba(8, 11, 21, .6);
}

.creator-tools-heading {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
}

.creator-tools-heading h3 {
    margin: 0;
    font-size: 15px;
    font-weight: 800;
}

.creator-tools-heading span {
    color: var(--profile-muted);
    font-size: 10px;
}

.tools-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 9px;
}

.tool-btn {
    min-height: 46px;
    display: flex;
    justify-content: flex-start;
    align-items: center;
    gap: 9px;
    padding: 10px 11px;
    border: 1px solid var(--profile-border);
    border-radius: 12px;
    background: #151b2a;
    color: #e7e9f6;
    font-size: 11px;
    font-weight: 700;
    text-decoration: none;
    transition: background .16s ease, border-color .16s ease,
                transform .16s ease;
}

.tool-btn:active {
    transform: scale(.97);
}

.tool-btn:hover {
    background: #20283b;
    border-color: rgba(146, 112, 255, .55);
}

.profile-section {
    margin-top: 20px;
}

.profile-section-heading {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin: 0 3px 12px;
}

.profile-section-heading h3 {
    margin: 0;
    font-size: 15px;
    font-weight: 800;
}

.profile-section-heading span {
    color: var(--profile-muted);
    font-size: 11px;
}

.profile-tabs {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 7px;
    margin: 20px 0 12px;
    padding: 5px;
    border: 1px solid var(--profile-border);
    border-radius: 14px;
    background: #101522;
}

.profile-tab {
    min-height: 40px;
    border: 1px solid transparent;
    border-radius: 10px;
    background: transparent;
    color: var(--profile-muted);
    font-size: 12px;
    font-weight: 750;
    cursor: pointer;
    transition: background .18s ease, color .18s ease;
}

.profile-tab.active {
    color: #fff;
    background: linear-gradient(120deg, #443574, #30264f);
    border-color: rgba(164, 139, 255, .28);
}

.video-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 5px;
}

.video-grid[hidden] {
    display: none !important;
}

.profile-video {
    position: relative;
    display: block;
    min-width: 0;
    aspect-ratio: 9 / 16;
    overflow: hidden;
    border-radius: 9px;
    background: linear-gradient(145deg, #20283c, #101522 70%);
    border: 1px solid rgba(255,255,255,.06);
    text-decoration: none;
}

.profile-video img {
    width: 100%;
    height: 100%;
    display: block;
    object-fit: cover;
    transition: transform .25s ease;
}

.profile-video:active img {
    transform: scale(1.035);
}

.profile-video-placeholder {
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 8px;
    color: #b4a4ff;
    background:
        radial-gradient(circle at 50% 40%, rgba(126, 91, 239, .2), transparent 55%),
        linear-gradient(145deg, #20283c, #101522);
}

.profile-video-placeholder strong {
    font-size: 25px;
}

.profile-video-placeholder small {
    color: #9ba4bd;
    font-size: 9px;
}

.profile-video-overlay {
    position: absolute;
    inset: auto 0 0;
    display: flex;
    align-items: center;
    justify-content: flex-start;
    padding: 24px 8px 8px;
    color: #fff;
    font-size: 11px;
    font-weight: 800;
    background: linear-gradient(transparent, rgba(0,0,0,.75));
}

.profile-empty {
    grid-column: 1 / -1;
    padding: 42px 15px;
    text-align: center;
    border: 1px dashed var(--profile-border);
    border-radius: 14px;
    color: var(--profile-muted);
    background: rgba(255,255,255,.02);
    font-size: 12px;
    line-height: 1.7;
}

.profile-empty strong {
    display: block;
    margin-bottom: 6px;
    color: #e8e9f5;
    font-size: 14px;
}

.profile-logout {
    margin: 22px 0 8px;
    padding: 14px;
    border: 1px solid var(--profile-border);
    border-radius: 15px;
    background: #101522;
}

@media (max-width: 380px) {
    .profile-page {
        padding-left: 8px;
        padding-right: 8px;
    }

    .profile-header {
        padding: 20px 9px 16px;
    }

    .tools-grid {
        gap: 7px;
    }

    .tool-btn {
        padding: 9px 7px;
        font-size: 10px;
    }

    .profile-btn {
        padding: 9px 12px;
    }
}

@media (prefers-reduced-motion: reduce) {
    .profile-page * {
        transition: none !important;
    }
}
</style>

<div class="profile-page">

    <section class="profile-header">
        <div class="profile-avatar-wrap {% if not has_active_stories %}no-story{% endif %}">
            {% if has_active_stories %}
                <a href="{{ url_for('view_story', story_id=latest_story_id) }}"
                   class="story-ring {% if has_unviewed_stories %}unviewed{% else %}viewed{% endif %}"
                   aria-label="View {{ user.username }}'s story">
                    <img src="{{ user.profile_pic or 'https://i.imgur.com/8Km9tLL.png' }}"
                         class="pfp" alt="{{ user.username }} profile picture">
                </a>
            {% else %}
                <img src="{{ user.profile_pic or 'https://i.imgur.com/8Km9tLL.png' }}"
                     class="pfp" alt="{{ user.username }} profile picture">
            {% endif %}

            {% if current_user == user.username %}
                <a href="/settings" class="profile-edit-dot"
                   aria-label="Edit profile">+</a>
            {% endif %}
        </div>

        <h1 class="profile-username">
            {{ user.username }}
            {% if user.verified %}
                <span class="profile-verified" title="Verified account">✓</span>
            {% endif %}
        </h1>

        <div class="profile-handle">@{{ user.username }}</div>

        <div class="profile-stats">
            <div class="profile-stat">
                <strong>{{ following_count }}</strong>
                Following
            </div>
            <div class="profile-stat">
                <strong>{{ user.followers }}</strong>
                Followers
            </div>
            <div class="profile-stat">
                <strong>{{ user.total_likes }}</strong>
                Likes
            </div>
        </div>

        {% if user.bio %}
            <div class="profile-bio">{{ user.bio }}</div>
        {% else %}
            <div class="profile-bio">No bio yet.</div>
        {% endif %}

        <div class="profile-actions">
            {% if current_user == user.username %}
                <a href="/settings" class="profile-btn primary">⚙ Edit Profile</a>

                {% if is_admin %}
                    <a href="/admin" class="profile-btn admin">🛡 Admin Dashboard</a>
                {% endif %}
            {% else %}
                <form method="POST" action="/follow/{{ user.username }}" class="profile-form">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
                    <button type="submit" class="profile-btn primary">
                        {% if is_following %}✓ Following{% else %}+ Follow{% endif %}
                    </button>
                </form>

                <a href="/dm/{{ user.username }}" class="profile-btn secondary">
                    ✉ Message
                </a>

                {% if current_user %}
                    <a href="{{ url_for('report_profile', username=user.username) }}"
                       class="profile-btn">⚑ Report</a>
                {% endif %}

                {% if current_user %}
                    <form method="POST" action="/block/{{ user.username }}"
                          class="profile-form">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
                        <button type="submit" class="profile-btn danger">
                            {% if is_blocked_by_me %}Unblock{% else %}Block{% endif %}
                        </button>
                    </form>
                {% endif %}
            {% endif %}
        </div>

        {% if current_user == user.username %}
            <section class="creator-tools">
                <div class="creator-tools-heading">
                    <h3>Creator Studio</h3>
                    <span>YOUR CREATOR TOOLS</span>
                </div>

                <div class="tools-grid">
                    <a href="/story/studio" class="tool-btn">📷 Add Story</a>
                    <a href="/upload" class="tool-btn">⬆ Upload Content</a>
                    <a href="/monetization" class="tool-btn">💰 Monetization</a>

                    {% if user.verified %}
                        <a href="/creator/tips" class="tool-btn">💝 Tips Received</a>
                        <a href="/creator/subscriptions" class="tool-btn">👥 Subscriptions</a>
                        <a href="/creator/withdrawals" class="tool-btn">💸 Withdrawals</a>
                        <a href="/creator/analytics" class="tool-btn">📈 Analytics</a>
                        <a href="/creator/transactions" class="tool-btn">🧾 Transactions</a>
                    {% endif %}

                    <a href="/pro" class="tool-btn">✨ Pro Creator Studio</a>
                    <a href="/support" class="tool-btn">🆘 Customer Care</a>
                    <a href="/live/studio" class="tool-btn">🔴 Live Studio</a>
                </div>
            </section>
        {% endif %}
    </section>

    <section class="profile-section">
        <div class="profile-section-heading">
            <h3>Content Library</h3>
            <span>{{ videos|length }} posts</span>
        </div>

        <div class="profile-tabs" role="tablist" aria-label="Profile content">
            <button type="button" class="profile-tab active"
                    id="tab-posts" data-profile-tab="posts"
                    role="tab" aria-selected="true"
                    aria-controls="posts">▦ Posts</button>

            <button type="button" class="profile-tab"
                    id="tab-liked" data-profile-tab="liked"
                    role="tab" aria-selected="false"
                    aria-controls="liked">♥ Liked</button>

            <button type="button" class="profile-tab"
                    id="tab-private" data-profile-tab="private"
                    role="tab" aria-selected="false"
                    aria-controls="private">🔒 Private</button>
        </div>

        <div id="posts" class="video-grid"
             role="tabpanel" aria-labelledby="tab-posts">
            {% for video in videos %}
                <a href="/video/{{ video.id }}" class="profile-video"
                   aria-label="Open post {{ loop.index }}">
                    {% if video.cover %}
                        <img src="{{ video.cover }}" alt="Post cover"
                             loading="lazy">
                    {% else %}
                        <div class="profile-video-placeholder">
                            <strong>▶</strong>
                            <small>MINITIK POST</small>
                        </div>
                    {% endif %}

                    <span class="profile-video-overlay">
                        ♥ {{ video.likes or 0 }}
                    </span>
                </a>
            {% else %}
                <div class="profile-empty">
                    <strong>No posts yet</strong>
                    This profile has not published any posts.
                </div>
            {% endfor %}
        </div>

        <div id="liked" class="video-grid"
             role="tabpanel" aria-labelledby="tab-liked" hidden>
            <div class="profile-empty">
                <strong>Liked posts</strong>
                This collection is not available yet.
            </div>
        </div>

        <div id="private" class="video-grid"
             role="tabpanel" aria-labelledby="tab-private" hidden>
            <div class="profile-empty">
                <strong>🔒 Private collection</strong>
                Private content is not displayed here.
            </div>
        </div>
    </section>

    {% if current_user == user.username %}
        <div class="profile-logout">
            <form method="POST" action="/logout">
                <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
                <button type="submit" class="profile-btn danger"
                        style="width:100%">
                    ↪ Log Out
                </button>
            </form>
        </div>
    {% endif %}

</div>

<script>
(function () {
    const tabs = document.querySelectorAll('[data-profile-tab]');
    const panels = document.querySelectorAll('.profile-section [role="tabpanel"]');

    tabs.forEach(function (tab) {
        tab.addEventListener('click', function () {
            const selected = tab.dataset.profileTab;

            tabs.forEach(function (item) {
                const active = item === tab;
                item.classList.toggle('active', active);
                item.setAttribute('aria-selected', active ? 'true' : 'false');
            });

            panels.forEach(function (panel) {
                panel.hidden = panel.id !== selected;
            });
        });
    });
})();
</script>
{% endblock %}
'''

try:
    TEMPLATE.write_text(new_template)
except Exception as exc:
    shutil.copy2(backup_dir / "profile.html", TEMPLATE)
    print("ERROR: Update failed. Original template restored.")
    print(exc)
    sys.exit(1)

print("BATCH 10A PROFILE REDESIGN APPLIED")
print("Backup:", backup_dir)
print("Updated: templates/profile.html")
print("Shared base navigation preserved.")
print("Duplicate profile navigation removed.")
print("Profile tabs now use accessible event listeners.")
print("Existing backend routes and CSRF forms preserved.")
