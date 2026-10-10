"""头像上传工具：扩展名 + magic bytes 双重校验、服务端重命名、旧文件清理。

不使用用户提供的文件名，文件名完全由服务端生成，杜绝路径穿越。
"""

import os
import uuid

from flask import current_app

import config

MAGIC = {
    "jpg":  [b"\xff\xd8\xff"],
    "jpeg": [b"\xff\xd8\xff"],
    "png":  [b"\x89PNG\r\n\x1a\n"],
    "webp": [b"RIFF"],
}


def validate_avatar(file_storage):
    """返回 (扩展名, error)；error 为 None 或 (code, message)。"""
    if file_storage is None or not file_storage.filename:
        return None, ("INVALID_PARAMS", "请选择要上传的头像文件")

    ext = file_storage.filename.rsplit(".", 1)[-1].lower() if "." in file_storage.filename else ""
    if ext not in config.ALLOWED_AVATAR_EXT:
        return None, ("FILE_TYPE_UNSUPPORTED", None)

    head = file_storage.stream.read(16)
    file_storage.stream.seek(0)

    if ext == "webp":
        if not (head.startswith(b"RIFF") and head[8:12] == b"WEBP"):
            return None, ("FILE_TYPE_UNSUPPORTED", None)
    elif not any(head.startswith(sig) for sig in MAGIC[ext]):
        return None, ("FILE_TYPE_UNSUPPORTED", None)

    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size > config.AVATAR_MAX_BYTES:
        return None, ("FILE_TOO_LARGE", None)

    return ("jpg" if ext == "jpeg" else ext), None


def save_avatar(file_storage, user_id, ext):
    """文件名完全由服务端生成，杜绝路径穿越。"""
    filename = f"{user_id}_{uuid.uuid4().hex}.{ext}"
    folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    file_storage.save(os.path.join(folder, filename))
    return filename


def delete_avatar(filename):
    if not filename:
        return
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], os.path.basename(filename))
    if os.path.isfile(path):
        os.remove(path)
