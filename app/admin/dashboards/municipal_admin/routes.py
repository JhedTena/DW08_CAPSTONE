"""
Municipal Administrator Dashboard Routes
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from flask import render_template, request, flash, redirect, url_for, jsonify, current_app, g
from flask import send_file
import json
from flask_login import login_required, current_user
from app.admin.dashboards.municipal_admin import municipal_admin_bp
from app.models import User, Citizen, VehicleRequest, FacilityRequest, CSMFeedback, MayorsClearance, MarriageApplication, Facility, Ambulance, Announcement, Notification, db
from app.utils.decorators import admin_required
from app.utils.notifications import NotificationManager
from datetime import datetime, timedelta
from sqlalchemy import func, or_, text

@municipal_admin_bp.before_request
@admin_required
def load_sidebar_data():
    """Load sidebar data for all municipal admin routes"""
    # Get pending requests counts for sidebar
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    under_review_vehicle_requests = VehicleRequest.query.filter_by(status='under_review').count()
    ma_approved_vehicle_requests = VehicleRequest.query.filter_by(status='ma_approved').count()
    
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    under_review_facility_requests = FacilityRequest.query.filter_by(status='under_review').count()
    
    # Total requests needing approval (both pending and under_review)
    pending_approvals = (pending_vehicle_requests + pending_facility_requests +
                        under_review_vehicle_requests + under_review_facility_requests +
                        ma_approved_vehicle_requests)
    
    # Get Mayor's Clearance counts
    pending_clearances = MayorsClearance.query.filter_by(status='submitted').count()
    verified_clearances = MayorsClearance.query.filter_by(status='verified').count()
    # Total clearances needing attention
    pending_clearances_total = pending_clearances + verified_clearances
    
    # Get Marriage Application counts
    try:
        pending_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'paid'}
        ).scalar() or 0
    except Exception:
        pending_marriages = 0
    
    # Unread notifications for current user
    unread_notifications_count = 0
    if current_user and current_user.is_authenticated:
        unread_notifications_count = Notification.query.filter_by(
            user_id=current_user.id, is_read=False, is_active=True
        ).count()

    # Store in g for template access
    g.pending_approvals = pending_approvals
    g.pending_vehicle_requests = pending_vehicle_requests + under_review_vehicle_requests + ma_approved_vehicle_requests
    g.pending_facility_requests = pending_facility_requests + under_review_facility_requests
    g.pending_clearances = pending_clearances_total
    g.pending_marriages = pending_marriages
    g.unread_notifications_count = unread_notifications_count

@municipal_admin_bp.context_processor
def inject_sidebar_data():
    """Inject sidebar data into all template contexts"""
    # Get values from g if available, otherwise calculate
    if hasattr(g, 'pending_approvals'):
        return {
            'pending_approvals': g.pending_approvals,
            'pending_vehicle_requests': g.pending_vehicle_requests,
            'pending_facility_requests': g.pending_facility_requests,
            'pending_clearances': g.pending_clearances,
            'pending_marriages': g.pending_marriages,
            'unread_notifications_count': getattr(g, 'unread_notifications_count', 0)
        }
    else:
        # Fallback: calculate if g is not available
        pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
        under_review_vehicle_requests = VehicleRequest.query.filter_by(status='under_review').count()
        ma_approved_vehicle_requests = VehicleRequest.query.filter_by(status='ma_approved').count()
        pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
        under_review_facility_requests = FacilityRequest.query.filter_by(status='under_review').count()
        pending_approvals = (pending_vehicle_requests + pending_facility_requests +
                            under_review_vehicle_requests + under_review_facility_requests +
                            ma_approved_vehicle_requests)
        
        pending_clearances = MayorsClearance.query.filter_by(status='submitted').count()
        verified_clearances = MayorsClearance.query.filter_by(status='verified').count()
        pending_clearances_total = pending_clearances + verified_clearances
        
        try:
            pending_marriages = db.session.execute(
                text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
                {'status': 'paid'}
            ).scalar() or 0
        except Exception:
            pending_marriages = 0
        
        unread_notifications_count = 0
        if current_user and current_user.is_authenticated:
            unread_notifications_count = Notification.query.filter_by(
                user_id=current_user.id, is_read=False, is_active=True
            ).count()
        return {
            'pending_approvals': pending_approvals,
            'pending_vehicle_requests': pending_vehicle_requests + under_review_vehicle_requests + ma_approved_vehicle_requests,
            'pending_facility_requests': pending_facility_requests + under_review_facility_requests,
            'pending_clearances': pending_clearances_total,
            'pending_marriages': pending_marriages,
            'unread_notifications_count': unread_notifications_count
        }

@municipal_admin_bp.route('/municipal-admin-dashboard')
@admin_required
def dashboard():
    """Municipal Administrator Dashboard"""
    
    # Get approval statistics (All E-mayor Services)
    pending_approvals = VehicleRequest.query.filter_by(status='pending').count()
    under_review_vehicle_requests = VehicleRequest.query.filter_by(status='under_review').count()
    pending_facility_approvals = FacilityRequest.query.filter_by(status='pending').count()
    pending_clearance_approvals = MayorsClearance.query.filter_by(status='verified').count()
    
    # Get pending marriage applications (status='paid' means ready for solemnization)
    try:
        pending_marriage_approvals = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'paid'}
        ).scalar() or 0
    except Exception:
        pending_marriage_approvals = 0
    
    total_pending = pending_approvals + pending_facility_approvals + pending_clearance_approvals + pending_marriage_approvals
    
    today = datetime.now().date()
    approved_today = VehicleRequest.query.filter(
        VehicleRequest.status == 'approved',
        func.date(VehicleRequest.approved_date) == today
    ).count()
    
    rejected_today = VehicleRequest.query.filter(
        VehicleRequest.status == 'rejected',
        func.date(VehicleRequest.approved_date) == today
    ).count()
    
    emergency_requests = VehicleRequest.query.filter(
        VehicleRequest.vehicle_type == 'ambulance',
        VehicleRequest.status == 'pending'
    ).count()
    
    # Get pending requests for display
    pending_requests = VehicleRequest.query.filter_by(status='pending').order_by(
        VehicleRequest.submitted_date.desc()
    ).limit(5).all()
    
    # Calculate approval statistics
    total_requests = VehicleRequest.query.count()
    approved_requests = VehicleRequest.query.filter_by(status='approved').count()
    approval_rate = round((approved_requests / total_requests * 100) if total_requests > 0 else 0, 1)
    
    ambulance_requests = VehicleRequest.query.filter_by(vehicle_type='ambulance').count()
    service_vehicle_requests = VehicleRequest.query.filter_by(vehicle_type='service_vehicle').count()
    
    # Calculate average processing time
    completed_requests = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['approved', 'completed']),
        VehicleRequest.approved_date.isnot(None)
    ).all()
    
    if completed_requests:
        total_hours = sum([
            (req.approved_date - req.submitted_date).total_seconds() / 3600 
            for req in completed_requests
        ])
        avg_processing_time = round(total_hours / len(completed_requests), 1)
    else:
        avg_processing_time = 0
    
    # Get recent approvals
    recent_approvals = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['approved', 'rejected']),
        VehicleRequest.approved_date >= datetime.now() - timedelta(days=7)
    ).order_by(VehicleRequest.approved_date.desc()).limit(10).all()
    
    # Get monthly statistics
    current_month = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    # Get facility request statistics
    total_facility_requests = FacilityRequest.query.count()
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    under_review_facility_requests = FacilityRequest.query.filter_by(status='under_review').count()
    approved_facility_requests = FacilityRequest.query.filter_by(status='approved').count()
    rejected_facility_requests = FacilityRequest.query.filter_by(status='rejected').count()
    
    # Get recent facility requests
    recent_facility_requests = FacilityRequest.query.order_by(FacilityRequest.submitted_date.desc()).limit(5).all()
    
    # Get monthly facility requests
    monthly_facility_requests = FacilityRequest.query.filter(FacilityRequest.submitted_date >= current_month).count()
    
    # Calculate facility request approval rate
    facility_approval_rate = round((approved_facility_requests / total_facility_requests * 100) if total_facility_requests > 0 else 0, 1)
    
    # Get Mayor's Clearance statistics
    total_clearances = MayorsClearance.query.count()
    pending_clearances = MayorsClearance.query.filter_by(status='submitted').count()
    verified_clearances = MayorsClearance.query.filter_by(status='verified').count()
    approved_clearances = MayorsClearance.query.filter_by(status='approved').count()
    completed_clearances = MayorsClearance.query.filter_by(status='completed').count()
    rejected_clearances = MayorsClearance.query.filter_by(status='rejected').count()
    
    # Get recent clearances
    recent_clearances = MayorsClearance.query.order_by(MayorsClearance.submitted_date.desc()).limit(5).all()
    
    # Get monthly clearances
    monthly_clearances = MayorsClearance.query.filter(MayorsClearance.submitted_date >= current_month).count()
    
    # Calculate clearance approval rate
    clearance_approval_rate = round((approved_clearances / total_clearances * 100) if total_clearances > 0 else 0, 1)
    
    # Get Marriage Application statistics
    try:
        total_marriages = db.session.execute(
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
        released_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = :status"),
            {'status': 'released'}
        ).scalar() or 0
        monthly_marriages = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE submitted_date >= :month"),
            {'month': current_month}
        ).scalar() or 0
    except Exception:
        total_marriages = 0
        pending_marriages = 0
        under_review_marriages = 0
        scheduled_marriages = 0
        paid_marriages = 0
        solemnized_marriages = 0
        released_marriages = 0
        monthly_marriages = 0
    
    # Calculate marriage application completion rate
    marriage_completion_rate = round((solemnized_marriages / total_marriages * 100) if total_marriages > 0 else 0, 1)
    
    # ===== CHART DATA GENERATION =====
    
    # 1. Facility Request Trends (Bar Chart) - Last 12 months by facility type
    months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    facility_types = ['covered_court', 'recs_village', 'evacuation_center', 'one_stop_shop', 'als_center', 'audio_video_equipment', 'other']
    facility_type_labels = {
        'covered_court': 'Covered Court',
        'recs_village': 'RECS Village',
        'evacuation_center': 'Evacuation Center',
        'one_stop_shop': 'One-Stop-Shop',
        'als_center': 'ALS Center',
        'audio_video_equipment': 'Audio/Video Equipment',
        'other': 'Others'
    }
    
    # Get current year and last 12 months
    current_year = datetime.now().year
    facility_chart_data = {}
    
    for facility_type in facility_types:
        facility_chart_data[facility_type] = [0] * 12
        for month in range(1, 13):
            month_start = datetime(current_year, month, 1)
            if month == 12:
                month_end = datetime(current_year + 1, 1, 1)
            else:
                month_end = datetime(current_year, month + 1, 1)
            
            count = FacilityRequest.query.filter(
                FacilityRequest.facility_type == facility_type,
                FacilityRequest.submitted_date >= month_start,
                FacilityRequest.submitted_date < month_end
            ).count()
            facility_chart_data[facility_type][month - 1] = count
    
    # 2. Vehicle/Ambulance Request Trends (Line Chart) - Last 12 months
    vehicle_chart_data = {
        'ambulance': [0] * 12,
        'service_vehicle': [0] * 12
    }
    
    for month in range(1, 13):
        month_start = datetime(current_year, month, 1)
        if month == 12:
            month_end = datetime(current_year + 1, 1, 1)
        else:
            month_end = datetime(current_year, month + 1, 1)
        
        ambulance_count = VehicleRequest.query.filter(
            VehicleRequest.vehicle_type == 'ambulance',
            VehicleRequest.submitted_date >= month_start,
            VehicleRequest.submitted_date < month_end
        ).count()
        
        vehicle_count = VehicleRequest.query.filter(
            VehicleRequest.vehicle_type == 'service_vehicle',
            VehicleRequest.submitted_date >= month_start,
            VehicleRequest.submitted_date < month_end
        ).count()
        
        vehicle_chart_data['ambulance'][month - 1] = ambulance_count
        vehicle_chart_data['service_vehicle'][month - 1] = vehicle_count
    
    # 3. Mayor's Clearance Trends (Bar Chart) - Last 12 months by status
    clearance_chart_data = {
        'submitted': [0] * 12,
        'verified': [0] * 12,
        'approved': [0] * 12,
        'completed': [0] * 12,
        'rejected': [0] * 12
    }
    
    for month in range(1, 13):
        month_start = datetime(current_year, month, 1)
        if month == 12:
            month_end = datetime(current_year + 1, 1, 1)
        else:
            month_end = datetime(current_year, month + 1, 1)
        
        submitted_count = MayorsClearance.query.filter(
            MayorsClearance.status == 'submitted',
            MayorsClearance.submitted_date >= month_start,
            MayorsClearance.submitted_date < month_end
        ).count()
        
        verified_count = MayorsClearance.query.filter(
            MayorsClearance.status == 'verified',
            MayorsClearance.submitted_date >= month_start,
            MayorsClearance.submitted_date < month_end
        ).count()
        
        approved_count = MayorsClearance.query.filter(
            MayorsClearance.status == 'approved',
            MayorsClearance.submitted_date >= month_start,
            MayorsClearance.submitted_date < month_end
        ).count()
        
        completed_count = MayorsClearance.query.filter(
            MayorsClearance.status == 'completed',
            MayorsClearance.submitted_date >= month_start,
            MayorsClearance.submitted_date < month_end
        ).count()
        
        rejected_count = MayorsClearance.query.filter(
            MayorsClearance.status == 'rejected',
            MayorsClearance.submitted_date >= month_start,
            MayorsClearance.submitted_date < month_end
        ).count()
        
        clearance_chart_data['submitted'][month - 1] = submitted_count
        clearance_chart_data['verified'][month - 1] = verified_count
        clearance_chart_data['approved'][month - 1] = approved_count
        clearance_chart_data['completed'][month - 1] = completed_count
        clearance_chart_data['rejected'][month - 1] = rejected_count
    
    # 4. Marriage Application Trends (Bar Chart) - Last 12 months by status
    marriage_chart_data = {
        'submitted': [0] * 12,
        'under_review': [0] * 12,
        'scheduled': [0] * 12,
        'paid': [0] * 12,
        'solemnized': [0] * 12,
        'released': [0] * 12,
        'rejected': [0] * 12
    }
    
    for month in range(1, 13):
        month_start = datetime(current_year, month, 1)
        if month == 12:
            month_end = datetime(current_year + 1, 1, 1)
        else:
            month_end = datetime(current_year, month + 1, 1)
        
        try:
            submitted_count = db.session.execute(
                text("SELECT COUNT(*) FROM marriage_application WHERE status = :status AND submitted_date >= :start AND submitted_date < :end"),
                {'status': 'submitted', 'start': month_start, 'end': month_end}
            ).scalar() or 0
            
            under_review_count = db.session.execute(
                text("SELECT COUNT(*) FROM marriage_application WHERE status = :status AND submitted_date >= :start AND submitted_date < :end"),
                {'status': 'under_review', 'start': month_start, 'end': month_end}
            ).scalar() or 0
            
            scheduled_count = db.session.execute(
                text("SELECT COUNT(*) FROM marriage_application WHERE status = :status AND submitted_date >= :start AND submitted_date < :end"),
                {'status': 'scheduled', 'start': month_start, 'end': month_end}
            ).scalar() or 0
            
            paid_count = db.session.execute(
                text("SELECT COUNT(*) FROM marriage_application WHERE status = :status AND submitted_date >= :start AND submitted_date < :end"),
                {'status': 'paid', 'start': month_start, 'end': month_end}
            ).scalar() or 0
            
            solemnized_count = db.session.execute(
                text("SELECT COUNT(*) FROM marriage_application WHERE status = :status AND submitted_date >= :start AND submitted_date < :end"),
                {'status': 'solemnized', 'start': month_start, 'end': month_end}
            ).scalar() or 0
            
            released_count = db.session.execute(
                text("SELECT COUNT(*) FROM marriage_application WHERE status = :status AND submitted_date >= :start AND submitted_date < :end"),
                {'status': 'released', 'start': month_start, 'end': month_end}
            ).scalar() or 0
            
            rejected_count = db.session.execute(
                text("SELECT COUNT(*) FROM marriage_application WHERE status = :status AND submitted_date >= :start AND submitted_date < :end"),
                {'status': 'rejected', 'start': month_start, 'end': month_end}
            ).scalar() or 0
        except Exception:
            submitted_count = 0
            under_review_count = 0
            scheduled_count = 0
            paid_count = 0
            solemnized_count = 0
            released_count = 0
            rejected_count = 0
        
        marriage_chart_data['submitted'][month - 1] = submitted_count
        marriage_chart_data['under_review'][month - 1] = under_review_count
        marriage_chart_data['scheduled'][month - 1] = scheduled_count
        marriage_chart_data['paid'][month - 1] = paid_count
        marriage_chart_data['solemnized'][month - 1] = solemnized_count
        marriage_chart_data['released'][month - 1] = released_count
        marriage_chart_data['rejected'][month - 1] = rejected_count
    
    # Pending counts for dashboard cards (awaiting municipal admin action)
    pending_mc = verified_clearances  # Mayor's Clearance verified = ready for approval
    pending_ma = paid_marriages  # Marriage paid = ready for solemnization
    pending_fac = pending_facility_approvals + under_review_facility_requests
    pending_veh = pending_approvals + under_review_vehicle_requests
    total_pending_approvals = pending_mc + pending_ma + pending_fac + pending_veh

    # Service distribution for donut (total per type)
    service_distribution = {
        'mayors_clearance': total_clearances,
        'marriage': total_marriages,
        'facility': total_facility_requests,
        'vehicle': VehicleRequest.query.count()
    }
    # Monthly request activity (combined count per month)
    monthly_activity = []
    for month in range(1, 13):
        month_start = datetime(current_year, month, 1)
        month_end = datetime(current_year, month + 1, 1) if month < 12 else datetime(current_year + 1, 1, 1)
        v = VehicleRequest.query.filter(VehicleRequest.submitted_date >= month_start, VehicleRequest.submitted_date < month_end).count()
        f = FacilityRequest.query.filter(FacilityRequest.submitted_date >= month_start, FacilityRequest.submitted_date < month_end).count()
        c = MayorsClearance.query.filter(MayorsClearance.submitted_date >= month_start, MayorsClearance.submitted_date < month_end).count()
        try:
            m = db.session.execute(
                text("SELECT COUNT(*) FROM marriage_application WHERE submitted_date >= :start AND submitted_date < :end"),
                {'start': month_start, 'end': month_end}
            ).scalar() or 0
        except Exception:
            m = 0
        monthly_activity.append(v + f + c + m)
    # Approval status: approved vs rejected (all types)
    total_approved = (VehicleRequest.query.filter_by(status='approved').count() +
                      FacilityRequest.query.filter_by(status='approved').count() +
                      MayorsClearance.query.filter(MayorsClearance.status.in_(['approved', 'completed'])).count())
    try:
        marriage_done = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status IN ('solemnized','released')")
        ).scalar() or 0
    except Exception:
        marriage_done = 0
    total_approved += marriage_done
    total_rejected = (VehicleRequest.query.filter_by(status='rejected').count() +
                     FacilityRequest.query.filter_by(status='rejected').count() +
                     MayorsClearance.query.filter_by(status='rejected').count())
    try:
        marriage_rej = db.session.execute(
            text("SELECT COUNT(*) FROM marriage_application WHERE status = 'rejected'")
        ).scalar() or 0
    except Exception:
        marriage_rej = 0
    total_rejected += marriage_rej

    # Recent requests (mixed, by date) with pagination
    recent_page = request.args.get('recent_page', 1, type=int)
    if recent_page < 1:
        recent_page = 1
    recent_per_page = 10
    recent_vehicle = VehicleRequest.query.order_by(VehicleRequest.submitted_date.desc()).limit(50).all()
    recent_facility = FacilityRequest.query.order_by(FacilityRequest.submitted_date.desc()).limit(50).all()
    recent_clearances = MayorsClearance.query.order_by(MayorsClearance.submitted_date.desc()).limit(50).all()
    try:
        recent_marriages = MarriageApplication.query.order_by(db.desc('submitted_date')).limit(50).all()
    except Exception:
        recent_marriages = []
    recent_requests_all = []
    for r in recent_vehicle:
        recent_requests_all.append(('vehicle', r.submitted_date, r, None))
    for r in recent_facility:
        recent_requests_all.append(('facility', r.submitted_date, r, None))
    for r in recent_clearances:
        recent_requests_all.append(('clearance', r.submitted_date, None, r))
    for r in recent_marriages:
        recent_requests_all.append(('marriage', r.submitted_date, None, r))
    recent_requests_all.sort(key=lambda x: x[1], reverse=True)
    recent_total = len(recent_requests_all)
    recent_pages = max(1, (recent_total + recent_per_page - 1) // recent_per_page)
    start = (recent_page - 1) * recent_per_page
    recent_requests = recent_requests_all[start:start + recent_per_page]
    recent_pagination = type('RecentPagination', (), {
        'items': recent_requests,
        'page': recent_page,
        'per_page': recent_per_page,
        'total': recent_total,
        'pages': recent_pages,
        'has_prev': recent_page > 1,
        'has_next': recent_page < recent_pages,
        'prev_num': recent_page - 1,
        'next_num': recent_page + 1
    })()

    dashboard_data = {
        'pending_approvals': total_pending_approvals,
        'pending_vehicle_requests': pending_veh,
        'pending_facility_requests': pending_fac,
        'pending_clearances': pending_mc,
        'pending_marriages': pending_ma,
        'approved_today': approved_today,
        'rejected_today': rejected_today,
        'emergency_requests': emergency_requests,
        'pending_requests': pending_requests,
        'approval_rate': approval_rate,
        'ambulance_requests': ambulance_requests,
        'service_vehicle_requests': service_vehicle_requests,
        'avg_processing_time': avg_processing_time,
        'recent_approvals': recent_approvals,
        # Facility request data
        'total_facility_requests': total_facility_requests,
        'under_review_facility_requests': under_review_facility_requests,
        'approved_facility_requests': approved_facility_requests,
        'rejected_facility_requests': rejected_facility_requests,
        'recent_facility_requests': recent_facility_requests,
        'monthly_facility_requests': monthly_facility_requests,
        'facility_approval_rate': facility_approval_rate,
        # Mayor's Clearance data
        'total_clearances': total_clearances,
        'pending_clearances': pending_clearances,
        'verified_clearances': verified_clearances,
        'approved_clearances': approved_clearances,
        'completed_clearances': completed_clearances,
        'rejected_clearances': rejected_clearances,
        'recent_clearances': recent_clearances,
        'monthly_clearances': monthly_clearances,
        'clearance_approval_rate': clearance_approval_rate,
        # Marriage Application data
        'total_marriages': total_marriages,
        'pending_marriages': pending_marriages,
        'under_review_marriages': under_review_marriages,
        'scheduled_marriages': scheduled_marriages,
        'paid_marriages': paid_marriages,
        'solemnized_marriages': solemnized_marriages,
        'released_marriages': released_marriages,
        'monthly_marriages': monthly_marriages,
        'marriage_completion_rate': marriage_completion_rate,
        'pending_marriage_approvals': pending_marriage_approvals,
        # Chart data
        'chart_months': months,
        'facility_chart_data': facility_chart_data,
        'facility_type_labels': facility_type_labels,
        'vehicle_chart_data': vehicle_chart_data,
        'clearance_chart_data': clearance_chart_data,
        'marriage_chart_data': marriage_chart_data,
        # New dashboard: LGU style
        'service_distribution': service_distribution,
        'monthly_activity': monthly_activity,
        'total_approved': total_approved,
        'total_rejected': total_rejected,
        'recent_requests': recent_requests,
        'recent_pagination': recent_pagination,
        'chart_data_json': json.dumps({
            'chart_months': months,
            'service_distribution': service_distribution,
            'monthly_activity': monthly_activity,
            'total_approved': total_approved,
            'total_rejected': total_rejected
        })
    }
    
    return render_template('admin/dashboards/municipal_admin/dashboard.html', **dashboard_data)

# ===== FINAL APPROVAL AUTHORITY ROUTES =====

@municipal_admin_bp.route('/approvals')
@admin_required
def approvals():
    """Legacy URL; consolidated list removed — send users to the dashboard."""
    return redirect(url_for('municipal_admin.dashboard'))

@municipal_admin_bp.route('/approve-vehicle/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def approve_vehicle_request(request_id):
    """Approve vehicle request (POST from list/modal; GET redirects to list)."""
    vehicle_request = VehicleRequest.query.get_or_404(request_id)

    if request.method == 'GET':
        flash('Use Approve on the Vehicle Requests list and confirm in the dialog.', 'info')
        return redirect(url_for('municipal_admin.vehicle_requests'))
    
    if request.method == 'POST':
        if vehicle_request.status not in ('pending', 'under_review'):
            flash('Only pending or verified requests can be approved.', 'warning')
            return redirect(url_for('municipal_admin.vehicle_requests'))
        vehicle_request.status = 'ma_approved'
        vehicle_request.approved_date = datetime.utcnow()
        vehicle_request.assigned_to = current_user.id
        vehicle_request.admin_notes = request.form.get('admin_notes', '')
        db.session.commit()
        try:
            NotificationManager.create_notification(
                citizen_id=vehicle_request.citizen_id,
                title='Vehicle Request Approved',
                message=f'Your {vehicle_request.vehicle_type.replace("_", " ").title()} request has been approved by the Municipal Administrator. It will be forwarded to MHO next.',
                notification_type='vehicle_request',
                priority='high',
                related_id=vehicle_request.id
            )
        except Exception as e:
            print(f"Notification error: {e}")
        flash('Request approved. Use Forward to MHO when ready to notify MHO.', 'success')
        return redirect(url_for('municipal_admin.vehicle_requests'))
    
    return redirect(url_for('municipal_admin.vehicle_requests'))

@municipal_admin_bp.route('/reject-vehicle/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def reject_vehicle_request(request_id):
    """Reject vehicle request (POST from list/modal; GET redirects to list)."""
    vehicle_request = VehicleRequest.query.get_or_404(request_id)

    if request.method == 'GET':
        flash('Use Reject on the Vehicle Requests list and confirm in the dialog.', 'info')
        return redirect(url_for('municipal_admin.vehicle_requests'))
    
    if request.method == 'POST':
        rejection_reason = request.form.get('rejection_reason', '')
        
        if not rejection_reason:
            flash('Please provide a rejection reason.', 'danger')
            return redirect(url_for('municipal_admin.vehicle_requests'))
        
        vehicle_request.status = 'rejected'
        vehicle_request.approved_date = datetime.utcnow()
        vehicle_request.assigned_to = current_user.id
        vehicle_request.rejection_reason = rejection_reason
        vehicle_request.admin_notes = request.form.get('admin_notes', '')
        
        db.session.commit()
        
        # Send notification to citizen
        try:
            NotificationManager.create_notification(
                citizen_id=vehicle_request.citizen_id,
                title='Vehicle Request Rejected',
                message=f'Your {vehicle_request.vehicle_type.replace("_", " ").title()} request has been rejected. Reason: {rejection_reason}',
                notification_type='vehicle_request',
                priority='normal',
                related_id=vehicle_request.id
            )
        except Exception as e:
            print(f"Notification error: {e}")
        
        flash('Vehicle request rejected.', 'info')
        return redirect(url_for('municipal_admin.vehicle_requests'))
    
    return redirect(url_for('municipal_admin.vehicle_requests'))

@municipal_admin_bp.route('/approve-facility/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def approve_facility_request(request_id):
    """Approve facility request with details"""
    facility_request = FacilityRequest.query.get_or_404(request_id)
    
    if request.method == 'POST':
        facility_request.status = 'approved'
        facility_request.approved_date = datetime.utcnow()
        facility_request.assigned_to = current_user.id
        facility_request.admin_notes = request.form.get('admin_notes', '')
        facility_request.fees = request.form.get('fees', '')
        
        db.session.commit()
        
        # Send notification to citizen
        try:
            NotificationManager.create_notification(
                citizen_id=facility_request.citizen_id,
                title='Facility Request Approved',
                message=f'Your {facility_request.facility_type.replace("_", " ").title()} request has been approved by the Municipal Administrator.',
                notification_type='facility_request',
                priority='high',
                related_id=facility_request.id
            )
        except Exception as e:
            print(f"Notification error: {e}")
        
        # Send MHO notification for approved facility request
        try:
            NotificationManager.create_facility_request_mho_notification(facility_request)
        except Exception as e:
            print(f"MHO notification error: {e}")
        
        flash('Facility request approved successfully!', 'success')
        return redirect(url_for('municipal_admin.dashboard'))
    
    return redirect(url_for('municipal_admin.facility_requests'))

@municipal_admin_bp.route('/reject-facility/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def reject_facility_request(request_id):
    """Reject facility request with reason"""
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
        
        # Send notification to citizen
        try:
            NotificationManager.create_notification(
                citizen_id=facility_request.citizen_id,
                title='Facility Request Rejected',
                message=f'Your {facility_request.facility_type.replace("_", " ").title()} request has been rejected. Reason: {rejection_reason}',
                notification_type='facility_request',
                priority='normal',
                related_id=facility_request.id
            )
        except Exception as e:
            print(f"Notification error: {e}")
        
        flash('Facility request rejected.', 'info')
        return redirect(url_for('municipal_admin.dashboard'))
    
    return render_template('admin/dashboards/municipal_admin/reject_facility.html',
                         title='Reject Facility Request',
                         request=facility_request)

@municipal_admin_bp.route('/override-facility/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def override_facility_decision(request_id):
    """Override previous decision on a facility request"""
    facility_request = FacilityRequest.query.get_or_404(request_id)
    
    if request.method == 'POST':
        new_status = request.form.get('new_status')
        override_reason = request.form.get('override_reason', '')
        
        if not override_reason:
            flash('Please provide an override reason.', 'error')
            return redirect(request.url)
        
        old_status = facility_request.status
        facility_request.status = new_status
        facility_request.admin_notes = f"[OVERRIDE] Previous status: {old_status}. Reason: {override_reason}. " + (facility_request.admin_notes or '')
        
        db.session.commit()
        
        flash(f'Decision overridden successfully. Status changed from {old_status} to {new_status}.', 'success')
        return redirect(url_for('municipal_admin.dashboard'))
    
    return render_template('admin/dashboards/municipal_admin/override_facility.html',
                         title='Override Decision',
                         request=facility_request)

# Removed routes not part of new structure: complaints, emergency, crisis, staff assignment, etc.

# ===== ADMINISTRATIVE REPORTS ROUTES =====

@municipal_admin_bp.route('/reports')
@admin_required
def reports():
    """Administrative Reports Dashboard"""
    # Filters
    service_type = request.args.get('service_type', 'all')
    status_filter = request.args.get('status', 'all')
    date_from_str = request.args.get('date_from', '')
    date_to_str = request.args.get('date_to', '')
    page = request.args.get('page', 1, type=int)
    per_page = 20

    # Parse date range
    date_from = None
    date_to = None
    if date_from_str:
        try:
            date_from = datetime.strptime(date_from_str, '%Y-%m-%d')
        except ValueError:
            date_from = None
    if date_to_str:
        try:
            # Include entire end day
            date_to = datetime.strptime(date_to_str, '%Y-%m-%d')
            date_to = date_to.replace(hour=23, minute=59, second=59, microsecond=999999)
        except ValueError:
            date_to = None

    report_rows = []

    def add_row(request_id, service_label, requester, purpose, submitted, approved, completed, status):
        """Helper to append a normalized report row."""
        # Normalize dates to strings
        def fmt(dt):
            return dt.strftime('%b %d, %Y') if dt else None

        # Map status to badge class/label
        normalized_status = (status or '').lower()
        if normalized_status in ['submitted', 'under_review', 'pending']:
            status_class = 'pending'
            status_label = 'Pending' if normalized_status != 'submitted' else 'Submitted'
        elif normalized_status in ['approved', 'verified', 'scheduled', 'paid', 'in_transit']:
            status_class = 'approved'
            status_label = status.replace('_', ' ').title() if status else 'Approved'
        elif normalized_status in ['completed', 'released', 'solemnized']:
            status_class = 'completed'
            status_label = 'Completed'
        elif normalized_status == 'rejected':
            status_class = 'rejected'
            status_label = 'Rejected'
        else:
            status_class = 'submitted'
            status_label = status.replace('_', ' ').title() if status else 'Submitted'

        report_rows.append({
            'request_id': request_id,
            'service_type': service_label,
            'requester': requester,
            'purpose': purpose or '-',
            'date_submitted': fmt(submitted),
            'date_approved': fmt(approved),
            'date_completed': fmt(completed),
            'status_label': status_label,
            'status_class': status_class,
        })

    # Build queries per service, respecting filters
    # Mayor's Clearance
    if service_type in ['all', 'clearance']:
        mc_query = MayorsClearance.query
        if status_filter != 'all':
            mc_query = mc_query.filter_by(status=status_filter)
        if date_from:
            mc_query = mc_query.filter(MayorsClearance.submitted_date >= date_from)
        if date_to:
            mc_query = mc_query.filter(MayorsClearance.submitted_date <= date_to)
        for mc in mc_query.all():
            add_row(
                mc.request_id,
                'Mayor\'s Clearance',
                mc.requester_name,
                'Mayor\'s Clearance Request',
                mc.submitted_date,
                mc.approved_date,
                mc.completed_date,
                mc.status,
            )

    # Marriage Applications
    if service_type in ['all', 'marriage']:
        ma_query = MarriageApplication.query
        if status_filter != 'all':
            ma_query = ma_query.filter_by(status=status_filter)
        if date_from:
            ma_query = ma_query.filter(MarriageApplication.submitted_date >= date_from)
        if date_to:
            ma_query = ma_query.filter(MarriageApplication.submitted_date <= date_to)
        for ma in ma_query.all():
            requester = f"{ma.groom_name} & {ma.bride_name}"
            add_row(
                ma.request_id,
                'Marriage Application',
                requester,
                'Marriage/Solemnization Request',
                ma.submitted_date,
                ma.approved_date if hasattr(ma, 'approved_date') else ma.scheduled_date,
                ma.completed_date,
                ma.status,
            )

    # Facility Requests
    if service_type in ['all', 'facility']:
        fac_query = FacilityRequest.query
        if status_filter != 'all':
            fac_query = fac_query.filter_by(status=status_filter)
        if date_from:
            fac_query = fac_query.filter(FacilityRequest.submitted_date >= date_from)
        if date_to:
            fac_query = fac_query.filter(FacilityRequest.submitted_date <= date_to)
        for fr in fac_query.all():
            purpose = fr.purpose
            add_row(
                f"FR-{fr.id}",
                'Facility Request',
                fr.requester_name if hasattr(fr, 'requester_name') else (fr.citizen.get_full_name() if fr.citizen else 'N/A'),
                purpose,
                fr.submitted_date,
                fr.approved_date,
                fr.completed_date if hasattr(fr, 'completed_date') else None,
                fr.status,
            )

    # Vehicle Requests
    if service_type in ['all', 'vehicle']:
        veh_query = VehicleRequest.query
        if status_filter != 'all':
            veh_query = veh_query.filter_by(status=status_filter)
        if date_from:
            veh_query = veh_query.filter(VehicleRequest.submitted_date >= date_from)
        if date_to:
            veh_query = veh_query.filter(VehicleRequest.submitted_date <= date_to)
        for vr in veh_query.all():
            purpose = vr.purpose or (vr.illness_description if vr.vehicle_type == 'ambulance' else None)
            add_row(
                f"VR-{vr.id}",
                'Vehicle Request',
                vr.requester_name,
                purpose,
                vr.submitted_date,
                vr.approved_date,
                vr.completed_date,
                vr.status,
            )

    # Sort combined rows by submitted date (desc)
    report_rows.sort(key=lambda r: (datetime.strptime(r['date_submitted'], '%b %d, %Y') if r['date_submitted'] else datetime.min), reverse=True)

    # Pagination (manual, since we combined Python-side)
    total_rows = len(report_rows)
    start = (page - 1) * per_page
    end = start + per_page
    paginated_rows = report_rows[start:end]

    class SimplePagination:
        def __init__(self, page, per_page, total):
            self.page = page
            self.per_page = per_page
            self.total = total

        @property
        def pages(self):
            from math import ceil
            return ceil(self.total / float(self.per_page)) if self.per_page else 1

        @property
        def has_prev(self):
            return self.page > 1

        @property
        def has_next(self):
            return self.page < self.pages

        @property
        def prev_num(self):
            return self.page - 1

        @property
        def next_num(self):
            return self.page + 1

    pagination = SimplePagination(page, per_page, total_rows)

    # Aggregate statistics across services
    total_requests = total_rows
    approved_requests = len([r for r in report_rows if r['status_class'] == 'approved'])
    completed_requests = len([r for r in report_rows if r['status_class'] == 'completed'])
    pending_requests = len([r for r in report_rows if r['status_class'] in ['pending', 'submitted']])
    rejected_requests = len([r for r in report_rows if r['status_class'] == 'rejected'])

    # Service distribution counts
    service_counts = {
        'clearance': len([r for r in report_rows if r['service_type'] == "Mayor's Clearance"]),
        'marriage': len([r for r in report_rows if r['service_type'] == "Marriage Application"]),
        'facility': len([r for r in report_rows if r['service_type'] == "Facility Request"]),
        'vehicle': len([r for r in report_rows if r['service_type'] == "Vehicle Request"]),
    }

    # Monthly statistics and trend (all services, grouped by month)
    current_month = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    monthly_requests = len([
        r for r in report_rows
        if r['date_submitted'] and datetime.strptime(r['date_submitted'], '%b %d, %Y') >= current_month
    ])

    month_buckets = {}
    for r in report_rows:
        if not r['date_submitted']:
            continue
        dt = datetime.strptime(r['date_submitted'], '%b %d, %Y')
        key = dt.strftime('%b %Y')
        month_buckets[key] = month_buckets.get(key, 0) + 1

    # Sort months chronologically
    sorted_month_items = sorted(
        month_buckets.items(),
        key=lambda kv: datetime.strptime(kv[0], '%b %Y')
    )
    monthly_labels = [label for label, _ in sorted_month_items]
    monthly_values = [value for _, value in sorted_month_items]

    stats = {
        'total_requests': total_requests,
        'approved_requests': approved_requests,
        'rejected_requests': rejected_requests,
        'pending_requests': pending_requests,
        'completed_requests': completed_requests,
        'monthly_requests': monthly_requests,
        'emergency_total': 0,
        'emergency_approved': 0,
        'approval_rate': round((approved_requests / total_requests * 100) if total_requests > 0 else 0, 1),
        'service_counts': service_counts,
    }

    return render_template(
        'admin/dashboards/municipal_admin/reports.html',
        title='Reports',
        stats=stats,
        report_rows=paginated_rows,
        pagination=pagination,
        monthly_labels=monthly_labels,
        monthly_values=monthly_values
    )


@municipal_admin_bp.route('/reports/export/<string:export_format>')
@admin_required
def export_reports(export_format):
    """Export combined reports data (same filters as UI) to CSV (Excel/PDF)."""
    import io
    import csv

    # Use same filters as reports()
    service_type = request.args.get('service_type', 'all')
    status_filter = request.args.get('status', 'all')
    date_from_str = request.args.get('date_from', '')
    date_to_str = request.args.get('date_to', '')

    date_from = None
    date_to = None
    if date_from_str:
        try:
            date_from = datetime.strptime(date_from_str, '%Y-%m-%d')
        except ValueError:
            date_from = None
    if date_to_str:
        try:
            date_to = datetime.strptime(date_to_str, '%Y-%m-%d')
            date_to = date_to.replace(hour=23, minute=59, second=59, microsecond=999999)
        except ValueError:
            date_to = None

    rows = []

    def add_row(request_id, service_label, requester, purpose, submitted, approved, completed, status):
        def fmt(dt):
            return dt.strftime('%Y-%m-%d') if dt else ''
        rows.append([
            request_id,
            service_label,
            requester,
            purpose or '',
            fmt(submitted),
            fmt(approved),
            fmt(completed),
            status or ''
        ])

    # Mayor's Clearance
    if service_type in ['all', 'clearance']:
        mc_query = MayorsClearance.query
        if status_filter != 'all':
            mc_query = mc_query.filter_by(status=status_filter)
        if date_from:
            mc_query = mc_query.filter(MayorsClearance.submitted_date >= date_from)
        if date_to:
            mc_query = mc_query.filter(MayorsClearance.submitted_date <= date_to)
        for mc in mc_query.all():
            add_row(
                mc.request_id,
                "Mayor's Clearance",
                mc.requester_name,
                'Mayor\'s Clearance Request',
                mc.submitted_date,
                mc.approved_date,
                mc.completed_date,
                mc.status,
            )

    # Marriage Applications
    if service_type in ['all', 'marriage']:
        ma_query = MarriageApplication.query
        if status_filter != 'all':
            ma_query = ma_query.filter_by(status=status_filter)
        if date_from:
            ma_query = ma_query.filter(MarriageApplication.submitted_date >= date_from)
        if date_to:
            ma_query = ma_query.filter(MarriageApplication.submitted_date <= date_to)
        for ma in ma_query.all():
            requester = f"{ma.groom_name} & {ma.bride_name}"
            add_row(
                ma.request_id,
                'Marriage Application',
                requester,
                'Marriage/Solemnization Request',
                ma.submitted_date,
                ma.approved_date if hasattr(ma, 'approved_date') else ma.scheduled_date,
                ma.completed_date,
                ma.status,
            )

    # Facility Requests
    if service_type in ['all', 'facility']:
        fac_query = FacilityRequest.query
        if status_filter != 'all':
            fac_query = fac_query.filter_by(status=status_filter)
        if date_from:
            fac_query = fac_query.filter(FacilityRequest.submitted_date >= date_from)
        if date_to:
            fac_query = fac_query.filter(FacilityRequest.submitted_date <= date_to)
        for fr in fac_query.all():
            purpose = fr.purpose
            requester = fr.requester_name if hasattr(fr, 'requester_name') else (fr.citizen.get_full_name() if fr.citizen else 'N/A')
            add_row(
                f"FR-{fr.id}",
                'Facility Request',
                requester,
                purpose,
                fr.submitted_date,
                fr.approved_date,
                getattr(fr, 'completed_date', None),
                fr.status,
            )

    # Vehicle Requests
    if service_type in ['all', 'vehicle']:
        veh_query = VehicleRequest.query
        if status_filter != 'all':
            veh_query = veh_query.filter_by(status=status_filter)
        if date_from:
            veh_query = veh_query.filter(VehicleRequest.submitted_date >= date_from)
        if date_to:
            veh_query = veh_query.filter(VehicleRequest.submitted_date <= date_to)
        for vr in veh_query.all():
            purpose = vr.purpose or (vr.illness_description if vr.vehicle_type == 'ambulance' else None)
            add_row(
                f"VR-{vr.id}",
                'Vehicle Request',
                vr.requester_name,
                purpose,
                vr.submitted_date,
                vr.approved_date,
                vr.completed_date,
                vr.status,
            )

    # Build CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        'Request ID',
        'Service Type',
        'Requester Name',
        'Purpose',
        'Date Submitted',
        'Date Approved',
        'Date Completed',
        'Status'
    ])
    for row in rows:
        writer.writerow(row)

    output.seek(0)
    filename_suffix = datetime.now().strftime('%Y%m%d_%H%M%S')
    if export_format == 'excel':
        download_name = f'municipal_reports_{filename_suffix}.csv'
    else:
        download_name = f'municipal_reports_{filename_suffix}.csv'

    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=download_name
    )

@municipal_admin_bp.route('/announcements')
@admin_required
def announcements():
    """Announcements - Publish and manage announcements (uses admin blueprint list or own view)."""
    return redirect(url_for('admin.announcements'))


@municipal_admin_bp.route('/notifications')
@admin_required
def notifications():
    """Notifications - System alerts for new activity."""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    pagination = None
    notifications_list = []
    if current_user and current_user.is_authenticated:
        pagination = Notification.query.filter_by(
            user_id=current_user.id,
            is_active=True
        ).order_by(Notification.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        notifications_list = pagination.items
    return render_template('admin/dashboards/municipal_admin/notifications.html',
                         notifications=notifications_list,
                         pagination=pagination,
                         page=page,
                         per_page=per_page)


@municipal_admin_bp.route('/notifications/mark-read/<int:notification_id>', methods=['POST'])
@admin_required
def mark_notification_read(notification_id):
    """Mark a notification as read."""
    n = Notification.query.filter_by(id=notification_id, user_id=current_user.id).first()
    if n:
        n.mark_as_read()
        db.session.commit()
    return redirect(request.referrer or url_for('municipal_admin.notifications'))


# Removed routes not part of new structure: performance_metrics, department_reports, executive_summary

# ===== API ENDPOINTS FOR AJAX REQUESTS =====

@municipal_admin_bp.route('/api/quick-approve/<int:request_id>', methods=['POST'])
@admin_required
def api_quick_approve(request_id):
    """Quick approve via AJAX"""
    try:
        vehicle_request = VehicleRequest.query.get_or_404(request_id)
        if vehicle_request.status not in ('pending', 'under_review'):
            return jsonify({'success': False, 'message': 'Only pending or verified requests can be approved.'}), 400
        vehicle_request.status = 'ma_approved'
        vehicle_request.approved_date = datetime.utcnow()
        vehicle_request.assigned_to = current_user.id
        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'Approved. Forward to MHO from the request details when ready.'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 400

@municipal_admin_bp.route('/api/request-details/<int:request_id>')
@admin_required
def api_request_details(request_id):
    """Get request details via AJAX"""
    vehicle_request = VehicleRequest.query.get_or_404(request_id)
    citizen = Citizen.query.get(vehicle_request.citizen_id)
    
    return jsonify({
        'id': vehicle_request.id,
        'citizen_name': citizen.get_full_name(),
        'vehicle_type': vehicle_request.vehicle_type,
        'destination': vehicle_request.destination,
        'requested_date': vehicle_request.requested_date.strftime('%Y-%m-%d'),
        'status': vehicle_request.status,
        'submitted_date': vehicle_request.submitted_date.strftime('%Y-%m-%d %H:%M')
    })


def _vehicle_request_detail_json(vr):
    """Serialize a VehicleRequest (+ citizen) for the municipal admin modal."""
    citizen = vr.citizen or Citizen.query.get(vr.citizen_id)

    def fmt_dt(d):
        return d.strftime('%b %d, %Y %I:%M %p') if d else None

    def fmt_date(d):
        return d.strftime('%B %d, %Y') if d else None

    def fmt_time(t):
        return t.strftime('%I:%M %p') if t else None

    rl = vr.request_letter_filename
    ic = vr.indigency_cert_filename

    return {
        'id': vr.id,
        'request_code': f"VR-{str(vr.id).zfill(4)}",
        'requester_name': vr.requester_name,
        'contact_number': vr.contact_number,
        'citizen_id': vr.citizen_id,
        'citizen_valid_id': getattr(citizen, 'valid_id_number', None) if citizen else None,
        'citizen_address': citizen.get_full_address() if citizen and hasattr(citizen, 'get_full_address') else None,
        'vehicle_type': vr.vehicle_type,
        'status': vr.status,
        'destination': vr.destination,
        'requested_date': fmt_date(vr.requested_date),
        'requested_time': fmt_time(vr.requested_time),
        'patient_name': vr.patient_name,
        'illness_description': vr.illness_description,
        'purpose': vr.purpose,
        'submitted_date': fmt_dt(vr.submitted_date),
        'approved_date': fmt_dt(vr.approved_date) if vr.approved_date else None,
        'admin_notes': vr.admin_notes,
        'rejection_reason': vr.rejection_reason,
        'request_letter': bool(rl),
        'indigency_cert': bool(ic),
        'request_letter_url': url_for(
            'municipal_admin.view_document', request_id=vr.id, document_type='request_letter'
        ) if rl else None,
        'indigency_cert_url': url_for(
            'municipal_admin.view_document', request_id=vr.id, document_type='indigency_cert'
        ) if ic else None,
        'can_approve': vr.status in ('pending', 'under_review'),
        'can_forward_mho': (vr.status or '').lower() == 'ma_approved',
    }


@municipal_admin_bp.route('/api/vehicle-request/<int:request_id>')
@admin_required
def api_vehicle_request_detail(request_id):
    """Full vehicle request JSON for modal (Vehicle Requests list)."""
    vr = VehicleRequest.query.get_or_404(request_id)
    return jsonify(_vehicle_request_detail_json(vr))


@municipal_admin_bp.route('/api/vehicle-request/<int:request_id>/forward-mho', methods=['POST'])
@admin_required
def api_forward_vehicle_to_mho(request_id):
    """After MA approval (ma_approved): hand off to MHO queue and notify MHO."""
    vr = VehicleRequest.query.get_or_404(request_id)
    if (vr.status or '').lower() != 'ma_approved':
        return jsonify({'success': False, 'message': 'Approve the request first, then use Forward to MHO.'}), 400
    if (vr.vehicle_type or '').lower() == 'ambulance' and not vr.indigency_cert_filename:
        return jsonify({'success': False, 'message': 'Certificate of Indigency is required for ambulance requests.'}), 400
    line = f"Forwarded to MHO by {current_user.get_full_name()} on {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    vr.status = 'approved'
    vr.admin_notes = (vr.admin_notes + '\n' + line) if vr.admin_notes else line
    db.session.commit()
    try:
        NotificationManager.create_vehicle_request_mho_notification(vr)
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    return jsonify({'success': True, 'message': 'Forwarded to MHO successfully.', 'detail': _vehicle_request_detail_json(vr)})

# ===== DOCUMENT VIEWING ROUTES =====

@municipal_admin_bp.route('/view-document/<int:request_id>/<document_type>')
@admin_required
def view_document(request_id, document_type):
    """View uploaded documents (Certificate of Indigency, Request Letter, etc.)"""
    from flask import send_from_directory
    import os
    
    # Try vehicle request first
    vehicle_request = VehicleRequest.query.get(request_id)
    if vehicle_request:
        # Determine which document to show based on type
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
                flash(f'Error loading document: {str(e)}', 'error')
                return redirect(url_for('municipal_admin.dashboard'))
    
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
                flash(f'Error loading document: {str(e)}', 'error')
                return redirect(url_for('municipal_admin.dashboard'))
    
    flash(f'{document_type.replace("_", " ").title()} not found for this request.', 'error')
    return redirect(url_for('municipal_admin.dashboard'))

@municipal_admin_bp.route('/view-all-documents/<int:request_id>')
@admin_required
def view_all_documents(request_id):
    """View all documents for a vehicle request"""
    vehicle_request = VehicleRequest.query.get_or_404(request_id)
    citizen = Citizen.query.get(vehicle_request.citizen_id)
    
    documents = {
        'request_letter': vehicle_request.request_letter_filename,
        'indigency_cert': vehicle_request.indigency_cert_filename
    }
    
    return render_template('admin/dashboards/municipal_admin/view_documents.html',
                         title='View Request Documents',
                         request=vehicle_request,
                         citizen=citizen,
                         documents=documents)

@municipal_admin_bp.route('/facility-requests/detail-json/<int:request_id>')
@admin_required
def facility_request_detail_json(request_id):
    """JSON for Municipal Admin facility request documents modal."""
    fr = FacilityRequest.query.get_or_404(request_id)
    citizen = Citizen.query.get(fr.citizen_id) if fr.citizen_id else None

    rl = fr.request_letter_filename
    all_ok = bool(rl)
    name = citizen.get_full_name() if citizen else (fr.requester_name or 'Unknown')
    email = (citizen.email if citizen else None) or 'N/A'
    phone = citizen.phone_number if citizen and getattr(citizen, 'phone_number', None) else (fr.contact_number or 'N/A')
    address = citizen.get_full_address() if citizen and hasattr(citizen, 'get_full_address') else '—'

    if fr.requested_date:
        dt_disp = fr.requested_date.strftime('%B %d, %Y')
        if fr.requested_time:
            dt_disp += ' at ' + fr.requested_time.strftime('%I:%M %p')
    else:
        dt_disp = '—'

    status_display = (fr.status or '').replace('_', ' ').title()
    request_letter_url = None
    if rl:
        request_letter_url = url_for(
            'municipal_admin.view_document', request_id=fr.id, document_type='request_letter'
        )

    return jsonify({
        'success': True,
        'kind': 'facility',
        'id': fr.id,
        'status': fr.status,
        'status_display': status_display,
        'citizen_name': name,
        'citizen_email': email,
        'citizen_phone': phone,
        'citizen_address': address,
        'facility_type': (fr.facility_type or 'General').replace('_', ' ').title(),
        'purpose': fr.purpose or 'N/A',
        'requested_date_display': dt_disp,
        'duration_hours': fr.duration_hours,
        'request_letter_filename': rl,
        'request_letter_url': request_letter_url,
        'all_docs_ok': all_ok,
        'verification_message': 'All required documents submitted.' if all_ok else 'Request Letter is missing.',
        'can_verify': (fr.status or '').strip().lower() in ('pending', 'under_review'),
        'can_reject': (fr.status or '').strip().lower() in ('pending', 'under_review'),
    })


@municipal_admin_bp.route('/facility-requests/verify-documents/<int:request_id>', methods=['POST'])
@admin_required
def verify_facility_documents(request_id):
    """Municipal admin: verify documents and approve the facility request (same outcome as approve-facility POST)."""
    fr = FacilityRequest.query.get_or_404(request_id)
    st = (fr.status or '').strip().lower()
    if st not in ('pending', 'under_review'):
        return jsonify({'success': False, 'message': 'Only pending or under-review requests can be verified.'}), 400
    verifier = (
        current_user.get_full_name()
        if hasattr(current_user, 'get_full_name') and current_user.get_full_name()
        else (getattr(current_user, 'username', None) or 'Admin')
    )
    line = f'Documents verified by {verifier} on {datetime.utcnow().strftime("%Y-%m-%d %H:%M")} UTC'
    fr.admin_notes = (fr.admin_notes + '\n' + line) if fr.admin_notes else line
    fr.status = 'approved'
    fr.approved_date = datetime.utcnow()
    fr.assigned_to = current_user.id
    db.session.commit()

    try:
        NotificationManager.create_notification(
            citizen_id=fr.citizen_id,
            title='Facility Request Approved',
            message=(
                f'Your {fr.facility_type.replace("_", " ").title()} request has been approved '
                f'by the Municipal Administrator.'
            ),
            notification_type='facility_request',
            priority='high',
            related_id=fr.id,
        )
    except Exception as e:
        current_app.logger.warning('Facility approval notification: %s', e)

    try:
        NotificationManager.create_facility_request_mho_notification(fr)
    except Exception as e:
        current_app.logger.warning('Facility MHO notification: %s', e)

    return jsonify({'success': True, 'message': 'Facility request approved and verification recorded.'})


@municipal_admin_bp.route('/facility-requests/reject-json/<int:request_id>', methods=['POST'])
@admin_required
def reject_facility_request_json(request_id):
    """Reject facility request from documents modal (JSON body with rejection_reason)."""
    facility_request = FacilityRequest.query.get_or_404(request_id)
    if (facility_request.status or '').strip().lower() not in ('pending', 'under_review'):
        return jsonify({'success': False, 'message': 'Only pending or under-review requests can be rejected.'}), 400
    data = request.get_json(silent=True) or {}
    rejection_reason = (data.get('rejection_reason') or '').strip()
    if not rejection_reason:
        return jsonify({'success': False, 'message': 'Rejection reason is required.'}), 400

    facility_request.status = 'rejected'
    facility_request.approved_date = datetime.utcnow()
    facility_request.assigned_to = current_user.id
    facility_request.rejection_reason = rejection_reason
    admin_notes = (data.get('admin_notes') or '').strip()
    if admin_notes:
        facility_request.admin_notes = admin_notes

    db.session.commit()

    try:
        NotificationManager.create_notification(
            citizen_id=facility_request.citizen_id,
            title='Facility Request Rejected',
            message=f'Your {facility_request.facility_type.replace("_", " ").title()} request has been rejected. Reason: {rejection_reason}',
            notification_type='facility_request',
            priority='normal',
            related_id=facility_request.id
        )
    except Exception as e:
        print(f'Notification error: {e}')

    return jsonify({'success': True, 'message': 'Facility request rejected.'})


@municipal_admin_bp.route('/view-facility-documents/<int:request_id>')
@admin_required
def view_facility_documents(request_id):
    """Legacy URL: full-page documents view removed; use Facility Requests list modal."""
    flash('Open the request from Facility Requests to view documents in the modal.', 'info')
    return redirect(url_for('municipal_admin.facility_requests'))

# Removed routes not part of new structure: complaint management, complaint reports, citizen reports, comprehensive reports

# ===== REQUEST MANAGEMENT ROUTES =====

@municipal_admin_bp.route('/facility-requests')
@admin_required
def facility_requests():
    """Facility Requests Management - View and manage facility requests"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    status_filter = request.args.get('status', 'all')
    facility_type_filter = request.args.get('facility_type', '')
    search_query = request.args.get('search', '')
    
    # Build query
    query = FacilityRequest.query
    
    # Apply filters
    if status_filter and status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    if facility_type_filter:
        query = query.filter_by(facility_type=facility_type_filter)
    
    if search_query:
        query = query.filter(
            or_(
                FacilityRequest.requester_name.ilike(f'%{search_query}%'),
                FacilityRequest.purpose.ilike(f'%{search_query}%'),
                FacilityRequest.facility_type.ilike(f'%{search_query}%')
            )
        )
    
    # Get paginated results
    pagination = query.order_by(FacilityRequest.submitted_date.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    requests = pagination.items
    
    # Check availability for each request
    requests_with_availability = []
    for req in requests:
        availability_info = {'is_available': True, 'conflict_message': '', 'conflicts': []}
        
        if req.status in ['pending', 'approved']:
            try:
                # Find facility by type - use raw SQL to avoid loading all columns
                # Only query columns that are likely to exist
                facility_result = db.session.execute(
                    text("SELECT id, facility_name, facility_type FROM facility WHERE facility_type = :facility_type LIMIT 1"),
                    {'facility_type': req.facility_type}
                ).fetchone()
                
                if facility_result:
                    # Check availability by querying conflicting requests directly
                    conflicting = FacilityRequest.query.filter(
                        FacilityRequest.facility_type == req.facility_type,
                        FacilityRequest.status.in_(['pending', 'approved']),
                        FacilityRequest.id != req.id
                    ).all()
                    
                    req_datetime = datetime.combine(req.requested_date, req.requested_time)
                    req_end = req_datetime + timedelta(hours=req.duration_hours or 4)
                    
                    has_conflict = False
                    for conflict in conflicting:
                        conflict_datetime = datetime.combine(conflict.requested_date, conflict.requested_time)
                        conflict_end = conflict_datetime + timedelta(hours=conflict.duration_hours or 4)
                        
                        if (req_datetime < conflict_end and req_end > conflict_datetime):
                            has_conflict = True
                            availability_info['conflicts'].append({
                                'id': conflict.id,
                                'requester': conflict.requester_name,
                                'date': conflict.requested_date,
                                'time': conflict.requested_time
                            })
                    
                    if has_conflict:
                        availability_info['is_available'] = False
                        availability_info['conflict_message'] = f"Facility is already booked on {req.requested_date.strftime('%B %d, %Y')} at {req.requested_time.strftime('%I:%M %p')}"
                    else:
                        availability_info['is_available'] = True
                        availability_info['conflict_message'] = 'Available'
                else:
                    # No facility found, assume available but note it
                    availability_info['is_available'] = True
                    availability_info['conflict_message'] = 'Facility not configured'
            except Exception as e:
                # If there's an error (e.g., table doesn't exist), just check conflicts manually
                try:
                    conflicting = FacilityRequest.query.filter(
                        FacilityRequest.facility_type == req.facility_type,
                        FacilityRequest.status.in_(['pending', 'approved']),
                        FacilityRequest.id != req.id
                    ).all()
                    
                    req_datetime = datetime.combine(req.requested_date, req.requested_time)
                    req_end = req_datetime + timedelta(hours=req.duration_hours or 4)
                    
                    has_conflict = False
                    for conflict in conflicting:
                        conflict_datetime = datetime.combine(conflict.requested_date, conflict.requested_time)
                        conflict_end = conflict_datetime + timedelta(hours=conflict.duration_hours or 4)
                        
                        if (req_datetime < conflict_end and req_end > conflict_datetime):
                            has_conflict = True
                            availability_info['conflicts'].append({
                                'id': conflict.id,
                                'requester': conflict.requester_name,
                                'date': conflict.requested_date,
                                'time': conflict.requested_time
                            })
                    
                    if has_conflict:
                        availability_info['is_available'] = False
                        availability_info['conflict_message'] = f"Conflicts with other requests"
                    else:
                        availability_info['is_available'] = True
                        availability_info['conflict_message'] = 'Available'
                except Exception:
                    # If even basic conflict checking fails, just mark as available
                    availability_info['is_available'] = True
                    availability_info['conflict_message'] = 'Unable to check'
        
        requests_with_availability.append({
            'request': req,
            'availability': availability_info
        })
    
    # Get statistics
    pending_facility_requests = FacilityRequest.query.filter_by(status='pending').count()
    total_facility_requests = FacilityRequest.query.count()
    approved_facility_requests = FacilityRequest.query.filter_by(status='approved').count()
    rejected_facility_requests = FacilityRequest.query.filter_by(status='rejected').count()
    
    return render_template('admin/dashboards/municipal_admin/facility_requests.html',
                         title='Facility Requests Management',
                         requests=requests_with_availability,
                         pagination=pagination,
                         current_status=status_filter,
                         current_facility_type=facility_type_filter,
                         current_search=search_query)

@municipal_admin_bp.route('/vehicle-requests')
@admin_required
def vehicle_requests():
    """Vehicle / Ambulance Requests Management - View and manage vehicle requests"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    status_filter = request.args.get('status', 'all')
    vehicle_type_filter = request.args.get('vehicle_type', '')
    search_query = request.args.get('search', '')
    
    # Build query
    query = VehicleRequest.query
    
    # Workflow: Verified → under_review | Approved → ma_approved (MA approved, before forward)
    # | Forward To MHO → approved / scheduled / in_transit (with MHO)
    if status_filter == 'verified':
        query = query.filter_by(status='under_review')
    elif status_filter == 'approved':
        query = query.filter_by(status='ma_approved')
    elif status_filter == 'forward_mho':
        query = query.filter(VehicleRequest.status.in_(['approved', 'scheduled', 'in_transit']))
    elif status_filter == 'completed':
        query = query.filter(VehicleRequest.status.in_(['completed', 'released']))
    elif status_filter == 'cancelled':
        query = query.filter(VehicleRequest.status.in_(['rejected', 'cancelled', 'no_show']))
    elif status_filter and status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    if vehicle_type_filter:
        query = query.filter_by(vehicle_type=vehicle_type_filter)
    
    if search_query:
        query = query.filter(
            or_(
                VehicleRequest.requester_name.ilike(f'%{search_query}%'),
                VehicleRequest.destination.ilike(f'%{search_query}%'),
                VehicleRequest.vehicle_type.ilike(f'%{search_query}%')
            )
        )
    
    # Get paginated results
    pagination = query.order_by(VehicleRequest.submitted_date.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    requests = pagination.items
    
    # Check availability for each request
    requests_with_availability = []
    for req in requests:
        availability_info = {'is_available': True, 'conflict_message': '', 'conflicts': [], 'available_count': 0}
        
        if req.status in ['pending', 'ma_approved', 'approved', 'in_transit'] and req.vehicle_type == 'ambulance':
            # Check ambulance availability
            available_ambulances = Ambulance.query.filter_by(
                status='available',
                is_active=True
            ).all()
            availability_info['available_count'] = len(available_ambulances)
            
            if available_ambulances:
                # Check each ambulance's availability
                for ambulance in available_ambulances:
                    is_available, message = ambulance.check_availability(
                        req.requested_date,
                        req.requested_time,
                        exclude_request_id=req.id
                    )
                    if is_available:
                        availability_info['is_available'] = True
                        availability_info['conflict_message'] = f'Available ({len(available_ambulances)} ambulances)'
                        break
                else:
                    # No available ambulances
                    availability_info['is_available'] = False
                    availability_info['conflict_message'] = 'All ambulances are scheduled'
                    
                    # Find conflicting requests
                    conflicting = VehicleRequest.query.filter(
                        VehicleRequest.vehicle_type == 'ambulance',
                        VehicleRequest.status.in_(['pending', 'ma_approved', 'approved', 'in_transit']),
                        VehicleRequest.id != req.id
                    ).all()
                    
                    for conflict in conflicting:
                        conflict_datetime = datetime.combine(conflict.requested_date, conflict.requested_time)
                        req_datetime = datetime.combine(req.requested_date, req.requested_time)
                        req_end = req_datetime + timedelta(hours=3)
                        conflict_end = conflict_datetime + timedelta(hours=3)
                        
                        if (req_datetime < conflict_end and req_end > conflict_datetime):
                            availability_info['conflicts'].append({
                                'id': conflict.id,
                                'requester': conflict.requester_name,
                                'date': conflict.requested_date,
                                'time': conflict.requested_time
                            })
            else:
                availability_info['is_available'] = False
                availability_info['conflict_message'] = 'No ambulances available'
        
        requests_with_availability.append({
            'request': req,
            'availability': availability_info
        })
    
    # Get statistics
    pending_vehicle_requests = VehicleRequest.query.filter_by(status='pending').count()
    total_vehicle_requests = VehicleRequest.query.count()
    approved_vehicle_requests = VehicleRequest.query.filter_by(status='approved').count()
    rejected_vehicle_requests = VehicleRequest.query.filter_by(status='rejected').count()
    
    return render_template('admin/dashboards/municipal_admin/vehicle_requests.html',
                         title='Vehicle / Ambulance Requests Management',
                         requests=requests_with_availability,
                         pagination=pagination,
                         current_status=status_filter,
                         current_vehicle_type=vehicle_type_filter,
                         current_search=search_query)

# ===== CSM FEEDBACK MONITORING ROUTES =====

@municipal_admin_bp.route('/csm-feedback')
@admin_required
def csm_feedback():
    """CSM Feedback Monitoring - View CSM ratings and feedback"""
    # Get filter parameters
    service_type_filter = request.args.get('service_type', 'all')
    date_filter = request.args.get('date', '')
    
    # Build query
    query = CSMFeedback.query
    
    # Apply filters
    if service_type_filter and service_type_filter != 'all':
        query = query.filter_by(request_type=service_type_filter)
    
    if date_filter:
        # Filter by date if provided
        try:
            filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            query = query.filter(func.date(CSMFeedback.created_at) == filter_date)
        except ValueError:
            pass
    
    # Get all feedback ordered by date
    all_feedback = query.order_by(CSMFeedback.created_at.desc()).all()
    
    # Calculate summary statistics
    total_feedback = len(all_feedback)
    avg_service_rating = db.session.query(func.avg(CSMFeedback.service_rating)).scalar() or 0
    avg_staff_rating = db.session.query(func.avg(CSMFeedback.staff_rating)).scalar() or 0
    avg_timeliness_rating = db.session.query(func.avg(CSMFeedback.timeliness_rating)).scalar() or 0
    avg_overall = db.session.query(func.avg(CSMFeedback.overall_rating)).scalar() or 0
    
    return render_template('admin/dashboards/municipal_admin/csm_feedback.html',
                         all_feedback=all_feedback,
                         total_feedback=total_feedback,
                         avg_service_rating=round(avg_service_rating, 2),
                         avg_staff_rating=round(avg_staff_rating, 2),
                         avg_timeliness_rating=round(avg_timeliness_rating, 2),
                         avg_overall=round(avg_overall, 2),
                         current_service_type=service_type_filter,
                         current_date=date_filter)

# ===== MAYOR'S CLEARANCE APPROVAL ROUTES =====

@municipal_admin_bp.route('/mayors-clearance')
@admin_required
def mayors_clearance_list():
    """List Mayor's Clearance requests for approval (with filters and search)."""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    # Keep status buckets aligned with secretary marriage filter semantics.
    status_filter = request.args.get('status', 'all')
    search_query = request.args.get('search', '').strip()
    date_from_str = request.args.get('date_from', '')
    date_to_str = request.args.get('date_to', '')

    # Parse date range
    date_from = None
    date_to = None
    if date_from_str:
        try:
            date_from = datetime.strptime(date_from_str, '%Y-%m-%d')
        except ValueError:
            date_from = None
    if date_to_str:
        try:
            date_to = datetime.strptime(date_to_str, '%Y-%m-%d')
            date_to = date_to.replace(hour=23, minute=59, second=59, microsecond=999999)
        except ValueError:
            date_to = None

    query = MayorsClearance.query

    if status_filter != 'all':
        query = query.filter_by(status=status_filter)

    if search_query:
        like_term = f"%{search_query}%"
        query = query.filter(
            or_(
                MayorsClearance.request_id.ilike(like_term),
                MayorsClearance.requester_name.ilike(like_term)
            )
        )

    if date_from:
        query = query.filter(MayorsClearance.submitted_date >= date_from)
    if date_to:
        query = query.filter(MayorsClearance.submitted_date <= date_to)

    pagination = query.order_by(MayorsClearance.submitted_date.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    clearances = pagination.items

    return render_template(
        'admin/dashboards/municipal_admin/mayors_clearance_list.html',
        clearances=clearances,
        current_status=status_filter,
        pagination=pagination,
        current_search=search_query,
        date_from=date_from_str,
        date_to=date_to_str
    )

@municipal_admin_bp.route('/mayors-clearance/view/<int:clearance_id>')
@admin_required
def view_mayors_clearance(clearance_id):
    """View Mayor's Clearance request details"""
    clearance = MayorsClearance.query.get_or_404(clearance_id)
    
    return render_template('admin/dashboards/municipal_admin/view_mayors_clearance.html',
                         clearance=clearance)

@municipal_admin_bp.route('/mayors-clearance/detail-json/<int:clearance_id>')
@admin_required
def mayors_clearance_detail_json(clearance_id):
    """JSON details for Mayor's Clearance modal."""
    c = MayorsClearance.query.get_or_404(clearance_id)

    def doc_url(filename):
        if not filename:
            return None
        return url_for('static', filename=f'uploads/mayors_clearance/{filename}')

    has_police = bool(c.police_clearance_filename)
    has_barangay = bool(c.barangay_clearance_filename)
    has_or = bool(c.official_receipt_filename)

    status_key = (c.status or '').lower()
    if status_key == 'verified':
        status_display = 'Verified'
    elif status_key == 'approved':
        status_display = 'Approved'
    elif status_key == 'completed':
        status_display = 'Completed'
    elif status_key == 'rejected':
        status_display = 'Rejected'
    else:
        status_display = (c.status or '').replace('_', ' ').title()

    return jsonify({
        'success': True,
        'id': c.id,
        'request_id': c.request_id,
        'status': status_key,
        'status_display': status_display,
        'applicant_name': c.requester_name or (c.citizen.get_full_name() if c.citizen else 'N/A'),
        'contact_number': c.contact_number or '—',
        'submitted_date': c.submitted_date.strftime('%b %d, %Y %I:%M %p') if c.submitted_date else 'N/A',
        'police_clearance_filename': c.police_clearance_filename,
        'police_clearance_url': doc_url(c.police_clearance_filename),
        'barangay_clearance_filename': c.barangay_clearance_filename,
        'barangay_clearance_url': doc_url(c.barangay_clearance_filename),
        'official_receipt_filename': c.official_receipt_filename,
        'official_receipt_url': doc_url(c.official_receipt_filename),
        'has_police': has_police,
        'has_barangay': has_barangay,
        'has_or': has_or,
        'verification_complete': has_police and has_barangay and has_or,
        'can_approve': status_key == 'verified'
    })

@municipal_admin_bp.route('/mayors-clearance/approve/<int:clearance_id>', methods=['POST'])
@admin_required
def approve_mayors_clearance(clearance_id):
    """Approve Mayor's Clearance request"""
    try:
        clearance = MayorsClearance.query.get_or_404(clearance_id)
        
        if clearance.status != 'verified':
            return jsonify({
                'success': False,
                'message': 'Only verified clearances can be approved.'
            }), 400
        
        # Update status to approved
        clearance.status = 'approved'
        clearance.approved_date = datetime.utcnow()
        clearance.approved_by = current_user.id
        clearance.admin_notes = request.form.get('admin_notes', '')
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=clearance.citizen_id,
            title='Mayor\'s Clearance Approved',
            message=f'Your Mayor\'s Clearance request ({clearance.request_id}) has been approved. Please visit the office to collect it.',
            notification_type='mayors_clearance',
            priority='high',
            related_id=clearance.id
        )
        
        # Notify secretary
        secretaries = User.query.filter_by(role='secretary', is_active=True).all()
        for secretary in secretaries:
            NotificationManager.create_notification(
                user_id=secretary.id,
                title='Mayor\'s Clearance Ready for Release',
                message=f'Mayor\'s Clearance {clearance.request_id} has been approved and is ready for release.',
                notification_type='mayors_clearance',
                priority='normal',
                related_id=clearance.id
            )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Mayor\'s Clearance approved successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@municipal_admin_bp.route('/mayors-clearance/reject/<int:clearance_id>', methods=['POST'])
@admin_required
def reject_mayors_clearance(clearance_id):
    """Reject Mayor's Clearance request"""
    try:
        clearance = MayorsClearance.query.get_or_404(clearance_id)
        data = request.get_json() if request.is_json else request.form
        rejection_reason = data.get('rejection_reason', 'Request does not meet requirements')
        
        # Update status to rejected
        clearance.status = 'rejected'
        clearance.rejection_reason = rejection_reason
        clearance.approved_by = current_user.id
        clearance.admin_notes = data.get('admin_notes', '')
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=clearance.citizen_id,
            title='Mayor\'s Clearance Request Rejected',
            message=f'Your Mayor\'s Clearance request ({clearance.request_id}) was rejected. Reason: {rejection_reason}',
            notification_type='mayors_clearance',
            priority='high',
            related_id=clearance.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Mayor\'s Clearance request rejected'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

# ===== MARRIAGE APPLICATION SOLEMNIZATION ROUTES =====

@municipal_admin_bp.route('/marriage-applications')
@admin_required
def marriage_applications_list():
    """List Marriage Applications with search and filters."""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    # Default to submitted so the list behaves like "Submitted / Pending"
    status_filter = request.args.get('status', 'submitted')
    search_query = request.args.get('search', '').strip()
    date_from_str = request.args.get('date_from', '')
    date_to_str = request.args.get('date_to', '')

    date_from = None
    date_to = None
    if date_from_str:
        try:
            date_from = datetime.strptime(date_from_str, '%Y-%m-%d')
        except ValueError:
            date_from = None
    if date_to_str:
        try:
            date_to = datetime.strptime(date_to_str, '%Y-%m-%d')
            date_to = date_to.replace(hour=23, minute=59, second=59, microsecond=999999)
        except ValueError:
            date_to = None

    try:
        query = MarriageApplication.query

        if status_filter != 'all':
            if status_filter == 'for_verification':
                query = query.filter(MarriageApplication.status.in_(['submitted', 'under_review']))
            elif status_filter == 'payment_pending':
                query = query.filter(MarriageApplication.status == 'scheduled')
            elif status_filter == 'scheduled':
                query = query.filter(MarriageApplication.status == 'paid')
            elif status_filter == 'completed':
                query = query.filter(MarriageApplication.status.in_(['solemnized', 'completed']))
            elif status_filter == 'released':
                query = query.filter(MarriageApplication.status == 'released')

        if search_query:
            like_term = f"%{search_query}%"
            query = query.filter(or_(
                MarriageApplication.request_id.ilike(like_term),
                MarriageApplication.groom_name.ilike(like_term),
                MarriageApplication.bride_name.ilike(like_term)
            ))

        if date_from:
            query = query.filter(MarriageApplication.submitted_date >= date_from)
        if date_to:
            query = query.filter(MarriageApplication.submitted_date <= date_to)

        pagination = query.order_by(MarriageApplication.submitted_date.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        applications = pagination.items

        applications_with_availability = []
        for app in applications:
            availability_info = {'is_available': True, 'conflict_message': '', 'conflicts': [], 'available_slots': []}

            if app.status in ['scheduled', 'paid'] and app.scheduled_wedding_date:
                is_available, message, available_slots = MarriageApplication.check_mayor_availability(
                    app.scheduled_wedding_date,
                    app.scheduled_wedding_time,
                    exclude_application_id=app.id
                )
                availability_info['is_available'] = is_available
                availability_info['conflict_message'] = message
                availability_info['available_slots'] = available_slots

            applications_with_availability.append({
                'application': app,
                'availability': availability_info
            })

    except Exception:
        applications_with_availability = []
        pagination = None
        flash('Database migration required. Please run RUN_THIS_MIGRATION.sql in phpMyAdmin.', 'warning')

    return render_template(
        'admin/dashboards/municipal_admin/marriage_applications_list.html',
        applications=applications_with_availability,
        pagination=pagination,
        current_status=status_filter,
        current_search=search_query,
        date_from=date_from_str,
        date_to=date_to_str
    )

@municipal_admin_bp.route('/marriage-applications/detail-json/<int:application_id>')
@admin_required
def marriage_application_detail_json(application_id):
    """JSON details for Municipal Admin marriage modal."""
    try:
        app = MarriageApplication.query.get(application_id)
        if not app:
            return jsonify({'success': False, 'message': 'Application not found.'}), 404
    except Exception:
        return jsonify({'success': False, 'message': 'Could not load marriage application.'}), 500

    def static_doc_url(filename):
        if not filename:
            return None
        return url_for('static', filename=f'uploads/marriage_applications/{filename}')

    status_key = (app.status or '').lower()
    if status_key == 'submitted':
        status_display = 'Submitted'
    elif status_key == 'under_review':
        status_display = 'For Verification'
    elif status_key == 'scheduled':
        status_display = 'Payment Pending'
    elif status_key == 'paid':
        status_display = 'Scheduled'
    elif status_key in ('solemnized', 'completed'):
        status_display = 'Completed'
    elif status_key == 'released':
        status_display = 'Released'
    elif status_key == 'rejected':
        status_display = 'Rejected'
    else:
        status_display = (app.status or '—').replace('_', ' ').title()

    has_license = bool(app.marriage_license_filename)
    has_sponsors = bool(app.sponsors_list_filename)
    has_or = bool(app.official_receipt_filename)

    if app.scheduled_wedding_date:
        scheduled_dt = app.scheduled_wedding_date.strftime('%B %d, %Y')
        if app.scheduled_wedding_time:
            scheduled_dt += ' at ' + app.scheduled_wedding_time.strftime('%I:%M %p')
    else:
        scheduled_dt = 'Not scheduled'

    return jsonify({
        'success': True,
        'kind': 'marriage',
        'id': app.id,
        'request_id': app.request_id,
        'status': status_key,
        'status_display': status_display,
        'groom_name': app.groom_name or '—',
        'groom_address': app.groom_address or '—',
        'bride_name': app.bride_name or '—',
        'bride_address': app.bride_address or '—',
        'contact_number': app.contact_number or '—',
        'scheduled_datetime': scheduled_dt,
        'wedding_venue': app.wedding_venue or '',
        'marriage_license_filename': app.marriage_license_filename or '',
        'marriage_license_url': static_doc_url(app.marriage_license_filename),
        'sponsors_list_filename': app.sponsors_list_filename or '',
        'sponsors_list_url': static_doc_url(app.sponsors_list_filename),
        'official_receipt_filename': app.official_receipt_filename or '',
        'official_receipt_url': static_doc_url(app.official_receipt_filename),
        'or_note': 'Pending upload' if (not has_or and status_key in ('scheduled', 'paid', 'solemnized', 'completed', 'released')) else '—',
        'verification_complete': has_license and has_sponsors,
        'has_license': has_license,
        'has_sponsors': has_sponsors,
        'payment_status': 'Paid' if (status_key in ('paid', 'solemnized', 'completed', 'released') or has_or) else 'Unpaid',
        'has_or': has_or
    })

@municipal_admin_bp.route('/marriage-applications/view/<int:application_id>')
@admin_required
def view_marriage_application(application_id):
    """Legacy URL: full-page detail removed; use modal from list page."""
    flash('Open the request from Marriage Applications list to view details and actions in the modal.', 'info')
    return redirect(url_for('municipal_admin.marriage_applications_list'))

@municipal_admin_bp.route('/marriage-applications/solemnize/<int:application_id>', methods=['POST'])
@admin_required
def solemnize_marriage(application_id):
    """Step 5: Solemnize Marriage (Solemnized) - Includes signing of marriage contract"""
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
        actual_solemnization_date = data.get('actual_solemnization_date')
        marriage_contract_signed = data.get('marriage_contract_signed', False)
        admin_notes = data.get('admin_notes', '')
        
        if not actual_solemnization_date:
            return jsonify({'success': False, 'message': 'Please provide the actual solemnization date'}), 400
        
        if not marriage_contract_signed:
            return jsonify({'success': False, 'message': 'Please confirm that the marriage contract has been signed'}), 400
        
        # Parse date
        try:
            solemnization_date = datetime.strptime(actual_solemnization_date, '%Y-%m-%d').date()
        except ValueError as e:
            return jsonify({'success': False, 'message': f'Invalid date format: {str(e)}. Please use YYYY-MM-DD format'}), 400
        
        if application.status != 'paid':
            return jsonify({
                'success': False,
                'message': 'Only paid applications can be solemnized. Please ensure payment is verified first.'
            }), 400
        
        # Update status to solemnized
        application.status = 'solemnized'
        application.solemnized_date = datetime.utcnow()
        application.solemnized_by = current_user.id
        application.actual_solemnization_date = solemnization_date
        application.marriage_contract_signed = bool(marriage_contract_signed)
        application.admin_notes = admin_notes
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=application.citizen_id,
            title='Marriage Solemnized',
            message=f'Your marriage application ({application.request_id}) has been solemnized on {solemnization_date.strftime("%B %d, %Y")}. The marriage contract has been signed. Please visit the office to collect your marriage certificate.',
            notification_type='marriage_application',
            priority='high',
            related_id=application.id
        )
        
        # Notify secretary for certificate release
        secretaries = User.query.filter_by(role='secretary', is_active=True).all()
        for secretary in secretaries:
            NotificationManager.create_notification(
                user_id=secretary.id,
                title='Marriage Certificate Ready for Release',
                message=f'Marriage application {application.request_id} has been solemnized. Marriage certificate is ready for release.',
                notification_type='marriage_application',
                priority='normal',
                related_id=application.id
            )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Marriage solemnized successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@municipal_admin_bp.route('/marriage-applications/reject/<int:application_id>', methods=['POST'])
@admin_required
def reject_marriage_application(application_id):
    """Reject Marriage Application"""
    try:
        try:
            application = MarriageApplication.query.get_or_404(application_id)
        except Exception:
            return jsonify({'success': False, 'message': 'Database migration required. Please run RUN_THIS_MIGRATION.sql in phpMyAdmin.'}), 500
        data = request.get_json() if request.is_json else request.form
        rejection_reason = data.get('rejection_reason', 'Application does not meet requirements')
        
        # Update status to rejected
        application.status = 'rejected'
        application.rejection_reason = rejection_reason
        application.admin_notes = data.get('admin_notes', '')
        
        # Notify citizen
        NotificationManager.create_notification(
            citizen_id=application.citizen_id,
            title='Marriage Application Rejected',
            message=f'Your marriage application ({application.request_id}) was rejected. Reason: {rejection_reason}',
            notification_type='marriage_application',
            priority='high',
            related_id=application.id
        )
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Marriage application rejected'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
