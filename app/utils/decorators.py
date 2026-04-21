from functools import wraps
from flask import flash, redirect, url_for, abort
from flask_login import current_user

def admin_required(f):
    """Decorator to require admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login'))
        
        # Check if current_user is a Citizen
        if current_user.__class__.__name__ == 'Citizen':
            flash('Access denied. Citizens cannot access admin dashboard.', 'danger')
            return redirect(url_for('citizen.dashboard'))
        
        # Allow all admin roles
        admin_roles = ['admin', 'system_admin', 'municipal_admin', 'secretary', 'mho_staff', 'office_staff']
        if current_user.role not in admin_roles:
            flash('Access denied. Admin privileges required.', 'danger')
            return redirect(url_for('admin.dashboard'))
        return f(*args, **kwargs)
    return decorated_function


def admin_only(f):
    """Decorator to require admin role only (excludes sub-admin)"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login'))
        if current_user.role != 'admin':
            flash('Access denied. Admin privileges required.', 'danger')
            return redirect(url_for('admin.dashboard'))
        return f(*args, **kwargs)
    return decorated_function


def system_admin_required(f):
    """Decorator to require system_admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        
        # Check if current_user is a Citizen
        if current_user.__class__.__name__ == 'Citizen':
            flash('Access denied. Citizens cannot access admin dashboard.', 'danger')
            return redirect(url_for('citizen.dashboard'))
        
        if current_user.role != 'system_admin':
            flash('Access denied. System administrator privileges required.', 'danger')
            return redirect(url_for('admin.dashboard'))
        return f(*args, **kwargs)
    return decorated_function


def municipal_admin_required(f):
    """Decorator to require municipal_admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        
        # Check if current_user is a Citizen
        if current_user.__class__.__name__ == 'Citizen':
            flash('Access denied. Citizens cannot access admin dashboard.', 'danger')
            return redirect(url_for('citizen.dashboard'))
        
        if current_user.role != 'municipal_admin':
            flash('Access denied. Municipal administrator privileges required.', 'danger')
            return redirect(url_for('admin.dashboard'))
        return f(*args, **kwargs)
    return decorated_function


def secretary_required(f):
    """Decorator to require secretary role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        
        # Check if current_user is a Citizen
        if current_user.__class__.__name__ == 'Citizen':
            flash('Access denied. Citizens cannot access admin dashboard.', 'danger')
            return redirect(url_for('citizen.dashboard'))
        
        if current_user.role != 'secretary':
            flash('Access denied. Secretary privileges required.', 'danger')
            return redirect(url_for('admin.dashboard'))
        return f(*args, **kwargs)
    return decorated_function


def mho_staff_required(f):
    """Decorator to require mho_staff role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        
        # Check if current_user is a Citizen
        if current_user.__class__.__name__ == 'Citizen':
            flash('Access denied. Citizens cannot access admin dashboard.', 'danger')
            return redirect(url_for('citizen.dashboard'))
        
        if current_user.role != 'mho_staff':
            flash('Access denied. MHO Staff privileges required.', 'danger')
            return redirect(url_for('admin.dashboard'))
        return f(*args, **kwargs)
    return decorated_function
