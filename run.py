import os
import sys

# Add backend/ to Python path so 'app' and 'config' resolve cleanly
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))

from app import create_app, db
from app.models.business import Business
from app.models.product import Product

app = create_app(os.environ.get("FLASK_ENV", "development"))


def init_database_defaults():
    """Ensure database tables exist and default business record is seeded."""
    with app.app_context():
        db.create_all()
        # Seed business if not yet configured
        biz = Business.query.first()
        if not biz:
            biz = Business(
                name=app.config.get("SELLER_NAME", "A K Dharia & Co."),
                gstin=app.config.get("SELLER_GSTIN", "27AACPD1661L1ZU"),
                state=app.config.get("SELLER_STATE", "Maharashtra"),
                address=app.config.get("SELLER_ADDRESS", ""),
                phone=app.config.get("SELLER_PHONE", ""),
                email=app.config.get("SELLER_EMAIL", ""),
            )
            db.session.add(biz)
            db.session.commit()


@app.cli.command("init-db")
def init_db():
    """Initialize database and seed defaults via Flask CLI."""
    init_database_defaults()
    print("Database initialized successfully.")


if __name__ == "__main__":
    init_database_defaults()
    app.run(host="127.0.0.1", port=5000, debug=True)
