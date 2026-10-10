from flask import jsonify

SUCCESS_CODE = "OK"

ERROR_MESSAGES = {
    "OK": "操作成功",
    "INVALID_PARAMS": "请求参数不正确",
    "PASSWORD_MISMATCH": "两次输入的密码不一致",
    "CONTENT_TOO_LONG": "内容超出长度限制",
    "TAG_LIMIT_EXCEEDED": "标签最多添加 5 个",
    "FILE_TYPE_UNSUPPORTED": "仅支持 JPG、PNG、WebP 格式的头像",
    "INVALID_CREDENTIALS": "邮箱或密码错误",
    "UNAUTHORIZED": "请先登录",
    "FORBIDDEN": "无权操作该笔记",
    "SHARE_PASSWORD_REQUIRED": "该分享需要密码",
    "SHARE_PASSWORD_INVALID": "分享密码错误",
    "NOTE_NOT_PUBLISHED": "草稿不能分享或评论",
    "NOTE_NOT_FOUND": "笔记不存在或已被删除",
    "COMMENT_NOT_FOUND": "评论不存在",
    "SHARE_NOT_FOUND": "分享链接不存在或已关闭",
    "EMAIL_EXISTS": "该邮箱已被注册",
    "USERNAME_EXISTS": "该用户名已被使用",
    "FILE_TOO_LARGE": "头像文件不能超过 2MB",
    "SERVER_ERROR": "服务器开小差了，请稍后重试",
}

STATUS_BY_CODE = {
    "INVALID_PARAMS": 400,
    "PASSWORD_MISMATCH": 400,
    "CONTENT_TOO_LONG": 400,
    "TAG_LIMIT_EXCEEDED": 400,
    "FILE_TYPE_UNSUPPORTED": 400,
    "INVALID_CREDENTIALS": 401,
    "UNAUTHORIZED": 401,
    "FORBIDDEN": 403,
    "SHARE_PASSWORD_REQUIRED": 403,
    "SHARE_PASSWORD_INVALID": 403,
    "NOTE_NOT_PUBLISHED": 403,
    "NOTE_NOT_FOUND": 404,
    "COMMENT_NOT_FOUND": 404,
    "SHARE_NOT_FOUND": 404,
    "EMAIL_EXISTS": 409,
    "USERNAME_EXISTS": 409,
    "FILE_TOO_LARGE": 413,
    "SERVER_ERROR": 500,
}


def message_for(code, override=None):
    return override or ERROR_MESSAGES.get(code, ERROR_MESSAGES["SERVER_ERROR"])


def ok(data=None, message="操作成功"):
    return jsonify({"code": SUCCESS_CODE, "message": message, "data": data})


def fail(code, message=None, status=None):
    body = {"code": code, "message": message_for(code, message), "data": None}
    return jsonify(body), status or STATUS_BY_CODE.get(code, 400)


def fail_json(code, message=None, status=None):
    """给 404 / 500 错误处理器用：返回响应对象而非 (响应, 状态) 元组。"""
    response, status_code = fail(code, message, status)
    response.status_code = status_code
    return response
