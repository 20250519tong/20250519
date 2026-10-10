"""标签表读写。所有 SQL 使用 ? 参数化占位符，本模块不 commit。"""


def get_or_create(conn, user_id, name, now):
    row = conn.execute(
        "SELECT id FROM tags WHERE user_id = ? AND name = ?", (user_id, name)
    ).fetchone()
    if row is not None:
        return row["id"]
    cur = conn.execute(
        "INSERT INTO tags (user_id, name, created_at) VALUES (?, ?, ?)",
        (user_id, name, now),
    )
    return cur.lastrowid


def replace_note_tags(conn, note_id, user_id, names, now):
    """用给定标签集合重建某篇笔记的标签关联。"""
    conn.execute("DELETE FROM note_tags WHERE note_id = ?", (note_id,))
    for name in names:
        tag_id = get_or_create(conn, user_id, name, now)
        conn.execute(
            "INSERT OR IGNORE INTO note_tags (note_id, tag_id) VALUES (?, ?)",
            (note_id, tag_id),
        )


def list_for_note(conn, note_id):
    return conn.execute(
        "SELECT t.* FROM tags t JOIN note_tags nt ON nt.tag_id = t.id "
        "WHERE nt.note_id = ? ORDER BY t.name ASC",
        (note_id,),
    ).fetchall()


def list_by_user(conn, user_id, only_used=True):
    """only_used 为真时只返回至少关联一篇未删除笔记的标签，并带 note_count。"""
    if only_used:
        sql = (
            "SELECT t.id, t.name, COUNT(DISTINCT n.id) AS note_count "
            "FROM tags t "
            "JOIN note_tags nt ON nt.tag_id = t.id "
            "JOIN notes n ON n.id = nt.note_id AND n.deleted_at IS NULL "
            "WHERE t.user_id = ? "
            "GROUP BY t.id, t.name "
            "ORDER BY t.name ASC"
        )
    else:
        sql = (
            "SELECT t.id, t.name, "
            "COUNT(DISTINCT CASE WHEN n.deleted_at IS NULL THEN n.id END) AS note_count "
            "FROM tags t "
            "LEFT JOIN note_tags nt ON nt.tag_id = t.id "
            "LEFT JOIN notes n ON n.id = nt.note_id "
            "WHERE t.user_id = ? "
            "GROUP BY t.id, t.name "
            "ORDER BY t.name ASC"
        )
    return conn.execute(sql, (user_id,)).fetchall()


def list_for_notes(conn, note_ids):
    """一次查询返回 {note_id: [标签名, ...]}，避免 N+1。"""
    if not note_ids:
        return {}
    placeholders = ",".join("?" * len(note_ids))
    rows = conn.execute(
        "SELECT nt.note_id, t.name FROM note_tags nt "
        "JOIN tags t ON t.id = nt.tag_id "
        f"WHERE nt.note_id IN ({placeholders}) "
        "ORDER BY t.name ASC",
        list(note_ids),
    ).fetchall()
    result = {note_id: [] for note_id in note_ids}
    for row in rows:
        result[row["note_id"]].append(row["name"])
    return result
