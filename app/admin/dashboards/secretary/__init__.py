"""
Secretary Dashboard Module
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from flask import Blueprint

# Create blueprint for secretary dashboard
secretary_bp = Blueprint('secretary', __name__, url_prefix='/admin/secretary')

from . import routes
