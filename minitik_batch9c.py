from pathlib import Path
from datetime import datetime
import shutil
import sys

MAIN = Path("main.py")
TEMPLATE = Path("templates/comments.html")

if not MAIN.exists() or not TEMPLATE.exists():
    sys.exit("ERROR: Required project files were not found.")

main = MAIN.read_text()
html = TEMPLATE.read_text()

backup_dir = Path(
    "backups/batch9c_comment_quality_" +
    datetime.now().strftime("%Y%m%d_%H%M%S")
)
backup_dir.mkdir(parents=True, exist_ok=True)

shutil.copy2(MAIN, backup_dir / "main.py")
shutil.copy2(TEMPLATE, backup_dir / "comments.html")

def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(
            f"PATCH STOPPED: {label}: expected 1 match, found {count}. "
            "No project files have been changed."
        )
    return source.replace(old, new, 1)


# ---------------------------------------------------------
# 1. Create the one-pinned-comment-per-video table.
# ---------------------------------------------------------

anchor = "    # Performance indexes for frequently used app actions"

database_patch = '''    # ===== MINITIK BATCH 9C PINNED COMMENTS =====
    c.execute("""
        CREATE TABLE IF NOT EXISTS pinned_comments (
            video_id INTEGER PRIMARY KEY
                REFERENCES videos(id) ON DELETE CASCADE,
            comment_id INTEGER NOT NULL UNIQUE
                REFERENCES comments(id) ON DELETE CASCADE,
            pinned_by TEXT NOT NULL,
            pinned_at REAL NOT NULL
        )
    """)

    c.execute("""
        CREATE INDEX IF NOT EXISTS idx_pinned_comments_comment
        ON pinned_comments(comment_id)
    """)
    # ===== END MINITIK BATCH 9C PINNED COMMENTS =====

'''

main = replace_once(
    main, anchor, database_patch + anchor,
    "pinned comments database table"
)


# ---------------------------------------------------------
# 2. Load the pinned comment on the comments page.
# ---------------------------------------------------------

anchor = '''        if not video:
            conn.close()
            return "Video not found", 404

        # Get reaction totals and current user's reaction state.
'''

replacement = '''        if not video:
            conn.close()
            return "Video not found", 404

        c.execute("""
            SELECT comment_id
            FROM pinned_comments
            WHERE video_id=%s
        """, (video_id,))

        pinned_row = c.fetchone()
        pinned_comment_id = (
            pinned_row["comment_id"] if pinned_row else None
        )

        # Get reaction totals and current user's reaction state.
'''

main = replace_once(
    main, anchor, replacement,
    "comments page pinned-comment lookup"
)

anchor = '''            comment_replies=comment_replies,
            sort=sort
'''

replacement = '''            comment_replies=comment_replies,
            pinned_comment_id=pinned_comment_id,
            sort=sort
'''

main = replace_once(
    main, anchor, replacement,
    "comments page pinned-comment template value"
)


# ---------------------------------------------------------
# 3. Add secure edit, delete and pin routes.
# ---------------------------------------------------------

route_anchor = "@app.route('/comment/<int:comment_id>/like', methods=['POST'])"

routes = r'''
# ===== MINITIK BATCH 9C COMMENT QUALITY ROUTES =====

@app.route('/comment/<int:comment_id>/edit', methods=['POST'])
@login_required
def edit_comment(comment_id):
    try:
        validate_csrf(
            request.headers.get('X-CSRFToken')
            or request.form.get('csrf_token', '')
        )
    except Exception:
        return jsonify({
            'status': 'error',
            'message': 'Security token expired. Refresh the page.'
        }), 400

    text = request.form.get('comment', '').strip()

    if not text:
        return jsonify({
            'status': 'error',
            'message': 'Comment cannot be empty.'
        }), 400

    if len(text) > 1000:
        return jsonify({
            'status': 'error',
            'message': 'Comments must be 1000 characters or fewer.'
        }), 400

    conn = get_db()
    c = conn.cursor()

    try:
        c.execute("""
            UPDATE comments
            SET comment=%s
            WHERE id=%s AND username=%s
            RETURNING id, video_id, comment
        """, (text, comment_id, current_user.username))

        updated = c.fetchone()

        if not updated:
            conn.rollback()
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'Comment not found or you cannot edit it.'
            }), 403

        conn.commit()
        conn.close()

        return jsonify({
            'status': 'success',
            'id': updated['id'],
            'comment': updated['comment']
        })

    except Exception:
        conn.rollback()
        conn.close()
        raise


@app.route('/comment/<int:comment_id>/delete', methods=['POST'])
@login_required
def delete_comment(comment_id):
    try:
        validate_csrf(
            request.headers.get('X-CSRFToken')
            or request.form.get('csrf_token', '')
        )
    except Exception:
        return jsonify({
            'status': 'error',
            'message': 'Security token expired. Refresh the page.'
        }), 400

    conn = get_db()
    c = conn.cursor()

    try:
        c.execute("""
            DELETE FROM comments
            WHERE id=%s AND username=%s
            RETURNING id, video_id
        """, (comment_id, current_user.username))

        deleted = c.fetchone()

        if not deleted:
            conn.rollback()
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'Comment not found or you cannot delete it.'
            }), 403

        conn.commit()
        conn.close()

        return jsonify({
            'status': 'success',
            'id': deleted['id'],
            'video_id': deleted['video_id'],
            'message': 'Comment deleted.'
        })

    except Exception:
        conn.rollback()
        conn.close()
        raise


@app.route('/comment/<int:comment_id>/pin', methods=['POST'])
@login_required
def pin_comment(comment_id):
    try:
        validate_csrf(
            request.headers.get('X-CSRFToken')
            or request.form.get('csrf_token', '')
        )
    except Exception:
        return jsonify({
            'status': 'error',
            'message': 'Security token expired. Refresh the page.'
        }), 400

    conn = get_db()
    c = conn.cursor()

    try:
        # Only the owner of the video's post may pin its comments.
        c.execute("""
            SELECT cm.id, cm.video_id, v.username AS video_owner
            FROM comments cm
            JOIN videos v ON v.id=cm.video_id
            WHERE cm.id=%s
        """, (comment_id,))

        row = c.fetchone()

        if not row:
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'Comment not found.'
            }), 404

        if row['video_owner'] != current_user.username:
            conn.close()
            return jsonify({
                'status': 'error',
                'message': 'Only the video owner can pin comments.'
            }), 403

        video_id = row['video_id']

        c.execute("""
            SELECT comment_id
            FROM pinned_comments
            WHERE video_id=%s
        """, (video_id,))

        existing = c.fetchone()

        if existing and existing['comment_id'] == comment_id:
            # Pressing the current pinned comment unpins it.
            c.execute("""
                DELETE FROM pinned_comments
                WHERE video_id=%s AND comment_id=%s
            """, (video_id, comment_id))

        else:
            # A video can have only one pinned comment.
            c.execute("""
                INSERT INTO pinned_comments
                    (video_id, comment_id, pinned_by, pinned_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (video_id)
                DO UPDATE SET
                    comment_id=EXCLUDED.comment_id,
                    pinned_by=EXCLUDED.pinned_by,
                    pinned_at=EXCLUDED.pinned_at
            """, (
                video_id,
                comment_id,
                current_user.username,
                time.time()
            ))

        c.execute("""
            SELECT comment_id
            FROM pinned_comments
            WHERE video_id=%s
        """, (video_id,))

        current_pin = c.fetchone()
        pinned_comment_id = (
            current_pin['comment_id'] if current_pin else None
        )

        conn.commit()
        conn.close()

        return jsonify({
            'status': 'success',
            'pinned_comment_id': pinned_comment_id,
            'pinned': pinned_comment_id == comment_id,
            'message': (
                'Comment pinned.'
                if pinned_comment_id == comment_id
                else 'Comment unpinned.'
            )
        })

    except Exception:
        conn.rollback()
        conn.close()
        raise

# ===== END MINITIK BATCH 9C COMMENT QUALITY ROUTES =====


'''

main = replace_once(
    main, route_anchor, routes + route_anchor,
    "comment quality routes insertion"
)


# ---------------------------------------------------------
# 4. Add styling for pinned comments and edit controls.
# ---------------------------------------------------------

anchor = '''.reply-status {
    color: #aaa4bd;
    font-size: 11px;
    margin-top: 7px;
}
'''

replacement = '''.reply-status {
    color: #aaa4bd;
    font-size: 11px;
    margin-top: 7px;
}
.comment-pinned {
    border-color: rgba(132, 111, 255, .65);
    box-shadow: 0 0 0 1px rgba(132, 111, 255, .12);
}
.comment-pin-label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: #c2b4ff;
    background: rgba(126, 100, 255, .13);
    border: 1px solid rgba(150, 130, 255, .25);
    border-radius: 20px;
    padding: 5px 9px;
    margin-bottom: 10px;
    font-size: 11px;
    font-weight: 700;
}
.comment-edit,
.comment-delete,
.comment-pin {
    background: transparent;
    border: 0;
    color: #aaa5bd;
    font-size: 12px;
    padding: 5px 0;
    cursor: pointer;
}
.comment-edit { color: #8ddbe7; }
.comment-delete { color: #e99aa8; }
.comment-pin { color: #c2b4ff; }
.comment-edit-form {
    display: none;
    margin: 12px 0;
}
.comment-edit-form.visible { display: block; }
.comment-edit-form textarea {
    width: 100%;
    box-sizing: border-box;
    min-height: 85px;
    resize: vertical;
    background: #090c19;
    border: 1px solid #39304e;
    border-radius: 10px;
    color: white;
    padding: 11px;
    font: inherit;
}
.comment-edit-form button {
    margin: 8px 8px 0 0;
    padding: 8px 12px;
    border: 0;
    border-radius: 8px;
    background: #8065f5;
    color: white;
    cursor: pointer;
}
.comment-edit-form button.edit-cancel {
    background: #302d40;
}
.comment-edit-form button:disabled,
.comment-delete:disabled,
.comment-pin:disabled,
.comment-edit:disabled {
    opacity: .55;
    cursor: wait;
}
.comment-action-status {
    color: #aaa4bd;
    font-size: 11px;
    margin-top: 7px;
}
'''

html = replace_once(
    html, anchor, replacement,
    "comment quality CSS"
)


# ---------------------------------------------------------
# 5. Show pin label on an already pinned comment.
# ---------------------------------------------------------

anchor = '''            <article class="comment-card" data-comment-id="{{ c['id'] }}">

                <div>
'''

replacement = '''            <article
                class="comment-card {% if pinned_comment_id == c['id'] %}comment-pinned{% endif %}"
                data-comment-id="{{ c['id'] }}">

                {% if pinned_comment_id == c['id'] %}
                    <div class="comment-pin-label">★ Pinned by creator</div>
                {% endif %}

                <div>
'''

html = replace_once(
    html, anchor, replacement,
    "pinned comment card display"
)


# ---------------------------------------------------------
# 6. Add edit/delete/pin buttons to existing comments.
# ---------------------------------------------------------

anchor = '''                    {% if c['username'] != current_user.username %}
                        <a
                            class="comment-report"
                            href="{{ url_for('report_comment', comment_id=c['id']) }}">
                            Report
                        </a>
                    {% endif %}

                </div>

                <form
                    class="reply-form"
'''

replacement = '''                    {% if c['username'] != current_user.username %}
                        <a
                            class="comment-report"
                            href="{{ url_for('report_comment', comment_id=c['id']) }}">
                            Report
                        </a>
                    {% endif %}

                    {% if c['username'] == current_user.username %}
                        <button type="button" class="comment-edit">
                            Edit
                        </button>
                        <button type="button" class="comment-delete">
                            Delete
                        </button>
                    {% endif %}

                    {% if video['username'] == current_user.username %}
                        <button
                            type="button"
                            class="comment-pin"
                            data-pinned="{{ 'true' if pinned_comment_id == c['id'] else 'false' }}">
                            {{ 'Unpin' if pinned_comment_id == c['id'] else 'Pin' }}
                        </button>
                    {% endif %}

                </div>

                {% if c['username'] == current_user.username %}
                    <form class="comment-edit-form"
                          data-comment-id="{{ c['id'] }}">
                        <textarea name="comment"
                                  maxlength="1000"
                                  required>{{ c['comment'] }}</textarea>
                        <button type="submit">Save changes</button>
                        <button type="button" class="edit-cancel">
                            Cancel
                        </button>
                    </form>
                {% endif %}

                <div class="comment-action-status" aria-live="polite"></div>

                <form
                    class="reply-form"
'''

html = replace_once(
    html, anchor, replacement,
    "existing comment management controls"
)


# ---------------------------------------------------------
# 7. Add ownership-aware controls to newly posted comments.
# ---------------------------------------------------------

anchor = '''    const commentCount = document.getElementById('comment-count');

    function makeReplyElement(data) {
'''

replacement = '''    const commentCount = document.getElementById('comment-count');
    const canPinComments =
        {{ 'true' if video['username'] == current_user.username else 'false' }};

    function makeReplyElement(data) {
'''

html = replace_once(
    html, anchor, replacement,
    "comment owner JavaScript setting"
)


# ---------------------------------------------------------
# 8. Add management controls to dynamically created comments.
# ---------------------------------------------------------

anchor = '''        const report = document.createElement('a');
        report.className = 'comment-report';
        report.href = '/report/comment/' + data.id;
        report.textContent = 'Report';

        actions.append(like, replyToggle, threadToggle, report);

        const replyForm = document.createElement('form');
'''

replacement = '''        const report = document.createElement('a');
        report.className = 'comment-report';
        report.href = '/report/comment/' + data.id;
        report.textContent = 'Report';

        const edit = document.createElement('button');
        edit.type = 'button';
        edit.className = 'comment-edit';
        edit.textContent = 'Edit';

        const remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'comment-delete';
        remove.textContent = 'Delete';

        actions.append(
            like, replyToggle, threadToggle,
            report, edit, remove
        );

        if (canPinComments) {
            const pin = document.createElement('button');
            pin.type = 'button';
            pin.className = 'comment-pin';
            pin.dataset.pinned = 'false';
            pin.textContent = 'Pin';
            actions.append(pin);
        }

        const editForm = document.createElement('form');
        editForm.className = 'comment-edit-form';
        editForm.dataset.commentId = data.id;

        const editArea = document.createElement('textarea');
        editArea.name = 'comment';
        editArea.maxLength = 1000;
        editArea.required = true;
        editArea.value = data.comment;

        const saveEdit = document.createElement('button');
        saveEdit.type = 'submit';
        saveEdit.textContent = 'Save changes';

        const cancelEdit = document.createElement('button');
        cancelEdit.type = 'button';
        cancelEdit.className = 'edit-cancel';
        cancelEdit.textContent = 'Cancel';

        editForm.append(editArea, saveEdit, cancelEdit);

        const actionStatus = document.createElement('div');
        actionStatus.className = 'comment-action-status';

        const replyForm = document.createElement('form');
'''

html = replace_once(
    html, anchor, replacement,
    "new comment management controls"
)

anchor = '''        card.append(
            heading,
            message,
            actions,
            replyForm,
            status,
            replies
        );
'''

replacement = '''        card.append(
            heading,
            message,
            actions,
            editForm,
            actionStatus,
            replyForm,
            status,
            replies
        );
'''

html = replace_once(
    html, anchor, replacement,
    "new comment element layout"
)


# ---------------------------------------------------------
# 9. Add edit, delete and pin click handlers.
# ---------------------------------------------------------

anchor = '''    // Event delegation handles both existing and newly added comments.
    list.addEventListener('click', async function (event) {
        const threadToggle = event.target.closest('.thread-toggle');
'''

replacement = '''    // Event delegation handles both existing and newly added comments.
    list.addEventListener('click', async function (event) {
        const editButton = event.target.closest('.comment-edit');

        if (editButton) {
            const card = editButton.closest('.comment-card');
            const form = card.querySelector('.comment-edit-form');

            if (form) {
                form.classList.toggle('visible');
                if (form.classList.contains('visible')) {
                    form.querySelector('textarea').focus();
                }
            }
            return;
        }

        const cancelEdit = event.target.closest('.edit-cancel');

        if (cancelEdit) {
            const form = cancelEdit.closest('.comment-edit-form');
            form.classList.remove('visible');
            return;
        }

        const deleteButton = event.target.closest('.comment-delete');

        if (deleteButton) {
            const card = deleteButton.closest('.comment-card');
            const commentId = card.dataset.commentId;

            if (!window.confirm('Delete this comment and its replies?')) {
                return;
            }

            deleteButton.disabled = true;

            const status = card.querySelector('.comment-action-status');
            status.textContent = 'Deleting...';

            try {
                const response = await fetch(
                    '/comment/' + commentId + '/delete',
                    {
                        method: 'POST',
                        headers: {
                            'X-CSRFToken': csrfToken,
                            'X-Requested-With': 'XMLHttpRequest'
                        }
                    }
                );

                const data = await response.json();

                if (!response.ok || data.status !== 'success') {
                    throw new Error(data.message || 'Could not delete comment.');
                }

                card.remove();

                commentCount.textContent = Math.max(
                    0,
                    Number(commentCount.textContent) - 1
                );

                if (!list.querySelector('.comment-card')) {
                    const empty = document.createElement('p');
                    empty.id = 'no-comments';
                    empty.style.cssText =
                        'color:#888;text-align:center;padding:25px';
                    empty.textContent =
                        'No comments yet. Start the conversation!';
                    list.append(empty);
                }

            } catch (error) {
                status.textContent = error.message;
                deleteButton.disabled = false;
            }
            return;
        }

        const pinButton = event.target.closest('.comment-pin');

        if (pinButton) {
            const card = pinButton.closest('.comment-card');
            const commentId = card.dataset.commentId;
            const status = card.querySelector('.comment-action-status');

            pinButton.disabled = true;
            status.textContent = 'Updating pin...';

            try {
                const response = await fetch(
                    '/comment/' + commentId + '/pin',
                    {
                        method: 'POST',
                        headers: {
                            'X-CSRFToken': csrfToken,
                            'X-Requested-With': 'XMLHttpRequest'
                        }
                    }
                );

                const data = await response.json();

                if (!response.ok || data.status !== 'success') {
                    throw new Error(data.message || 'Could not update pin.');
                }

                list.querySelectorAll('.comment-card').forEach(function (item) {
                    const itemId = Number(item.dataset.commentId);
                    const isPinned =
                        data.pinned_comment_id !== null &&
                        itemId === Number(data.pinned_comment_id);

                    item.classList.toggle('comment-pinned', isPinned);

                    let label = item.querySelector('.comment-pin-label');

                    if (isPinned && !label) {
                        label = document.createElement('div');
                        label.className = 'comment-pin-label';
                        label.textContent = '★ Pinned by creator';
                        item.prepend(label);
                    } else if (!isPinned && label) {
                        label.remove();
                    }

                    const button = item.querySelector('.comment-pin');

                    if (button) {
                        button.dataset.pinned = String(isPinned);
                        button.textContent = isPinned ? 'Unpin' : 'Pin';
                    }
                });

                status.textContent = data.message;

            } catch (error) {
                status.textContent = error.message;
            } finally {
                pinButton.disabled = false;
            }
            return;
        }

        const threadToggle = event.target.closest('.thread-toggle');
'''

html = replace_once(
    html, anchor, replacement,
    "comment management click handlers"
)


# ---------------------------------------------------------
# 10. Add edit form submission without disturbing replies.
# ---------------------------------------------------------

anchor = '''    // Submit replies without reloading the page.
    list.addEventListener('submit', async function (event) {
        const form = event.target.closest('.reply-form');
        if (!form) return;

        event.preventDefault();
'''

replacement = '''    // Save edits without reloading the page.
    list.addEventListener('submit', async function (event) {
        const form = event.target.closest('.comment-edit-form');
        if (!form) return;

        event.preventDefault();

        const textarea = form.querySelector('textarea[name="comment"]');
        const button = form.querySelector('button[type="submit"]');
        const card = form.closest('.comment-card');
        const status = card.querySelector('.comment-action-status');
        const text = textarea.value.trim();

        if (!text) {
            status.textContent = 'Comment cannot be empty.';
            return;
        }

        button.disabled = true;
        status.textContent = 'Saving changes...';

        try {
            const body = new FormData();
            body.append('comment', text);
            body.append('csrf_token', csrfToken);

            const response = await fetch(
                '/comment/' + form.dataset.commentId + '/edit',
                {
                    method: 'POST',
                    body: body,
                    headers: {
                        'X-CSRFToken': csrfToken,
                        'X-Requested-With': 'XMLHttpRequest'
                    }
                }
            );

            const data = await response.json();

            if (!response.ok || data.status !== 'success') {
                throw new Error(data.message || 'Could not edit comment.');
            }

            card.querySelector('.comment-message').textContent =
                data.comment;

            textarea.value = data.comment;
            form.classList.remove('visible');
            status.textContent = 'Changes saved.';

        } catch (error) {
            status.textContent = error.message;
        } finally {
            button.disabled = false;
        }
    });

    // Submit replies without reloading the page.
    list.addEventListener('submit', async function (event) {
        const form = event.target.closest('.reply-form');
        if (!form) return;

        event.preventDefault();
'''

html = replace_once(
    html, anchor, replacement,
    "comment edit submission handler"
)


# ---------------------------------------------------------
# 11. Save both files only after every check has succeeded.
# ---------------------------------------------------------

MAIN.write_text(main)
TEMPLATE.write_text(html)

print("BATCH 9C PATCH APPLIED")
print("Backup folder:", backup_dir)
print("Updated: main.py")
print("Updated: templates/comments.html")
