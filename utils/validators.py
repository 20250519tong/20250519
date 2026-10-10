import re

import config

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
USERNAME_RE = re.compile(r"^[\w\u4e00-\u9fa5]{2,20}$", re.UNICODE)


def validate_email(raw):
    value = (raw or "").strip().lower()
    if not value or len(value) > config.EMAIL_MAX or not EMAIL_RE.match(value):
        return None, ("INVALID_PARAMS", "请输入正确的邮箱地址")
    return value, None


def validate_username(raw):
    value = (raw or "").strip()
    if not USERNAME_RE.match(value):
        return None, ("INVALID_PARAMS", "用户名需为 2-20 个中文、字母、数字或下划线")
    return value, None


def validate_password(raw):
    value = raw or ""
    if not (config.PASSWORD_MIN <= len(value) <= config.PASSWORD_MAX):
        return None, ("INVALID_PARAMS", "密码长度需为 8-64 位")
    if not (re.search(r"[A-Za-z]", value) and re.search(r"\d", value)):
        return None, ("INVALID_PARAMS", "密码需同时包含字母和数字")
    return value, None


def validate_password_pair(password, confirm):
    if password != confirm:
        return ("PASSWORD_MISMATCH", "两次输入的密码不一致")
    return None


def validate_title(raw):
    value = (raw or "").strip()
    if len(value) > config.TITLE_MAX:
        return None, ("INVALID_PARAMS", f"标题不能超过 {config.TITLE_MAX} 个字符")
    return (value or "无标题笔记"), None


def validate_content(raw):
    value = raw or ""
    if len(value) > config.CONTENT_MAX:
        return None, ("CONTENT_TOO_LONG", f"正文最多 {config.CONTENT_MAX} 字")
    return value, None


def validate_comment(raw):
    value = (raw or "").strip()
    if not value:
        return None, ("INVALID_PARAMS", "评论内容不能为空")
    if len(value) > config.COMMENT_MAX:
        return None, ("CONTENT_TOO_LONG", f"评论最多 {config.COMMENT_MAX} 字")
    return value, None


def validate_tags(raw):
    """接受 list[str] 或逗号分隔字符串，去重、去空、限长限量。"""
    if raw is None:
        items = []
    elif isinstance(raw, str):
        items = re.split(r"[,，]", raw)
    elif isinstance(raw, list):
        items = raw
    else:
        return None, ("INVALID_PARAMS", "标签格式不正确")
    seen, cleaned = set(), []
    for item in items:
        name = str(item).strip()
        if not name:
            continue
        if len(name) > config.TAG_NAME_MAX:
            return None, ("INVALID_PARAMS", f"单个标签不能超过 {config.TAG_NAME_MAX} 个字符")
        if name not in seen:
            seen.add(name)
            cleaned.append(name)
    if len(cleaned) > config.TAG_MAX_COUNT:
        return None, ("TAG_LIMIT_EXCEEDED", f"标签最多添加 {config.TAG_MAX_COUNT} 个")
    return cleaned, None


def validate_share_password(raw):
    """空串或 None 视为不使用密码；否则按密码规则校验。"""
    value = (raw or "").strip()
    if not value:
        return None, None
    if not (config.PASSWORD_MIN <= len(value) <= config.PASSWORD_MAX):
        return None, ("INVALID_PARAMS", "分享密码长度需为 8-64 位")
    return value, None
