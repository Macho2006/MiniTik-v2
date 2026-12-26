from pathlib import Path
from datetime import datetime
import shutil
import sys

TEMPLATE = Path("templates/index.html")

if not TEMPLATE.exists():
    print("ERROR: templates/index.html was not found.")
    sys.exit(1)

original = TEMPLATE.read_text()

backup_dir = Path(
    "backups/batch10c2_hashtag_feed_" +
    datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=True)
shutil.copy2(TEMPLATE, backup_dir / "index.html")

updated = original

# 1. Add professional hashtag styling.
style_anchor = """/* Shared bottom navigation is provided by base.html. */
</style>"""

style_replacement = """
/* ===== MINITIK BATCH 10C2: HASHTAG DISCOVERY ===== */
.hashtag-hero {
    position: relative;
    margin: 12px auto 14px;
    width: calc(100% - 28px);
    max-width: 680px;
    padding: 20px;
    box-sizing: border-box;
    border: 1px solid rgba(151, 111, 255, .28);
    border-radius: 20px;
    background:
        radial-gradient(circle at 90% 0%, rgba(0,242,234,.13), transparent 42%),
        linear-gradient(135deg, #17132b, #0b1020 75%);
    color: #fff;
    box-shadow: 0 12px 35px rgba(0,0,0,.25);
}
.hashtag-kicker {
    color: #a99aff;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 2px;
    text-transform: uppercase;
}
.hashtag-title {
    margin: 8px 0 5px;
    font-size: clamp(27px, 7vw, 38px);
    line-height: 1.1;
    font-weight: 850;
    overflow-wrap: anywhere;
    background: linear-gradient(90deg, #fff, #b9a7ff);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
}
.hashtag-description {
    margin: 0;
    color: #a9afc4;
    font-size: 13px;
    line-height: 1.5;
}
.hashtag-meta {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    margin-top: 17px;
}
.hashtag-count {
    color: #e4e0ff;
    font-size: 12px;
    font-weight: 700;
}
.hashtag-links {
    display: flex;
    gap: 9px;
    flex-wrap: wrap;
}
.hashtag-link {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 36px;
    padding: 0 14px;
    border-radius: 11px;
    border: 1px solid rgba(180,160,255,.28);
    background: rgba(255,255,255,.06);
    color: #eeeaff;
    text-decoration: none;
    font-size: 12px;
    font-weight: 750;
    transition: background .18s ease, transform .18s ease;
}
.hashtag-link.primary {
    background: linear-gradient(110deg, #7654ed, #5740c8);
    border-color: transparent;
    color: white;
}
.hashtag-link:active {
    transform: scale(.96);
}
.top-nav-transparent.hashtag-hidden {
    display: none !important;
}
.video-feed.hashtag-feed {
    height: calc(100dvh - 180px);
    min-height: 260px;
}
.hashtag-feed .video-item,
.hashtag-feed .video-container {
    height: calc(100dvh - 180px);
    min-height: 260px;
}
.hashtag-empty {
    width: calc(100% - 36px);
    max-width: 440px;
    min-height: 250px;
    margin: 20px auto;
    padding: 28px 20px;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    border: 1px solid rgba(151,111,255,.22);
    border-radius: 22px;
    background: linear-gradient(145deg, #17152a, #0c1020);
    color: white;
}
.hashtag-empty-icon {
    width: 62px;
    height: 62px;
    display: grid;
    place-items: center;
    border-radius: 19px;
    background: rgba(126,91,255,.16);
    color: #b9a7ff;
    font-size: 30px;
    margin-bottom: 15px;
}
.hashtag-empty h3 {
    margin: 0 0 8px;
    font-size: 19px;
}
.hashtag-empty p {
    color: #a9afc4;
    font-size: 13px;
    line-height: 1.6;
    margin: 0 0 18px;
}
@media (max-width: 600px) {
    .hashtag-hero {
        margin-top: 8px;
        padding: 17px;
    }
    .video-feed.hashtag-feed {
        height: calc(100dvh - 180px - env(safe-area-inset-bottom));
    }
    .hashtag-feed .video-item,
    .hashtag-feed .video-container {
        height: calc(100dvh - 180px - env(safe-area-inset-bottom));
        min-height: 240px;
    }
}
/* Shared bottom navigation is provided by base.html. */
</style>"""

if original.count(style_anchor) != 1:
    print("ERROR: Could not safely locate the stylesheet insertion point.")
    sys.exit(1)

updated = updated.replace(style_anchor, style_replacement, 1)

# 2. Hide the regular feed tabs on hashtag pages.
nav_anchor = """<!-- === TRANSPARENT TOP NAV === -->"""

if updated.count(nav_anchor) != 1:
    print("ERROR: Could not locate the feed navigation.")
    sys.exit(1)

updated = updated.replace(
    nav_anchor,
    """<!-- === TRANSPARENT TOP NAV === -->
{% if tab != 'hashtag' %}""",
    1
)

nav_end = """</div>

<div class="new-videos-banner" id="new-banner">"""

if updated.count(nav_end) != 1:
    print("ERROR: Could not locate the end of the feed navigation.")
    sys.exit(1)

updated = updated.replace(
    nav_end,
    """</div>
{% endif %}

{% if tab == 'hashtag' %}
<section class="hashtag-hero" aria-label="Hashtag discovery">
    <div class="hashtag-kicker">MINITIK DISCOVER</div>
    <h1 class="hashtag-title">#{{ hashtag }}</h1>
    <p class="hashtag-description">
        Explore videos and creators sharing content under this hashtag.
    </p>
    <div class="hashtag-meta">
        <span class="hashtag-count">
            {{ videos|length }} video{{ '' if videos|length == 1 else 's' }} found
        </span>
        <div class="hashtag-links">
            <a class="hashtag-link" href="/search">Search</a>
            <a class="hashtag-link primary" href="/trending">Discover</a>
        </div>
    </div>
</section>
{% endif %}

<div class="new-videos-banner" id="new-banner">""",
    1
)

# 3. Give hashtag feed its own height rules.
feed_anchor = """<div class="video-feed" id="video-feed">"""

if updated.count(feed_anchor) != 1:
    print("ERROR: Could not locate the video feed container.")
    sys.exit(1)

updated = updated.replace(
    feed_anchor,
    """<div class="video-feed{% if tab == 'hashtag' %} hashtag-feed{% endif %}" id="video-feed">""",
    1
)

# 4. Give hashtag pages a dedicated empty state.
empty_anchor = """    <div style="height:100vh;display:flex;align-items:center;justify-content:center">
        <p style="text-align:center;color:#888">No posts yet. <a href="/upload" style="color:#ff0050">Upload first!</a></p>
    </div>"""

empty_replacement = """    {% if tab == 'hashtag' %}
    <div class="hashtag-empty">
        <div class="hashtag-empty-icon">#</div>
        <h3>No videos under this hashtag yet</h3>
        <p>
            There are no videos to show here right now.
            Explore other topics or search for another hashtag.
        </p>
        <div class="hashtag-links">
            <a class="hashtag-link" href="/search">Search hashtags</a>
            <a class="hashtag-link primary" href="/trending">Explore videos</a>
        </div>
    </div>
    {% else %}
    <div style="height:100vh;display:flex;align-items:center;justify-content:center">
        <p style="text-align:center;color:#888">No posts yet. <a href="/upload" style="color:#ff0050">Upload first!</a></p>
    </div>
    {% endif %}"""

if updated.count(empty_anchor) != 1:
    print("ERROR: Could not safely locate the existing empty state.")
    sys.exit(1)

updated = updated.replace(empty_anchor, empty_replacement, 1)

# Write only after all expected source sections have been verified.
try:
    TEMPLATE.write_text(updated)
except Exception as exc:
    shutil.copy2(backup_dir / "index.html", TEMPLATE)
    print("ERROR: Update failed. Original template restored.")
    print(exc)
    sys.exit(1)

print("BATCH 10C2 PATCH APPLIED")
print("Backup:", backup_dir)
print("Updated: templates/index.html")
print("Hashtag header, count, navigation and empty state added.")
print("Existing video playback and interaction code preserved.")
