"""评论表读写。所有 SQL 使用 ? 参数化占位符，本模块不 commit。"""


def create(conn, note_id, user_id, content, now):
    cur = conn.execute(
        "INSERT INTO comments (note_id, user_id, content, created_at) VALUES (?, ?, ?, ?)",
        (note_id, user_id, content, now),
    )
    return cur.lastrowid


def list_by_note(conn, note_id):
    return conn.execute(
        "SELECT c.*, u.username, u.avatar_path FROM comments c "
        "JOIN users u ON u.id = c.user_id "
        "WHERE c.note_id = ? ORDER BY c.created_at ASC",
        (note_id,),
    ).fetchall()


def get(conn, comment_id):
    return conn.execute("SELECT * FROM comments WHERE id = ?", (comment_id,)).fetchone()


def delete(conn, comment_id):
    cur = conn.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    return cur.rowcount > 0
