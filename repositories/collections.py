"""收藏表读写。所有 SQL 使用 ? 参数化占位符，本模块不 commit。"""


def add(conn, user_id, note_id, now):
    """已存在则不重复插入，返回是否真正新增。"""
    cur = conn.execute(
        "INSERT OR IGNORE INTO collections (user_id, note_id, created_at) VALUES (?, ?, ?)",
        (user_id, note_id, now),
    )
    return cur.rowcount > 0


def remove(conn, user_id, note_id):
    cur = conn.execute(
        "DELETE FROM collections WHERE user_id = ? AND note_id = ?", (user_id, note_id)
    )
    return cur.rowcount > 0


def exists(conn, user_id, note_id):
    row = conn.execute(
        "SELECT 1 FROM collections WHERE user_id = ? AND note_id = ?", (user_id, note_id)
    ).fetchone()
    return row is not None


def list_by_user(conn, user_id, page, page_size):
    """返回 (rows, total)：当前用户的收藏，排除已软删除的笔记，按收藏时间倒序。"""
    total = conn.execute(
        "SELECT COUNT(*) FROM collections c "
        "JOIN notes n ON n.id = c.note_id "
        "WHERE c.user_id = ? AND n.deleted_at IS NULL",
        (user_id,),
    ).fetchone()[0]

    rows = conn.execute(
        "SELECT n.id AS note_id, n.title, n.content, n.status, n.created_at, "
        "n.updated_at, u.username AS author_name, u.id AS author_id, "
        "c.created_at AS collected_at "
        "FROM collections c "
        "JOIN notes n ON n.id = c.note_id "
        "JOIN users u ON u.id = n.user_id "
        "WHERE c.user_id = ? AND n.deleted_at IS NULL "
        "ORDER BY c.created_at DESC LIMIT ? OFFSET ?",
        (user_id, page_size, (page - 1) * page_size),
    ).fetchall()
    return rows, total


def status_map(conn, user_id, note_ids):
    """返回当前用户已收藏的 note_id 集合，用于批量渲染收藏态。"""
    if not note_ids:
        return set()
    placeholders = ",".join("?" * len(note_ids))
    rows = conn.execute(
        f"SELECT note_id FROM collections WHERE user_id = ? "
        f"AND note_id IN ({placeholders})",
        [user_id, *note_ids],
    ).fetchall()
    return {row["note_id"] for row in rows}
