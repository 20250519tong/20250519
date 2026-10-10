"""页面蓝图：首页与关于页。

本模块只做模板渲染，不出现任何 SQL，也不构造响应体。
"""

from flask import Blueprint, render_template

bp = Blueprint("pages", __name__)


@bp.get("/")
def home():
    return render_template("index.html")


@bp.get("/about")
def about():
    return render_template("about.html")
