from pathlib import Path
from datetime import datetime
import shutil
import re
import sys

ROOT = Path.cwd()
MAIN = ROOT / "main.py"
COMMENTS = ROOT / "templates/comments.html"
INBOX = ROOT / "templates/inbox.html"

files = [MAIN, COMMENTS, INBOX]

for path in files:
    if not path.exists():
        print("PATCH FAILED: Missing file:", path)
        sys.exit(1)

main_text = MAIN.read_text()
comments_text = COMMENTS.read_text()
inbox_text = INBOX.read_text()

def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise ValueError(
            f"{label}: expected exactly one match, found {count}"
        )
    return source.replace(old, new, 1)

def replace_twice(source, old, new, label):
    count = source.count(old)
    if count != 2:
        raise ValueError(
            f"{label}: expected exactly two matches, found {count}"
        )
    return source.replace(old, new)

try:
    # ---------------------------------------------------------
    # 1. COMMENT SORTING IN MAIN ROUTE
    # ---------------------------------------------------------
    old_query = """    try:
        c.execute(\"\"\"
            SELECT *
            FROM comments
            WHERE video_id=%s
            ORDER BY timestamp DESC
        \"\"\", (video_id,))
        comments = c.fetchall()
"""

    new_query = """    try:
        sort = request.args.get('sort', 'newest')
        if sort not in ('newest', 'oldest'):
            sort = 'newest'

        sort_order = 'ASC' if sort == 'oldest' else 'DESC'

        c.execute(f\"\"\"
            SELECT *
            FROM comments
            WHERE video_id=%s
            ORDER BY timestamp {sort_order}, id {sort_order}
        \"\"\", (video_id,))
        comments = c.fetchall()
"""

    main_text = replace_once(
        main_text, old_query, new_query, "Comment sorting query"
    )

    old_render = """            comment_reactions=comment_reactions,
            comment_replies=comment_replies
        )
"""

    new_render = """            comment_reactions=comment_reactions,
            comment_replies=comment_replies,
            sort=sort
        )
"""

    main_text = replace_once(
        main_text, old_render, new_render, "Comment template sorting data"
    )

    # ---------------------------------------------------------
    # 2. COMMENT NOTIFICATION DESTINATIONS
    # ---------------------------------------------------------
    old_case = """                   WHEN n.type = 'message' THEN '/dm/' || n.actor
                   ELSE '#'
"""

    new_case = """                   WHEN n.type = 'message' THEN '/dm/' || n.actor
                   WHEN n.type IN ('comment_like', 'comment_reply')
                       THEN '/comments_page/' || COALESCE(
                           (
                               SELECT cm.video_id::text
                               FROM comments cm
                               WHERE cm.id = n.target_id
                               LIMIT 1
                           ),
                           ''
                       )
                   ELSE '#'
"""

    main_text = replace_twice(
        main_text, old_case, new_case, "Notification destinations"
    )

    # ---------------------------------------------------------
    # 3. COMMENT PAGE CSS
    # ---------------------------------------------------------
    old_reply_css = """.reply-list {
    margin: 12px 0 0 13px;
    padding-left: 13px;
    border-left: 2px solid #39304e;
}
"""

    new_reply_css = """.reply-list {
    display: none;
    margin: 12px 0 0 13px;
    padding-left: 13px;
    border-left: 2px solid #39304e;
}
.reply-list.expanded {
    display: block;
}
.thread-toggle {
    background: transparent;
    border: 0;
    color: #69d9e8;
    font-size: 12px;
    padding: 5px 0;
    cursor: pointer;
}
.comment-sort-form {
    display: flex;
    justify-content: flex-end;
    align-items: center;
    gap: 9px;
    margin: 0 0 14px;
    color: #aaa5bd;
    font-size: 12px;
}
.comment-sort-form select {
    background: #171622;
    color: #eeeaff;
    border: 1px solid #39304e;
    border-radius: 9px;
    padding: 8px 10px;
}
"""

    comments_text = replace_once(
        comments_text, old_reply_css, new_reply_css, "Reply thread CSS"
    )

    # ---------------------------------------------------------
    # 4. SORT CONTROL
    # ---------------------------------------------------------
    old_heading = """    <div class="comment-heading">
        <h2>Conversation</h2>
        <span class="comment-total">
            <span id="comment-count">{{ comments|length }}</span> comments
        </span>
    </div>
"""

    new_heading = old_heading + """
    <form
        class="comment-sort-form"
        method="GET"
        action="{{ url_for('comments_page', video_id=video['id']) }}">

        <label for="comment-sort">Sort comments</label>
        <select id="comment-sort" name="sort" onchange="this.form.submit()">
            <option value="newest" {% if sort == 'newest' %}selected{% endif %}>
                Newest first
            </option>
            <option value="oldest" {% if sort == 'oldest' %}selected{% endif %}>
                Oldest first
            </option>
        </select>
    </form>
"""

    comments_text = replace_once(
        comments_text, old_heading, new_heading, "Comment sorting control"
    )

    # ---------------------------------------------------------
    # 5. EXISTING COMMENT THREAD BUTTON
    # ---------------------------------------------------------
    old_reply_button = """                    <button
                        type="button"
                        class="comment-reply-toggle">
                        Reply
                    </button>
"""

    new_reply_button = old_reply_button + """
                    <button
                        type="button"
                        class="thread-toggle"
                        data-reply-count="{{ replies|length }}">
                        Replies ({{ replies|length }})
                    </button>
"""

    comments_text = replace_once(
        comments_text, old_reply_button, new_reply_button,
        "Existing comment thread button"
    )

    # ---------------------------------------------------------
    # 6. EXISTING REPLY LIST COUNT
    # ---------------------------------------------------------
    old_reply_list = """                <div class="reply-list">
"""

    new_reply_list = """                <div
                    class="reply-list"
                    data-reply-count="{{ replies|length }}">
"""

    comments_text = replace_once(
        comments_text, old_reply_list, new_reply_list,
        "Existing reply list"
    )

    # ---------------------------------------------------------
    # 7. NEW COMMENT JAVASCRIPT THREAD BUTTON
    # ---------------------------------------------------------
    old_new_reply_toggle = """        replyToggle.textContent = 'Reply';

        const report = document.createElement('a');
"""

    new_new_reply_toggle = """        replyToggle.textContent = 'Reply';

        const threadToggle = document.createElement('button');
        threadToggle.type = 'button';
        threadToggle.className = 'thread-toggle';
        threadToggle.dataset.replyCount = '0';
        threadToggle.textContent = 'Replies (0)';

        const report = document.createElement('a');
"""

    comments_text = replace_once(
        comments_text, old_new_reply_toggle, new_new_reply_toggle,
        "New comment thread button"
    )

    comments_text = replace_once(
        comments_text,
        "        actions.append(like, replyToggle, report);",
        "        actions.append(like, replyToggle, threadToggle, report);",
        "New comment action buttons"
    )

    # ---------------------------------------------------------
    # 8. NEW COMMENT REPLY LIST
    # ---------------------------------------------------------
    comments_text = replace_once(
        comments_text,
        """        const replies = document.createElement('div');
        replies.className = 'reply-list';
""",
        """        const replies = document.createElement('div');
        replies.className = 'reply-list';
        replies.dataset.replyCount = '0';
""",
        "New comment reply list"
    )

    # ---------------------------------------------------------
    # 9. THREAD EXPAND/COLLAPSE CLICK HANDLER
    # ---------------------------------------------------------
    old_click_handler = """    list.addEventListener('click', async function (event) {
        const replyToggle = event.target.closest('.comment-reply-toggle');
"""

    new_click_handler = """    list.addEventListener('click', async function (event) {
        const threadToggle = event.target.closest('.thread-toggle');

        if (threadToggle) {
            const card = threadToggle.closest('.comment-card');
            const replyList = card.querySelector('.reply-list');
            const count = Number(replyList.dataset.replyCount || 0);

            replyList.classList.toggle('expanded');

            threadToggle.textContent =
                replyList.classList.contains('expanded')
                    ? 'Hide replies (' + count + ')'
                    : 'Replies (' + count + ')';

            return;
        }

        const replyToggle = event.target.closest('.comment-reply-toggle');
"""

    comments_text = replace_once(
        comments_text, old_click_handler, new_click_handler,
        "Reply thread click handler"
    )

    # ---------------------------------------------------------
    # 10. UPDATE REPLY COUNT AFTER SUCCESSFUL REPLY
    # ---------------------------------------------------------
    old_reply_success = """            replyList.append(makeReplyElement(data));
            input.value = '';
            status.textContent = 'Reply sent!';
"""

    new_reply_success = """            replyList.append(makeReplyElement(data));

            const newReplyCount =
                Number(replyList.dataset.replyCount || 0) + 1;

            replyList.dataset.replyCount = String(newReplyCount);

            const threadToggle = card.querySelector('.thread-toggle');

            if (threadToggle) {
                threadToggle.dataset.replyCount = String(newReplyCount);
                replyList.classList.add('expanded');
                threadToggle.textContent =
                    'Hide replies (' + newReplyCount + ')';
            }

            input.value = '';
            status.textContent = 'Reply sent!';
"""

    comments_text = replace_once(
        comments_text, old_reply_success, new_reply_success,
        "Reply count update"
    )

    # ---------------------------------------------------------
    # 11. CLICKABLE COMBINED INBOX NOTIFICATIONS
    # ---------------------------------------------------------
    old_inbox_item = """            <div class="notif-item {% if not n.is_read %}unread{% endif %}">
                <b>{{ n.actor }}</b> {{ n.message }}
                <span class="notif-time">{{ n.timestamp | datetimeformat }}</span>
            </div>
"""

    new_inbox_item = """            <a
                class="notif-link"
                href="{{ n.link if n.link else '#' }}">
                <div class="notif-item {% if not n.is_read %}unread{% endif %}">
                    <b>{{ n.actor }}</b> {{ n.message }}
                    <span class="notif-time">{{ n.timestamp | datetimeformat }}</span>
                </div>
            </a>
"""

    inbox_text = replace_once(
        inbox_text, old_inbox_item, new_inbox_item,
        "Inbox notification links"
    )

    old_inbox_css = """.notif-item{padding:12px;background:#1a1a1a;margin-bottom:8px;border-radius:8px;font-size:14px}"""

    new_inbox_css = old_inbox_css + """
.notif-link {
    display: block;
    color: inherit;
    text-decoration: none;
}
.notif-link .notif-item {
    transition: background .18s ease, border-color .18s ease;
}
.notif-link:active .notif-item {
    background: #29243b;
}
"""

    inbox_text = replace_once(
        inbox_text, old_inbox_css, new_inbox_css,
        "Inbox notification link styling"
    )

except Exception as error:
    print("PATCH STOPPED:", error)
    print("No project files were written.")
    sys.exit(1)

# -------------------------------------------------------------
# ALL CHECKS PASSED: BACK UP AND WRITE FILES
# -------------------------------------------------------------
backup_name = datetime.now().strftime(
    "batch9b_comment_polish_%Y%m%d_%H%M%S"
)
backup_dir = ROOT / "backups" / backup_name
backup_dir.mkdir(parents=True, exist_ok=False)

for path in files:
    shutil.copy2(path, backup_dir / path.name)

MAIN.write_text(main_text)
COMMENTS.write_text(comments_text)
INBOX.write_text(inbox_text)

print("BATCH 9B PATCH APPLIED.")
print("Backup directory:", backup_dir)
print("Updated files:")
for path in files:
    print(" -", path.relative_to(ROOT))
