import os
from flask import Flask, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from config import config_by_name

db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()


def create_app(config_name=None):
    """Application factory for GST Billing Application."""
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "development")

    template_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "templates")
    )
    static_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "static")
    )
    app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
    app.config.from_object(config_by_name.get(config_name, config_by_name["default"]))

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    # Register blueprints
    from app.routes.main import main_bp
    from app.routes.products import products_bp
    from app.routes.customers import customers_bp
    from app.routes.invoices import invoices_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(products_bp, url_prefix="/products")
    app.register_blueprint(customers_bp, url_prefix="/customers")
    app.register_blueprint(invoices_bp, url_prefix="/invoices")

    # Context processors for global template variables
    @app.context_processor
    def inject_seller_info():
        from app.models.business import Business
        try:
            biz = Business.query.first()
            if biz:
                return {
                    "seller_name": biz.name,
                    "seller_gstin": biz.gstin,
                    "seller_state": biz.state,
                    "seller_address": biz.address or "",
                    "seller_phone": biz.phone or "",
                    "seller_email": biz.email or "",
                    "business": biz,
                }
        except Exception:
            pass

        return {
            "seller_name": app.config.get("SELLER_NAME", "A K Dharia & Co."),
            "seller_gstin": app.config.get("SELLER_GSTIN", "27AACPD1661L1ZU"),
            "seller_state": app.config.get("SELLER_STATE", "Maharashtra"),
            "seller_address": app.config.get("SELLER_ADDRESS", ""),
            "seller_phone": app.config.get("SELLER_PHONE", ""),
            "seller_email": app.config.get("SELLER_EMAIL", ""),
            "business": None,
        }

    @app.route("/favicon.ico")
    def favicon():
        return send_from_directory(
            app.static_folder, "favicon.ico", mimetype="image/vnd.microsoft.icon"
        )

    return app
