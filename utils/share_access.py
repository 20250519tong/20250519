"""分享有效性判定：全站唯一的判定点。

本模块返回**错误码字符串**而非响应对象，因此不违反「`utils` 不构造响应体」的边界；
`blueprints/shares.py`、`blueprints/notes.py`、`blueprints/profile.py` 都复用此处，
从而避免跨蓝图互相导入。

`SHARE_NOT_FOUND` 与 `SHARE_PASSWORD_REQUIRED` 两个判定只在本文件（以及
`utils/responses.py` 的错误码表）中出现，蓝图不得各自重新实现。
"""

from repositories import notes as notes_repo
from repositories import shares as shares_repo
from utils.auth import is_share_unlocked


def resolve_share_target(conn, token):
    """失效判定（不含密码锁）：返回 (share, note, error_code)。

    解锁页与解锁接口需要拿到「正被密码锁住」的分享本身，因此把不含密码校验的
    判定单独抽出；`resolve_share` 复用本函数，保证失效规则只有一处。
    """
    share = shares_repo.get_by_token(conn, token)
    if share is None:
        return None, None, "SHARE_NOT_FOUND"
    note = notes_repo.get(conn, share["note_id"], include_deleted=True)
    if note is None or note["deleted_at"] is not None or note["status"] != "published":
        return None, None, "SHARE_NOT_FOUND"
    return share, note, None


def resolve_share(conn, token):
    """返回 (share, note, error_code)；error_code 为 None 或错误码字符串。"""
    share, note, error = resolve_share_target(conn, token)
    if error:
        return None, None, error
    if share["password_hash"] and not is_share_unlocked(token):
        return None, None, "SHARE_PASSWORD_REQUIRED"
    return share, note, None


def resolve_share_for_note(conn, note_id):
    """评论接口以 note_id 为参数，需要先找到对应分享再走同一套判定。"""
    share = shares_repo.get_by_note(conn, note_id)
    if share is None:
        return None, None, "SHARE_NOT_FOUND"
    return resolve_share(conn, share["token"])


def resolve_collectable_note(conn, note_id, user_id):
    """自己笔记直接可收藏；他人笔记需要有效分享且已解锁。"""
    note = notes_repo.get(conn, note_id, include_deleted=True)
    if note is None or note["deleted_at"] is not None:
        return None, "NOTE_NOT_FOUND"
    if note["user_id"] == user_id:
        return note, None
    share = shares_repo.get_by_note(conn, note_id)
    if share is None:
        return None, "NOTE_NOT_FOUND"      # 不泄露他人未分享笔记的存在性
    _share, note, error = resolve_share(conn, share["token"])
    return (None, error) if error else (note, None)
