import pymysql
pymysql.install_as_MySQLdb()

from datetime import datetime
from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
import sqlalchemy.exc
from flask_login import LoginManager, login_required, current_user
from flask_migrate import Migrate
from flask_mail import Mail
from config import Config

# Initialize extensions
db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()
mail = Mail()


def ensure_user_account_status_column(app):
    """
    Add user.account_status if the DB predates that column (avoids OperationalError 1054).
    Safe to run on every startup: no-op when the column already exists.
    """
    from sqlalchemy import inspect, text

    try:
        insp = inspect(db.engine)
        if 'user' not in insp.get_table_names():
            return
        col_names = {c['name'] for c in insp.get_columns('user')}
        if 'account_status' in col_names:
            return

        dialect = db.engine.dialect.name
        with db.engine.begin() as conn:
            if dialect == 'mysql':
                conn.execute(
                    text(
                        'ALTER TABLE `user` ADD COLUMN `account_status` VARCHAR(20) NOT NULL DEFAULT \'active\''
                    )
                )
                conn.execute(
                    text(
                        'UPDATE `user` SET `account_status` = IF(`is_active` = 1, \'active\', \'inactive\')'
                    )
                )
            elif dialect == 'sqlite':
                conn.execute(
                    text(
                        "ALTER TABLE user ADD COLUMN account_status VARCHAR(20) NOT NULL DEFAULT 'active'"
                    )
                )
                conn.execute(
                    text(
                        "UPDATE user SET account_status = CASE WHEN is_active = 1 THEN 'active' ELSE 'inactive' END"
                    )
                )
            else:
                conn.execute(
                    text(
                        'ALTER TABLE "user" ADD COLUMN account_status VARCHAR(20) NOT NULL DEFAULT \'active\''
                    )
                )
                conn.execute(
                    text(
                        'UPDATE "user" SET account_status = CASE WHEN is_active IS TRUE THEN \'active\' ELSE \'inactive\' END'
                    )
                )
        app.logger.info('Database schema: added user.account_status and backfilled from is_active.')
    except Exception as e:
        app.logger.warning('Could not ensure user.account_status column: %s', e)


def ensure_citizen_management_columns(app):
    """
    Add citizen.account_status and citizen.verification_status if missing (MySQL 1054 / legacy DB).
    """
    from sqlalchemy import inspect, text

    try:
        insp = inspect(db.engine)
        if 'citizen' not in insp.get_table_names():
            return
        cols = {c['name'] for c in insp.get_columns('citizen')}
        dialect = db.engine.dialect.name
        added = False
        with db.engine.begin() as conn:
            if 'account_status' not in cols:
                added = True
                if dialect == 'mysql':
                    conn.execute(
                        text(
                            'ALTER TABLE `citizen` ADD COLUMN `account_status` VARCHAR(20) NOT NULL DEFAULT \'active\''
                        )
                    )
                elif dialect == 'sqlite':
                    conn.execute(
                        text(
                            "ALTER TABLE citizen ADD COLUMN account_status VARCHAR(20) NOT NULL DEFAULT 'active'"
                        )
                    )
                else:
                    conn.execute(
                        text(
                            'ALTER TABLE "citizen" ADD COLUMN account_status VARCHAR(20) NOT NULL DEFAULT \'active\''
                        )
                    )
            if 'verification_status' not in cols:
                added = True
                if dialect == 'mysql':
                    conn.execute(
                        text(
                            'ALTER TABLE `citizen` ADD COLUMN `verification_status` VARCHAR(20) NOT NULL DEFAULT \'pending\''
                        )
                    )
                elif dialect == 'sqlite':
                    conn.execute(
                        text(
                            "ALTER TABLE citizen ADD COLUMN verification_status VARCHAR(20) NOT NULL DEFAULT 'pending'"
                        )
                    )
                else:
                    conn.execute(
                        text(
                            'ALTER TABLE "citizen" ADD COLUMN verification_status VARCHAR(20) NOT NULL DEFAULT \'pending\''
                        )
                    )
            if added:
                if dialect == 'mysql':
                    conn.execute(
                        text(
                            'UPDATE `citizen` SET `account_status` = IF(`is_active` = 1, \'active\', \'inactive\')'
                        )
                    )
                    conn.execute(
                        text(
                            'UPDATE `citizen` SET `verification_status` = IF(`is_verified` = 1, \'verified\', \'pending\')'
                        )
                    )
                elif dialect == 'sqlite':
                    conn.execute(
                        text(
                            "UPDATE citizen SET account_status = CASE WHEN is_active = 1 THEN 'active' ELSE 'inactive' END"
                        )
                    )
                    conn.execute(
                        text(
                            "UPDATE citizen SET verification_status = CASE WHEN is_verified = 1 THEN 'verified' ELSE 'pending' END"
                        )
                    )
                else:
                    conn.execute(
                        text(
                            'UPDATE "citizen" SET account_status = CASE WHEN is_active IS TRUE THEN \'active\' ELSE \'inactive\' END'
                        )
                    )
                    conn.execute(
                        text(
                            'UPDATE "citizen" SET verification_status = CASE WHEN is_verified IS TRUE THEN \'verified\' ELSE \'pending\' END'
                        )
                    )
                app.logger.info('Database schema: added citizen account/verification columns and backfilled.')
    except Exception as e:
        app.logger.warning('Could not ensure citizen management columns: %s', e)


def ensure_mayors_clearance_purpose_column(app):
    """
    Add mayors_clearance.purpose if missing (MySQL 1054 / legacy DB predates the column).
    Safe on every startup: no-op when the column already exists.
    """
    from sqlalchemy import inspect, text

    try:
        insp = inspect(db.engine)
        if 'mayors_clearance' not in insp.get_table_names():
            return
        cols = {c['name'] for c in insp.get_columns('mayors_clearance')}
        if 'purpose' in cols:
            return
        dialect = db.engine.dialect.name
        with db.engine.begin() as conn:
            if dialect == 'mysql':
                conn.execute(
                    text('ALTER TABLE `mayors_clearance` ADD COLUMN `purpose` VARCHAR(200) NULL')
                )
            elif dialect == 'sqlite':
                conn.execute(text('ALTER TABLE mayors_clearance ADD COLUMN purpose VARCHAR(200)'))
            else:
                conn.execute(
                    text('ALTER TABLE "mayors_clearance" ADD COLUMN purpose VARCHAR(200) NULL')
                )
        app.logger.info('Database schema: added mayors_clearance.purpose')
    except Exception as e:
        app.logger.warning('Could not ensure mayors_clearance.purpose column: %s', e)


def ensure_marriage_certificate_copy_column(app):
    """
    Add marriage_application.marriage_certificate_copy_filename if missing.
    Safe on every startup: no-op when the column already exists.
    """
    from sqlalchemy import inspect, text

    try:
        insp = inspect(db.engine)
        if 'marriage_application' not in insp.get_table_names():
            return
        cols = {c['name'] for c in insp.get_columns('marriage_application')}
        if 'marriage_certificate_copy_filename' in cols:
            return
        dialect = db.engine.dialect.name
        with db.engine.begin() as conn:
            if dialect == 'mysql':
                conn.execute(
                    text('ALTER TABLE `marriage_application` ADD COLUMN `marriage_certificate_copy_filename` VARCHAR(200) NULL')
                )
            elif dialect == 'sqlite':
                conn.execute(text('ALTER TABLE marriage_application ADD COLUMN marriage_certificate_copy_filename VARCHAR(200)'))
            else:
                conn.execute(
                    text('ALTER TABLE "marriage_application" ADD COLUMN marriage_certificate_copy_filename VARCHAR(200) NULL')
                )
        app.logger.info('Database schema: added marriage_application.marriage_certificate_copy_filename')
    except Exception as e:
        app.logger.warning('Could not ensure marriage_application.marriage_certificate_copy_filename column: %s', e)


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    # Enforce production security: require SECRET_KEY, DATABASE_URL, BASE_URL when using ProductionConfig
    if config_class.__name__ == 'ProductionConfig':
        config_class.validate_production_config()
    
    # Register custom Jinja2 filters
    @app.template_filter('strftime')
    def strftime_filter(value, format='%Y-%m-%d %H:%M:%S'):
        """Format datetime using strftime"""
        if isinstance(value, str):
            # If it's the string "now", return current date
            if value.lower() == 'now':
                return datetime.now().strftime(format)
            # Try to parse the string as datetime
            try:
                value = datetime.fromisoformat(value)
            except (ValueError, AttributeError):
                return value
        if isinstance(value, datetime):
            return value.strftime(format)
        return value
    
    # Make current date/time available to templates
    @app.context_processor
    def inject_now():
        return {'now': datetime.now()}
    
    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    mail.init_app(app)
    
    # Configure login manager
    login_manager.login_view = 'auth.login'  # Unified login system
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'
    
    # Import models for user loader
    from app.models import User, Citizen
    
    # Define user loader with error handling
    @login_manager.user_loader
    def load_user(user_id):
        try:
            # Try to load as User first
            user = db.session.get(User, int(user_id))
            if user:
                return user
            
            # If not found as User, try Citizen
            citizen = db.session.get(Citizen, int(user_id))
            if citizen:
                return citizen
        except (pymysql.err.OperationalError, pymysql.err.InterfaceError) as e:
            # Database connection error - log but don't crash
            error_code = e.args[0] if e.args else 0
            if error_code == 2003:  # Can't connect to MySQL server
                app.logger.debug(f"MySQL not running - user {user_id} will be logged out")
            else:
                app.logger.error(f"Database connection error in load_user: {e}")
            # Return None to allow user to continue (they'll be logged out)
        except (sqlalchemy.exc.OperationalError, sqlalchemy.exc.InterfaceError) as e:
            # SQLAlchemy-wrapped database connection error
            if hasattr(e, 'orig') and isinstance(e.orig, (pymysql.err.OperationalError, pymysql.err.InterfaceError)):
                error_code = e.orig.args[0] if e.orig.args else 0
                if error_code == 2003:  # Can't connect to MySQL server
                    app.logger.debug(f"MySQL not running - user {user_id} will be logged out")
                else:
                    app.logger.error(f"Database connection error in load_user: {e}")
            else:
                app.logger.error(f"Database error in load_user: {e}")
            # Return None to allow user to continue (they'll be logged out)
        except Exception as e:
            # Other errors - log but don't crash
            app.logger.error(f"Error loading user {user_id}: {e}")
        
        return None
    
    # Import and register blueprints
    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')
    
    from app.users import bp as users_bp
    app.register_blueprint(users_bp, url_prefix='/users')
    
    from app.admin import bp as admin_bp
    app.register_blueprint(admin_bp, url_prefix='/admin')
    
    # Register dashboard blueprints
    from app.admin.dashboards.system_admin import system_admin_bp
    app.register_blueprint(system_admin_bp)
    
    from app.admin.dashboards.municipal_admin import municipal_admin_bp
    app.register_blueprint(municipal_admin_bp)
    
    from app.admin.dashboards.secretary import secretary_bp
    app.register_blueprint(secretary_bp)
    
    from app.admin.dashboards.mho_staff import mho_staff_bp
    app.register_blueprint(mho_staff_bp)
    
    from app.admin.dashboards.office_staff import office_staff_bp
    app.register_blueprint(office_staff_bp)
    
    from app.public import bp as public_bp
    app.register_blueprint(public_bp)
    
    from app.chatbot import bp as chatbot_bp
    app.register_blueprint(chatbot_bp, url_prefix='/chatbot')
    
    from app.citizen import bp as citizen_bp
    app.register_blueprint(citizen_bp, url_prefix='/citizen')

    # Notification API routes used by base layouts (must be registered in factory)
    from app.utils.notifications import NotificationManager

    @app.route('/api/notifications/count')
    @login_required
    def get_notread_count():
        """Get unread notification count for AJAX requests."""
        if current_user.__class__.__name__ == 'Citizen':
            count = NotificationManager.get_unread_count(citizen_id=current_user.id)
        else:
            count = NotificationManager.get_unread_count(user_id=current_user.id)
        return jsonify({'count': count})

    @app.route('/api/notifications/mark-read/<int:notification_id>', methods=['POST'])
    @login_required
    def api_mark_notification_read(notification_id):
        """Mark notification as read via AJAX for the logged in owner only."""
        try:
            from app.models import Notification
            notification = Notification.query.get(notification_id)
            if not notification:
                return jsonify({'success': False, 'message': 'Notification not found'}), 404

            is_citizen = current_user.__class__.__name__ == 'Citizen'
            if is_citizen:
                if notification.citizen_id != current_user.id:
                    return jsonify({'success': False, 'message': 'Forbidden'}), 403
            else:
                if notification.user_id != current_user.id:
                    return jsonify({'success': False, 'message': 'Forbidden'}), 403

            success = NotificationManager.mark_notification_read(notification_id)
            if success:
                return jsonify({'success': True, 'message': 'Notification marked as read'})
            return jsonify({'success': False, 'message': 'Notification not found'}), 404
        except Exception as e:
            app.logger.exception(e)
            return jsonify({'success': False, 'message': 'An error occurred'}), 500

    @app.route('/api/notifications/recent')
    @login_required
    def get_recent_notifications():
        """Get recent unread notifications for AJAX requests."""
        if current_user.__class__.__name__ == 'Citizen':
            notifications = NotificationManager.get_user_notifications(
                citizen_id=current_user.id,
                limit=5,
                unread_only=True
            )
        else:
            notifications = NotificationManager.get_user_notifications(
                user_id=current_user.id,
                limit=5,
                unread_only=True
            )

        notification_data = []
        for notification in notifications:
            notification_data.append({
                'id': notification.id,
                'title': notification.title,
                'message': notification.message,
                'type': notification.notification_type,
                'priority': notification.priority,
                'created_at': notification.created_at.strftime('%Y-%m-%d %H:%M'),
                'is_read': notification.is_read
            })

        return jsonify({'notifications': notification_data})
    
    # Security headers on all responses
    @app.after_request
    def set_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        if not app.debug:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains; preload'
        return response
    
    # Add error handler for database connection errors
    @app.errorhandler(pymysql.err.InterfaceError)
    def handle_database_error(e):
        """Handle database connection errors gracefully"""
        error_code = e.args[0] if e.args else 0
        if error_code == 2003:  # Can't connect to MySQL server
            from flask import render_template
            return render_template('errors/database_connection_error.html', 
                                 error=str(e)), 503
        # For other database errors, re-raise
        raise e
    
    # Also handle SQLAlchemy wrapped errors
    @app.errorhandler(sqlalchemy.exc.OperationalError)
    @app.errorhandler(sqlalchemy.exc.InterfaceError)
    def handle_sqlalchemy_database_error(e):
        """Handle SQLAlchemy-wrapped database connection errors"""
        if hasattr(e, 'orig') and isinstance(e.orig, (pymysql.err.OperationalError, pymysql.err.InterfaceError)):
            error_code = e.orig.args[0] if e.orig.args else 0
            if error_code == 2003:  # Can't connect to MySQL server
                from flask import render_template
                return render_template('errors/database_connection_error.html', 
                                     error=str(e.orig)), 503
        # For other database errors, re-raise
        raise e
    
    # Create database tables
    with app.app_context():
        ensure_user_account_status_column(app)
        ensure_citizen_management_columns(app)
        ensure_mayors_clearance_purpose_column(app)
        ensure_marriage_certificate_copy_column(app)

        try:
            # Import models here to avoid circular imports
            from app.models import (
                User, Citizen, FAQ, Announcement, ChatSession, ChatMessage,
                Complaint, MunicipalService, Notification
            )
            db.create_all()
        except (pymysql.err.OperationalError, pymysql.err.InterfaceError) as e:
            # Database not available - log warning but don't crash
            error_code = e.args[0] if e.args else 0
            if error_code == 2003:  # Can't connect to MySQL server
                app.logger.warning("MySQL server is not running. Please start MySQL in XAMPP Control Panel.")
            else:
                app.logger.warning(f"Database not available during startup: {e}")
            app.logger.warning("The application will start, but database features will not work until MySQL is running.")
        except (sqlalchemy.exc.OperationalError, sqlalchemy.exc.InterfaceError) as e:
            # Catch SQLAlchemy-wrapped database errors
            if hasattr(e, 'orig') and isinstance(e.orig, (pymysql.err.OperationalError, pymysql.err.InterfaceError)):
                error_code = e.orig.args[0] if e.orig.args else 0
                if error_code == 2003:  # Can't connect to MySQL server
                    app.logger.warning("MySQL server is not running. Please start MySQL in XAMPP Control Panel.")
                else:
                    app.logger.warning(f"Database connection error during startup: {e}")
            else:
                app.logger.warning(f"Database error during startup: {e}")
            app.logger.warning("The application will start, but database features will not work until MySQL is running.")
        except Exception as e:
            # For other unexpected errors during table creation, log but don't crash
            app.logger.error(f"Unexpected error during database initialization: {e}")
            app.logger.warning("The application will start, but some features may not work.")
    
    return app
