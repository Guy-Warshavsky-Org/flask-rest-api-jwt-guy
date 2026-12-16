from datetime import timedelta
import os

from dotenv import load_dotenv
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate

from config import config

load_dotenv()

db = SQLAlchemy()
jwt = JWTManager()
migrate = Migrate()

# In-memory token blacklist (for revocation)
jwt_token_blacklist = set()


def create_app(config_name: str | None = None):
    app = Flask(__name__)

    # Resolve configuration: explicit argument wins, then APP_ENV/FLASK_ENV, then default.
    if config_name is None:
        env_name = os.getenv("APP_ENV") or os.getenv("FLASK_ENV") or "default"
        config_name = env_name if env_name in config else "default"

    app.config.from_object(config[config_name])
    app.config['JWT_SECRET_KEY'] = app.config['SECRET_KEY']
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(minutes=15)
    app.config['JWT_REFRESH_TOKEN_EXPIRES'] = timedelta(days=30)

    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)

    # JWT callbacks for blacklist
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        jti = jwt_payload['jti']
        return jti in jwt_token_blacklist

    # Register blueprints
    from .resources.users import users_bp
    from .resources.stores import stores_bp
    from .resources.tags import tags_bp
    from .resources.items import items_bp
    from .resources.health import health_bp
    app.register_blueprint(users_bp)
    app.register_blueprint(stores_bp)
    app.register_blueprint(tags_bp)
    app.register_blueprint(items_bp)
    app.register_blueprint(health_bp)

    return app
