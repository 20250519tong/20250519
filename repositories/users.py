"""用户表读写。所有 SQL 使用 ? 参数化占位符，本模块不 commit。"""


def create_user(conn, email, username, password_hash, created_at):
    cur = conn.execute(
        "INSERT INTO users (email, username, password_hash, avatar_path, created_at) "
        "VALUES (?, ?, ?, NULL, ?)",
        (email, username, password_hash, created_at),
    )
    return cur.lastrowid


def get_by_id(conn, user_id):
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def get_by_email(conn, email):
    return conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()


def get_by_username(conn, username):
    return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def update_username(conn, user_id, username):
    conn.execute("UPDATE users SET username = ? WHERE id = ?", (username, user_id))


def update_password(conn, user_id, password_hash):
    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))


def update_avatar(conn, user_id, avatar_path):
    conn.execute("UPDATE users SET avatar_path = ? WHERE id = ?", (avatar_path, user_id))


def count_stats(conn, user_id):
    """返回 {"notes": 未删除笔记数, "collections": 收藏数, "tags": 拥有的标签行数}。"""
    notes = conn.execute(
        "SELECT COUNT(*) FROM notes WHERE user_id = ? AND deleted_at IS NULL", (user_id,)
    ).fetchone()[0]
    collections = conn.execute(
        "SELECT COUNT(*) FROM collections WHERE user_id = ?", (user_id,)
    ).fetchone()[0]
    tags = conn.execute(
        "SELECT COUNT(*) FROM tags WHERE user_id = ?", (user_id,)
    ).fetchone()[0]
    return {"notes": notes, "collections": collections, "tags": tags}
