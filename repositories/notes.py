"""笔记表读写。所有 SQL 使用 ? 参数化占位符，本模块不 commit。

动态拼装的只有固定的 SQL 片段（WHERE / JOIN 子句），用户值一律通过 ? 传入，
不做字符串插值。
"""


def create(conn, user_id, title, content, status, now):
    cur = conn.execute(
        "INSERT INTO notes (user_id, title, content, status, deleted_at, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, NULL, ?, ?)",
        (user_id, title, content, status, now, now),
    )
    return cur.lastrowid


def get(conn, note_id, include_deleted=False):
    if include_deleted:
        return conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    return conn.execute(
        "SELECT * FROM notes WHERE id = ? AND deleted_at IS NULL", (note_id,)
    ).fetchone()


def list_by_user(conn, user_id, keyword, tag_id, page, page_size):
    """返回 (rows, total)：未删除笔记，可选关键词与标签筛选，按更新时间倒序分页。"""
    where = ["n.user_id = ?", "n.deleted_at IS NULL"]
    params = [user_id]

    join = ""
    if tag_id:
        join = "JOIN note_tags nt ON nt.note_id = n.id"
        where.append("nt.tag_id = ?")
        params.append(tag_id)

    if keyword:
        like = f"%{keyword}%"
        where.append("(n.title LIKE ? OR n.content LIKE ?)")
        params.extend([like, like])

    where_sql = " AND ".join(where)

    total = conn.execute(
        f"SELECT COUNT(DISTINCT n.id) FROM notes n {join} WHERE {where_sql}",
        params,
    ).fetchone()[0]

    rows = conn.execute(
        f"SELECT n.* FROM notes n {join} WHERE {where_sql} "
        "ORDER BY n.updated_at DESC LIMIT ? OFFSET ?",
        params + [page_size, (page - 1) * page_size],
    ).fetchall()
    return rows, total


def list_deleted(conn, user_id):
    return conn.execute(
        "SELECT * FROM notes WHERE user_id = ? AND deleted_at IS NOT NULL "
        "ORDER BY deleted_at DESC",
        (user_id,),
    ).fetchall()


def update(conn, note_id, title, content, status, now):
    conn.execute(
        "UPDATE notes SET title = ?, content = ?, status = ?, updated_at = ? WHERE id = ?",
        (title, content, status, now, note_id),
    )


def soft_delete(conn, note_id, now):
    conn.execute("UPDATE notes SET deleted_at = ? WHERE id = ?", (now, note_id))


def restore(conn, note_id):
    conn.execute("UPDATE notes SET deleted_at = NULL WHERE id = ?", (note_id,))


def hard_delete(conn, note_id):
    """先显式清理关联行，再删除笔记本身（CASCADE 已配置，显式删除便于阅读与验证）。"""
    conn.execute("DELETE FROM note_tags WHERE note_id = ?", (note_id,))
    conn.execute("DELETE FROM comments WHERE note_id = ?", (note_id,))
    conn.execute("DELETE FROM collections WHERE note_id = ?", (note_id,))
    conn.execute("DELETE FROM shares WHERE note_id = ?", (note_id,))
    conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))


def get_published(conn, note_id):
    return conn.execute(
        "SELECT * FROM notes WHERE id = ? AND status = 'published' AND deleted_at IS NULL",
        (note_id,),
    ).fetchone()


def count_published(conn, user_id):
    return conn.execute(
        "SELECT COUNT(*) FROM notes WHERE user_id = ? AND status = 'published' "
        "AND deleted_at IS NULL",
        (user_id,),
    ).fetchone()[0]
