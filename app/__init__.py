import os
import tempfile

from flask import Flask

from .config import Config
from .extensions import db


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    upload_folder = app.config.get("UPLOAD_FOLDER") or os.path.join(
        app.instance_path, "uploads"
    )
    try:
        os.makedirs(upload_folder, exist_ok=True)
    except OSError:
        # Serverless (mis. Vercel) hanya mengizinkan penulisan di /tmp.
        upload_folder = os.path.join(tempfile.gettempdir(), "kip-uploads")
        os.makedirs(upload_folder, exist_ok=True)
    app.config["UPLOAD_FOLDER"] = upload_folder

    from . import security
    from .auth import bp as auth_bp
    from .auth import current_mahasiswa, current_user
    from .blueprints.admin import bp as admin_bp
    from .blueprints.dokumen import bp as dokumen_bp
    from .blueprints.main import bp as main_bp
    from .blueprints.pendaftar import bp as pendaftar_bp
    from .blueprints.verifikasi import bp as verifikasi_bp
    from .services.charts import membership_svg, output_svg

    security.init_app(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(verifikasi_bp)
    app.register_blueprint(dokumen_bp)
    app.register_blueprint(pendaftar_bp)

    app.jinja_env.globals["membership_svg"] = membership_svg
    app.jinja_env.globals["output_svg"] = output_svg

    @app.context_processor
    def inject_current_user():
        return {
            "current_user": current_user(),
            "current_mahasiswa": current_mahasiswa(),
        }

    return app
