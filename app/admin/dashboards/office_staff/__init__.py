"""
Office Staff Dashboard Module
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from flask import Blueprint
from flask_login import current_user

# Create blueprint for office staff dashboard
office_staff_bp = Blueprint('office_staff', __name__, url_prefix='/admin/office-staff')


@office_staff_bp.app_context_processor
def inject_office_staff_portal_name():
    """Sidebar subtitle on pages that do not pass office_name (e.g. profile)."""
    if not current_user.is_authenticated or getattr(current_user, 'role', None) != 'office_staff':
        return {}
    from app.public.routes import OFFICE_SERVICES

    key = getattr(current_user, 'office', None) or ''
    name = OFFICE_SERVICES.get(key, {}).get('name', key.replace('_', ' ').title() if key else 'Office')
    return {'office_staff_portal_name': name}


from . import routes

