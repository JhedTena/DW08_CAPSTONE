"""
Secretary Dashboard Routes
Municipal Government of Nagcarlan - DW08_CAPSTONE
Following SECRETARY/CLERK MODULE STRUCTURE
"""

from flask import render_template, request, flash, redirect, url_for, jsonify, send_from_directory, send_file, current_app
from flask_login import login_required, current_user
from app.admin.dashboards.secretary import secretary_bp
from app.models import User, Citizen, VehicleRequest, FacilityRequest, Facility, CSMFeedback, Complaint, MayorsClearance, MarriageApplication, db
from app.utils.decorators import admin_required
from app.utils.notifications import NotificationManager
from datetime import datetime, date, timedelta
import os
from werkzeug.utils import secure_filename
from sqlalchemy import text, or_, and_
from sqlalchemy.exc import OperationalError, ProgrammingError
from app.utils.marriage_display import marriage_status_display

# ============================================================================
# 1. DASHBOARD OVERVIEW
# ============================================================================

@secretary_bp.route('/dashboard')
@admin_required
def dashboard():
    """Secretary/Clerk Dashboard - Clean, Minimalist, Professional Design"""
    
    today = datetime.now().date()
    
    # Get filter parameters (table filters still supported for future use)
    search_query = request.args.get('search', '').strip()
    status_filter = request.args.get('status', 'all')
    type_filter = request.args.get('type', 'all')

    # Date filter for charts (supports range presets)
    range_filter = request.args.get('range', 'today')
    date_from_str = request.args.get('from')
    date_to_str = request.args.get('to')
    
    if range_filter == 'custom' and date_from_str and date_to_str:
        try:
            date_from = datetime.strptime(date_from_str, '%Y-%m-%d').date()
            date_to = datetime.strptime(date_to_str, '%Y-%m-%d').date()
        except Exception:
            date_from = date_to = today
    elif range_filter == 'week':
        # Current week (Monday to today)
        date_to = today
        date_from = today - timedelta(days=today.weekday())
    elif range_filter == 'month':
        # Current month (1st to today)
        date_to = today
        date_from = today.replace(day=1)
    else:
        # Default: today
        range_filter = 'today'
        date_from = date_to = today
    
    # SECTION 1: STATUS OVERVIEW COUNTS (for main cards)
    # Aggregate request counts across all E-mayor services
    # Pending includes early workflow stages; Completed includes finished/released services.
    pending_vehicle = VehicleRequest.query.filter(VehicleRequest.status.in_(['pending', 'under_review'])).count()
    pending_facility = FacilityRequest.query.filter(FacilityRequest.status.in_(['pending', 'under_review'])).count()
    pending_clearance = MayorsClearance.query.filter(MayorsClearance.status.in_(['submitted', 'verified'])).count()
    try:
        pending_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status IN (:s1, :s2, :s3, :s4)"),
            {'s1': 'submitted', 's2': 'under_review', 's3': 'scheduled', 's4': 'paid'}
        ).scalar() or 0
    except Exception:
        pending_marriages = 0

    approved_total = (
        VehicleRequest.query.filter_by(status='approved').count() +
        FacilityRequest.query.filter_by(status='approved').count() +
        MayorsClearance.query.filter_by(status='approved').count()
    )

    rejected_total = (
        VehicleRequest.query.filter_by(status='rejected').count() +
        FacilityRequest.query.filter_by(status='rejected').count() +
        MayorsClearance.query.filter_by(status='rejected').count() +
        MarriageApplication.query.filter_by(status='rejected').count()
    )

    try:
        completed_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status IN (:c1, :c2)"),
            {'c1': 'solemnized', 'c2': 'completed'}
        ).scalar() or 0
    except Exception:
        completed_marriages = 0

    completed_total = (
        VehicleRequest.query.filter(VehicleRequest.status.in_(['completed', 'released'])).count() +
        FacilityRequest.query.filter(FacilityRequest.status.in_(['completed', 'released'])).count() +
        MayorsClearance.query.filter(MayorsClearance.status.in_(['completed', 'released'])).count() +
        completed_marriages
    )

    pending_total = pending_vehicle + pending_facility + pending_clearance + pending_marriages

    # SECTION 1B: SECRETARY DASHBOARD KPIs (Today + Workflow)
    # For Verification = document review stage
    for_verification_vehicle = VehicleRequest.query.filter_by(status='under_review').count()
    for_verification_facility = FacilityRequest.query.filter_by(status='under_review').count()
    for_verification_clearance = MayorsClearance.query.filter_by(status='verified').count()
    for_verification_marriages = MarriageApplication.query.filter(
        MarriageApplication.status.in_(['under_review', 'for_verification'])
    ).count()
    for_verification_total = (
        for_verification_vehicle +
        for_verification_facility +
        for_verification_clearance +
        for_verification_marriages
    )

    # Payment Pending (Marriage): after scheduling but before payment confirmation
    payment_pending_total = MarriageApplication.query.filter(
        MarriageApplication.status.in_(['scheduled', 'payment_pending'])
    ).count()

    # Scheduled Today (Vehicle / Facility / Marriage)
    # Vehicle: prefer scheduled_date; fallback to requested_date if scheduled_date is NULL
    vehicles_scheduled_today = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['in_transit', 'approved']),
        VehicleRequest.scheduled_date.isnot(None),
        db.func.date(VehicleRequest.scheduled_date) == today
    ).count()
    vehicles_scheduled_today_fallback = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['in_transit', 'approved']),
        VehicleRequest.scheduled_date.is_(None),
        VehicleRequest.requested_date == today
    ).count()

    facilities_scheduled_today = FacilityRequest.query.filter(
        FacilityRequest.status == 'approved',
        FacilityRequest.requested_date == today
    ).count()

    marriages_scheduled_today = MarriageApplication.query.filter(
        MarriageApplication.status.in_(['scheduled', 'paid']),
        MarriageApplication.scheduled_wedding_date == today
    ).count()

    scheduled_today_total = (
        vehicles_scheduled_today +
        vehicles_scheduled_today_fallback +
        facilities_scheduled_today +
        marriages_scheduled_today
    )

    # Completed Today (best-effort based on completed/released fields)
    vehicles_completed_today = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['completed', 'released']),
        VehicleRequest.completed_date.isnot(None),
        db.func.date(VehicleRequest.completed_date) == today
    ).count()
    facilities_completed_today = FacilityRequest.query.filter(
        FacilityRequest.status.in_(['completed', 'released']),
        FacilityRequest.completed_date.isnot(None),
        db.func.date(FacilityRequest.completed_date) == today
    ).count()
    clearances_completed_today = MayorsClearance.query.filter(
        MayorsClearance.status.in_(['completed']),
        MayorsClearance.completed_date.isnot(None),
        db.func.date(MayorsClearance.completed_date) == today
    ).count()
    marriages_completed_today = MarriageApplication.query.filter(
        MarriageApplication.status.in_(['solemnized']),
        MarriageApplication.solemnized_date.isnot(None),
        db.func.date(MarriageApplication.solemnized_date) == today
    ).count()

    completed_today_total = (
        vehicles_completed_today +
        facilities_completed_today +
        clearances_completed_today +
        marriages_completed_today
    )

    # Total Requests Today (submitted_date)
    total_requests_today = (
        VehicleRequest.query.filter(db.func.date(VehicleRequest.submitted_date) == today).count() +
        FacilityRequest.query.filter(db.func.date(FacilityRequest.submitted_date) == today).count() +
        MayorsClearance.query.filter(db.func.date(MayorsClearance.submitted_date) == today).count() +
        MarriageApplication.query.filter(db.func.date(MarriageApplication.submitted_date) == today).count()
    )

    # Request activity (Mon-Fri) - workload trend by submission date
    monday = today - timedelta(days=today.weekday())
    weekday_labels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']
    weekday_dates = [monday + timedelta(days=i) for i in range(5)]
    activity_values = []
    for d in weekday_dates:
        daily_total = (
            VehicleRequest.query.filter(db.func.date(VehicleRequest.submitted_date) == d).count() +
            FacilityRequest.query.filter(db.func.date(FacilityRequest.submitted_date) == d).count() +
            MayorsClearance.query.filter(db.func.date(MayorsClearance.submitted_date) == d).count() +
            MarriageApplication.query.filter(db.func.date(MarriageApplication.submitted_date) == d).count()
        )
        activity_values.append(daily_total)

    # Status summary (overall, not just today)
    verified_total = for_verification_total
    scheduled_total = (
        VehicleRequest.query.filter(VehicleRequest.status.in_(['approved', 'in_transit'])).count() +
        FacilityRequest.query.filter_by(status='approved').count() +
        MarriageApplication.query.filter_by(status='scheduled').count()
    )
    completed_total = completed_total  # already computed above

    # Alerts / Notifications (best-effort)
    incomplete_clearances = MayorsClearance.query.filter(
        MayorsClearance.status == 'submitted',
        or_(
            MayorsClearance.police_clearance_filename.is_(None),
            MayorsClearance.barangay_clearance_filename.is_(None),
            MayorsClearance.official_receipt_filename.is_(None)
        )
    ).count()

    incomplete_marriages = MarriageApplication.query.filter(
        MarriageApplication.status.in_(['submitted', 'under_review', 'for_verification']),
        or_(
            MarriageApplication.marriage_license_filename.is_(None),
            MarriageApplication.sponsors_list_filename.is_(None)
        )
    ).count()

    incomplete_facilities = FacilityRequest.query.filter(
        FacilityRequest.status.in_(['pending', 'under_review']),
        FacilityRequest.request_letter_filename.is_(None)
    ).count()

    incomplete_vehicles = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['pending', 'under_review']),
        or_(
            VehicleRequest.request_letter_filename.is_(None),
            and_(
                VehicleRequest.vehicle_type == 'ambulance',
                VehicleRequest.indigency_cert_filename.is_(None)
            )
        )
    ).count()

    incomplete_documents_total = (
        incomplete_clearances + incomplete_marriages + incomplete_facilities + incomplete_vehicles
    )

    payments_received_today = MarriageApplication.query.filter(
        MarriageApplication.status == 'paid',
        db.func.date(MarriageApplication.submitted_date) == today
    ).count()
    
    # Donut chart data: requests by service type for selected date range
    facility_count_by_date = FacilityRequest.query.filter(
        db.func.date(FacilityRequest.submitted_date).between(date_from, date_to)
    ).count()
    vehicle_count_by_date = VehicleRequest.query.filter(
        db.func.date(VehicleRequest.submitted_date).between(date_from, date_to)
    ).count()
    clearance_count_by_date = MayorsClearance.query.filter(
        db.func.date(MayorsClearance.submitted_date).between(date_from, date_to)
    ).count()
    marriage_count_by_date = MarriageApplication.query.filter(
        db.func.date(MarriageApplication.submitted_date).between(date_from, date_to)
    ).count()

    service_counts = {
        'facility': facility_count_by_date,
        'vehicle': vehicle_count_by_date,
        'clearance': clearance_count_by_date,
        'marriage': marriage_count_by_date
    }

    # Request summary for export (by status, same date range): Service, Total, Pending, Verified, Completed, Rejected
    def _date_range_q(model, date_col):
        return db.func.date(date_col).between(date_from, date_to)

    # Mayor's Clearance: submitted, verified, approved, completed, rejected
    mc_base = MayorsClearance.query.filter(_date_range_q(MayorsClearance, MayorsClearance.submitted_date))
    request_summary = [
        {
            'service': "Mayor's Clearance",
            'total': mc_base.count(),
            'pending': mc_base.filter_by(status='submitted').count(),
            'verified': mc_base.filter(MayorsClearance.status.in_(['verified', 'approved'])).count(),
            'completed': mc_base.filter_by(status='completed').count(),
            'rejected': mc_base.filter_by(status='rejected').count(),
        }
    ]
    # Marriage Application
    try:
        ma_base = MarriageApplication.query.filter(_date_range_q(MarriageApplication, MarriageApplication.submitted_date))
        request_summary.append({
            'service': 'Marriage Application',
            'total': ma_base.count(),
            'pending': ma_base.filter(MarriageApplication.status.in_(['submitted', 'for_verification', 'payment_pending', 'scheduled', 'under_review'])).count(),
            'verified': ma_base.filter(MarriageApplication.status.in_(['paid'])).count(),
            'completed': ma_base.filter(MarriageApplication.status.in_(['solemnized', 'completed', 'released'])).count(),
            'rejected': ma_base.filter_by(status='rejected').count(),
        })
    except Exception:
        request_summary.append({'service': 'Marriage Application', 'total': marriage_count_by_date, 'pending': 0, 'verified': 0, 'completed': 0, 'rejected': 0})
    # Facility Requests
    fc_base = FacilityRequest.query.filter(_date_range_q(FacilityRequest, FacilityRequest.submitted_date))
    request_summary.append({
        'service': 'Facility Requests',
        'total': fc_base.count(),
        'pending': fc_base.filter(FacilityRequest.status.in_(['pending', 'under_review'])).count(),
        'verified': fc_base.filter_by(status='approved').count(),
        'completed': fc_base.filter(FacilityRequest.status.in_(['completed', 'released'])).count(),
        'rejected': fc_base.filter_by(status='rejected').count(),
    })
    # Vehicle Requests
    vh_base = VehicleRequest.query.filter(_date_range_q(VehicleRequest, VehicleRequest.submitted_date))
    request_summary.append({
        'service': 'Vehicle Requests',
        'total': vh_base.count(),
        'pending': vh_base.filter_by(status='pending').count(),
        'verified': vh_base.filter(VehicleRequest.status.in_(['approved', 'in_transit'])).count(),
        'completed': vh_base.filter_by(status='completed').count(),
        'rejected': vh_base.filter_by(status='rejected').count(),
    })

    # Get all requests for the table (all 4 E-mayor services)
    all_requests = []
    
    # Vehicle Requests
    if type_filter == 'all' or type_filter == 'vehicle':
        vehicle_query = VehicleRequest.query
        if status_filter != 'all':
            vehicle_query = vehicle_query.filter_by(status=status_filter)
        if search_query:
            vehicle_query = vehicle_query.join(Citizen, VehicleRequest.citizen_id == Citizen.id, isouter=True).filter(
                (VehicleRequest.requester_name.contains(search_query)) |
                (VehicleRequest.destination.contains(search_query)) |
                (VehicleRequest.vehicle_type.contains(search_query)) |
                (Citizen.first_name.contains(search_query)) |
                (Citizen.last_name.contains(search_query))
            )
        vehicle_requests = vehicle_query.order_by(VehicleRequest.submitted_date.desc()).all()
        for req in vehicle_requests:
            all_requests.append({
                'id': req.id,
                'type': 'Vehicle Request',
                'service_type': req.vehicle_type.replace('_', ' ').title() if req.vehicle_type else 'Vehicle',
                'reference': f'VR-{req.id:04d}',
                'citizen_name': req.requester_name,
                'date_submitted': req.submitted_date,
                'status': req.status,
                'url': url_for('secretary.view_all_documents', request_id=req.id)
            })
    
    # Facility Requests
    if type_filter == 'all' or type_filter == 'facility':
        facility_query = FacilityRequest.query
        if status_filter != 'all':
            facility_query = facility_query.filter_by(status=status_filter)
        if search_query:
            facility_query = facility_query.join(Citizen, FacilityRequest.citizen_id == Citizen.id, isouter=True).filter(
                (FacilityRequest.requester_name.contains(search_query)) |
                (FacilityRequest.facility_type.contains(search_query)) |
                (FacilityRequest.purpose.contains(search_query)) |
                (Citizen.first_name.contains(search_query)) |
                (Citizen.last_name.contains(search_query))
            )
        facility_requests = facility_query.order_by(FacilityRequest.submitted_date.desc()).all()
        for req in facility_requests:
            citizen_name = req.citizen.get_full_name() if req.citizen else req.requester_name or 'Unknown'
            all_requests.append({
                'id': req.id,
                'type': 'Facility Request',
                'service_type': (req.facility_type or 'General').replace('_', ' ').title(),
                'reference': f'FR-{req.id:04d}',
                'citizen_name': citizen_name,
                'date_submitted': req.submitted_date,
                'status': req.status,
                'url': url_for('secretary.view_facility_documents', request_id=req.id)
            })
    
    # Mayor's Clearance
    if type_filter == 'all' or type_filter == 'clearance':
        clearance_query = MayorsClearance.query
        if status_filter != 'all':
            if status_filter == 'pending':
                clearance_query = clearance_query.filter_by(status='submitted')
            elif status_filter == 'verified':
                clearance_query = clearance_query.filter_by(status='verified')
            else:
                clearance_query = clearance_query.filter_by(status=status_filter)
        if search_query:
            clearance_query = clearance_query.join(Citizen, MayorsClearance.citizen_id == Citizen.id, isouter=True).filter(
                (MayorsClearance.request_id.contains(search_query)) |
                (Citizen.first_name.contains(search_query)) |
                (Citizen.last_name.contains(search_query))
            )
        clearance_requests = clearance_query.order_by(MayorsClearance.submitted_date.desc()).all()
        for req in clearance_requests:
            citizen_name = req.citizen.get_full_name() if req.citizen else req.requester_name or 'Unknown'
            all_requests.append({
                'id': req.id,
                'type': "Mayor's Clearance",
                'service_type': "Mayor's Clearance",
                'reference': req.request_id if req.request_id else f'MC-{req.id:04d}',
                'citizen_name': citizen_name,
                'date_submitted': req.submitted_date,
                'status': req.status,
                'url': url_for('secretary.view_mayors_clearance', clearance_id=req.id)
            })
    
    # Marriage Applications
    if type_filter == 'all' or type_filter == 'marriage':
        try:
            marriage_query = MarriageApplication.query
            if status_filter != 'all':
                if status_filter == 'pending':
                    marriage_query = marriage_query.filter_by(status='submitted')
                elif status_filter == 'verified':
                    marriage_query = marriage_query.filter_by(status='paid')
                else:
                    marriage_query = marriage_query.filter_by(status=status_filter)
            if search_query:
                marriage_query = marriage_query.join(Citizen, MarriageApplication.citizen_id == Citizen.id, isouter=True).filter(
                    (MarriageApplication.request_id.contains(search_query)) |
                    (MarriageApplication.groom_name.contains(search_query)) |
                    (MarriageApplication.bride_name.contains(search_query)) |
                    (Citizen.first_name.contains(search_query)) |
                    (Citizen.last_name.contains(search_query))
                )
            marriage_requests = marriage_query.order_by(MarriageApplication.submitted_date.desc()).all()
            for req in marriage_requests:
                citizen_name = req.citizen.get_full_name() if req.citizen else (req.groom_name or 'Unknown')
                all_requests.append({
                    'id': req.id,
                    'type': 'Marriage Application',
                    'service_type': 'Marriage Application',
                    'reference': req.request_id if req.request_id else f'MA-{req.id:04d}',
                    'citizen_name': citizen_name,
                    'date_submitted': req.submitted_date,
                    'status': req.status,
                    'url': url_for('secretary.marriage_applications_list')
                })
        except Exception:
            pass
    
    # Sort all requests by date (most recent first)
    all_requests.sort(key=lambda x: x['date_submitted'] if x['date_submitted'] else datetime.min, reverse=True)
    
    # Calculate processing time statistics
    # Get average processing times (simplified - based on status transitions)
    processing_stats = {
        'average_time': '2-3 days',
        'overdue_count': 0,  # Can be calculated based on submission date vs expected processing time
        'nearing_deadline': 0
    }
    
    # Citizen Charter Quick View Data
    charter_info = {
        'mayors_clearance': {
            'name': "Mayor's Clearance",
            'documents': ['Police Clearance', 'Barangay Clearance', 'Official Receipt (₱50)'],
            'processing_time': '25 minutes',
            'fee': '₱50.00',
            'office': 'Office of the Municipal Mayor'
        },
        'marriage_application': {
            'name': 'Marriage Application',
            'documents': ['Marriage License', 'List of Sponsors', 'Official Receipt (₱1,600)'],
            'processing_time': '1 hour 58 minutes',
            'fee': '₱1,600.00',
            'office': 'Office of the Municipal Mayor'
        },
        'facility_request': {
            'name': 'Facility Request',
            'documents': ['Request Letter (Optional)'],
            'processing_time': '2-3 days',
            'fee': 'Varies',
            'office': 'Office of the Municipal Mayor'
        },
        'vehicle_request': {
            'name': 'Vehicle & Ambulance',
            'documents': ['Certificate of Indigency (for ambulance)', 'Request Letter (Optional)'],
            'processing_time': '1-2 days',
            'fee': 'Free',
            'office': 'Office of the Municipal Mayor'
        }
    }
    
    # Get sidebar and overview counts
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    pending_clearances = MayorsClearance.query.filter_by(status='submitted').count()
    try:
        pending_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'submitted'}
        ).scalar() or 0
    except Exception:
        pending_marriages = 0
    
    total_requests_for_range = sum(service_counts.values())
    
    return render_template('admin/dashboards/secretary/dashboard.html',
                         all_requests=all_requests,
                         processing_stats=processing_stats,
                         charter_info=charter_info,
                         search_query=search_query,
                         status_filter=status_filter,
                         type_filter=type_filter,
                         pending_total=pending_total,
                         approved_total=approved_total,
                         rejected_total=rejected_total,
                         completed_total=completed_total,
                         service_counts=service_counts,
                         total_requests_for_range=total_requests_for_range,
                         request_summary=request_summary,
                         range_filter=range_filter,
                         date_from_str=date_from.strftime('%Y-%m-%d'),
                         date_to_str=date_to.strftime('%Y-%m-%d'),
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests,
                         pending_clearances=pending_clearances,
                         pending_marriages=pending_marriages,
                         today_str=today.strftime('%b %d, %Y'),
                         pending_requests=pending_total,
                         for_verification_requests=for_verification_total,
                         payment_pending_requests=payment_pending_total,
                         scheduled_today_events=scheduled_today_total,
                         completed_today_events=completed_today_total,
                         total_requests_today=total_requests_today,
                         status_pending=pending_total,
                         status_verified=verified_total,
                         status_scheduled=scheduled_total,
                         status_completed=completed_total,
                         alerts_new_requests=total_requests_today,
                         alerts_incomplete_documents=incomplete_documents_total,
                         alerts_payments_received=payments_received_today,
                         activity_labels=weekday_labels,
                         activity_values=activity_values,
                         service_workload_counts={
                             'clearance': MayorsClearance.query.filter(MayorsClearance.status.in_(['submitted', 'verified'])).count(),
                             'marriage': MarriageApplication.query.filter(MarriageApplication.status.in_(['submitted', 'under_review', 'scheduled', 'paid'])).count(),
                             'facility': FacilityRequest.query.filter(FacilityRequest.status.in_(['pending', 'under_review', 'approved'])).count(),
                             'vehicle': VehicleRequest.query.filter(VehicleRequest.status.in_(['pending', 'under_review', 'approved', 'in_transit'])).count()
                         }
                         )

# ============================================================================
# 2. FACILITY REQUESTS MODULE
# ============================================================================

def _format_date_for_table(value):
    """Format datetime/date values consistently for the reports table."""
    if not value:
        return "-"
    try:
        # Works for datetime and date
        return value.strftime('%b %d, %Y')
    except Exception:
        return str(value)


def _bucketize_secretary_status(service_type, status):
    """
    Map raw model statuses into report buckets:
    pending, verified, scheduled, completed
    """
    status = (status or '').lower()

    if service_type == 'clearance':
        if status == 'submitted':
            return 'pending'
        if status == 'verified':
            return 'verified'
        if status == 'approved':
            return 'scheduled'
        if status in ('completed',):
            return 'completed'
        if status == 'rejected':
            return 'pending'
        return 'pending'

    if service_type == 'marriage':
        # Marriage workflow (secretary side):
        # submitted -> under_review/for_verification -> (payment stages) -> scheduled -> solemnized/released/completed
        if status == 'submitted':
            return 'pending'
        if status in ('under_review', 'for_verification', 'payment_pending', 'paid'):
            return 'verified'
        if status in ('scheduled',):
            return 'scheduled'
        if status in ('solemnized', 'completed', 'released'):
            return 'completed'
        if status == 'rejected':
            return 'pending'
        return 'pending'

    if service_type == 'facility':
        if status == 'pending':
            return 'pending'
        if status in ('under_review',):
            return 'verified'
        if status in ('approved',):
            return 'scheduled'
        if status in ('completed', 'released'):
            return 'completed'
        if status == 'rejected':
            return 'pending'
        return 'pending'

    if service_type == 'vehicle':
        if status == 'pending':
            return 'pending'
        if status in ('under_review',):
            return 'verified'
        if status in ('approved', 'in_transit'):
            return 'scheduled'
        if status in ('completed', 'released'):
            return 'completed'
        if status == 'rejected':
            return 'pending'
        return 'pending'

    return 'pending'


def _build_secretary_reports(date_from, date_to, service_type, status_filter):
    """
    Build report rows across all services for the secretary module.
    Returns: (rows_full, stats, service_breakdown, chart_data)
    """
    rows_full = []

    def _in_bucket(bucket):
        return status_filter == 'all' or bucket == status_filter

    # 1) Load and normalize rows for each service
    if service_type in ('all', 'clearance'):
        mc_query = MayorsClearance.query.filter(
            db.func.date(MayorsClearance.submitted_date).between(date_from, date_to)
        )
        for mc in mc_query.order_by(MayorsClearance.submitted_date.desc()).all():
            bucket = _bucketize_secretary_status('clearance', mc.status)
            if not _in_bucket(bucket):
                continue
            date_processed = mc.verified_date if bucket == 'verified' else (
                mc.approved_date if bucket == 'scheduled' else (
                    mc.completed_date if bucket == 'completed' else None
                )
            )
            rows_full.append({
                'request_id': mc.request_id,
                'service_type_label': "Mayor's Clearance",
                'requester': mc.requester_name,
                'purpose': "Mayor's Clearance",
                'date_submitted': mc.submitted_date,
                'date_processed': date_processed,
                'status_bucket': bucket,
                'status_label': bucket.capitalize(),
                'date_submitted_dt': mc.submitted_date,
            })

    if service_type in ('all', 'marriage'):
        ma_query = MarriageApplication.query.filter(
            db.func.date(MarriageApplication.submitted_date).between(date_from, date_to)
        )
        for ma in ma_query.order_by(MarriageApplication.submitted_date.desc()).all():
            bucket = _bucketize_secretary_status('marriage', ma.status)
            if not _in_bucket(bucket):
                continue
            date_processed = None
            if bucket == 'verified':
                date_processed = ma.under_review_date
            elif bucket == 'scheduled':
                date_processed = ma.scheduled_date
            elif bucket == 'completed':
                date_processed = ma.solemnized_date or ma.released_date or ma.completed_date
            rows_full.append({
                'request_id': ma.request_id,
                'service_type_label': "Marriage Applications",
                'requester': f"{ma.groom_name} & {ma.bride_name}",
                'purpose': "Marriage/Solemnization Request",
                'date_submitted': ma.submitted_date,
                'date_processed': date_processed,
                'status_bucket': bucket,
                'status_label': bucket.capitalize(),
                'date_submitted_dt': ma.submitted_date,
            })

    if service_type in ('all', 'facility'):
        fc_query = FacilityRequest.query.filter(
            db.func.date(FacilityRequest.submitted_date).between(date_from, date_to)
        )
        for fr in fc_query.order_by(FacilityRequest.submitted_date.desc()).all():
            bucket = _bucketize_secretary_status('facility', fr.status)
            if not _in_bucket(bucket):
                continue

            date_processed = None
            if bucket == 'scheduled':
                date_processed = fr.approved_date
            elif bucket == 'completed':
                date_processed = fr.completed_date
            elif bucket == 'verified':
                # FacilityRequest has no explicit under_review timestamp; use submitted_date as best available.
                date_processed = fr.submitted_date

            rows_full.append({
                'request_id': f"FR-{fr.id:04d}",
                'service_type_label': "Facility Requests",
                'requester': fr.requester_name,
                'purpose': fr.purpose,
                'date_submitted': fr.submitted_date,
                'date_processed': date_processed,
                'status_bucket': bucket,
                'status_label': bucket.capitalize(),
                'date_submitted_dt': fr.submitted_date,
            })

    if service_type in ('all', 'vehicle'):
        vh_query = VehicleRequest.query.filter(
            db.func.date(VehicleRequest.submitted_date).between(date_from, date_to)
        )
        for vr in vh_query.order_by(VehicleRequest.submitted_date.desc()).all():
            bucket = _bucketize_secretary_status('vehicle', vr.status)
            if not _in_bucket(bucket):
                continue

            date_processed = None
            if bucket == 'scheduled':
                date_processed = vr.scheduled_date or vr.approved_date
            elif bucket == 'completed':
                date_processed = vr.completed_date
            elif bucket == 'verified':
                date_processed = vr.submitted_date

            vehicle_purpose = vr.illness_description if (vr.vehicle_type == 'ambulance' and vr.illness_description) else (vr.purpose or vr.vehicle_type)

            rows_full.append({
                'request_id': f"VR-{vr.id:04d}",
                'service_type_label': "Vehicle Requests",
                'requester': vr.requester_name,
                'purpose': vehicle_purpose,
                'date_submitted': vr.submitted_date,
                'date_processed': date_processed,
                'status_bucket': bucket,
                'status_label': bucket.capitalize(),
                'date_submitted_dt': vr.submitted_date,
            })

    # 2) Sort by submitted date desc
    rows_full.sort(key=lambda r: (r.get('date_submitted_dt') or datetime.min), reverse=True)

    # 3) KPI Stats from filtered rows
    def _count_bucket(b):
        return sum(1 for r in rows_full if r['status_bucket'] == b)

    stats = {
        'total_requests': len(rows_full),
        'pending_requests': _count_bucket('pending'),
        'verified_requests': _count_bucket('verified'),
        'scheduled_requests': _count_bucket('scheduled'),
        'completed_requests': _count_bucket('completed'),
    }

    # 4) Service breakdown (optional)
    service_breakdown = {
        'clearance': sum(1 for r in rows_full if r['service_type_label'] == "Mayor's Clearance"),
        'marriage': sum(1 for r in rows_full if r['service_type_label'] == "Marriage Applications"),
        'facility': sum(1 for r in rows_full if r['service_type_label'] == "Facility Requests"),
        'vehicle': sum(1 for r in rows_full if r['service_type_label'] == "Vehicle Requests"),
    }

    # 5) Chart data
    service_chart_data = {
        # Avoid "'" in JSON embedded in HTML data-* attributes.
        'labels': ['Mayors Clearance', 'Marriage', 'Facility', 'Vehicle'],
        'values': [
            service_breakdown['clearance'],
            service_breakdown['marriage'],
            service_breakdown['facility'],
            service_breakdown['vehicle'],
        ]
    }

    # Monthly grouped by submitted_date
    month_map = {}
    for r in rows_full:
        dt = r.get('date_submitted_dt')
        if not dt:
            continue
        key = dt.strftime('%Y-%m')
        if key not in month_map:
            month_map[key] = {'dt': dt, 'value': 0}
        month_map[key]['value'] += 1

    month_keys_sorted = sorted(month_map.keys(), key=lambda k: k)
    monthly_chart_data = {
        'labels': [datetime.strptime(k, '%Y-%m').strftime('%b') for k in month_keys_sorted],
        'values': [month_map[k]['value'] for k in month_keys_sorted],
    }

    status_chart_data = {
        'labels': ['Pending', 'Verified', 'Scheduled', 'Completed'],
        'values': [
            stats['pending_requests'],
            stats['verified_requests'],
            stats['scheduled_requests'],
            stats['completed_requests'],
        ]
    }

    # 6) Prepare final rows for template (string formatted)
    rows_for_template = []
    for r in rows_full:
        rows_for_template.append({
            'request_id': r['request_id'],
            'service_type_label': r['service_type_label'],
            'requester': r['requester'],
            'purpose': (r['purpose'] or '').strip(),
            'date_submitted': _format_date_for_table(r.get('date_submitted_dt')),
            'date_processed': _format_date_for_table(r.get('date_processed')),
            'status_bucket': r['status_bucket'],
            'status_label': r['status_label'],
        })

    return rows_for_template, stats, service_breakdown, service_chart_data, monthly_chart_data, status_chart_data


@secretary_bp.route('/reports')
@admin_required
def reports():
    """Secretary Reports - unified list with KPI cards, charts, and exports."""
    today = datetime.now().date()
    all_time_default_start = date(2000, 1, 1)

    date_from_str = request.args.get('date_from')
    date_to_str = request.args.get('date_to')
    service_type = request.args.get('service_type', 'all')
    status_filter = request.args.get('status', 'all')

    try:
        date_from = datetime.strptime(date_from_str, '%Y-%m-%d').date() if date_from_str else all_time_default_start
    except Exception:
        date_from = all_time_default_start
    try:
        date_to = datetime.strptime(date_to_str, '%Y-%m-%d').date() if date_to_str else today
    except Exception:
        date_to = today

    if date_from > date_to:
        date_from, date_to = date_to, date_from

    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    page = max(page, 1)
    per_page = max(per_page, 1)

    # Used for building pagination/export URLs without duplicate query keys.
    query_params = request.args.to_dict(flat=True)
    query_params.pop('page', None)
    query_params.pop('per_page', None)

    service_label = {
        'all': 'All Services',
        'clearance': "Mayor's Clearance",
        'marriage': 'Marriage Applications',
        'facility': 'Facility Requests',
        'vehicle': 'Vehicle Requests'
    }.get(service_type, 'All Services')

    status_label = {
        'all': 'All',
        'pending': 'Pending',
        'verified': 'Verified',
        'scheduled': 'Scheduled',
        'completed': 'Completed'
    }.get(status_filter, 'All')

    rows_for_template_full, stats, service_breakdown, service_chart_data, monthly_chart_data, status_chart_data = _build_secretary_reports(
        date_from=date_from,
        date_to=date_to,
        service_type=service_type,
        status_filter=status_filter
    )

    total_rows = len(rows_for_template_full)
    total_pages = (total_rows + per_page - 1) // per_page if per_page else 1
    page = min(page, total_pages) if total_pages > 0 else 1

    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    report_rows = rows_for_template_full[start_idx:end_idx]

    return render_template(
        'admin/dashboards/secretary/reports.html',
        date_from=date_from.strftime('%Y-%m-%d'),
        date_to=date_to.strftime('%Y-%m-%d'),
        service_type=service_type,
        status_filter=status_filter,
        service_label=service_label,
        status_label=status_label,
        stats=stats,
        service_breakdown=service_breakdown,
        service_chart_data=service_chart_data,
        monthly_chart_data=monthly_chart_data,
        status_chart_data=status_chart_data,
        report_rows=report_rows,
        page=page,
        per_page=per_page,
        total_pages=total_pages,
        total_rows=total_rows,
        query_params=query_params
    )


@secretary_bp.route('/reports/export/excel')
@admin_required
def export_reports_excel():
    """Export Secretary Reports (filters applied) as CSV (Excel-friendly)."""
    from io import StringIO, BytesIO
    import csv

    today = datetime.now().date()
    all_time_default_start = date(2000, 1, 1)

    date_from_str = request.args.get('date_from')
    date_to_str = request.args.get('date_to')
    service_type = request.args.get('service_type', 'all')
    status_filter = request.args.get('status', 'all')

    try:
        date_from = datetime.strptime(date_from_str, '%Y-%m-%d').date() if date_from_str else all_time_default_start
    except Exception:
        date_from = all_time_default_start
    try:
        date_to = datetime.strptime(date_to_str, '%Y-%m-%d').date() if date_to_str else today
    except Exception:
        date_to = today

    if date_from > date_to:
        date_from, date_to = date_to, date_from

    rows_full, stats, _, _, _, _ = _build_secretary_reports(
        date_from=date_from,
        date_to=date_to,
        service_type=service_type,
        status_filter=status_filter
    )

    # Excel-friendly CSV
    output = StringIO()
    writer = csv.writer(output)

    # Report metadata rows
    writer.writerow(['Report Title', 'Secretary Reports'])
    writer.writerow(['Date Range', f'{date_from.isoformat()} to {date_to.isoformat()}'])
    writer.writerow(['Total Requests', stats['total_requests']])
    writer.writerow([])

    # Column header
    writer.writerow([
        'Request ID',
        'Service Type',
        'Requester Name',
        'Purpose',
        'Date Submitted',
        'Date Processed',
        'Status'
    ])

    for r in rows_full:
        writer.writerow([
            r['request_id'],
            r['service_type_label'],
            r['requester'],
            r['purpose'],
            r['date_submitted'],
            r['date_processed'],
            r['status_label'],
        ])

    output.seek(0)

    filename = f"secretary_reports_{date_from.isoformat()}_to_{date_to.isoformat()}.csv"
    return send_file(
        BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=filename
    )

@secretary_bp.route('/facility-requests')
@admin_required
def facility_requests():
    """Facility Requests Management - Redirected to Manage Requests page"""
    # Redirect to manage requests page with facility type filter
    return redirect(url_for('secretary.manage_requests', status='pending', type='facility'))

@secretary_bp.route('/facility-requests/add', methods=['GET', 'POST'])
@admin_required
def add_facility_request():
    """Add New Facility Request (Secretary can add on behalf)"""
    if request.method == 'POST':
        try:
            # Get citizen by email or ID
            citizen_email = request.form.get('citizen_email')
            citizen = Citizen.query.filter_by(email=citizen_email).first()
            
            if not citizen:
                flash('Citizen not found. Please check the email address.', 'error')
                return redirect(request.url)
            
            # Create facility request
            facility_request = FacilityRequest(
                citizen_id=citizen.id,
                requester_name=request.form.get('requester_name'),
                contact_number=request.form.get('contact_number'),
                facility_type=request.form.get('facility_type'),
                purpose=request.form.get('purpose'),
                requested_date=datetime.strptime(request.form.get('requested_date'), '%Y-%m-%d').date(),
                requested_time=datetime.strptime(request.form.get('requested_time'), '%H:%M').time(),
                duration_hours=int(request.form.get('duration_hours', 4)),
                status='pending'
            )
            
            # Handle file upload
            if 'request_letter' in request.files:
                file = request.files['request_letter']
                if file and file.filename:
                    filename = secure_filename(file.filename)
                    if filename:  # Ensure filename is not empty
                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                        filename = f"{timestamp}_{filename}"
                        # Use absolute path from app root
                        from flask import current_app
                        upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', 'facility_requests')
                        os.makedirs(upload_folder, exist_ok=True)
                        file_path = os.path.join(upload_folder, filename)
                        file.save(file_path)
                        facility_request.request_letter_filename = filename
            
            db.session.add(facility_request)
            db.session.commit()
            
            # Send notification to citizen
            NotificationManager.create_notification(
                citizen_id=citizen.id,
                title='Facility Request Created',
                message=f'A facility request for {facility_request.facility_type} has been created on your behalf.',
                notification_type='facility_request',
                related_id=facility_request.id
            )
            
            flash('Facility request added successfully!', 'success')
            return redirect(url_for('secretary.facility_requests'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding facility request: {str(e)}', 'error')
            return redirect(request.url)
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/add_facility_request.html',
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/facility-requests/verify/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def verify_facility_request(request_id):
    """Verify Facility Request - Check completeness and availability"""
    facility_request = FacilityRequest.query.get_or_404(request_id)
    
    # If JSON request (from manage requests page), do simple verification
    if request.is_json or request.content_type == 'application/json':
        try:
            # Forward to admin (municipal admin)
            facility_request.status = 'under_review'
            facility_request.admin_notes = f"Verified by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            
            # Notify municipal admin (users with role 'municipal_admin')
            municipal_admins = User.query.filter_by(role='municipal_admin', is_active=True).all()
            for admin in municipal_admins:
                NotificationManager.create_notification(
                    user_id=admin.id,
                    title='Facility Request Ready for Review',
                    message=f'Facility request #{facility_request.id} has been verified and is ready for review.',
                    notification_type='facility_request',
                    related_id=facility_request.id
                )
            
            db.session.commit()
            return jsonify({'success': True, 'message': 'Facility request verified and forwarded successfully'})
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': str(e)}), 500
    
    if request.method == 'POST':
        try:
            # Check completeness
            is_complete = request.form.get('is_complete') == 'yes'
            facility_available = request.form.get('facility_available') == 'yes'
            remarks = request.form.get('remarks', '')
            
            if is_complete and facility_available:
                # Forward to admin (municipal admin)
                facility_request.status = 'under_review'
                facility_request.admin_notes = f"Verified by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}. Remarks: {remarks}"
                
                # Notify municipal admin (users with role 'municipal_admin')
                municipal_admins = User.query.filter_by(role='municipal_admin', is_active=True).all()
                for admin in municipal_admins:
                    NotificationManager.create_notification(
                        user_id=admin.id,
                        title='Facility Request Ready for Review',
                        message=f'Facility request #{facility_request.id} has been verified and is ready for review.',
                        notification_type='facility_request',
                        related_id=facility_request.id
                    )
                
                db.session.commit()
                flash('Facility request verified and forwarded to administrator!', 'success')
            else:
                # Mark as needing attention
                facility_request.admin_notes = f"Verification incomplete by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}. Remarks: {remarks}"
                db.session.commit()
                flash('Verification notes added. Request requires attention.', 'warning')
            
            return redirect(url_for('secretary.facility_requests'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error verifying request: {str(e)}', 'error')
            return redirect(request.url)
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/verify_facility_request.html',
                         request=facility_request,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/facility-requests/forward/<int:request_id>', methods=['POST'])
@admin_required
def forward_facility_to_admin(request_id):
    """Forward verified facility request to Municipal Admin"""
    try:
        facility_request = FacilityRequest.query.get_or_404(request_id)
        
        if facility_request.status != 'under_review':
            facility_request.status = 'under_review'
        
        facility_request.admin_notes = f"Forwarded to Municipal Admin by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        
        # Notify municipal admins
        municipal_admins = User.query.filter_by(role='municipal_admin', is_active=True).all()
        for admin in municipal_admins:
            NotificationManager.create_notification(
                user_id=admin.id,
                title='Facility Request Forwarded',
                message=f'Facility request #{facility_request.id} has been forwarded for approval.',
                notification_type='facility_request',
                related_id=facility_request.id
            )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Request forwarded to administrator successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@secretary_bp.route('/facility-requests/view/<int:request_id>')
@admin_required
def view_facility_request(request_id):
    """View detailed facility request information"""
    facility_request = FacilityRequest.query.get_or_404(request_id)
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
        
    return render_template('admin/dashboards/secretary/view_facility_request.html',
                         request=facility_request,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/facility-requests/update/<int:request_id>', methods=['POST'])
@admin_required
def update_facility_request(request_id):
    """Update facility request information"""
    try:
        facility_request = FacilityRequest.query.get_or_404(request_id)
        
        if request.form.get('requester_name'):
            facility_request.requester_name = request.form.get('requester_name')
        if request.form.get('contact_number'):
            facility_request.contact_number = request.form.get('contact_number')
        if request.form.get('purpose'):
            facility_request.purpose = request.form.get('purpose')
        
        db.session.commit()
        flash('Facility request updated successfully!', 'success')
        return redirect(url_for('secretary.view_facility_request', request_id=request_id))
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error updating request: {str(e)}', 'error')
        return redirect(url_for('secretary.view_facility_request', request_id=request_id))

# ============================================================================
# 3. VEHICLE / AMBULANCE REQUESTS MODULE
# ============================================================================

@secretary_bp.route('/vehicle-requests')
@admin_required
def vehicle_requests():
    """Vehicle/Ambulance Requests Management - Redirected to Dashboard"""
    # Redirect to dashboard with vehicle type filter
    status_filter = request.args.get('status', 'all')
    return redirect(url_for('secretary.dashboard', status=status_filter, type='vehicle'))

@secretary_bp.route('/vehicle-requests/add', methods=['GET', 'POST'])
@admin_required
def add_vehicle_request():
    """Add New Vehicle/Ambulance Request (with Patient Details)"""
    if request.method == 'POST':
        try:
            # Get citizen by email or ID
            citizen_email = request.form.get('citizen_email')
            citizen = Citizen.query.filter_by(email=citizen_email).first()
            
            if not citizen:
                flash('Citizen not found. Please check the email address.', 'error')
                return redirect(request.url)
            
            # Create vehicle request
            vehicle_request = VehicleRequest(
                citizen_id=citizen.id,
                requester_name=request.form.get('requester_name'),
                contact_number=request.form.get('contact_number'),
                vehicle_type=request.form.get('vehicle_type'),
                patient_name=request.form.get('patient_name'),
                illness_description=request.form.get('illness_description'),
                destination=request.form.get('destination'),
                purpose=request.form.get('purpose'),
                requested_date=datetime.strptime(request.form.get('requested_date'), '%Y-%m-%d').date(),
                requested_time=datetime.strptime(request.form.get('requested_time'), '%H:%M').time(),
                status='pending'
            )
            
            # Handle file uploads
            from flask import current_app
            if 'request_letter' in request.files:
                file = request.files['request_letter']
                if file and file.filename:
                    filename = secure_filename(file.filename)
                    if filename:  # Ensure filename is not empty
                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                        filename = f"{timestamp}_{filename}"
                        # Use absolute path from app root
                        upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', 'vehicle_requests')
                        os.makedirs(upload_folder, exist_ok=True)
                        file_path = os.path.join(upload_folder, filename)
                        file.save(file_path)
                        vehicle_request.request_letter_filename = filename
            
            if 'indigency_cert' in request.files:
                file = request.files['indigency_cert']
                if file and file.filename:
                    filename = secure_filename(file.filename)
                    if filename:  # Ensure filename is not empty
                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                        filename = f"{timestamp}_{filename}"
                        # Use absolute path from app root
                        upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', 'vehicle_requests')
                        os.makedirs(upload_folder, exist_ok=True)
                        file_path = os.path.join(upload_folder, filename)
                        file.save(file_path)
                        vehicle_request.indigency_cert_filename = filename
            
            db.session.add(vehicle_request)
            db.session.commit()
            
            # Send notification to citizen
            NotificationManager.create_notification(
                citizen_id=citizen.id,
                title='Vehicle Request Created',
                message=f'A {vehicle_request.vehicle_type.replace("_", " ").title()} request has been created on your behalf.',
                notification_type='vehicle_request',
                related_id=vehicle_request.id
            )
            
            flash('Vehicle request added successfully!', 'success')
            return redirect(url_for('secretary.vehicle_requests'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding vehicle request: {str(e)}', 'error')
            return redirect(request.url)
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/add_vehicle_request.html',
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/vehicle-requests/verify/<int:request_id>', methods=['POST'])
@admin_required
def verify_vehicle_request(request_id):
    """Verify and Forward Vehicle Request to Municipal Admin"""
    try:
        vehicle_request = VehicleRequest.query.get_or_404(request_id)
        
        # Check document completeness based on vehicle type
        # For ambulance: indigency cert is required
        # For service vehicle: no specific document required (request letter is optional)
        if vehicle_request.vehicle_type == 'ambulance':
            has_indigency_cert = vehicle_request.indigency_cert_filename is not None
            if not has_indigency_cert:
                return jsonify({
                    'success': False,
                    'message': 'Missing required document: Certificate of Indigency is required for ambulance requests.'
                }), 400
        
        # Update status to under_review (verified and forwarded)
        vehicle_request.status = 'under_review'
        vehicle_request.admin_notes = f"Verified by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        
        # Notify municipal admins
        municipal_admins = User.query.filter_by(role='municipal_admin', is_active=True).all()
        for admin in municipal_admins:
            NotificationManager.create_notification(
                user_id=admin.id,
                title='Vehicle Request Ready for Review',
                message=f'Vehicle request #{vehicle_request.id} has been verified and is ready for review.',
                notification_type='vehicle_request',
                related_id=vehicle_request.id
            )
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=vehicle_request.citizen_id,
            title='Vehicle Request Verified',
            message='Your vehicle request has been verified and forwarded for approval.',
            notification_type='vehicle_request',
            related_id=vehicle_request.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Vehicle request verified and forwarded successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@secretary_bp.route('/vehicle-requests/forward-to-mho/<int:request_id>', methods=['POST'])
@admin_required
def forward_vehicle_to_mho(request_id):
    """MHO handoff is done by Municipal Admin after MA approval (ma_approved → approved)."""
    return jsonify({
        'success': False,
        'message': 'The Municipal Administrator must approve the request, then use Forward to MHO. Secretaries cannot forward to MHO directly.',
    }), 400


@secretary_bp.route('/vehicle-requests/reject-json/<int:request_id>', methods=['POST'])
@admin_required
def reject_vehicle_request_json(request_id):
    """Reject vehicle request from Vehicle Requests list modal (JSON)."""
    vr = VehicleRequest.query.get_or_404(request_id)
    if vr.status not in ('pending', 'under_review'):
        return jsonify({'success': False, 'message': 'Only pending or verified requests can be rejected.'}), 400
    data = request.get_json(silent=True) or {}
    rejection_reason = (data.get('rejection_reason') or '').strip()
    if not rejection_reason:
        return jsonify({'success': False, 'message': 'Rejection reason is required.'}), 400
    vr.status = 'rejected'
    vr.approved_date = datetime.utcnow()
    vr.assigned_to = current_user.id
    vr.rejection_reason = rejection_reason
    db.session.commit()
    try:
        NotificationManager.create_notification(
            citizen_id=vr.citizen_id,
            title='Vehicle Request Rejected',
            message=f'Your {vr.vehicle_type.replace("_", " ").title()} request has been rejected. Reason: {rejection_reason}',
            notification_type='vehicle_request',
            priority='normal',
            related_id=vr.id
        )
    except Exception as e:
        print(f'Notification error: {e}')
    return jsonify({'success': True, 'message': 'Request rejected.'})


@secretary_bp.route('/vehicle-requests/view/<int:request_id>')
@admin_required
def view_vehicle_request(request_id):
    """View detailed vehicle request information"""
    vehicle_request = VehicleRequest.query.get_or_404(request_id)
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/view_vehicle_request.html',
                         request=vehicle_request,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/vehicle-requests/track/<int:request_id>')
@admin_required
def track_vehicle_request(request_id):
    """Track Vehicle Request Status"""
    vehicle_request = VehicleRequest.query.get_or_404(request_id)
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/track_vehicle_request.html',
                         request=vehicle_request,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

# ============================================================================
# 4. RELEASE & CSM MANAGEMENT
# ============================================================================

@secretary_bp.route('/release-requests')
@admin_required
def release_requests():
    """Release Approved Requests - View approved list ready for release"""
    # Get approved requests
    approved_vehicle_requests = VehicleRequest.query.filter_by(status='approved').order_by(
        VehicleRequest.approved_date.desc()).all()
    approved_facility_requests = FacilityRequest.query.filter_by(status='approved').order_by(
        FacilityRequest.approved_date.desc()).all()
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/release_requests.html',
                         approved_vehicle_requests=approved_vehicle_requests,
                         approved_facility_requests=approved_facility_requests,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/release-requests/release/<request_type>/<int:request_id>', methods=['POST'])
@admin_required
def release_request(request_type, request_id):
    """Release approved request to client"""
    try:
        if request_type == 'vehicle':
            req = VehicleRequest.query.get_or_404(request_id)
            if req.status != 'approved':
                return jsonify({'success': False, 'message': 'Request is not approved'}), 400
        elif request_type == 'facility':
            req = FacilityRequest.query.get_or_404(request_id)
            if req.status != 'approved':
                return jsonify({'success': False, 'message': 'Request is not approved'}), 400
        else:
            return jsonify({'success': False, 'message': 'Invalid request type'}), 400
        
        # Mark as released (for facility, use 'completed', for vehicle, we can add a 'released' status or use 'completed')
        # For now, we'll add a note that it's been released
        release_note = f"Released to client by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        if not req.admin_notes:
            req.admin_notes = release_note
        else:
            req.admin_notes += f"\n{release_note}"
        
        # For facility requests, mark as completed when released
        if request_type == 'facility':
            req.status = 'completed'
            req.completed_date = datetime.now()
        
        # Notify client
        NotificationManager.create_notification(
            citizen_id=req.citizen_id,
            title=f'{request_type.title()} Request Ready for Pickup',
            message=f'Your {request_type} request has been approved and is ready for pickup. Please visit the municipal office.',
            notification_type=f'{request_type}_request',
            related_id=req.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Request released successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@secretary_bp.route('/release-requests/print/<request_type>/<int:request_id>')
@admin_required
def print_approval_letter(request_type, request_id):
    """Print/Download Approval Letter"""
    if request_type == 'vehicle':
        req = VehicleRequest.query.get_or_404(request_id)
    elif request_type == 'facility':
        req = FacilityRequest.query.get_or_404(request_id)
    else:
        flash('Invalid request type', 'error')
        return redirect(url_for('secretary.release_requests'))
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/print_approval_letter.html',
                         request=req,
                         request_type=request_type,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

# CSM Management Routes

@secretary_bp.route('/csm-feedback')
@admin_required
def csm_feedback():
    """Client Satisfaction Measurement - View submitted feedback"""
    # Get all CSM feedback
    all_feedback = CSMFeedback.query.order_by(CSMFeedback.created_at.desc()).all()
    
    # Calculate summary statistics
    total_feedback = len(all_feedback)
    avg_service_rating = db.session.query(db.func.avg(CSMFeedback.service_rating)).scalar() or 0
    avg_staff_rating = db.session.query(db.func.avg(CSMFeedback.staff_rating)).scalar() or 0
    avg_timeliness_rating = db.session.query(db.func.avg(CSMFeedback.timeliness_rating)).scalar() or 0
    avg_overall = db.session.query(db.func.avg(CSMFeedback.overall_rating)).scalar() or 0
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/csm_feedback.html',
                         all_feedback=all_feedback,
                         total_feedback=total_feedback,
                         avg_service_rating=round(avg_service_rating, 2),
                         avg_staff_rating=round(avg_staff_rating, 2),
                         avg_timeliness_rating=round(avg_timeliness_rating, 2),
                         avg_overall=round(avg_overall, 2),
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/csm-feedback/add/<request_type>/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def add_csm_feedback(request_type, request_id):
    """Input CSM Feedback from Client"""
    if request_type == 'vehicle':
        req = VehicleRequest.query.get_or_404(request_id)
    elif request_type == 'facility':
        req = FacilityRequest.query.get_or_404(request_id)
    else:
        flash('Invalid request type', 'error')
        return redirect(url_for('secretary.release_requests'))
    
    # Check if feedback already exists
    existing_feedback = CSMFeedback.query.filter_by(
        request_type=request_type + '_request',
        request_id=request_id
    ).first()
    
    if request.method == 'POST':
        try:
            if existing_feedback:
                # Update existing feedback
                feedback = existing_feedback
            else:
                # Create new feedback
                feedback = CSMFeedback(
                    request_type=request_type + '_request',
                    request_id=request_id,
                    citizen_id=req.citizen_id
                )
                db.session.add(feedback)
            
            feedback.service_rating = int(request.form.get('service_rating'))
            feedback.staff_rating = int(request.form.get('staff_rating'))
            feedback.timeliness_rating = int(request.form.get('timeliness_rating'))
            feedback.comments = request.form.get('comments', '')
            feedback.overall_rating = feedback.calculate_overall_rating()
            
            db.session.commit()
            flash('CSM feedback recorded successfully!', 'success')
            return redirect(url_for('secretary.csm_feedback'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error recording feedback: {str(e)}', 'error')
            return redirect(request.url)
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/add_csm_feedback.html',
                         request=req,
                         request_type=request_type,
                         existing_feedback=existing_feedback,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/csm-feedback/summary')
@admin_required
def csm_summary():
    """Generate CSM Summary Report"""
    # Get all feedback
    all_feedback = CSMFeedback.query.all()
    
    # Calculate statistics
    total_feedback = len(all_feedback)
    avg_service = db.session.query(db.func.avg(CSMFeedback.service_rating)).scalar() or 0
    avg_staff = db.session.query(db.func.avg(CSMFeedback.staff_rating)).scalar() or 0
    avg_timeliness = db.session.query(db.func.avg(CSMFeedback.timeliness_rating)).scalar() or 0
    avg_overall = db.session.query(db.func.avg(CSMFeedback.overall_rating)).scalar() or 0
    
    # Group by request type
    vehicle_feedback = CSMFeedback.query.filter_by(request_type='vehicle_request').all()
    facility_feedback = CSMFeedback.query.filter_by(request_type='facility_request').all()
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/csm_summary.html',
                         total_feedback=total_feedback,
                         avg_service=round(avg_service, 2),
                         avg_staff=round(avg_staff, 2),
                         avg_timeliness=round(avg_timeliness, 2),
                         avg_overall=round(avg_overall, 2),
                         vehicle_feedback=vehicle_feedback,
                         facility_feedback=facility_feedback,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

# ============================================================================
# 5. NOTIFICATIONS (Handled by NotificationManager)
# ============================================================================

# Notification routes are handled through the NotificationManager utility
# The secretary can view notifications through the dashboard

# ============================================================================
# DOCUMENT VIEWING AND APPROVAL ROUTES (Legacy - kept for compatibility)
# ============================================================================

@secretary_bp.route('/view-document/<int:request_id>/<document_type>')
@admin_required
def view_document(request_id, document_type):
    """View uploaded documents"""
    from flask import current_app, send_from_directory
    
    # Try vehicle request first
    vehicle_request = VehicleRequest.query.get(request_id)
    if vehicle_request:
        filename = None
        upload_folder_name = 'vehicle_requests'
        
        if document_type == 'indigency_cert':
            filename = vehicle_request.indigency_cert_filename
        elif document_type == 'request_letter':
            filename = vehicle_request.request_letter_filename
        
        if filename:
            upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', upload_folder_name)
            try:
                return send_from_directory(upload_folder, filename)
            except Exception as e:
                flash(f'Error viewing document: {str(e)}', 'error')
                return redirect(url_for('secretary.manage_requests'))
    
    # Try facility request
    facility_request = FacilityRequest.query.get(request_id)
    if facility_request:
        filename = None
        upload_folder_name = 'facility_requests'
        
        if document_type == 'request_letter':
            filename = facility_request.request_letter_filename
        
        if filename:
            upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', upload_folder_name)
            try:
                return send_from_directory(upload_folder, filename)
            except Exception as e:
                flash(f'Error viewing document: {str(e)}', 'error')
                return redirect(url_for('secretary.manage_requests'))
    
    flash(f'{document_type.replace("_", " ").title()} not found for this request.', 'error')
    return redirect(url_for('secretary.manage_requests'))

@secretary_bp.route('/view-all-documents/<int:request_id>')
@admin_required
def view_all_documents(request_id):
    """View all documents for a vehicle request"""
    # Get the vehicle request and refresh from database to ensure latest data
    vehicle_request = VehicleRequest.query.get_or_404(request_id)
    # Refresh the object to get latest data from database
    db.session.refresh(vehicle_request)
    citizen = Citizen.query.get(vehicle_request.citizen_id) if vehicle_request.citizen_id else None
    
    # Get filenames directly from the request object (ensures we have the latest data)
    # Check both the documents dict and the request object in template as fallback
    request_letter = vehicle_request.request_letter_filename if vehicle_request.request_letter_filename else None
    indigency_cert = vehicle_request.indigency_cert_filename if vehicle_request.indigency_cert_filename else None
    
    documents = {
        'request_letter': request_letter,
        'indigency_cert': indigency_cert
    }
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/view_documents.html',
                         title='View Request Documents',
                         request=vehicle_request,
                         citizen=citizen,
                         documents=documents,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/view-facility-documents/<int:request_id>')
@admin_required
def view_facility_documents(request_id):
    """View all documents for a facility request"""
    facility_request = FacilityRequest.query.get_or_404(request_id)
    citizen = Citizen.query.get(facility_request.citizen_id) if facility_request.citizen_id else None
    
    documents = {
        'request_letter': facility_request.request_letter_filename
    }
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/view_facility_documents.html',
                         title='View Facility Request Documents',
                         request=facility_request,
                         citizen=citizen,
                         documents=documents,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)


def _fmt_req_date_vehicle(vr):
    if vr.requested_date:
        s = vr.requested_date.strftime('%B %d, %Y')
        if vr.requested_time:
            s += ' at ' + vr.requested_time.strftime('%I:%M %p')
        return s
    if vr.submitted_date:
        return vr.submitted_date.strftime('%B %d, %Y at %I:%M %p')
    return 'N/A'


def _vehicle_table_status_label(status):
    """Secretary Vehicle Requests list / badges (UI labels)."""
    s = (status or '').lower().strip()
    if s == 'pending':
        return 'For Verification'
    if s == 'under_review':
        return 'With Municipal Admin'
    if s == 'ma_approved':
        return 'Approved (MA)'
    if s == 'approved':
        return 'Forwarded to MHO'
    if s == 'scheduled':
        return 'Scheduled'
    if s == 'in_transit':
        return 'Dispatched'
    if s == 'completed':
        return 'Completed'
    if s == 'rejected':
        return 'Cancelled'
    if s == 'cancelled':
        return 'Cancelled'
    if s == 'no_show':
        return 'No Show'
    return (status or '—').replace('_', ' ').title()


def _fmt_req_date_facility(fr):
    if fr.requested_date:
        s = fr.requested_date.strftime('%B %d, %Y')
        if fr.requested_time:
            s += ' at ' + fr.requested_time.strftime('%I:%M %p')
        return s
    if fr.submitted_date:
        return fr.submitted_date.strftime('%B %d, %Y at %I:%M %p')
    return 'N/A'


@secretary_bp.route('/vehicle-requests/documents-detail/<int:request_id>')
@admin_required
def vehicle_request_documents_detail_json(request_id):
    """JSON for Verification Center modal (vehicle documents)."""
    vr = VehicleRequest.query.get_or_404(request_id)
    db.session.refresh(vr)
    citizen = Citizen.query.get(vr.citizen_id) if vr.citizen_id else None

    request_letter = vr.request_letter_filename
    indigency = vr.indigency_cert_filename
    is_ambulance = (vr.vehicle_type or '').lower() == 'ambulance'

    has_rl = bool(request_letter)
    has_ind = bool(indigency)
    all_ok = has_rl and (has_ind or not is_ambulance)

    missing_parts = []
    if not has_rl:
        missing_parts.append('Request Letter is missing.')
    if is_ambulance and not has_ind:
        missing_parts.append('Certificate of Indigency is missing.')

    name = citizen.get_full_name() if citizen else (vr.requester_name or 'Unknown')
    email = citizen.email if citizen else 'N/A'
    phone = citizen.phone_number if citizen else (vr.contact_number or 'None')
    address = citizen.get_full_address() if citizen else ''
    barangay = ''
    if citizen and getattr(citizen, 'barangay', None):
        barangay = f"Brgy. {citizen.barangay}"
    elif citizen:
        barangay = '—'

    yr = vr.submitted_date.year if vr.submitted_date else None
    vr_id_display = f"VR-{yr if yr else '----'}-{vr.id:04d}"

    purpose_summary = (
        (vr.illness_description or vr.purpose or '—')
        if is_ambulance
        else (vr.purpose or vr.destination or '—')
    )

    st = (vr.status or '').lower()
    return jsonify({
        'success': True,
        'kind': 'vehicle',
        'id': vr.id,
        'status': vr.status,
        'status_display': _vehicle_table_status_label(vr.status),
        'vr_id_display': vr_id_display,
        'citizen_name': name,
        'citizen_email': email or 'N/A',
        'citizen_phone': phone if phone is not None else 'None',
        'citizen_barangay': barangay or '—',
        'citizen_address': address,
        'vehicle_type': (vr.vehicle_type or '').replace('_', ' ').title(),
        'destination': vr.destination or 'N/A',
        'patient_name': vr.patient_name or '',
        'illness_description': vr.illness_description or '',
        'purpose_summary': purpose_summary,
        'requested_date_display': _fmt_req_date_vehicle(vr),
        'status_title': (vr.status or '').replace('_', ' ').title(),
        'request_letter_filename': request_letter,
        'indigency_filename': indigency,
        'request_letter_url': url_for('secretary.view_document', request_id=vr.id, document_type='request_letter') if request_letter else None,
        'indigency_url': url_for('secretary.view_document', request_id=vr.id, document_type='indigency_cert') if indigency else None,
        'is_ambulance': is_ambulance,
        'all_docs_ok': all_ok,
        'verification_message': ' '.join(missing_parts) if missing_parts else 'All required documents submitted.',
        'can_verify': st == 'pending',
        'can_forward_mho': False,
        'can_reject': st in ('pending', 'under_review'),
    })


def _facility_request_availability_for_secretary(fr):
    """
    Returns dict with available (bool) and message (str).
    Uses facility catalog flags when present, then detects overlapping requests
    (same facility_type, pending / under_review / approved).
    """
    if not fr.requested_date or fr.requested_time is None:
        return {
            'available': False,
            'message': 'Cannot check availability: this request has no date or time on file.',
        }

    fac = None
    try:
        fac = Facility.query.filter_by(facility_type=fr.facility_type).first()
    except (OperationalError, ProgrammingError) as e:
        current_app.logger.warning('Facility catalog unavailable for availability check: %s', e)
    except Exception as e:
        current_app.logger.warning('Facility catalog lookup failed: %s', e)

    if fac:
        try:
            if getattr(fac, 'is_active', True) is False:
                return {'available': False, 'message': 'Not available: this facility is inactive in the catalog.'}
            if getattr(fac, 'is_available', True) is False:
                return {'available': False, 'message': 'Not available: this facility is marked unavailable in the catalog.'}
        except Exception:
            pass

    requested_start = datetime.combine(fr.requested_date, fr.requested_time)
    requested_end = requested_start + timedelta(hours=fr.duration_hours or 4)

    others = FacilityRequest.query.filter(
        FacilityRequest.facility_type == fr.facility_type,
        FacilityRequest.id != fr.id,
        FacilityRequest.status.in_(['pending', 'under_review', 'approved']),
    ).all()

    for req in others:
        if not req.requested_date or req.requested_time is None:
            continue
        rs = datetime.combine(req.requested_date, req.requested_time)
        re_end = rs + timedelta(hours=req.duration_hours or 4)
        if requested_start < re_end and requested_end > rs:
            st = (req.status or '').replace('_', ' ')
            y = req.submitted_date.year if req.submitted_date else None
            ref = f'FR-{y or "----"}-{req.id:04d}' if y else f'request #{req.id}'
            return {
                'available': False,
                'message': (
                    f'Not available: overlaps with {ref} ({st}) on '
                    f'{req.requested_date.strftime("%b %d, %Y")} at {req.requested_time.strftime("%I:%M %p")}.'
                ),
            }

    return {
        'available': True,
        'message': 'Available: no conflicting bookings for this facility type, date, and time.',
    }


@secretary_bp.route('/facility-requests/check-availability/<int:request_id>', methods=['GET'])
@admin_required
def facility_request_check_availability(request_id):
    """JSON: whether the requested slot appears free (secretary Check Availability)."""
    fr = FacilityRequest.query.get(request_id)
    if fr is None:
        return jsonify({'success': False, 'available': False, 'message': 'Facility request not found.'}), 404
    try:
        result = _facility_request_availability_for_secretary(fr)
        return jsonify({'success': True, **result})
    except Exception as e:
        current_app.logger.exception('facility_request_check_availability failed')
        return jsonify({
            'success': False,
            'available': False,
            'message': 'Could not check availability due to a server error. Please try again or contact support.',
        }), 500


@secretary_bp.route('/facility-requests/documents-detail/<int:request_id>')
@admin_required
def facility_request_documents_detail_json(request_id):
    """JSON for Verification Center modal (facility documents)."""
    fr = FacilityRequest.query.get_or_404(request_id)
    citizen = Citizen.query.get(fr.citizen_id) if fr.citizen_id else None

    rl = fr.request_letter_filename
    all_ok = bool(rl)
    name = citizen.get_full_name() if citizen else (fr.requester_name or 'Unknown')
    email = citizen.email if citizen else 'N/A'
    phone = citizen.phone_number if citizen else (fr.contact_number or 'None')
    address = citizen.get_full_address() if citizen else ''

    return jsonify({
        'kind': 'facility',
        'id': fr.id,
        'status': fr.status,
        'citizen_name': name,
        'citizen_email': email or 'N/A',
        'citizen_phone': phone if phone is not None else 'None',
        'citizen_address': address,
        'facility_type': (fr.facility_type or 'General').replace('_', ' ').title(),
        'purpose': fr.purpose or 'N/A',
        'requested_date_display': _fmt_req_date_facility(fr),
        'duration_hours': fr.duration_hours,
        'status_title': (fr.status or '').replace('_', ' ').title(),
        'request_letter_filename': rl,
        'request_letter_url': url_for('secretary.view_document', request_id=fr.id, document_type='request_letter') if rl else None,
        'all_docs_ok': all_ok,
        'verification_message': 'All required documents submitted.' if all_ok else 'Request Letter is missing.',
    })


@secretary_bp.route('/view-complaint-documents/<int:complaint_id>')
@admin_required
def view_complaint_documents(complaint_id):
    """View all documents/photos for a complaint"""
    complaint = Complaint.query.get_or_404(complaint_id)
    citizen = Citizen.query.get(complaint.citizen_id) if complaint.citizen_id else None
    
    documents = {
        'photo': complaint.photo_filename
    }
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/view_complaint_documents.html',
                         title='View Complaint Documents',
                         complaint=complaint,
                         citizen=citizen,
                         documents=documents,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/approve-vehicle/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def approve_vehicle_request(request_id):
    """Approve vehicle request (Legacy route - kept for compatibility)"""
    vehicle_request = VehicleRequest.query.get_or_404(request_id)
    
    if request.method == 'POST':
        flash(
            'Municipal Administrator approves vehicle requests and forwards them to MHO. Use Vehicle Requests under Municipal Admin.',
            'info',
        )
        return redirect(url_for('secretary.vehicle_requests'))
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/approve_vehicle.html',
                         title='Approve Vehicle Request',
                         request=vehicle_request,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/approve-facility/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def approve_facility_request(request_id):
    """Approve facility request (Legacy route - kept for compatibility)"""
    facility_request = FacilityRequest.query.get_or_404(request_id)
        
    if request.method == 'POST':
        facility_request.status = 'approved'
        facility_request.approved_date = datetime.utcnow()
        facility_request.assigned_to = current_user.id
        facility_request.admin_notes = request.form.get('admin_notes', '')
        facility_request.fees = request.form.get('fees', '')
        
        db.session.commit()
        
        NotificationManager.create_notification(
            citizen_id=facility_request.citizen_id,
            title='Facility Request Approved',
            message=f'Your {facility_request.facility_type.replace("_", " ").title()} request has been approved.',
            notification_type='facility_request',
            priority='high',
            related_id=facility_request.id
        )
        
        flash('Facility request approved successfully!', 'success')
        return redirect(url_for('secretary.facility_requests'))
    
    return redirect(url_for('secretary.view_facility_documents', request_id=request_id))

@secretary_bp.route('/reject-vehicle/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def reject_vehicle_request(request_id):
    """Reject vehicle request"""
    vehicle_request = VehicleRequest.query.get_or_404(request_id)
    
    if request.method == 'POST':
        rejection_reason = request.form.get('rejection_reason', '')
        
        if not rejection_reason:
            flash('Please provide a rejection reason.', 'error')
            return redirect(request.url)
        
        vehicle_request.status = 'rejected'
        vehicle_request.approved_date = datetime.utcnow()
        vehicle_request.assigned_to = current_user.id
        vehicle_request.rejection_reason = rejection_reason
        vehicle_request.admin_notes = request.form.get('admin_notes', '')
        
        db.session.commit()
        
        NotificationManager.create_notification(
            citizen_id=vehicle_request.citizen_id,
            title='Vehicle Request Rejected',
            message=f'Your {vehicle_request.vehicle_type.replace("_", " ").title()} request has been rejected. Reason: {rejection_reason}',
            notification_type='vehicle_request',
            priority='normal',
            related_id=vehicle_request.id
        )
        
        flash('Vehicle request rejected.', 'info')
        return redirect(url_for('secretary.manage_requests', type='vehicle', status='all'))
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/reject_vehicle.html',
                         title='Reject Vehicle Request',
                         request=vehicle_request,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

@secretary_bp.route('/reject-facility/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def reject_facility_request(request_id):
    """Reject facility request"""
    facility_request = FacilityRequest.query.get_or_404(request_id)
    
    if request.method == 'POST':
        rejection_reason = request.form.get('rejection_reason', '')
        
        if not rejection_reason:
            flash('Please provide a rejection reason.', 'error')
            return redirect(request.url)
        
        facility_request.status = 'rejected'
        facility_request.approved_date = datetime.utcnow()
        facility_request.assigned_to = current_user.id
        facility_request.rejection_reason = rejection_reason
        facility_request.admin_notes = request.form.get('admin_notes', '')
        
        db.session.commit()
        
        NotificationManager.create_notification(
            citizen_id=facility_request.citizen_id,
            title='Facility Request Rejected',
            message=f'Your {facility_request.facility_type.replace("_", " ").title()} request has been rejected. Reason: {rejection_reason}',
            notification_type='facility_request',
            priority='normal',
            related_id=facility_request.id
        )
        
        flash('Facility request rejected.', 'info')
        return redirect(url_for('secretary.facility_requests'))
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/reject_facility.html',
                         title='Reject Facility Request',
                         request=facility_request,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)

# ============================================================================
# 5. MANAGE REQUESTS (APPROVALS) - VERIFY AND FORWARD TO ADMIN
# ============================================================================

@secretary_bp.route('/manage-requests')
@admin_required
def manage_requests():
    """Verification Center - Verify and forward to Municipal Admin (Facility, Vehicle, Marriage)"""
    status_filter = request.args.get('status', 'pending')
    request_type = request.args.get('type', 'facility')  # facility, vehicle, clearance, marriage (no 'all')
    
    # Redirect "all" to facility so only one type is shown per page
    if request_type == 'all' or request_type not in ('vehicle', 'facility', 'clearance', 'marriage', 'complaint'):
        return redirect(url_for('secretary.manage_requests', status=status_filter, type='facility'))
    
    # Get sidebar counts
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    pending_clearances = MayorsClearance.query.filter_by(status='submitted').count()
    try:
        pending_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'submitted'}
        ).scalar() or 0
    except Exception:
        pending_marriages = 0
    
    # Build query based on type (with pagination)
    page = request.args.get('page', 1, type=int)
    per_page = 5
    if request_type == 'vehicle':
        per_page = 12
        search_q = (request.args.get('q') or '').strip()
        date_from_s = (request.args.get('date_from') or '').strip()
        date_to_s = (request.args.get('date_to') or '').strip()

        total_requests = VehicleRequest.query.count()
        for_verification_count = VehicleRequest.query.filter_by(status='pending').count()
        forwarded_count = VehicleRequest.query.filter(
            VehicleRequest.status.in_(['under_review', 'ma_approved', 'approved'])
        ).count()
        scheduled_count = VehicleRequest.query.filter_by(status='scheduled').count()
        completed_count = VehicleRequest.query.filter_by(status='completed').count()
        cancelled_count = VehicleRequest.query.filter(
            VehicleRequest.status.in_(['rejected', 'cancelled', 'no_show'])
        ).count()

        query = VehicleRequest.query
        if search_q:
            like = f'%{search_q}%'
            query = query.filter(
                or_(
                    VehicleRequest.requester_name.ilike(like),
                    VehicleRequest.patient_name.ilike(like),
                    VehicleRequest.purpose.ilike(like),
                    VehicleRequest.illness_description.ilike(like),
                    VehicleRequest.destination.ilike(like),
                    db.cast(VehicleRequest.id, db.String).ilike(like),
                )
            )
        if date_from_s:
            try:
                df = datetime.strptime(date_from_s, '%Y-%m-%d').date()
                query = query.filter(VehicleRequest.requested_date >= df)
            except ValueError:
                pass
        if date_to_s:
            try:
                dt_end = datetime.strptime(date_to_s, '%Y-%m-%d').date()
                query = query.filter(VehicleRequest.requested_date <= dt_end)
            except ValueError:
                pass

        ui_status = (status_filter or 'all').lower()
        # UI labels: Submitted → pending; Forward To admin → under_review; Approve → approved; Completed → completed
        if ui_status in ('submitted', 'for_verification', 'pending'):
            query = query.filter_by(status='pending')
            ui_status = 'submitted'
        elif ui_status in ('forward_to_admin', 'forwarded'):
            query = query.filter_by(status='under_review')
            ui_status = 'forward_to_admin'
        elif ui_status in ('approve', 'approved'):
            query = query.filter(VehicleRequest.status.in_(['ma_approved', 'approved']))
            ui_status = 'approve'
        elif ui_status == 'completed':
            query = query.filter_by(status='completed')
        elif ui_status == 'all':
            pass
        else:
            ui_status = 'all'

        pagination = query.order_by(VehicleRequest.submitted_date.desc()).paginate(page=page, per_page=per_page)
        return render_template(
            'admin/dashboards/secretary/vehicle_requests_list.html',
            vehicle_requests=pagination.items,
            vehicle_pagination=pagination,
            current_status=ui_status,
            search_q=search_q,
            date_from=date_from_s,
            date_to=date_to_s,
            total_requests=total_requests,
            for_verification_count=for_verification_count,
            forwarded_count=forwarded_count,
            scheduled_count=scheduled_count,
            completed_count=completed_count,
            cancelled_count=cancelled_count,
            current_type=request_type,
            pending_vehicle_requests=pending_vehicle_requests,
            pending_facility_requests=pending_facility_requests,
            pending_clearances=pending_clearances,
            pending_marriages=pending_marriages,
        )
    elif request_type == 'facility':
        search_q = (request.args.get('q') or '').strip()
        date_from_s = (request.args.get('date_from') or '').strip()
        date_to_s = (request.args.get('date_to') or '').strip()
        facility_type_filter = (request.args.get('facility_type') or 'all').strip().lower()

        # Summary cards
        total_requests = FacilityRequest.query.count()
        for_verification_count = FacilityRequest.query.filter_by(status='pending').count()
        under_review_count = FacilityRequest.query.filter_by(status='under_review').count()
        approved_count = FacilityRequest.query.filter_by(status='approved').count()
        released_count = FacilityRequest.query.filter(FacilityRequest.status.in_(['completed', 'released'])).count()

        # Build filtered query
        query = FacilityRequest.query
        if search_q:
            like = f'%{search_q}%'
            query = query.filter(
                or_(
                    FacilityRequest.requester_name.ilike(like),
                    FacilityRequest.purpose.ilike(like),
                    db.cast(FacilityRequest.id, db.String).ilike(like),
                )
            )
        if facility_type_filter and facility_type_filter != 'all':
            query = query.filter(db.func.lower(FacilityRequest.facility_type) == facility_type_filter)
        if date_from_s:
            try:
                df = datetime.strptime(date_from_s, '%Y-%m-%d').date()
                query = query.filter(db.func.date(FacilityRequest.requested_date) >= df)
            except ValueError:
                pass
        if date_to_s:
            try:
                dt_end = datetime.strptime(date_to_s, '%Y-%m-%d').date()
                query = query.filter(db.func.date(FacilityRequest.requested_date) <= dt_end)
            except ValueError:
                pass

        ui_status = (status_filter or 'all').lower()
        if ui_status in ('for_verification', 'pending'):
            query = query.filter_by(status='pending')
            ui_status = 'for_verification'
        elif ui_status in ('under_review',):
            query = query.filter_by(status='under_review')
        elif ui_status in ('approved',):
            query = query.filter_by(status='approved')
        elif ui_status in ('released', 'completed'):
            query = query.filter(FacilityRequest.status.in_(['completed', 'released']))
            ui_status = 'released'
        else:
            ui_status = 'all'

        pagination = query.order_by(FacilityRequest.submitted_date.desc()).paginate(page=page, per_page=per_page)
        return render_template(
            'admin/dashboards/secretary/facility_requests_list.html',
            facility_requests=pagination.items,
            facility_pagination=pagination,
            current_status=ui_status,
            search_q=search_q,
            date_from=date_from_s,
            date_to=date_to_s,
            current_facility_type=facility_type_filter,
            total_requests=total_requests,
            for_verification_count=for_verification_count,
            under_review_count=under_review_count,
            approved_count=approved_count,
            released_count=released_count,
            current_type=request_type,
            pending_vehicle_requests=pending_vehicle_requests,
            pending_facility_requests=pending_facility_requests,
            pending_clearances=pending_clearances,
            pending_marriages=pending_marriages,
        )
    elif request_type == 'clearance':
        query = MayorsClearance.query
        # Map 'pending' filter to 'submitted' status for clearances
        if status_filter == 'pending' or status_filter == 'all':
            query = query.filter_by(status='submitted')
        elif status_filter:
            query = query.filter_by(status=status_filter)
        requests_list = query.order_by(db.desc('submitted_date')).all()
        return render_template('admin/dashboards/secretary/approvals.html', 
                             clearance_requests=requests_list,
                             current_status=status_filter,
                             current_type=request_type,
                             pending_vehicle_requests=pending_vehicle_requests,
                             pending_facility_requests=pending_facility_requests,
                             pending_clearances=pending_clearances,
                             pending_marriages=pending_marriages)
    elif request_type == 'marriage':
        # Map 'pending' filter to 'submitted' status for marriage applications
        try:
            if status_filter == 'pending' or status_filter == 'all':
                applications = MarriageApplication.query.filter_by(status='submitted').order_by(db.desc('submitted_date')).all()
            elif status_filter:
                applications = MarriageApplication.query.filter_by(status=status_filter).order_by(db.desc('submitted_date')).all()
            else:
                applications = MarriageApplication.query.filter_by(status='submitted').order_by(db.desc('submitted_date')).all()
        except Exception:
            applications = []
        return render_template('admin/dashboards/secretary/approvals.html', 
                             marriage_requests=applications,
                             current_status=status_filter,
                             current_type=request_type,
                             pending_vehicle_requests=pending_vehicle_requests,
                             pending_facility_requests=pending_facility_requests,
                             pending_clearances=pending_clearances,
                             pending_marriages=pending_marriages)
    elif request_type == 'complaint':
        query = Complaint.query
        # Map 'pending' filter to 'submitted' status for complaints
        if status_filter == 'pending' or status_filter == 'all':
            query = query.filter_by(status='submitted')
        elif status_filter:
            query = query.filter_by(status=status_filter)
        requests_list = query.order_by(db.desc('submitted_date')).all()
        return render_template('admin/dashboards/secretary/approvals.html', 
                             complaint_requests=requests_list,
                             current_status=status_filter,
                             current_type=request_type,
                             pending_vehicle_requests=pending_vehicle_requests,
                             pending_facility_requests=pending_facility_requests,
                             pending_clearances=pending_clearances,
                             pending_marriages=pending_marriages)
    else:
        # complaint or other: redirect to facility
        return redirect(url_for('secretary.manage_requests', status=status_filter, type='facility'))

@secretary_bp.route('/complaints/verify/<int:complaint_id>', methods=['POST'])
@admin_required
def verify_complaint(complaint_id):
    """Verify and Forward Complaint to Municipal Admin"""
    try:
        complaint = Complaint.query.get_or_404(complaint_id)
        
        # Update status to under_investigation (verified and forwarded)
        complaint.status = 'under_investigation'
        
        # Notify municipal admins
        municipal_admins = User.query.filter_by(role='municipal_admin', is_active=True).all()
        for admin in municipal_admins:
            NotificationManager.create_notification(
                user_id=admin.id,
                title='Complaint Ready for Review',
                message=f'Complaint #{complaint.id} has been verified and is ready for review.',
                notification_type='complaint',
                related_id=complaint.id
            )
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=complaint.citizen_id,
            title='Complaint Verified',
            message='Your complaint has been verified and forwarded for review.',
            notification_type='complaint',
            related_id=complaint.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Complaint verified and forwarded successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

# ============================================================================
# MAYOR'S CLEARANCE ROUTES
# ============================================================================

@secretary_bp.route('/mayors-clearance')
@admin_required
def mayors_clearance_list():
    """List Mayor's Clearance requests with search, date range, and status filters."""
    ui_status = (request.args.get('status') or 'all').strip().lower()
    allowed_status = {
        'all', 'for_verification', 'submitted', 'verified', 'approved',
        'released', 'completed', 'rejected',
    }
    if ui_status not in allowed_status:
        ui_status = 'all'
    search_q = (request.args.get('q') or '').strip()
    date_from_s = (request.args.get('date_from') or '').strip()
    date_to_s = (request.args.get('date_to') or '').strip()

    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()

    total_mc = MayorsClearance.query.count()
    pending_clearances = MayorsClearance.query.filter_by(status='submitted').count()
    verified_clearances = MayorsClearance.query.filter_by(status='verified').count()
    approved_clearances = MayorsClearance.query.filter_by(status='approved').count()
    released_clearances = MayorsClearance.query.filter(
        MayorsClearance.status.in_(['completed', 'released'])
    ).count()

    query = MayorsClearance.query
    if search_q:
        like = f'%{search_q}%'
        query = query.filter(
            or_(
                MayorsClearance.request_id.ilike(like),
                MayorsClearance.requester_name.ilike(like),
                MayorsClearance.contact_number.ilike(like),
            )
        )
    if date_from_s:
        try:
            df = datetime.strptime(date_from_s, '%Y-%m-%d').date()
            query = query.filter(db.func.date(MayorsClearance.submitted_date) >= df)
        except ValueError:
            pass
    if date_to_s:
        try:
            dt_end = datetime.strptime(date_to_s, '%Y-%m-%d').date()
            query = query.filter(db.func.date(MayorsClearance.submitted_date) <= dt_end)
        except ValueError:
            pass

    if ui_status == 'all':
        pass
    elif ui_status in ('for_verification', 'submitted'):
        query = query.filter_by(status='submitted')
    elif ui_status in ('released', 'completed'):
        query = query.filter(MayorsClearance.status.in_(['completed', 'released']))
    elif ui_status in ('verified', 'approved', 'rejected'):
        query = query.filter_by(status=ui_status)

    page = request.args.get('page', 1, type=int)
    per_page = 5
    pagination = query.order_by(MayorsClearance.submitted_date.desc()).paginate(page=page, per_page=per_page)
    clearances = pagination.items

    return render_template(
        'admin/dashboards/secretary/mayors_clearance_list.html',
        clearances=clearances,
        pagination=pagination,
        current_status=ui_status,
        search_q=search_q,
        date_from=date_from_s,
        date_to=date_to_s,
        pending_vehicle_requests=pending_vehicle_requests,
        pending_facility_requests=pending_facility_requests,
        pending_clearances=pending_clearances,
        verified_clearances=verified_clearances,
        approved_clearances=approved_clearances,
        total_clearances=total_mc,
        released_clearances=released_clearances,
    )

@secretary_bp.route('/mayors-clearance/view/<int:clearance_id>')
@admin_required
def view_mayors_clearance(clearance_id):
    """View Mayor's Clearance request details"""
    clearance = MayorsClearance.query.get_or_404(clearance_id)
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    pending_clearances = MayorsClearance.query.filter_by(status='submitted').count()
    
    return render_template('admin/dashboards/secretary/view_mayors_clearance.html',
                         clearance=clearance,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests,
                         pending_clearances=pending_clearances)


@secretary_bp.route('/mayors-clearance/detail/<int:clearance_id>')
@admin_required
def mayors_clearance_detail_json(clearance_id):
    """JSON payload for list-page modal (same data as view page)."""
    clearance = MayorsClearance.query.get_or_404(clearance_id)

    def doc_url(filename):
        if not filename:
            return None
        return url_for('static', filename=f'uploads/mayors_clearance/{filename}')

    all_ok = bool(
        clearance.police_clearance_filename
        and clearance.barangay_clearance_filename
        and clearance.official_receipt_filename
    )

    citizen = clearance.citizen
    addr = citizen.get_full_address() if citizen else ''
    brgy = (citizen.barangay or '') if citizen else ''

    return jsonify({
        'id': clearance.id,
        'request_id': clearance.request_id,
        'status': clearance.status,
        'requester_name': clearance.requester_name or '',
        'contact_number': clearance.contact_number or '',
        'purpose': (clearance.purpose or '').strip() or None,
        'address': addr,
        'barangay': brgy,
        'submitted_date': clearance.submitted_date.strftime('%Y-%m-%d %H:%M') if clearance.submitted_date else None,
        'police_clearance_filename': clearance.police_clearance_filename,
        'barangay_clearance_filename': clearance.barangay_clearance_filename,
        'official_receipt_filename': clearance.official_receipt_filename,
        'police_url': doc_url(clearance.police_clearance_filename),
        'barangay_url': doc_url(clearance.barangay_clearance_filename),
        'receipt_url': doc_url(clearance.official_receipt_filename),
        'all_docs_ok': all_ok,
        'rejection_reason': clearance.rejection_reason or None,
    })


@secretary_bp.route('/mayors-clearance/verify/<int:clearance_id>', methods=['POST'])
@admin_required
def verify_mayors_clearance(clearance_id):
    """Verify Mayor's Clearance documents"""
    try:
        clearance = MayorsClearance.query.get_or_404(clearance_id)
        
        # Check document completeness
        has_police = clearance.police_clearance_filename is not None
        has_barangay = clearance.barangay_clearance_filename is not None
        has_receipt = clearance.official_receipt_filename is not None
        
        if not has_police or not has_barangay or not has_receipt:
            return jsonify({
                'success': False,
                'message': 'Missing required documents. Please ensure all documents (Police Clearance, Barangay Clearance, Official Receipt) are uploaded.'
            }), 400
        
        # Update status to verified
        clearance.status = 'verified'
        clearance.verified_date = datetime.utcnow()
        clearance.verified_by = current_user.id
        clearance.verification_notes = f"Verified by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        
        # Notify Mayor/Admin
        admins = User.query.filter_by(role='municipal_admin', is_active=True).all()
        for admin in admins:
            NotificationManager.create_notification(
                user_id=admin.id,
                title='Mayor\'s Clearance Ready for Approval',
                message=f'Mayor\'s Clearance request {clearance.request_id} has been verified and is ready for approval.',
                notification_type='mayors_clearance',
                priority='high',
                related_id=clearance.id
            )
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=clearance.citizen_id,
            title='Mayor\'s Clearance Verified',
            message=f'Your Mayor\'s Clearance request ({clearance.request_id}) has been verified and forwarded for approval.',
            notification_type='mayors_clearance',
            priority='normal',
            related_id=clearance.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Mayor\'s Clearance verified and forwarded successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@secretary_bp.route('/mayors-clearance/reject/<int:clearance_id>', methods=['POST'])
@admin_required
def reject_mayors_clearance(clearance_id):
    """Reject Mayor's Clearance request (incomplete documents)"""
    try:
        clearance = MayorsClearance.query.get_or_404(clearance_id)
        data = request.get_json()
        rejection_reason = data.get('rejection_reason', 'Documents incomplete or invalid')
        
        # Update status to rejected
        clearance.status = 'rejected'
        clearance.rejection_reason = rejection_reason
        clearance.verified_by = current_user.id
        clearance.verification_notes = f"Rejected by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=clearance.citizen_id,
            title='Mayor\'s Clearance Request Rejected',
            message=f'Your Mayor\'s Clearance request ({clearance.request_id}) was rejected. Reason: {rejection_reason}. Please re-upload missing requirements.',
            notification_type='mayors_clearance',
            priority='high',
            related_id=clearance.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Mayor\'s Clearance request rejected and citizen notified'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@secretary_bp.route('/mayors-clearance/release/<int:clearance_id>', methods=['POST'])
@admin_required
def release_mayors_clearance(clearance_id):
    """Release approved Mayor's Clearance"""
    try:
        clearance = MayorsClearance.query.get_or_404(clearance_id)
        
        if clearance.status != 'approved':
            return jsonify({
                'success': False,
                'message': 'Only approved clearances can be released.'
            }), 400
        
        # Update status to completed
        clearance.status = 'completed'
        clearance.completed_date = datetime.utcnow()
        clearance.released_by = current_user.id
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=clearance.citizen_id,
            title='Mayor\'s Clearance Ready for Pickup',
            message=f'Your Mayor\'s Clearance ({clearance.request_id}) is ready for pickup. Please visit the office to collect it and fill out the CSM form.',
            notification_type='mayors_clearance',
            priority='normal',
            related_id=clearance.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Mayor\'s Clearance released successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@secretary_bp.route('/mayors-clearance/approved')
@admin_required
def approved_mayors_clearance():
    """List approved Mayor's Clearance requests ready for release"""
    clearances = MayorsClearance.query.filter_by(status='approved').order_by(MayorsClearance.approved_date.desc()).all()
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    pending_clearances = MayorsClearance.query.filter_by(status='submitted').count()
    
    return render_template('admin/dashboards/secretary/approved_mayors_clearance.html',
                         clearances=clearances,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests,
                         pending_clearances=pending_clearances)

# ============================================================================
# MARRIAGE APPLICATION ROUTES
# ============================================================================

@secretary_bp.route('/marriage-applications')
@admin_required
def marriage_applications_list():
    """List all Marriage Applications with search/date/status filters."""
    status_filter = (request.args.get('status', 'all') or 'all').strip().lower()
    search_q = (request.args.get('q') or '').strip()
    date_from_s = (request.args.get('date_from') or '').strip()
    date_to_s = (request.args.get('date_to') or '').strip()
    
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    # Use raw SQL for counts to avoid loading all model columns
    try:
        total_applications = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application")
        ).scalar() or 0
        pending_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'submitted'}
        ).scalar() or 0
        under_review_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'under_review'}
        ).scalar() or 0
        scheduled_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'scheduled'}
        ).scalar() or 0
        paid_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'paid'}
        ).scalar() or 0
        solemnized_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'solemnized'}
        ).scalar() or 0
        completed_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'completed'}
        ).scalar() or 0
        released_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'released'}
        ).scalar() or 0
    except Exception:
        total_applications = 0
        pending_marriages = 0
        under_review_marriages = 0
        scheduled_marriages = 0
        paid_marriages = 0
        solemnized_marriages = 0
        completed_marriages = 0
        released_marriages = 0
    
    # UI summary mapping (align requested labels with existing workflow)
    for_verification_marriages = pending_marriages + under_review_marriages
    payment_pending_marriages = scheduled_marriages
    payment_verified_marriages = paid_marriages
    completed_bucket_marriages = solemnized_marriages + completed_marriages

    # For listing applications, we need the full model; use pagination
    page = request.args.get('page', 1, type=int)
    per_page = 5
    try:
        query = MarriageApplication.query
        if search_q:
            like = f'%{search_q}%'
            query = query.filter(
                or_(
                    MarriageApplication.request_id.ilike(like),
                    MarriageApplication.groom_name.ilike(like),
                    MarriageApplication.bride_name.ilike(like),
                )
            )
        if date_from_s:
            try:
                df = datetime.strptime(date_from_s, '%Y-%m-%d').date()
                query = query.filter(db.func.date(MarriageApplication.submitted_date) >= df)
            except ValueError:
                pass
        if date_to_s:
            try:
                dt_end = datetime.strptime(date_to_s, '%Y-%m-%d').date()
                query = query.filter(db.func.date(MarriageApplication.submitted_date) <= dt_end)
            except ValueError:
                pass

        # Map UI filter names to DB statuses
        if status_filter == 'all':
            pass
        elif status_filter == 'for_verification':
            query = query.filter(MarriageApplication.status.in_(['submitted', 'under_review']))
        elif status_filter == 'payment_pending':
            query = query.filter_by(status='scheduled')
        elif status_filter == 'payment_verified':
            query = query.filter_by(status='paid')
        elif status_filter == 'scheduled':
            query = query.filter_by(status='paid')
        elif status_filter == 'completed':
            query = query.filter(MarriageApplication.status.in_(['solemnized', 'completed']))
        elif status_filter in ('released', 'rejected', 'submitted', 'under_review', 'scheduled', 'paid', 'solemnized'):
            query = query.filter_by(status=status_filter)
        else:
            status_filter = 'all'

        pagination = query.order_by(MarriageApplication.submitted_date.desc()).paginate(page=page, per_page=per_page)
        applications = pagination.items
    except Exception:
        applications = []
        pagination = None
        flash('Database migration required. Please run RUN_THIS_MIGRATION.sql in phpMyAdmin.', 'warning')
    
    return render_template('admin/dashboards/secretary/marriage_applications_list.html',
                         applications=applications,
                         pagination=pagination,
                         current_status=status_filter,
                         search_q=search_q,
                         date_from=date_from_s,
                         date_to=date_to_s,
                         total_applications=total_applications,
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests,
                         pending_marriages=pending_marriages,
                         under_review_marriages=under_review_marriages,
                         scheduled_marriages=scheduled_marriages,
                         paid_marriages=paid_marriages,
                         solemnized_marriages=solemnized_marriages,
                         completed_marriages=completed_marriages,
                         released_marriages=released_marriages,
                         for_verification_marriages=for_verification_marriages,
                         payment_pending_marriages=payment_pending_marriages,
                         payment_verified_marriages=payment_verified_marriages,
                         completed_bucket_marriages=completed_bucket_marriages)

@secretary_bp.route('/marriage-applications/view/<int:application_id>')
@admin_required
def view_marriage_application(application_id):
    """Legacy URL: full-page detail removed; open requests from Marriage Application Requests."""
    flash('Open the application from Marriage Application Requests to view details and actions in the modal.', 'info')
    return redirect(url_for('secretary.marriage_applications_list'))


@secretary_bp.route('/marriage-applications/documents-detail/<int:application_id>')
@admin_required
def marriage_application_documents_detail_json(application_id):
    """JSON for Verification Center modal (marriage application)."""
    try:
        ma = MarriageApplication.query.get(application_id)
        if not ma:
            return jsonify({'success': False, 'message': 'Application not found.'}), 404
    except Exception:
        return jsonify({'success': False, 'message': 'Could not load marriage application.'}), 500

    def static_doc_url(filename):
        if not filename:
            return None
        return url_for('static', filename=f'uploads/marriage_applications/{filename}')

    has_license = bool(ma.marriage_license_filename)
    has_sponsors = bool(ma.sponsors_list_filename)
    docs_ok = has_license and has_sponsors

    if docs_ok:
        verification_message = (
            'Marriage License and List of Sponsors submitted. '
            'Official Receipt is uploaded after scheduling.'
        )
    else:
        parts = []
        if not has_license:
            parts.append('Marriage License is missing.')
        if not has_sponsors:
            parts.append('List of Sponsors is missing.')
        verification_message = ' '.join(parts)

    receipt_statuses = ('scheduled', 'paid', 'solemnized', 'released', 'completed')
    st = (ma.status or '').lower()
    if ma.official_receipt_filename:
        receipt_mode = 'has_file'
    elif st in receipt_statuses:
        receipt_mode = 'pending_upload'
    else:
        receipt_mode = 'after_scheduling'

    preferred_display = ma.preferred_wedding_date.strftime('%b %d, %Y') if ma.preferred_wedding_date else '—'
    if ma.scheduled_wedding_date:
        scheduled_display = ma.scheduled_wedding_date.strftime('%b %d, %Y')
        if ma.scheduled_wedding_time:
            scheduled_display += ' ' + ma.scheduled_wedding_time.strftime('%I:%M %p')
        if ma.wedding_venue:
            scheduled_display += '\n' + (ma.wedding_venue or '')
    else:
        scheduled_display = 'Not scheduled yet'

    submitted_meta = ''
    if ma.submitted_date:
        submitted_meta = 'Request submitted ' + ma.submitted_date.strftime('%b %d, %Y at %I:%M %p')

    return jsonify({
        'kind': 'marriage',
        'id': ma.id,
        'request_id': ma.request_id,
        'status': ma.status,
        'status_display': marriage_status_display(ma.status),
        'submitted_meta': submitted_meta,
        'groom_name': ma.groom_name,
        'groom_address': ma.groom_address,
        'bride_name': ma.bride_name,
        'bride_address': ma.bride_address,
        'contact_number': ma.contact_number,
        'preferred_wedding_display': preferred_display,
        'preferred_wedding_date_iso': ma.preferred_wedding_date.isoformat() if ma.preferred_wedding_date else '',
        'scheduled_display': scheduled_display,
        'scheduled_wedding_date_iso': ma.scheduled_wedding_date.isoformat() if ma.scheduled_wedding_date else '',
        'scheduled_wedding_time_hm': ma.scheduled_wedding_time.strftime('%H:%M') if ma.scheduled_wedding_time else '',
        'wedding_venue': ma.wedding_venue or '',
        'scheduling_notes': ma.scheduling_notes or '',
        'marriage_license_filename': ma.marriage_license_filename,
        'marriage_license_url': static_doc_url(ma.marriage_license_filename),
        'sponsors_list_filename': ma.sponsors_list_filename,
        'sponsors_list_url': static_doc_url(ma.sponsors_list_filename),
        'official_receipt_filename': ma.official_receipt_filename,
        'official_receipt_url': static_doc_url(ma.official_receipt_filename),
        'marriage_certificate_copy_filename': ma.marriage_certificate_copy_filename,
        'marriage_certificate_copy_url': static_doc_url(ma.marriage_certificate_copy_filename),
        'receipt_mode': receipt_mode,
        'docs_ok': docs_ok,
        'verification_message': verification_message,
        'rejection_reason': ma.rejection_reason or None,
    })


@secretary_bp.route('/marriage-applications/upload-certificate-copy/<int:application_id>', methods=['POST'])
@admin_required
def upload_marriage_certificate_copy(application_id):
    """Upload marriage certificate copy required before release."""
    try:
        try:
            application = MarriageApplication.query.get_or_404(application_id)
        except Exception:
            return jsonify({'success': False, 'message': 'Database migration required. Please run RUN_THIS_MIGRATION.sql in phpMyAdmin.'}), 500

        if application.status != 'solemnized':
            return jsonify({
                'success': False,
                'message': 'Certificate copy can only be uploaded for solemnized applications.'
            }), 400

        if 'certificate_copy' not in request.files:
            return jsonify({'success': False, 'message': 'Please choose a certificate file to upload.'}), 400

        file = request.files.get('certificate_copy')
        if not file or not file.filename:
            return jsonify({'success': False, 'message': 'Please choose a valid file.'}), 400

        filename = secure_filename(file.filename)
        if not filename:
            return jsonify({'success': False, 'message': 'Invalid file name.'}), 400

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"marriage_certificate_{timestamp}_{filename}"
        upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', 'marriage_applications')
        os.makedirs(upload_folder, exist_ok=True)
        file.save(os.path.join(upload_folder, filename))

        application.marriage_certificate_copy_filename = filename
        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'Marriage certificate copy uploaded successfully.',
            'filename': filename,
            'url': url_for('static', filename=f'uploads/marriage_applications/{filename}')
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@secretary_bp.route('/marriage-applications/review/<int:application_id>', methods=['POST'])
@admin_required
def review_marriage_application(application_id):
    """Step 1: Review Marriage Application documents (Under Review)"""
    try:
        try:
            application = MarriageApplication.query.get_or_404(application_id)
        except Exception:
            return jsonify({'success': False, 'message': 'Database migration required. Please run RUN_THIS_MIGRATION.sql in phpMyAdmin.'}), 500
        
        if application.status != 'submitted':
            return jsonify({
                'success': False,
                'message': 'Only submitted applications can be reviewed.'
            }), 400
        
        # Check document completeness (Official Receipt is uploaded by citizen after scheduling)
        has_license = application.marriage_license_filename is not None
        has_sponsors = application.sponsors_list_filename is not None
        
        if not has_license or not has_sponsors:
            return jsonify({
                'success': False,
                'message': 'Missing required documents. Please ensure Marriage License and List of Sponsors are uploaded.'
            }), 400
        
        # Update status to under_review
        application.status = 'under_review'
        application.under_review_date = datetime.utcnow()
        application.reviewed_by = current_user.id
        application.review_notes = f"Under review by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=application.citizen_id,
            title='Marriage Application Under Review',
            message=f'Your marriage application ({application.request_id}) is now under review by the Secretary.',
            notification_type='marriage_application',
            priority='normal',
            related_id=application.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Marriage application is now under review'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@secretary_bp.route('/marriage-applications/schedule/<int:application_id>', methods=['POST'])
@admin_required
def schedule_marriage_application(application_id):
    """Step 2: Schedule wedding after review (Scheduled)"""
    try:
        try:
            application = MarriageApplication.query.get_or_404(application_id)
        except Exception:
            return jsonify({'success': False, 'message': 'Database migration required. Please run RUN_THIS_MIGRATION.sql in phpMyAdmin.'}), 500
        
        # Get data from JSON request
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'Invalid request data'}), 400
        
        # Validate required fields
        scheduled_wedding_date = data.get('scheduled_wedding_date')
        scheduled_wedding_time = data.get('scheduled_wedding_time')
        wedding_venue = data.get('wedding_venue')
        scheduling_notes = data.get('scheduling_notes', '')
        
        if not scheduled_wedding_date or not scheduled_wedding_time or not wedding_venue:
            return jsonify({'success': False, 'message': 'Please fill in all required fields (Date, Time, and Venue)'}), 400
        
        # Parse date and time
        try:
            scheduled_date = datetime.strptime(scheduled_wedding_date, '%Y-%m-%d').date()
            # Handle time format - could be HH:MM or HH:MM:SS
            if ':' in scheduled_wedding_time:
                time_parts = scheduled_wedding_time.split(':')
                if len(time_parts) >= 2:
                    scheduled_time = datetime.strptime(f"{time_parts[0]}:{time_parts[1]}", '%H:%M').time()
                else:
                    return jsonify({'success': False, 'message': 'Invalid time format. Please use HH:MM format'}), 400
            else:
                return jsonify({'success': False, 'message': 'Invalid time format. Please use HH:MM format'}), 400
        except ValueError as e:
            return jsonify({'success': False, 'message': f'Invalid date or time format: {str(e)}. Date should be YYYY-MM-DD and time should be HH:MM'}), 400
        
        if application.status != 'under_review':
            return jsonify({
                'success': False,
                'message': 'Only applications under review can be scheduled.'
            }), 400
        
        # Update status to scheduled
        application.status = 'scheduled'
        application.scheduled_date = datetime.utcnow()
        application.scheduled_by = current_user.id
        application.scheduled_wedding_date = scheduled_date
        application.scheduled_wedding_time = scheduled_time
        application.wedding_venue = wedding_venue
        application.scheduling_notes = scheduling_notes
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=application.citizen_id,
            title='Marriage Application Scheduled',
            message=f'Your marriage application ({application.request_id}) has been scheduled for {application.scheduled_wedding_date.strftime("%B %d, %Y")} at {application.scheduled_wedding_time.strftime("%I:%M %p")} at {application.wedding_venue}. Please proceed with payment.',
            notification_type='marriage_application',
            priority='high',
            related_id=application.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Marriage application scheduled successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@secretary_bp.route('/marriage-applications/verify-payment/<int:application_id>', methods=['POST'])
@admin_required
def verify_payment_marriage(application_id):
    """Step 3: Verify payment (Paid) - Can be done by Secretary or Treasurer"""
    try:
        try:
            application = MarriageApplication.query.get_or_404(application_id)
        except Exception:
            return jsonify({'success': False, 'message': 'Database migration required. Please run RUN_THIS_MIGRATION.sql in phpMyAdmin.'}), 500
        
        if application.status != 'scheduled':
            return jsonify({
                'success': False,
                'message': 'Only scheduled applications can have payment verified.'
            }), 400
        
        # Check if official receipt exists
        if not application.official_receipt_filename:
            return jsonify({
                'success': False,
                'message': 'Official receipt not found. Please ensure payment receipt is uploaded.'
            }), 400
        
        # Update status to paid
        application.status = 'paid'
        application.paid_date = datetime.utcnow()
        application.payment_verified_by = current_user.id
        application.payment_notes = f"Payment verified by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}. Total: ₱1,600.00 (₱600 Filing + ₱1,000 Solemnization)"
        
        # Notify Mayor/Admin
        admins = User.query.filter_by(role='municipal_admin', is_active=True).all()
        for admin in admins:
            NotificationManager.create_notification(
                user_id=admin.id,
                title='Marriage Application Ready for Solemnization',
                message=f'Marriage application {application.request_id} has been scheduled and payment verified. Ready for solemnization on {application.scheduled_wedding_date.strftime("%B %d, %Y")} at {application.scheduled_wedding_time.strftime("%I:%M %p")}.',
                notification_type='marriage_application',
                priority='high',
                related_id=application.id
            )
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=application.citizen_id,
            title='Payment Verified',
            message=f'Payment for your marriage application ({application.request_id}) has been verified. Please attend the scheduled wedding on {application.scheduled_wedding_date.strftime("%B %d, %Y")} at {application.scheduled_wedding_time.strftime("%I:%M %p")}.',
            notification_type='marriage_application',
            priority='high',
            related_id=application.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Payment verified successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@secretary_bp.route('/marriage-applications/reject/<int:application_id>', methods=['POST'])
@admin_required
def reject_marriage_application(application_id):
    """Reject Marriage Application (incomplete documents)"""
    try:
        try:
            application = MarriageApplication.query.get_or_404(application_id)
        except Exception:
            return jsonify({'success': False, 'message': 'Database migration required. Please run RUN_THIS_MIGRATION.sql in phpMyAdmin.'}), 500
        data = request.get_json()
        rejection_reason = data.get('rejection_reason', 'Documents incomplete or invalid')
        
        # Update status to rejected
        application.status = 'rejected'
        application.rejection_reason = rejection_reason
        application.verified_by = current_user.id
        application.verification_notes = f"Rejected by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=application.citizen_id,
            title='Marriage Application Rejected',
            message=f'Your marriage application ({application.request_id}) was rejected. Reason: {rejection_reason}. Please re-upload missing requirements.',
            notification_type='marriage_application',
            priority='high',
            related_id=application.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Marriage application rejected and citizen notified'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@secretary_bp.route('/marriage-applications/release/<int:application_id>', methods=['POST'])
@admin_required
def release_marriage_certificate(application_id):
    """Step 6: Release Marriage Certificate after solemnization (Released)"""
    try:
        try:
            application = MarriageApplication.query.get_or_404(application_id)
        except Exception:
            return jsonify({'success': False, 'message': 'Database migration required. Please run RUN_THIS_MIGRATION.sql in phpMyAdmin.'}), 500
        
        if application.status != 'solemnized':
            return jsonify({
                'success': False,
                'message': 'Only solemnized marriages can have certificates released.'
            }), 400
        if not application.marriage_certificate_copy_filename:
            return jsonify({
                'success': False,
                'message': 'Upload a copy of the marriage certificate before releasing.'
            }), 400
        
        # Update status to released
        application.status = 'released'
        application.released_date = datetime.utcnow()
        application.released_by = current_user.id
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=application.citizen_id,
            title='Marriage Certificate Ready for Pickup',
            message=f'Your marriage certificate for application ({application.request_id}) is ready for pickup. Please visit the office to collect it and fill out the Client Satisfaction Measurement (CSM) form.',
            notification_type='marriage_application',
            priority='normal',
            related_id=application.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Marriage certificate released successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@secretary_bp.route('/profile')
@admin_required
def profile():
    """Secretary Profile Page"""
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    
    return render_template('admin/dashboards/secretary/profile.html',
                         title='Profile',
                         pending_vehicle_requests=pending_vehicle_requests,
                         pending_facility_requests=pending_facility_requests)
