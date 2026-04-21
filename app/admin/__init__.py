from flask import Blueprint
from flask_login import current_user
from app import db
from sqlalchemy import text

bp = Blueprint('admin', __name__)

@bp.app_context_processor
def inject_admin_context():
    """Inject notification counts and pending items into all admin templates"""
    if current_user.is_authenticated and hasattr(current_user, 'role'):
        from app.models import Citizen, Complaint, FacilityRequest, VehicleRequest, MayorsClearance, MarriageApplication
        from app.utils.notifications import NotificationManager
        
        # Calculate pending_clearances based on role
        if current_user.role == 'secretary':
            pending_clearances = MayorsClearance.query.filter_by(status='submitted').count()
        elif current_user.role == 'municipal_admin':
            pending_clearances = MayorsClearance.query.filter_by(status='verified').count()
        else:
            pending_clearances = 0
        
        # Calculate pending_marriages based on role (with error handling for missing columns)
        pending_marriages = 0
        try:
            if current_user.role == 'secretary':
                # Use raw SQL to avoid SQLAlchemy trying to load all model columns
                result = db.session.execute(
                    text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
                    {'status': 'submitted'}
                )
                pending_marriages = result.scalar() or 0
            elif current_user.role == 'municipal_admin':
                result = db.session.execute(
                    text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
                    {'status': 'paid'}
                )
                pending_marriages = result.scalar() or 0
        except Exception:
            # If table doesn't have new columns yet or table doesn't exist, return 0
            # User needs to run migration script: RUN_THIS_MIGRATION.sql
            # Silently fail to allow app to continue running
            pending_marriages = 0
        
        return dict(
            unread_count=NotificationManager.get_unread_count(user_id=current_user.id),
            pending_citizens=Citizen.query.filter_by(is_verified=False).count(),
            pending_complaints=Complaint.query.filter(Complaint.status.in_(['submitted', 'under_investigation'])).count(),
            pending_facility_requests=FacilityRequest.query.filter(FacilityRequest.status.in_(['pending', 'approved'])).count(),
            pending_vehicle_requests=VehicleRequest.query.filter(VehicleRequest.status.in_(['pending', 'approved', 'in_transit'])).count(),
            pending_clearances=pending_clearances,
            pending_marriages=pending_marriages
        )
    return dict()

from app.admin import routes, sub_admin
from app.admin.dashboards import system_admin, municipal_admin, secretary, mho_staff
