"""分享表读写。所有 SQL 使用 ? 参数化占位符，本模块不 commit。"""


def upsert(conn, note_id, token, password_hash, created_at):
    """一篇笔记至多一条分享：存在则更新 token / 密码 / 时间，否则插入。"""
    conn.execute(
        "INSERT INTO shares (note_id, token, password_hash, created_at) "
        "VALUES (?, ?, ?, ?) "
        "ON CONFLICT(note_id) DO UPDATE SET "
        "token = excluded.token, "
        "password_hash = excluded.password_hash, "
        "created_at = excluded.created_at",
        (note_id, token, password_hash, created_at),
    )


def get_by_note(conn, note_id):
    return conn.execute("SELECT * FROM shares WHERE note_id = ?", (note_id,)).fetchone()


def get_by_token(conn, token):
    return conn.execute("SELECT * FROM shares WHERE token = ?", (token,)).fetchone()


def delete_by_note(conn, note_id):
    cur = conn.execute("DELETE FROM shares WHERE note_id = ?", (note_id,))
    return cur.rowcount > 0
