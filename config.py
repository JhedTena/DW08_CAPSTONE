import os
from dotenv import load_dotenv
from sqlalchemy.engine.url import make_url

load_dotenv()


def _resolve_database_url():
    """
    Resolve a SQLAlchemy-compatible DB URL from Railway/local env vars.
    Handles common deployment mistakes (quoted values, mysql:// driver).
    """
    # Prefer explicit SQLAlchemy URL first, then Railway-provided aliases.
    raw = (
        os.environ.get('DATABASE_URL')
        or os.environ.get('MYSQL_PRIVATE_URL')
        or os.environ.get('MYSQL_URL')
        or os.environ.get('MYSQL_PUBLIC_URL')
        or ''
    ).strip()

    # Remove accidental wrapping quotes from env values.
    if raw.startswith(("'", '"')) and raw.endswith(("'", '"')) and len(raw) >= 2:
        raw = raw[1:-1].strip()

    # Ignore unresolved template literals accidentally pasted as plain text.
    if raw.startswith('${{') or raw.startswith('${'):
        raw = ''

    if raw:
        # SQLAlchemy + PyMySQL driver for MySQL.
        if raw.startswith('mysql://'):
            raw = 'mysql+pymysql://' + raw[len('mysql://'):]
        elif raw.startswith('mysql+pymysql://'):
            pass
        elif raw.startswith('mysql:'):
            # Normalize odd mysql: URI forms.
            raw = raw.replace('mysql:', 'mysql+pymysql:', 1)

        # If someone pasted host:port/db only, build proper URL from parts.
        if '://' not in raw and '/' in raw:
            # Expected pattern host:port/database
            maybe_user = os.environ.get('MYSQLUSER') or 'root'
            maybe_pass = os.environ.get('MYSQLPASSWORD') or ''
            raw = f"mysql+pymysql://{maybe_user}:{maybe_pass}@{raw}"

        # Validate URL; if invalid, try split env vars.
        try:
            make_url(raw)
            return raw
        except Exception:
            pass

    # Build URL from split Railway vars when available.
    host = os.environ.get('MYSQLHOST')
    port = os.environ.get('MYSQLPORT')
    user = os.environ.get('MYSQLUSER')
    password = os.environ.get('MYSQLPASSWORD')
    database = os.environ.get('MYSQLDATABASE')
    if host and port and user and database:
        built = f"mysql+pymysql://{user}:{password or ''}@{host}:{port}/{database}"
        try:
            make_url(built)
            return built
        except Exception:
            pass

    # Final local fallback for development.
    return 'mysql+pymysql://root:@localhost/dw08_capstone_db'


class Config:
    # SECRET_KEY must be set via environment in production; dev fallback only
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-secret-key-here-change-in-production'
    
    # Database configuration for MySQL (XAMPP)
    SQLALCHEMY_DATABASE_URI = _resolve_database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Mail configuration for password reset (no hardcoded credentials)
    MAIL_SERVER = os.environ.get('MAIL_SERVER') or 'smtp.gmail.com'
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER') or os.environ.get('MAIL_USERNAME') or None
    
    # Base URL for password reset links
    BASE_URL = os.environ.get('BASE_URL') or 'http://localhost:5000'
    
    # Security settings (session cookies)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # OpenRouter DeepSeek API Configuration (Primary)
    OPENROUTER_API_KEY = os.environ.get('OPENROUTER_API_KEY')
    OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY') or os.environ.get('OPENROUTER_API_KEY')
    OPENROUTER_MODEL = os.environ.get('OPENROUTER_MODEL', 'deepseek/deepseek-chat')
    
    # Legacy AI Service Configuration (for backward compatibility)
    DEEPSEEK_API_KEY = os.environ.get('DEEPSEEK_API_KEY') or os.environ.get('OPENAI_API_KEY')
    DEEPSEEK_MODEL = os.environ.get('DEEPSEEK_MODEL', 'deepseek/deepseek-chat')
    OPENAI_MODEL = os.environ.get('OPENAI_MODEL') or 'deepseek/deepseek-chat'
    
    # GPT Service Configuration
    HUGGINGFACE_API_KEY = os.environ.get('HUGGINGFACE_API_KEY')
    GPT_SERVICE_ENABLED = os.environ.get('GPT_SERVICE_ENABLED', 'true').lower() in ['true', 'on', '1']
    GPT_FALLBACK_ENABLED = os.environ.get('GPT_FALLBACK_ENABLED', 'true').lower() in ['true', 'on', '1']


class ProductionConfig(Config):
    """Production configuration with security best practices"""
    DEBUG = False
    TESTING = False
    
    # Production: require environment variables; no fallbacks to default secrets
    SECRET_KEY = os.environ.get('SECRET_KEY')
    SQLALCHEMY_DATABASE_URI = _resolve_database_url()
    BASE_URL = os.environ.get('BASE_URL')
    
    # Validate required env when this config is used (see create_app)
    @staticmethod
    def validate_production_config():
        """Call when using ProductionConfig. Raises if required env vars are missing or insecure."""
        if not os.environ.get('SECRET_KEY') or os.environ.get('SECRET_KEY') == 'your-secret-key-here-change-in-production':
            raise ValueError(
                "SECRET_KEY must be set in production to a long random string. "
                "Do not use the default value."
            )
        if not (
            os.environ.get('DATABASE_URL')
            or os.environ.get('MYSQL_PRIVATE_URL')
            or os.environ.get('MYSQL_URL')
            or os.environ.get('MYSQL_PUBLIC_URL')
        ):
            raise ValueError(
                "A database URL must be set in production (DATABASE_URL or MYSQL_*_URL)."
            )
        if not os.environ.get('BASE_URL') or os.environ.get('BASE_URL', '').startswith('http://localhost'):
            raise ValueError("BASE_URL must be set in production to your public HTTPS URL.")
        if os.environ.get('GPT_SERVICE_ENABLED', 'true').lower() in ['true', 'on', '1']:
            if not os.environ.get('OPENROUTER_API_KEY') and not os.environ.get('OPENAI_API_KEY'):
                import warnings
                warnings.warn("OPENROUTER_API_KEY or OPENAI_API_KEY not set. GPT service may not work in production.")
    
    # Mail: no hardcoded defaults in production
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER') or os.environ.get('MAIL_USERNAME')
    
    # Production database settings
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 300,
        'pool_size': 10,
        'max_overflow': 20
    }
    
    # Security settings
    SESSION_COOKIE_SECURE = True  # Only send cookies over HTTPS
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # Logging
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
    
    # Note: Validation of required environment variables is deferred
    # When actually deploying to production, ensure these are set:
    # - SECRET_KEY
    # - DATABASE_URL  
    # - BASE_URL
    # - OPENROUTER_API_KEY (only if GPT_SERVICE_ENABLED is true)


class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    TESTING = False