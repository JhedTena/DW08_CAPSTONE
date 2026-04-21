"""
Municipal Administrator Dashboard Module
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from flask import Blueprint

# Create blueprint for municipal admin dashboard
municipal_admin_bp = Blueprint('municipal_admin', __name__, url_prefix='/admin/municipal-admin')

from . import routes
