"""
MHO Staff Dashboard Module
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from flask import Blueprint

# Create blueprint for MHO staff dashboard
mho_staff_bp = Blueprint('mho_staff', __name__, url_prefix='/admin/mho-staff')

from . import routes
