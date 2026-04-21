"""
System Administrator Dashboard Module
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from flask import Blueprint

# Create blueprint for system admin dashboard
system_admin_bp = Blueprint('system_admin', __name__, url_prefix='/admin/system-admin')

from . import routes
