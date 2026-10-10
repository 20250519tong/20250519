import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# 会话密钥：优先环境变量；开发模式回退到随机值并打印告警
SECRET_KEY = os.environ.get("NOTES_SECRET_KEY") or secrets.token_hex(32)
if not os.environ.get("NOTES_SECRET_KEY"):
    print("[警告] 未设置 NOTES_SECRET_KEY，已使用随机密钥；重启后会话将失效。")

DATABASE = str(BASE_DIR / "notes.db")
SCHEMA_FILE = str(BASE_DIR / "schema.sql")
UPLOAD_FOLDER = str(BASE_DIR / "static" / "uploads" / "avatars")
UPLOAD_URL_PREFIX = "uploads/avatars/"

MAX_CONTENT_LENGTH = 3 * 1024 * 1024      # 兜住超大请求体
AVATAR_MAX_BYTES = 2 * 1024 * 1024        # 头像上限 2MB
ALLOWED_AVATAR_EXT = {"jpg", "jpeg", "png", "webp"}

PAGE_SIZE = 10

TITLE_MAX = 100
CONTENT_MAX = 50000
COMMENT_MAX = 500
TAG_MAX_COUNT = 5
TAG_NAME_MAX = 20
USERNAME_MIN, USERNAME_MAX = 2, 20
EMAIL_MAX = 254
PASSWORD_MIN, PASSWORD_MAX = 8, 64

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = os.environ.get("NOTES_HTTPS") == "1"
