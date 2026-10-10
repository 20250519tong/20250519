import click
from flask import Flask, render_template, request
from werkzeug.exceptions import HTTPException

import config
from blueprints import auth as auth_bp
from blueprints import markdown_api as markdown_api_bp
from blueprints import notes as notes_bp
from blueprints import pages as pages_bp
from blueprints import profile as profile_bp
from blueprints import shares as shares_bp
from db import close_db, init_db
from utils.auth import current_user
from utils.responses import fail, fail_json


def create_app():
    app = Flask(__name__)
    app.config.from_object(config)

    # 请求结束释放连接
    app.teardown_appcontext(close_db)

    # 启动时自动建表并创建头像上传目录（幂等）
    with app.app_context():
        init_db()

    # 模板里可直接使用 current_user
    @app.context_processor
    def inject_current_user():
        return {"current_user": current_user()}

    app.register_blueprint(pages_bp.bp)
    app.register_blueprint(auth_bp.bp)
    app.register_blueprint(profile_bp.bp)
    app.register_blueprint(notes_bp.bp)
    app.register_blueprint(shares_bp.bp)
    app.register_blueprint(markdown_api_bp.bp)

    @app.before_request
    def guard_api_content_type():
        if not request.path.startswith("/api/") or request.method not in ("POST", "PUT", "DELETE"):
            return None
        if request.path == "/api/profile/avatar":
            # 仅「上传头像」(POST, multipart) 要求 X-Requested-With；
            # 「移除头像」(DELETE) 无请求体，放行（由 SameSite=Lax 兜底 CSRF）。
            if request.method == "POST" and request.headers.get("X-Requested-With") != "XMLHttpRequest":
                return fail("INVALID_PARAMS", "请求格式不正确")
        elif request.content_type != "application/json":
            return fail("INVALID_PARAMS", "请求格式不正确")
        return None

    @app.errorhandler(404)
    def handle_404(error):
        if request.path.startswith("/api/"):
            return fail_json("NOTE_NOT_FOUND", "接口不存在")
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def handle_413(error):
        # 请求体超过 MAX_CONTENT_LENGTH（3MB）时兜底为统一的 FILE_TOO_LARGE
        if request.path.startswith("/api/"):
            return fail_json("FILE_TOO_LARGE")
        return error

    @app.errorhandler(Exception)
    def handle_500(error):
        if isinstance(error, HTTPException):
            return error
        app.logger.exception("未捕获异常: %s", error)
        if request.path.startswith("/api/"):
            return fail_json("SERVER_ERROR")
        return render_template("errors/500.html"), 500

    return app


app = create_app()


@app.cli.command("init-db")
def init_db_command():
    """建表并创建头像上传目录。"""
    init_db()
    click.echo("数据库初始化完成")


if __name__ == "__main__":
    app.run(debug=True)
