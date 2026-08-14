"""
Lionix Portal Application Factory Module.
Initializes Flask, configures CORS, sets up the database, registers blueprints,
and serves the frontend static assets.
"""
import logging
import os
import secrets
from flask import Flask, send_from_directory, jsonify, request
from flask_cors import CORS
from .config import Config, safe_error
from .database import init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_app():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    frontend_dir = os.path.abspath(os.path.join(base_dir, "../../frontend"))

    app = Flask(__name__, static_url_path="", static_folder=frontend_dir)
    app.config.from_object(Config)
    app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024

    CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=True)

    init_db(app)

    from .auth import seed_default_permissions
    try:
        seed_default_permissions()
    except Exception as e:
        logger.warning(f"Could not seed permissions (non-critical): {e}")

    @app.before_request
    def set_csp_nonce():
        if not hasattr(request, "csp_nonce"):
            request.csp_nonce = secrets.token_urlsafe(16)

    @app.route("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.route("/favicon.ico")
    def favicon():
        return send_from_directory(app.static_folder, "images/logo.png")

    from .routes.auth_routes import auth_bp
    from .routes.crm_routes import crm_bp
    from .routes.recruitment import recruitment_bp
    from .routes.chat import chat_bp
    from .routes.leaves import leaves_bp
    from .routes.tickets import tickets_bp
    from .routes.payroll import payroll_bp
    from .routes.assessment import assessment_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(crm_bp)
    app.register_blueprint(recruitment_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(leaves_bp)
    app.register_blueprint(tickets_bp)
    app.register_blueprint(payroll_bp)
    app.register_blueprint(assessment_bp)

    @app.errorhandler(500)
    def handle_500(error):
        logger.error(f"Internal server error: {error}")
        return jsonify(safe_error()), 500

    @app.errorhandler(404)
    def handle_404(error):
        return jsonify({"error": "Resource not found"}), 404

    @app.errorhandler(405)
    def handle_405(error):
        return jsonify({"error": "Method not allowed"}), 405

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        nonce = getattr(request, "csp_nonce", secrets.token_urlsafe(16))
        csp = (
            f"default-src 'self'; "
            f"script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://unpkg.com https://cdnjs.cloudflare.com; "
            f"style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            f"img-src 'self' data:; "
            f"media-src 'self' blob: data:; "
            f"font-src 'self' https://fonts.gstatic.com; "
            f"connect-src 'self' https://unpkg.com; "
            f"frame-src 'self' https://www.google.com https://maps.google.com; "
            f"object-src 'none'"
        )
        response.headers["Content-Security-Policy"] = csp
        response.headers["X-Nonce"] = nonce
        if app.config.get("FLASK_ENV") == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        if response.status_code == 200:
            content_type = response.headers.get("Content-Type", "").lower()
            if any(ext in content_type for ext in ("image", "font", "text/css", "javascript")):
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response

    return app
