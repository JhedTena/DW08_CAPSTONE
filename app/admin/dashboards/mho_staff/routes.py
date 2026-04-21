"""
MHO Staff Dashboard Routes
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from flask import render_template, request, flash, redirect, url_for, jsonify
from flask_login import login_required, current_user
from app.admin.dashboards.mho_staff import mho_staff_bp
from app.models import User, Citizen, VehicleRequest, MedicalPersonnel, Ambulance, MedicalActivity, PersonnelSchedule, db
from app.utils.decorators import admin_required
from app.admin.dashboards.mho_staff.services import MHOStaffService
from app.admin.dashboards.mho_staff.utils import MHOUtils
from app.utils.notifications import NotificationManager
from datetime import datetime, date, timedelta, time as dt_time
from sqlalchemy import func, or_, and_
from sqlalchemy.orm import joinedload

@mho_staff_bp.route('/dashboard')
@admin_required
def dashboard():
    """MHO Staff Dashboard"""
    
    # Get statistics from service layer
    stats = MHOStaffService.get_dashboard_statistics()
    
    # Get approved requests for scheduling
    approved_requests = MHOStaffService.get_approved_requests(limit=5)
    
    # Get requests in different workflow stages
    scheduled_requests = VehicleRequest.query.filter_by(status='scheduled').order_by(
        VehicleRequest.scheduled_date.asc()
    ).limit(5).all()
    
    in_transit_requests = VehicleRequest.query.filter_by(status='in_transit').order_by(
        VehicleRequest.scheduled_date.asc()
    ).limit(5).all()
    
    # Get ambulance fleet status
    ambulance_fleet = MHOStaffService.get_ambulance_fleet()
    
    # Get medical staff status
    medical_staff = MHOStaffService.get_medical_staff()
    
    # Get recent medical activity
    recent_medical_activity = MHOStaffService.get_recent_medical_activity(limit=10)
    
    # Get MHO service alerts (notifications)
    service_alerts = NotificationManager.get_user_notifications(
        user_id=current_user.id,
        limit=10,
        unread_only=True
    )
    
    # Filter for service-related notifications
    service_notifications = [n for n in service_alerts if n.notification_type in ['vehicle_request', 'facility_request', 'service_request']]
    
    # Get unread notification count
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)
    
    # Get workflow counts
    workflow_counts = {
        'approved': VehicleRequest.query.filter_by(status='approved').count(),
        'scheduled': VehicleRequest.query.filter_by(status='scheduled').count(),
        'in_transit': VehicleRequest.query.filter_by(status='in_transit').count(),
        'completed_today': VehicleRequest.query.filter(
            VehicleRequest.status == 'completed',
            func.date(VehicleRequest.completed_date) == date.today()
        ).count()
    }
    
    # Get completed trips for today
    completed_today = VehicleRequest.query.filter(
        VehicleRequest.status == 'completed',
        func.date(VehicleRequest.completed_date) == date.today()
    ).count()
    
    # Get scheduled requests for notification modal
    scheduled_for_notification = VehicleRequest.query.filter_by(status='scheduled').order_by(
        VehicleRequest.scheduled_date.asc()
    ).limit(10).all()
    
    # Get recent requests for dashboard
    recent_requests = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['approved', 'scheduled', 'in_transit', 'completed'])
    ).order_by(VehicleRequest.submitted_date.desc()).limit(10).all()
    
    # Combine all data
    dashboard_data = {
        **stats,
        'approved_requests': approved_requests,
        'scheduled_requests': scheduled_requests,
        'in_transit_requests': in_transit_requests,
        'scheduled_for_notification': scheduled_for_notification,
        'recent_requests': recent_requests,
        'workflow_counts': workflow_counts,
        'ambulance_fleet': ambulance_fleet,
        'medical_staff': medical_staff,
        'recent_medical_activity': recent_medical_activity,
        'service_alerts': service_notifications,
        'unread_count': unread_count,
        'completed_today': completed_today
    }
    
    return render_template('admin/dashboards/mho_staff/dashboard.html', **dashboard_data)

@mho_staff_bp.route('/mho-scheduling')
@admin_required
def mho_scheduling():
    """Vehicle Requests page (MHO)"""

    # Filters
    search = (request.args.get('search') or '').strip()
    status_filter = (request.args.get('status') or '').strip()
    date_filter = (request.args.get('date') or '').strip()  # YYYY-MM-DD

    # Base query
    vr_query = VehicleRequest.query

    if search:
        like = f"%{search}%"
        vr_query = vr_query.filter(
            or_(
                VehicleRequest.patient_name.ilike(like),
                VehicleRequest.requester_name.ilike(like)
            )
        )

    if status_filter == 'forward_mho':
        # UI alias: same rows as approved (handed off to MHO, not yet scheduled by MHO)
        vr_query = vr_query.filter(VehicleRequest.status == 'approved')
    elif status_filter:
        vr_query = vr_query.filter(VehicleRequest.status == status_filter)

    if date_filter:
        try:
            parsed_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            vr_query = vr_query.filter(func.date(VehicleRequest.requested_date) == parsed_date)
        except ValueError:
            pass

    page = request.args.get('page', 1, type=int)
    per_page = 15
    pagination = vr_query.order_by(VehicleRequest.submitted_date.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    vehicle_requests = pagination.items

    # Summary counts (overall, not filtered)
    total_count = VehicleRequest.query.count()
    pending_count = VehicleRequest.query.filter(VehicleRequest.status.in_(['pending'])).count()
    for_verification_count = VehicleRequest.query.filter(VehicleRequest.status.in_(['approved'])).count()
    scheduled_count = VehicleRequest.query.filter(VehicleRequest.status.in_(['scheduled'])).count()
    completed_count = VehicleRequest.query.filter(VehicleRequest.status.in_(['completed'])).count()

    # Sidebar data
    stats = MHOStaffService.get_dashboard_statistics()
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)

    return render_template(
        'admin/dashboards/mho_staff/scheduling.html',
        title='Vehicle Requests',
        vehicle_requests=vehicle_requests,
        pagination=pagination,
        summary_counts={
            'total': total_count,
            'pending': pending_count,
            'for_verification': for_verification_count,
            'scheduled': scheduled_count,
            'completed': completed_count
        },
        filters={
            'search': search,
            'status': status_filter,
            'date': date_filter
        },
        pending_scheduling=stats.get('pending_scheduling', 0),
        active_dispatches=stats.get('active_dispatches', 0),
        unread_count=unread_count
    )


@mho_staff_bp.route('/ambulance-schedule')
@admin_required
def ambulance_schedule():
    """Ambulance Schedule page (calendar + availability)"""

    # Filters (UI-driven)
    ambulance_filter = request.args.get('ambulance_id', type=int)
    status_filter = (request.args.get('status') or '').strip()

    available_ambulances = MHOStaffService.get_available_ambulances()
    available_drivers = MHOStaffService.get_available_personnel_by_role('driver')
    available_nurses = MHOStaffService.get_available_personnel_by_role('nurse')

    ambulances = Ambulance.query.filter_by(is_active=True).order_by(Ambulance.vehicle_id.asc()).all()
    status_counts = {
        'available': Ambulance.query.filter_by(is_active=True, status='available').count(),
        'in_use': Ambulance.query.filter_by(is_active=True, status='in_use').count(),
        'maintenance': Ambulance.query.filter_by(is_active=True, status='maintenance').count()
    }

    # Schedules (for KPI + Today's panel)
    schedules_query = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['scheduled', 'in_transit', 'completed'])
    )
    if status_filter:
        schedules_query = schedules_query.filter(VehicleRequest.status == status_filter)

    total_schedules = schedules_query.count()
    today_count = schedules_query.filter(func.date(VehicleRequest.scheduled_date) == date.today()).count()

    today_requests = schedules_query.filter(
        func.date(VehicleRequest.scheduled_date) == date.today()
    ).order_by(VehicleRequest.scheduled_date.asc()).limit(10).all()

    # Enrich today's schedules with ambulance unit name if possible
    today_schedule = []
    for req in today_requests:
        ambulance_unit = 'Not assigned'
        amb = Ambulance.query.filter_by(current_request_id=req.id).first()
        if amb:
            ambulance_unit = amb.vehicle_id
        today_schedule.append({
            'time': req.scheduled_date,
            'ambulance': ambulance_unit,
            'patient': req.patient_name or req.requester_name,
            'destination': req.destination,
            'status': req.status,
            'request_id': req.id
        })

    stats = MHOStaffService.get_dashboard_statistics()
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)

    return render_template(
        'admin/dashboards/mho_staff/ambulance_schedule.html',
        title='Ambulance Schedule',
        ambulances=ambulances,
        status_counts=status_counts,
        kpis={
            'total_schedules': total_schedules,
            'today': today_count,
            'available': status_counts['available'],
            'in_use': status_counts['in_use'],
            'maintenance': status_counts['maintenance']
        },
        filters={'ambulance_id': ambulance_filter, 'status': status_filter},
        today_schedule=today_schedule,
        available_ambulances=available_ambulances,
        available_drivers=available_drivers,
        available_nurses=available_nurses,
        pending_scheduling=stats.get('pending_scheduling', 0),
        active_dispatches=stats.get('active_dispatches', 0),
        unread_count=unread_count
    )

@mho_staff_bp.route('/api/calendar-events')
@admin_required
def get_calendar_events():
    """API endpoint to fetch calendar events for scheduling calendar"""
    
    try:
        # Get filter parameters
        start_date = request.args.get('start')  # ISO format: YYYY-MM-DD
        end_date = request.args.get('end')      # ISO format: YYYY-MM-DD
        ambulance_filter = request.args.get('ambulance_id', type=int)
        driver_filter = request.args.get('driver_id', type=int)
        status_filter = (request.args.get('status') or '').strip()
        
        # Parse dates
        if start_date:
            try:
                start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
            except ValueError:
                start_date = date.today().replace(day=1)  # First day of current month
        else:
            start_date = date.today().replace(day=1)  # First day of current month
        
        if end_date:
            try:
                # FullCalendar fetchInfo.end is exclusive; use last inclusive calendar day for filtering
                end_exclusive = datetime.strptime(end_date, '%Y-%m-%d').date()
                end_date = end_exclusive - timedelta(days=1)
            except ValueError:
                # Last day of current month
                from calendar import monthrange
                last_day = monthrange(date.today().year, date.today().month)[1]
                end_date = date.today().replace(day=last_day)
        else:
            # Last day of current month
            from calendar import monthrange
            last_day = monthrange(date.today().year, date.today().month)[1]
            end_date = date.today().replace(day=last_day)
        
        # Query ALL requests - we'll filter by date when building events
        # This ensures we get all requests and show them on their exact dates
        start_datetime = datetime.combine(start_date, dt_time.min)
        end_datetime = datetime.combine(end_date, dt_time.max)
        
        print(f"Calendar date range: {start_date} to {end_date}")
        
        # Get ALL requests - we'll filter by date when building events
        # This way we don't miss any requests
        query = VehicleRequest.query

        if status_filter:
            query = query.filter(VehicleRequest.status == status_filter)
        
        # Apply filters
        # When set, driver/nurse calendar extras must match these request IDs too (same as main query).
        ambulance_allowed_request_ids = None
        if ambulance_filter:
            # Match requests linked via MedicalActivity or Ambulance.current_request_id.
            # Avoid .subquery() inside .in_() — it can break on some DB drivers and return no rows.
            ambulance = Ambulance.query.get(ambulance_filter)
            if ambulance:
                rq_ids = set()
                for (rid,) in (
                    db.session.query(MedicalActivity.request_id)
                    .filter(MedicalActivity.ambulance_id == ambulance_filter)
                    .distinct()
                    .all()
                ):
                    if rid is not None:
                        rq_ids.add(rid)
                if ambulance.current_request_id:
                    rq_ids.add(ambulance.current_request_id)
                if rq_ids:
                    query = query.filter(VehicleRequest.id.in_(list(rq_ids)))
                    ambulance_allowed_request_ids = frozenset(rq_ids)
                else:
                    query = query.filter(VehicleRequest.id == -1)
                    ambulance_allowed_request_ids = frozenset()
            else:
                query = query.filter(VehicleRequest.id == -1)
                ambulance_allowed_request_ids = frozenset()
        
        if driver_filter:
            # Filter by driver through MedicalActivity or driver_name
            driver = MedicalPersonnel.query.get(driver_filter)
            if driver:
                drq_ids = set()
                for (rid,) in (
                    db.session.query(MedicalActivity.request_id)
                    .filter(MedicalActivity.driver_id == driver_filter)
                    .distinct()
                    .all()
                ):
                    if rid is not None:
                        drq_ids.add(rid)
                query = query.filter(
                    or_(
                        VehicleRequest.id.in_(list(drq_ids)) if drq_ids else VehicleRequest.id == -1,
                        VehicleRequest.driver_name.contains(driver.first_name) |
                        VehicleRequest.driver_name.contains(driver.last_name)
                    )
                )
        
        requests = query.all()
        print(f"Total requests found: {len(requests)}")
        
        # Build events array for FullCalendar
        events = []
        # Track which resources we've already added to avoid duplicates
        added_resources = set()

        for req in requests:
            print(f"Processing request {req.id}: status={req.status}, requested_date={req.requested_date}, scheduled_date={req.scheduled_date}")
            # Determine event color based on status
            if req.status in ('approved', 'ma_approved', 'under_review'):
                color = '#f59e0b'  # Yellow - queue / pending MHO action
                border_color = '#d97706'
            elif req.status == 'scheduled':
                color = '#3b82f6'  # Blue - Scheduled
                border_color = '#2563eb'
            elif req.status == 'in_transit':
                color = '#10b981'  # Green - In Transit
                border_color = '#059669'
            else:
                color = '#6b7280'  # Gray
                border_color = '#4b5563'
            
            # Check for conflicts (same ambulance or driver at same time)
            # Simple conflict detection - check if same ambulance/driver scheduled at overlapping times
            conflict = False
            if req.scheduled_date:
                overlapping = VehicleRequest.query.filter(
                    VehicleRequest.id != req.id,
                    VehicleRequest.status.in_(['scheduled', 'in_transit']),
                    VehicleRequest.scheduled_date == req.scheduled_date,
                    (
                        (VehicleRequest.driver_name == req.driver_name) |
                        (VehicleRequest.nurse_name == req.nurse_name)
                    )
                ).first()
                
                if overlapping:
                    conflict = True
                    color = '#ef4444'  # Red - Conflict
                    border_color = '#dc2626'
            
            # Get ambulance vehicle_id
            # First check if ambulance is directly assigned to this request
            vehicle_id = 'Not assigned'
            ambulance = Ambulance.query.filter_by(current_request_id=req.id).first()
            if ambulance:
                vehicle_id = ambulance.vehicle_id
            else:
                # Check MedicalActivity records
                activity = MedicalActivity.query.filter_by(
                    request_id=req.id,
                    activity_type='scheduled'
                ).first()
                if activity and activity.ambulance_id:
                    ambulance = Ambulance.query.get(activity.ambulance_id)
                    if ambulance:
                        vehicle_id = ambulance.vehicle_id
                else:
                    # Check for any activity with this request_id
                    activity = MedicalActivity.query.filter_by(
                        request_id=req.id
                    ).order_by(MedicalActivity.start_time.desc()).first()
                    if activity and activity.ambulance_id:
                        ambulance = Ambulance.query.get(activity.ambulance_id)
                        if ambulance:
                            vehicle_id = ambulance.vehicle_id
            
            # Get the exact date for the event - use scheduled_date if available, otherwise requested_date
            event_start_datetime = None
            
            # Priority 1: Use scheduled_date if available
            if req.scheduled_date:
                event_start_datetime = req.scheduled_date
                print(f"  Using scheduled_date: {req.scheduled_date}")
            # Priority 2: Use requested_date with requested_time
            elif req.requested_date:
                if req.requested_time:
                    event_start_datetime = datetime.combine(req.requested_date, req.requested_time)
                else:
                    event_start_datetime = datetime.combine(req.requested_date, dt_time(9, 0))
                print(f"  Using requested_date: {req.requested_date} with time: {req.requested_time}")
            # Priority 3: Fallback to today if no date available (shouldn't happen, but just in case)
            else:
                if req.requested_time:
                    event_start_datetime = datetime.combine(date.today(), req.requested_time)
                else:
                    event_start_datetime = datetime.now().replace(second=0, microsecond=0)
                print(f"  WARNING: No date found for request {req.id}, using today")
            
            # Ensure event_start_datetime is a datetime object
            if not isinstance(event_start_datetime, datetime):
                if isinstance(event_start_datetime, date):
                    event_start_datetime = datetime.combine(event_start_datetime, req.requested_time or dt_time(9, 0))
                else:
                    event_start_datetime = datetime.now().replace(second=0, microsecond=0)
            
            # Get the date part for range checking
            event_date_only = event_start_datetime.date()
            print(f"  Event date: {event_date_only}, Range: {start_date} to {end_date}")
            
            # Update color for pending requests
            if req.status == 'pending':
                color = '#f59e0b'  # Yellow - Pending
                border_color = '#d97706'
            elif req.status == 'rejected':
                color = '#6b7280'  # Gray - Rejected
                border_color = '#4b5563'
            elif req.status == 'completed':
                color = '#10b981'  # Green - Completed
                border_color = '#059669'
            
            # Always create an event for the request on its exact date
            # Calculate end time (estimate 1.5 hours for trip)
            event_end_datetime = event_start_datetime + timedelta(hours=1, minutes=30)
            
            # Build event object - show on exact date (string id for FullCalendar)
            event = {
                'id': f'vr-{req.id}',
                'title': f"{vehicle_id} - {req.patient_name or req.requester_name}",
                'start': event_start_datetime.isoformat(),
                'end': event_end_datetime.isoformat(),
                'allDay': False,
                'color': color,
                'borderColor': border_color,
                'textColor': '#ffffff',
                'extendedProps': {
                    'request_id': req.id,
                    'patient_name': req.patient_name or req.requester_name,
                    'destination': req.destination,
                    'pickup_location': _pickup_location_for_request(req),
                    'driver_name': req.driver_name or 'Not assigned',
                    'nurse_name': req.nurse_name or 'Not assigned',
                    'vehicle_id': vehicle_id,
                    'status': req.status,
                    'conflict': conflict,
                    'illness': req.illness_description or 'No description'
                }
            }
            
            # Only add to events if date is within the calendar view range
            if start_date <= event_date_only <= end_date:
                print(f"  Adding event for request {req.id} on {event_date_only}")
                events.append(event)
            else:
                print(f"  Skipping request {req.id} - date {event_date_only} outside range {start_date} to {end_date}")
        
        # Add separate events for in-use ambulances, drivers, and nurses
        # Query all ambulances that are in_use
        in_use_ambulances = Ambulance.query.filter_by(status='in_use').all()
        if ambulance_filter:
            in_use_ambulances = [a for a in in_use_ambulances if a.id == ambulance_filter]
        print(f"Found {len(in_use_ambulances)} in-use ambulances")
        for ambulance in in_use_ambulances:
            req = None
            # First check current_request_id
            if ambulance.current_request_id:
                req = VehicleRequest.query.get(ambulance.current_request_id)
            
            # If not found, check MedicalActivity records
            if not req:
                activity = MedicalActivity.query.filter_by(ambulance_id=ambulance.id).order_by(
                    MedicalActivity.start_time.desc()
                ).first()
                if activity and activity.request_id:
                    req = VehicleRequest.query.get(activity.request_id)
            
            # Show ambulance even if not linked to a request (use today's date)
            if req:
                    # Determine color based on request status
                    if req.status == 'scheduled':
                        color = '#3b82f6'  # Blue - Scheduled
                        border_color = '#2563eb'
                    elif req.status == 'in_transit':
                        color = '#10b981'  # Green - In Transit
                        border_color = '#059669'
                    elif req.status in ('approved', 'ma_approved', 'under_review'):
                        color = '#f59e0b'  # Yellow - Pending
                        border_color = '#d97706'
                    else:
                        color = '#6b7280'  # Gray
                        border_color = '#4b5563'
                    
                    # Same date rules as main calendar events: scheduled_date, then requested_date/time
                    if req.scheduled_date:
                        event_date = req.scheduled_date
                    elif req.requested_date:
                        if req.requested_time:
                            event_date = datetime.combine(req.requested_date, req.requested_time)
                        else:
                            event_date = datetime.combine(req.requested_date, dt_time(9, 0))
                    else:
                        if req.requested_time:
                            event_date = datetime.combine(date.today(), req.requested_time)
                        else:
                            event_date = datetime.now().replace(second=0, microsecond=0)

                    if not isinstance(event_date, datetime):
                        if isinstance(event_date, date):
                            event_date = datetime.combine(event_date, req.requested_time or dt_time(9, 0))
                        else:
                            event_date = datetime.now().replace(second=0, microsecond=0)

                    trip_date_only = event_date.date()
                    # In-use ambulances appear only on the request's trip date (no shifting to "today" / view start)
                    if not (start_date <= trip_date_only <= end_date):
                        continue

                    resource_key = f'ambulance_{ambulance.id}_inuse_{trip_date_only}'
                    if resource_key not in added_resources:
                        added_resources.add(resource_key)
                        event_end_datetime = event_date + timedelta(hours=1, minutes=30)
                        title_in_use = f"🚑 {ambulance.vehicle_id} (In use)"
                        ambulance_event = {
                            'id': f'ambulance_{ambulance.id}_{req.id}_inuse',
                            'title': title_in_use,
                            'start': event_date.isoformat(),
                            'end': event_end_datetime.isoformat(),
                            'allDay': False,
                            'color': color,
                            'borderColor': border_color,
                            'textColor': '#ffffff',
                            'extendedProps': {
                                'type': 'ambulance',
                                'ambulance_id': ambulance.id,
                                'vehicle_id': ambulance.vehicle_id,
                                'request_id': req.id,
                                'patient_name': req.patient_name or req.requester_name,
                                'pickup_location': _pickup_location_for_request(req),
                                'destination': req.destination,
                                'status': req.status,
                                'driver_name': req.driver_name or 'Not assigned',
                                'nurse_name': req.nurse_name or 'Not assigned',
                                'trip_date': trip_date_only.isoformat(),
                            }
                        }
                        events.append(ambulance_event)
            else:
                # In use but no request row — still show on the visible calendar
                today_d = date.today()
                if start_date <= today_d <= end_date:
                    anchor_d = today_d
                else:
                    anchor_d = start_date
                event_date = datetime.combine(anchor_d, dt_time(9, 0))
                event_end_datetime = event_date + timedelta(hours=1, minutes=30)
                resource_key = f'ambulance_{ambulance.id}_unlinked_{anchor_d}'
                if resource_key not in added_resources:
                    added_resources.add(resource_key)
                    ambulance_event = {
                        'id': f'ambulance_{ambulance.id}_unlinked',
                        'title': f"🚑 {ambulance.vehicle_id} (In use)",
                        'start': event_date.isoformat(),
                        'end': event_end_datetime.isoformat(),
                        'color': '#f59e0b',
                        'borderColor': '#d97706',
                        'textColor': '#ffffff',
                        'extendedProps': {
                            'type': 'ambulance',
                            'ambulance_id': ambulance.id,
                            'vehicle_id': ambulance.vehicle_id,
                            'status': 'in_use',
                            'unlinked': True
                        }
                    }
                    events.append(ambulance_event)
        
        # Query all assigned drivers
        assigned_drivers = MedicalPersonnel.query.filter_by(
            role='driver',
            current_status='assigned'
        ).all()
        print(f"Found {len(assigned_drivers)} assigned drivers")
        for driver in assigned_drivers:
            # Find the request this driver is assigned to
            req = None
            activity = MedicalActivity.query.filter_by(driver_id=driver.id).order_by(
                MedicalActivity.start_time.desc()
            ).first()
            
            if activity and activity.request_id:
                req = VehicleRequest.query.get(activity.request_id)
            else:
                # Check if driver is assigned through VehicleRequest directly (by name match)
                driver_full_name = driver.get_full_name()
                req = VehicleRequest.query.filter(
                    VehicleRequest.driver_name.contains(driver.first_name) |
                    VehicleRequest.driver_name.contains(driver.last_name)
                ).order_by(VehicleRequest.scheduled_date.desc()).first()
            
            if req:
                    if ambulance_allowed_request_ids is not None and req.id not in ambulance_allowed_request_ids:
                        continue
                    # Determine color based on request status
                    if req.status == 'scheduled':
                        color = '#3b82f6'  # Blue - Scheduled
                        border_color = '#2563eb'
                    elif req.status == 'in_transit':
                        color = '#10b981'  # Green - In Transit
                        border_color = '#059669'
                    elif req.status in ('approved', 'ma_approved', 'under_review'):
                        color = '#f59e0b'  # Yellow - Pending
                        border_color = '#d97706'
                    else:
                        color = '#6b7280'  # Gray
                        border_color = '#4b5563'
                    
                    # Get the date for the event - use the exact date from the request
                    event_date = None
                    if activity and activity.start_time:
                        event_date = activity.start_time
                    elif activity and activity.timestamp:
                        event_date = activity.timestamp
                    elif req.scheduled_date:
                        event_date = req.scheduled_date
                    elif req.requested_date:
                        event_date = datetime.combine(req.requested_date, req.requested_time or dt_time(9, 0))
                    else:
                        if req.requested_date:
                            event_date = datetime.combine(req.requested_date, req.requested_time or dt_time(9, 0))
                        else:
                            event_date = datetime.now().replace(second=0, microsecond=0)
                    
                    # Ensure event_date is a datetime object
                    if not isinstance(event_date, datetime):
                        if isinstance(event_date, date):
                            event_date = datetime.combine(event_date, req.requested_time or dt_time(9, 0))
                        else:
                            event_date = datetime.now().replace(second=0, microsecond=0)
                    
                    # Get the date part for range checking
                    event_date_only = event_date.date()
                    
                    # Always show assigned drivers on their actual dates, even if outside current view
                    # But only add to events if within the requested date range
                    if start_date <= event_date_only <= end_date:
                        # Check if we've already added this driver for this date
                        resource_key = f'driver_{driver.id}_{event_date_only}'
                        if resource_key not in added_resources:
                            added_resources.add(resource_key)
                            event_end_datetime = event_date + timedelta(hours=1, minutes=30)
                            
                            # Create event for driver
                            driver_event = {
                                'id': f'driver_{driver.id}_{req.id}',
                                'title': f"🚗 Driver: {driver.get_full_name()}",
                                'start': event_date.isoformat(),
                                'end': event_end_datetime.isoformat(),
                                'color': color,
                                'borderColor': border_color,
                                'textColor': '#ffffff',
                                'extendedProps': {
                                    'type': 'driver',
                                    'driver_id': driver.id,
                                    'driver_name': driver.get_full_name(),
                                    'request_id': req.id,
                                    'patient_name': req.patient_name or req.requester_name,
                                    'status': req.status
                                }
                            }
                            events.append(driver_event)
        
        # Query all assigned nurses
        assigned_nurses = MedicalPersonnel.query.filter_by(
            role='nurse',
            current_status='assigned'
        ).all()
        print(f"Found {len(assigned_nurses)} assigned nurses")
        for nurse in assigned_nurses:
            # Find the request this nurse is assigned to
            req = None
            activity = MedicalActivity.query.filter_by(nurse_id=nurse.id).order_by(
                MedicalActivity.start_time.desc()
            ).first()
            
            if activity and activity.request_id:
                req = VehicleRequest.query.get(activity.request_id)
            else:
                # Check if nurse is assigned through VehicleRequest directly (by name match)
                nurse_full_name = nurse.get_full_name()
                req = VehicleRequest.query.filter(
                    VehicleRequest.nurse_name.contains(nurse.first_name) |
                    VehicleRequest.nurse_name.contains(nurse.last_name)
                ).order_by(VehicleRequest.scheduled_date.desc()).first()
            
            if req:
                    if ambulance_allowed_request_ids is not None and req.id not in ambulance_allowed_request_ids:
                        continue
                    # Determine color based on request status
                    if req.status == 'scheduled':
                        color = '#3b82f6'  # Blue - Scheduled
                        border_color = '#2563eb'
                    elif req.status == 'in_transit':
                        color = '#10b981'  # Green - In Transit
                        border_color = '#059669'
                    elif req.status in ('approved', 'ma_approved', 'under_review'):
                        color = '#f59e0b'  # Yellow - Pending
                        border_color = '#d97706'
                    else:
                        color = '#6b7280'  # Gray
                        border_color = '#4b5563'
                    
                    # Get the date for the event - use the exact date from the request
                    event_date = None
                    if activity and activity.start_time:
                        event_date = activity.start_time
                    elif activity and activity.timestamp:
                        event_date = activity.timestamp
                    elif req.scheduled_date:
                        event_date = req.scheduled_date
                    elif req.requested_date:
                        event_date = datetime.combine(req.requested_date, req.requested_time or dt_time(9, 0))
                    else:
                        if req.requested_date:
                            event_date = datetime.combine(req.requested_date, req.requested_time or dt_time(9, 0))
                        else:
                            event_date = datetime.now().replace(second=0, microsecond=0)
                    
                    # Ensure event_date is a datetime object
                    if not isinstance(event_date, datetime):
                        if isinstance(event_date, date):
                            event_date = datetime.combine(event_date, req.requested_time or dt_time(9, 0))
                        else:
                            event_date = datetime.now().replace(second=0, microsecond=0)
                    
                    # Get the date part for range checking
                    event_date_only = event_date.date()
                    
                    # Always show assigned nurses on their actual dates, even if outside current view
                    # But only add to events if within the requested date range
                    if start_date <= event_date_only <= end_date:
                        # Check if we've already added this nurse for this date
                        resource_key = f'nurse_{nurse.id}_{event_date_only}'
                        if resource_key not in added_resources:
                            added_resources.add(resource_key)
                            event_end_datetime = event_date + timedelta(hours=1, minutes=30)
                            
                            # Create event for nurse
                            nurse_event = {
                                'id': f'nurse_{nurse.id}_{req.id}',
                                'title': f"👩‍⚕️ Nurse: {nurse.get_full_name()}",
                                'start': event_date.isoformat(),
                                'end': event_end_datetime.isoformat(),
                                'color': color,
                                'borderColor': border_color,
                                'textColor': '#ffffff',
                                'extendedProps': {
                                    'type': 'nurse',
                                    'nurse_id': nurse.id,
                                    'nurse_name': nurse.get_full_name(),
                                    'request_id': req.id,
                                    'patient_name': req.patient_name or req.requester_name,
                                    'status': req.status
                                }
                            }
                            events.append(nurse_event)
        
        print(f"Total events created: {len(events)}")
        return jsonify(events)
    
    except Exception as e:
        # Log error and return empty array
        import traceback
        print(f"Error in get_calendar_events: {str(e)}")
        print(traceback.format_exc())
        return jsonify([])

@mho_staff_bp.route('/schedule-vehicle-request/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def schedule_vehicle_request(request_id):
    """Schedule a specific vehicle request"""
    
    request_obj = VehicleRequest.query.get_or_404(request_id)
    
    # Handle POST request (form submission)
    if request.method == 'POST':
        # Get form data
        ambulance_id = request.form.get('ambulance_id', type=int)
        driver_id = request.form.get('driver_id', type=int)
        nurse_id = request.form.get('nurse_id', type=int)
        scheduled_date = request.form.get('scheduled_date')
        scheduled_time = request.form.get('scheduled_time')
        notes = request.form.get('notes')
        
        # Validate required fields
        if not all([ambulance_id, driver_id, scheduled_date, scheduled_time]):
            flash('Please fill in all required fields', 'danger')
            # If AJAX request, return error JSON
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'success': False, 'message': 'Please fill in all required fields'}), 400
            return redirect(url_for('mho_staff.view_request', request_id=request_id))
        
        # Call service to schedule the request
        success, message = MHOStaffService.schedule_vehicle_request(
            request_id=request_id,
            ambulance_id=ambulance_id,
            driver_id=driver_id,
            nurse_id=nurse_id,
            scheduled_date=scheduled_date,
            scheduled_time=scheduled_time,
            notes=notes
        )
        
        # If AJAX request, return JSON response
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            if success:
                return jsonify({'success': True, 'message': message})
            else:
                return jsonify({'success': False, 'message': message}), 400
        
        # Regular POST request - redirect (non-AJAX fallback)
        if success:
            flash(message, 'success')
            return redirect(url_for('mho_staff.mho_scheduling'))
        else:
            flash(message, 'danger')
            return redirect(url_for('mho_staff.view_request', request_id=request_id))
    
    # GET: full-page UI removed — scheduling uses modal on Vehicle Requests / Request Details
    available_ambulances = MHOStaffService.get_available_ambulances()
    available_drivers = MHOStaffService.get_available_personnel_by_role('driver')
    available_nurses = MHOStaffService.get_available_personnel_by_role('nurse')
    
    is_ajax = (request.headers.get('X-Requested-With') == 'XMLHttpRequest' or
               request.args.get('ajax') == 'true')
    
    if is_ajax:
        return render_template('admin/dashboards/mho_staff/schedule_panel.html',
                             request=request_obj,
                             available_ambulances=available_ambulances,
                             available_drivers=available_drivers,
                             available_nurses=available_nurses)
    
    flash('Use the Schedule button to assign ambulance and personnel.', 'info')
    return redirect(url_for('mho_staff.view_request', request_id=request_id))

@mho_staff_bp.route('/schedule/<int:request_id>', methods=['POST'])
@admin_required
def schedule_request_ajax(request_id):
    """Schedule a request via AJAX (for modal)"""
    try:
        data = request.get_json()
        
        # Get the first available ambulance
        available_ambulances = MHOStaffService.get_available_ambulances()
        if not available_ambulances:
            return jsonify({'success': False, 'message': 'No available ambulances'})
        
        ambulance_id = available_ambulances[0].id
        driver_id = data.get('assigned_driver')
        nurse_id = data.get('assigned_nurse')
        scheduled_date = data.get('scheduled_date')
        notes = data.get('notes', '')
        
        # Parse scheduled date
        from datetime import datetime
        scheduled_datetime = datetime.fromisoformat(scheduled_date.replace('Z', '+00:00'))
        scheduled_date_str = scheduled_datetime.strftime('%Y-%m-%d')
        scheduled_time_str = scheduled_datetime.strftime('%H:%M:%S')
        
        # Call service to schedule the request
        success, message = MHOStaffService.schedule_vehicle_request(
            request_id=request_id,
            ambulance_id=ambulance_id,
            driver_id=driver_id,
            nurse_id=nurse_id,
            scheduled_date=scheduled_date_str,
            scheduled_time=scheduled_time_str,
            notes=notes
        )
        
        if success:
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'message': message})
            
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})

@mho_staff_bp.route('/dispatch-ambulance/<int:request_id>', methods=['POST'])
@admin_required
def dispatch_ambulance(request_id):
    """Dispatch ambulance for a scheduled request"""
    
    success, message = MHOStaffService.dispatch_ambulance(request_id, current_user.id)
    
    if success:
        flash(message, 'success')
    else:
        flash(message, 'danger')
    
    return redirect(url_for('mho_staff.dashboard'))

@mho_staff_bp.route('/complete-request/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def complete_request(request_id):
    """Redirect to dispatch monitoring - Completion is now handled in dispatch & monitoring module"""
    flash('Request completion is now handled in the Dispatch & Monitoring module.', 'info')
    return redirect(url_for('mho_staff.dispatch_monitoring'))

@mho_staff_bp.route('/assign-personnel', methods=['GET', 'POST'])
@admin_required
def assign_personnel():
    """Medical Personnel management page"""
    # Filters
    search = (request.args.get('search') or '').strip()
    role_filter = (request.args.get('role') or '').strip().lower()
    status_filter = (request.args.get('status') or '').strip().lower()  # available / assigned / on_leave / unavailable
    availability_filter = (request.args.get('availability') or '').strip().lower()  # available / not_available

    page = request.args.get('page', 1, type=int)
    per_page = 10

    query = MedicalPersonnel.query.filter_by(is_active=True)

    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                MedicalPersonnel.employee_id.ilike(like),
                MedicalPersonnel.first_name.ilike(like),
                MedicalPersonnel.last_name.ilike(like),
                MedicalPersonnel.phone_number.ilike(like)
            )
        )

    if role_filter:
        query = query.filter(func.lower(MedicalPersonnel.role) == role_filter)

    if status_filter:
        if status_filter == 'unavailable':
            query = query.filter(
                or_(
                    MedicalPersonnel.current_status.in_(['on_leave', 'off_duty']),
                    MedicalPersonnel.employment_status.in_(['suspended', 'inactive'])
                )
            )
        else:
            query = query.filter(func.lower(MedicalPersonnel.current_status) == status_filter)

    if availability_filter:
        if availability_filter == 'available':
            query = query.filter(
                MedicalPersonnel.current_status == 'available',
                or_(MedicalPersonnel.employment_status.is_(None), MedicalPersonnel.employment_status == 'active')
            )
        elif availability_filter == 'not_available':
            query = query.filter(
                or_(
                    MedicalPersonnel.current_status != 'available',
                    MedicalPersonnel.employment_status.in_(['suspended', 'inactive'])
                )
            )

    pagination = query.order_by(MedicalPersonnel.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    personnel_items = pagination.items

    # KPI summary
    total_personnel = MedicalPersonnel.query.filter_by(is_active=True).count()
    available_count = MedicalPersonnel.query.filter(
        MedicalPersonnel.is_active == True,
        MedicalPersonnel.current_status == 'available',
        or_(MedicalPersonnel.employment_status.is_(None), MedicalPersonnel.employment_status == 'active')
    ).count()
    assigned_count = MedicalPersonnel.query.filter(
        MedicalPersonnel.is_active == True,
        MedicalPersonnel.current_status.in_(['assigned', 'on_duty'])
    ).count()
    unavailable_count = MedicalPersonnel.query.filter(
        MedicalPersonnel.is_active == True,
        or_(
            MedicalPersonnel.current_status.in_(['on_leave', 'off_duty']),
            MedicalPersonnel.employment_status.in_(['suspended', 'inactive'])
        )
    ).count()

    # Alerts
    driver_needed = 1 if available_count == 0 else 0
    currently_assigned = assigned_count

    # Role counts for chart
    role_counts_raw = db.session.query(
        func.lower(MedicalPersonnel.role),
        func.count(MedicalPersonnel.id)
    ).filter(
        MedicalPersonnel.is_active == True
    ).group_by(func.lower(MedicalPersonnel.role)).all()
    role_counts = {'doctor': 0, 'nurse': 0, 'driver': 0, 'staff': 0}
    for role, count in role_counts_raw:
        if role in ['doctor']:
            role_counts['doctor'] += count
        elif role in ['nurse', 'paramedic']:
            role_counts['nurse'] += count
        elif role in ['driver']:
            role_counts['driver'] += count
        else:
            role_counts['staff'] += count

    # Resolve assignment display
    assignment_map = {}
    for p in personnel_items:
        assigned_to = p.current_assignment or 'None'
        if p.assigned_vehicle_id:
            amb = Ambulance.query.get(p.assigned_vehicle_id)
            if amb:
                assigned_to = amb.vehicle_id
        assignment_map[p.id] = assigned_to

    stats = MHOStaffService.get_dashboard_statistics()
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)

    return render_template(
        'admin/dashboards/mho_staff/medical_personnel.html',
        title='Medical Personnel',
        personnel_items=personnel_items,
        assignment_map=assignment_map,
        pagination=pagination,
        filters={
            'search': search,
            'role': role_filter,
            'status': status_filter,
            'availability': availability_filter
        },
        summary={
            'total': total_personnel,
            'available': available_count,
            'assigned': assigned_count,
            'unavailable': unavailable_count
        },
        alerts={
            'unavailable': unavailable_count,
            'driver_needed': driver_needed,
            'assigned': currently_assigned
        },
        role_counts=role_counts,
        pending_scheduling=stats.get('pending_scheduling', 0),
        active_dispatches=stats.get('active_dispatches', 0),
        unread_count=unread_count
    )


@mho_staff_bp.route('/medical-personnel/add', methods=['POST'])
@admin_required
def add_medical_personnel():
    """Add medical personnel"""
    try:
        full_name = (request.form.get('full_name') or '').strip()
        role = (request.form.get('role') or '').strip().lower()
        phone_number = (request.form.get('phone_number') or '').strip()
        address = (request.form.get('address') or '').strip()

        if not full_name or not role or not phone_number:
            flash('Full Name, Role, and Contact Number are required.', 'danger')
            return redirect(url_for('mho_staff.assign_personnel'))

        name_parts = full_name.split()
        first_name = name_parts[0]
        last_name = name_parts[-1] if len(name_parts) > 1 else 'N/A'
        middle_name = ' '.join(name_parts[1:-1]) if len(name_parts) > 2 else None

        # Generate MP-YYYY-XXXX ID
        year_str = datetime.utcnow().strftime('%Y')
        year_count = MedicalPersonnel.query.filter(
            MedicalPersonnel.employee_id.like(f'MP-{year_str}-%')
        ).count()
        employee_id = f"MP-{year_str}-{str(year_count + 1).zfill(4)}"

        new_personnel = MedicalPersonnel(
            employee_id=employee_id,
            first_name=first_name,
            last_name=last_name,
            middle_name=middle_name,
            role=role,
            phone_number=phone_number,
            notes=address,
            current_status='available',
            employment_status='active',
            date_hired=date.today(),
            is_active=True
        )
        db.session.add(new_personnel)
        db.session.commit()
        flash('Medical personnel added successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error adding personnel: {str(e)}', 'danger')
    return redirect(url_for('mho_staff.assign_personnel'))


@mho_staff_bp.route('/medical-personnel/edit/<int:personnel_id>', methods=['POST'])
@admin_required
def edit_medical_personnel(personnel_id):
    """Edit medical personnel basic info"""
    try:
        personnel = MedicalPersonnel.query.get_or_404(personnel_id)
        full_name = (request.form.get('full_name') or '').strip()
        role = (request.form.get('role') or '').strip().lower()
        phone_number = (request.form.get('phone_number') or '').strip()
        address = (request.form.get('address') or '').strip()

        if full_name:
            name_parts = full_name.split()
            personnel.first_name = name_parts[0]
            personnel.last_name = name_parts[-1] if len(name_parts) > 1 else personnel.last_name
            personnel.middle_name = ' '.join(name_parts[1:-1]) if len(name_parts) > 2 else None
        if role:
            personnel.role = role
        if phone_number:
            personnel.phone_number = phone_number
        personnel.notes = address

        db.session.commit()
        flash('Personnel updated successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error updating personnel: {str(e)}', 'danger')
    return redirect(url_for('mho_staff.assign_personnel'))


@mho_staff_bp.route('/medical-personnel/<int:personnel_id>')
@admin_required
def medical_personnel_details(personnel_id):
    """Medical personnel details page"""
    personnel = MedicalPersonnel.query.get_or_404(personnel_id)
    assigned_ambulance = Ambulance.query.get(personnel.assigned_vehicle_id) if personnel.assigned_vehicle_id else None

    latest_schedule = PersonnelSchedule.query.filter_by(
        personnel_id=personnel.id
    ).order_by(PersonnelSchedule.date.desc()).first()

    stats = MHOStaffService.get_dashboard_statistics()
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)

    return render_template(
        'admin/dashboards/mho_staff/medical_personnel_details.html',
        title=f'Medical Personnel - {personnel.get_full_name()}',
        personnel=personnel,
        assigned_ambulance=assigned_ambulance,
        latest_schedule=latest_schedule,
        pending_scheduling=stats.get('pending_scheduling', 0),
        active_dispatches=stats.get('active_dispatches', 0),
        unread_count=unread_count
    )


@mho_staff_bp.route('/medical-personnel/set-status/<int:personnel_id>', methods=['POST'])
@admin_required
def set_medical_personnel_status(personnel_id):
    """Set personnel availability status"""
    try:
        personnel = MedicalPersonnel.query.get_or_404(personnel_id)
        new_status = (request.form.get('status') or '').strip().lower()

        allowed = {'available', 'assigned', 'on_leave', 'off_duty'}
        if new_status not in allowed:
            flash('Invalid status selected.', 'danger')
            return redirect(url_for('mho_staff.assign_personnel'))

        personnel.current_status = new_status
        if new_status == 'available':
            personnel.current_assignment = None
            personnel.assigned_vehicle_id = None
        db.session.commit()
        flash('Personnel status updated successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error updating status: {str(e)}', 'danger')
    return redirect(url_for('mho_staff.assign_personnel'))

@mho_staff_bp.route('/vehicle-management', methods=['GET', 'POST'])
@admin_required
def vehicle_management():
    """Redirect to dispatch monitoring - Vehicle status is now part of dispatch & monitoring module"""
    flash('Vehicle management is now handled in the Dispatch & Monitoring module.', 'info')
    return redirect(url_for('mho_staff.dispatch_monitoring'))

@mho_staff_bp.route('/fleet-reports')
@admin_required
def fleet_reports():
    """Fleet Reports Interface"""
    
    # Get date range from query parameters
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    
    if date_from:
        date_from = datetime.strptime(date_from, '%Y-%m-%d').date()
    else:
        date_from = date.today().replace(day=1)  # First day of current month
    
    if date_to:
        date_to = datetime.strptime(date_to, '%Y-%m-%d').date()
    else:
        date_to = date.today()
    
    # Get comprehensive fleet report data
    utilization_data = MHOStaffService.get_fleet_utilization_report(date_from, date_to)
    response_metrics = MHOStaffService.get_response_time_metrics(date_from, date_to)
    completion_rates = MHOStaffService.get_service_completion_rates(date_from, date_to)
    peak_usage = MHOStaffService.get_peak_usage_hours(date_from, date_to)
    reliability_score = MHOStaffService.get_fleet_reliability_score()
    overdue_maintenance = MHOStaffService.get_maintenance_schedule_overdue()
    geographic_coverage = MHOStaffService.get_geographic_coverage_report()
    
    # Get chart data
    utilization_chart_data = MHOStaffService.get_utilization_chart_data(date_from, date_to)
    status_distribution = MHOStaffService.get_status_distribution_data()
    
    # Get fleet-specific report data
    from sqlalchemy import func
    
    # Ambulance fleet status
    ambulance_fleet = MHOStaffService.get_ambulance_fleet()
    
    # Ambulance utilization
    ambulance_trips = db.session.query(
        Ambulance.vehicle_id,
        Ambulance.total_trips,
        Ambulance.status
    ).filter(Ambulance.is_active == True).all()
    
    # Vehicle maintenance records (if available) - Get full ambulance objects
    maintenance_records = Ambulance.query.filter_by(is_active=True).all()
    
    # Calculate fleet status counts
    fleet_status_counts = {
        'total': len(ambulance_fleet),
        'available': len([a for a in ambulance_fleet if a.get('status') == 'available']),
        'in_use': len([a for a in ambulance_fleet if a.get('status') == 'in_use']),
        'maintenance': len([a for a in ambulance_fleet if a.get('status') == 'maintenance'])
    }
    
    # Get sidebar data
    stats = MHOStaffService.get_dashboard_statistics()
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)
    
    return render_template('admin/dashboards/mho_staff/fleet_reports.html',
                         title='Fleet Reports',
                         date_from=date_from,
                         date_to=date_to,
                         ambulance_fleet=ambulance_fleet,
                         ambulance_trips=ambulance_trips,
                         maintenance_records=maintenance_records,
                         utilization_data=utilization_data,
                         response_metrics=response_metrics,
                         completion_rates=completion_rates,
                         peak_usage=peak_usage,
                         reliability_score=reliability_score,
                         overdue_maintenance=overdue_maintenance,
                         geographic_coverage=geographic_coverage,
                         utilization_chart_data=utilization_chart_data,
                         status_distribution=status_distribution,
                         fleet_status_counts=fleet_status_counts,
                         pending_scheduling=stats['pending_scheduling'],
                         active_dispatches=stats.get('active_dispatches', 0),
                         unread_count=unread_count)

@mho_staff_bp.route('/fleet-performance-report')
@admin_required
def fleet_performance_report():
    """Generate comprehensive fleet performance report"""
    
    # Get date range from query parameters
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    
    if date_from:
        date_from = datetime.strptime(date_from, '%Y-%m-%d').date()
    else:
        date_from = date.today().replace(day=1)  # First day of current month
    
    if date_to:
        date_to = datetime.strptime(date_to, '%Y-%m-%d').date()
    else:
        date_to = date.today()
    
    # Generate comprehensive report
    performance_report = MHOStaffService.generate_fleet_performance_report(date_from, date_to)
    
    # Get sidebar data
    stats = MHOStaffService.get_dashboard_statistics()
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)
    
    return render_template('admin/dashboards/mho_staff/performance_report.html',
                         title='Fleet Performance Report',
                         date_from=date_from,
                         date_to=date_to,
                         performance_report=performance_report,
                         stats=stats,
                         unread_count=unread_count)

@mho_staff_bp.route('/export-fleet-report')
@admin_required
def export_fleet_report():
    """Export fleet report data - Supports both fleet reports and trip summary reports"""
    
    # Get date range from query parameters
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    export_format = request.args.get('format', 'csv')
    report_type = request.args.get('report_type', 'fleet')  # fleet or trips
    
    if date_from:
        date_from = datetime.strptime(date_from, '%Y-%m-%d').date()
    else:
        date_from = date.today().replace(day=1)
    
    if date_to:
        date_to = datetime.strptime(date_to, '%Y-%m-%d').date()
    else:
        date_to = date.today()
    
    # Export based on report type
    if report_type == 'trips':
        # Export trip summary data
        from sqlalchemy import func
        all_requests = VehicleRequest.query.filter(
            VehicleRequest.submitted_date >= date_from,
            VehicleRequest.submitted_date <= date_to
        ).all()
        
        # Prepare trip data for export
        trip_data = []
        for req in all_requests:
            trip_data.append({
                'request_id': req.id,
                'patient_name': req.patient_name or req.requester_name,
                'destination': req.destination,
                'illness': req.illness_description or 'N/A',
                'status': req.status,
                'driver': req.driver_name or 'Not assigned',
                'nurse': req.nurse_name or 'Not assigned',
                'requested_date': req.requested_date.strftime('%Y-%m-%d') if req.requested_date else 'N/A',
                'scheduled_date': req.scheduled_date.strftime('%Y-%m-%d %H:%M') if req.scheduled_date else 'N/A',
                'completed_date': req.completed_date.strftime('%Y-%m-%d %H:%M') if req.completed_date else 'N/A'
            })
        
        if export_format == 'excel':
            try:
                excel_data = MHOStaffService.export_fleet_data_to_excel(trip_data, 'trip_summary_report')
                if excel_data:
                    from flask import Response
                    return Response(
                        excel_data,
                        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                        headers={'Content-Disposition': f'attachment; filename=trip_summary_{date_from}_{date_to}.xlsx'}
                    )
            except Exception as e:
                flash(f'Excel export failed: {str(e)}', 'warning')
        
        # Fallback to CSV for trips
        csv_data = MHOUtils.export_report_to_csv(trip_data, 'trip_summary_report')
        from flask import Response
        return Response(
            csv_data,
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename=trip_summary_{date_from}_{date_to}.csv'}
        )
    else:
        # Export fleet performance data
        performance_report = MHOStaffService.generate_fleet_performance_report(date_from, date_to)
        
        # Export based on format
        if export_format == 'excel':
            try:
                excel_data = MHOStaffService.export_fleet_data_to_excel(performance_report, 'fleet_report')
                if excel_data:
                    from flask import Response
                    return Response(
                        excel_data,
                        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                        headers={'Content-Disposition': f'attachment; filename=fleet_report_{date_from}_{date_to}.xlsx'}
                    )
            except Exception as e:
                flash(f'Excel export failed: {str(e)}', 'warning')
        
        # Fallback to CSV
        csv_data = MHOUtils.export_report_to_csv(performance_report['utilization_data'], 'fleet_report')
        from flask import Response
        return Response(
            csv_data,
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename=fleet_report_{date_from}_{date_to}.csv'}
        )

@mho_staff_bp.route('/schedule-maintenance', methods=['GET', 'POST'])
@admin_required
def schedule_maintenance():
    """Redirect to dispatch monitoring - Maintenance scheduling is now part of dispatch & monitoring module"""
    flash('Vehicle maintenance is now handled in the Dispatch & Monitoring module.', 'info')
    return redirect(url_for('mho_staff.dispatch_monitoring'))

def _ambulance_unit_for_vehicle_request(req):
    """Resolve ambulance vehicle_id for a vehicle request (same logic as dispatch)."""
    ambulance = Ambulance.query.filter_by(current_request_id=req.id).first()
    if ambulance:
        return ambulance.vehicle_id
    activity = MedicalActivity.query.filter_by(
        request_id=req.id,
        activity_type='scheduled'
    ).order_by(MedicalActivity.start_time.desc()).first()
    if activity and activity.ambulance_id:
        amb = Ambulance.query.get(activity.ambulance_id)
        if amb:
            return amb.vehicle_id
    return 'Not assigned'


def _pickup_location_for_request(req):
    if getattr(req, 'citizen', None) and req.citizen.barangay:
        return req.citizen.barangay
    return 'N/A'


@mho_staff_bp.route('/medical-reports')
@admin_required
def medical_reports():
    """MHO Reports – operations, dispatch, personnel, exports."""
    date_from_str = request.args.get('date_from')
    date_to_str = request.args.get('date_to')
    report_type = (request.args.get('report_type') or 'dispatch').strip().lower()
    status_filter = (request.args.get('status') or '').strip().lower()
    page = request.args.get('page', 1, type=int)
    per_page = 15

    if date_from_str:
        try:
            date_from = datetime.strptime(date_from_str, '%Y-%m-%d').date()
        except ValueError:
            date_from = date.today().replace(day=1)
    else:
        date_from = date.today().replace(day=1)

    if date_to_str:
        try:
            date_to = datetime.strptime(date_to_str, '%Y-%m-%d').date()
        except ValueError:
            date_to = date.today()
    else:
        date_to = date.today()

    start_dt = datetime.combine(date_from, dt_time.min)
    end_dt = datetime.combine(date_to, dt_time.max)

    # --- Summary cards (date range on submitted_date for vehicle requests) ---
    vr_in_range = VehicleRequest.query.filter(
        VehicleRequest.submitted_date >= start_dt,
        VehicleRequest.submitted_date <= end_dt
    )
    total_vehicle_requests = vr_in_range.count()

    dispatch_base = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['scheduled', 'in_transit', 'completed']),
        VehicleRequest.submitted_date >= start_dt,
        VehicleRequest.submitted_date <= end_dt
    )
    total_dispatch = dispatch_base.count()
    active_dispatch = dispatch_base.filter_by(status='in_transit').count()
    completed_dispatch = dispatch_base.filter_by(status='completed').count()

    total_personnel = MedicalPersonnel.query.filter_by(is_active=True).count()
    ambulance_counts = {
        'available': Ambulance.query.filter_by(is_active=True, status='available').count(),
        'in_use': Ambulance.query.filter_by(is_active=True, status='in_use').count(),
        'maintenance': Ambulance.query.filter_by(is_active=True, status='maintenance').count()
    }

    # Dispatch status pie (same window)
    pending_dispatch = dispatch_base.filter_by(status='scheduled').count()
    chart_dispatch_status = {
        'completed': completed_dispatch,
        'ongoing': active_dispatch,
        'pending': pending_dispatch
    }

    # Main table (paginated for dispatch + vehicle_requests)
    pagination = None
    report_rows = []

    if report_type == 'vehicle_requests':
        vq = VehicleRequest.query.options(joinedload(VehicleRequest.citizen)).filter(
            VehicleRequest.submitted_date >= start_dt,
            VehicleRequest.submitted_date <= end_dt
        )
        if status_filter == 'completed':
            vq = vq.filter_by(status='completed')
        elif status_filter in ('ongoing', 'in_transit'):
            vq = vq.filter_by(status='in_transit')
        elif status_filter in ('pending', 'scheduled'):
            vq = vq.filter(VehicleRequest.status.in_(['pending', 'approved', 'scheduled']))
        pagination = vq.order_by(VehicleRequest.submitted_date.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        for req in pagination.items:
            unit = _ambulance_unit_for_vehicle_request(req)
            y = req.scheduled_date.year if req.scheduled_date else datetime.utcnow().year
            dispatch_id = f"D-{y}-{str(req.id).zfill(4)}" if req.status in ('scheduled', 'in_transit', 'completed') else '—'
            if req.status == 'completed':
                disp_status = 'Completed'
            elif req.status == 'in_transit':
                disp_status = 'Ongoing'
            elif req.status == 'scheduled':
                disp_status = 'Pending'
            else:
                disp_status = req.status.replace('_', ' ').title()
            disp_date = req.submitted_date.date() if req.submitted_date else None
            report_rows.append({
                'dispatch_id': dispatch_id,
                'request_id': f"VR-{str(req.id).zfill(4)}",
                'patient': req.patient_name or req.requester_name or 'N/A',
                'ambulance': unit,
                'driver': req.driver_name or 'Not assigned',
                'personnel': req.nurse_name or 'Not assigned',
                'pickup': _pickup_location_for_request(req),
                'destination': req.destination or 'N/A',
                'date': disp_date,
                'status': disp_status,
                'raw_status': req.status
            })
    elif report_type == 'dispatch':
        table_query = VehicleRequest.query.options(joinedload(VehicleRequest.citizen)).filter(
            VehicleRequest.status.in_(['scheduled', 'in_transit', 'completed']),
            VehicleRequest.submitted_date >= start_dt,
            VehicleRequest.submitted_date <= end_dt
        )
        if status_filter == 'completed':
            table_query = table_query.filter_by(status='completed')
        elif status_filter in ('ongoing', 'in_transit'):
            table_query = table_query.filter_by(status='in_transit')
        elif status_filter in ('pending', 'scheduled'):
            table_query = table_query.filter_by(status='scheduled')
        pagination = table_query.order_by(
            (VehicleRequest.scheduled_date.is_(None)).asc(),
            VehicleRequest.scheduled_date.desc(),
            VehicleRequest.id.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        for req in pagination.items:
            unit = _ambulance_unit_for_vehicle_request(req)
            y = req.scheduled_date.year if req.scheduled_date else datetime.utcnow().year
            dispatch_id = f"D-{y}-{str(req.id).zfill(4)}"
            if req.status == 'completed':
                disp_status = 'Completed'
            elif req.status == 'in_transit':
                disp_status = 'Ongoing'
            else:
                disp_status = 'Pending'
            disp_date = req.scheduled_date.date() if req.scheduled_date else (
                req.submitted_date.date() if req.submitted_date else None
            )
            report_rows.append({
                'dispatch_id': dispatch_id,
                'request_id': f"VR-{str(req.id).zfill(4)}",
                'patient': req.patient_name or req.requester_name or 'N/A',
                'ambulance': unit,
                'driver': req.driver_name or 'Not assigned',
                'personnel': req.nurse_name or 'Not assigned',
                'pickup': _pickup_location_for_request(req),
                'destination': req.destination or 'N/A',
                'date': disp_date,
                'status': disp_status,
                'raw_status': req.status
            })

    # Monthly dispatch activity (last 6 months, all time not filtered by page)
    monthly_labels = []
    monthly_values = []
    for i in range(5, -1, -1):
        ref = date.today().replace(day=1)
        y, m = ref.year, ref.month
        for _ in range(i):
            m -= 1
            if m < 1:
                m = 12
                y -= 1
        from calendar import monthrange
        first = date(y, m, 1)
        last = date(y, m, monthrange(y, m)[1])
        cnt = VehicleRequest.query.filter(
            VehicleRequest.status.in_(['scheduled', 'in_transit', 'completed']),
            func.date(VehicleRequest.submitted_date) >= first,
            func.date(VehicleRequest.submitted_date) <= last
        ).count()
        monthly_labels.append(first.strftime('%b'))
        monthly_values.append(cnt)

    # Personnel role distribution (active staff)
    role_counts_raw = db.session.query(
        func.lower(MedicalPersonnel.role),
        func.count(MedicalPersonnel.id)
    ).filter(MedicalPersonnel.is_active == True).group_by(func.lower(MedicalPersonnel.role)).all()
    personnel_chart = {'drivers': 0, 'nurses': 0, 'doctors': 0, 'staff': 0}
    for role, cnt in role_counts_raw:
        role = (role or '').lower()
        if role == 'driver':
            personnel_chart['drivers'] += cnt
        elif role in ('nurse', 'paramedic'):
            personnel_chart['nurses'] += cnt
        elif role == 'doctor':
            personnel_chart['doctors'] += cnt
        else:
            personnel_chart['staff'] += cnt

    # Ambulance usage chart (top units in range – full dataset count)
    full_dispatch = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['scheduled', 'in_transit', 'completed']),
        VehicleRequest.submitted_date >= start_dt,
        VehicleRequest.submitted_date <= end_dt
    ).all()
    full_usage = {}
    for req in full_dispatch:
        u = _ambulance_unit_for_vehicle_request(req)
        if u != 'Not assigned':
            full_usage[u] = full_usage.get(u, 0) + 1
    ambulance_chart_labels = list(full_usage.keys())[:8] or ['No data']
    ambulance_chart_values = [full_usage.get(l, 0) for l in ambulance_chart_labels] if full_usage else [0]
    ambulance_usage_sorted = sorted(full_usage.items(), key=lambda x: (-x[1], x[0]))

    # Personnel report rows (activities in range)
    personnel_rows = db.session.query(
        MedicalPersonnel.employee_id,
        MedicalPersonnel.first_name,
        MedicalPersonnel.last_name,
        MedicalPersonnel.role,
        func.count(MedicalActivity.id).label('acts')
    ).join(
        MedicalActivity,
        (MedicalActivity.driver_id == MedicalPersonnel.id) |
        (MedicalActivity.nurse_id == MedicalPersonnel.id)
    ).filter(
        MedicalActivity.timestamp >= start_dt,
        MedicalActivity.timestamp <= end_dt
    ).group_by(
        MedicalPersonnel.id,
        MedicalPersonnel.employee_id,
        MedicalPersonnel.first_name,
        MedicalPersonnel.last_name,
        MedicalPersonnel.role
    ).limit(50).all()

    # Optional grouped views (full dispatch set in range)
    grouped_by_ambulance = {}
    grouped_by_status = {'Completed': 0, 'Ongoing': 0, 'Pending': 0}
    for req in full_dispatch:
        u = _ambulance_unit_for_vehicle_request(req)
        if u != 'Not assigned':
            grouped_by_ambulance.setdefault(u, []).append(req.id)
        if req.status == 'completed':
            grouped_by_status['Completed'] += 1
        elif req.status == 'in_transit':
            grouped_by_status['Ongoing'] += 1
        else:
            grouped_by_status['Pending'] += 1

    stats = MHOStaffService.get_dashboard_statistics()
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)

    return render_template(
        'admin/dashboards/mho_staff/medical_reports.html',
        title='Reports',
        date_from=date_from,
        date_to=date_to,
        report_type=report_type,
        status_filter=status_filter,
        pagination=pagination,
        report_rows=report_rows,
        summary={
            'total_vehicle_requests': total_vehicle_requests,
            'total_dispatch': total_dispatch,
            'active_dispatch': active_dispatch,
            'completed_dispatch': completed_dispatch,
            'total_personnel': total_personnel
        },
        ambulance_counts=ambulance_counts,
        chart_dispatch_status=chart_dispatch_status,
        monthly_labels=monthly_labels,
        monthly_values=monthly_values,
        personnel_chart=personnel_chart,
        ambulance_chart_labels=ambulance_chart_labels,
        ambulance_chart_values=ambulance_chart_values,
        personnel_rows=personnel_rows,
        ambulance_usage_by_unit=full_usage,
        ambulance_usage_sorted=ambulance_usage_sorted,
        grouped_by_ambulance=grouped_by_ambulance,
        grouped_by_status=grouped_by_status,
        pending_scheduling=stats.get('pending_scheduling', 0),
        active_dispatches=stats.get('active_dispatches', 0),
        unread_count=unread_count
    )


@mho_staff_bp.route('/export-mho-reports')
@admin_required
def export_mho_reports():
    """CSV export for MHO reports table."""
    date_from_str = request.args.get('date_from')
    date_to_str = request.args.get('date_to')
    status_filter = (request.args.get('status') or '').strip().lower()

    if date_from_str:
        date_from = datetime.strptime(date_from_str, '%Y-%m-%d').date()
    else:
        date_from = date.today().replace(day=1)
    if date_to_str:
        date_to = datetime.strptime(date_to_str, '%Y-%m-%d').date()
    else:
        date_to = date.today()

    start_dt = datetime.combine(date_from, dt_time.min)
    end_dt = datetime.combine(date_to, dt_time.max)

    q = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['scheduled', 'in_transit', 'completed']),
        VehicleRequest.submitted_date >= start_dt,
        VehicleRequest.submitted_date <= end_dt
    )
    if status_filter == 'completed':
        q = q.filter_by(status='completed')
    elif status_filter in ('ongoing', 'in_transit'):
        q = q.filter_by(status='in_transit')
    elif status_filter in ('pending', 'scheduled'):
        q = q.filter_by(status='scheduled')

    rows = q.order_by(VehicleRequest.id.desc()).limit(2000).all()

    import io
    import csv
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        'Report Title', 'MHO Operations Report',
        'Date Range', f'{date_from} to {date_to}',
        'Total Rows', len(rows)
    ])
    w.writerow([])
    w.writerow([
        'Dispatch ID', 'Request ID', 'Patient Name', 'Ambulance', 'Driver', 'Personnel',
        'Pickup Location', 'Destination', 'Date', 'Status'
    ])
    for req in rows:
        unit = _ambulance_unit_for_vehicle_request(req)
        y = req.scheduled_date.year if req.scheduled_date else datetime.utcnow().year
        dispatch_id = f"D-{y}-{str(req.id).zfill(4)}"
        st = 'Completed' if req.status == 'completed' else ('Ongoing' if req.status == 'in_transit' else 'Pending')
        d = req.scheduled_date.date() if req.scheduled_date else (req.submitted_date.date() if req.submitted_date else '')
        pickup = _pickup_location_for_request(req)
        if pickup == 'N/A':
            pickup = ''
        w.writerow([
            dispatch_id,
            f"VR-{str(req.id).zfill(4)}",
            req.patient_name or req.requester_name or '',
            unit,
            req.driver_name or '',
            req.nurse_name or '',
            pickup,
            req.destination or '',
            d,
            st
        ])

    from flask import Response
    return Response(
        buf.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename=mho_report_{date_from}_{date_to}.csv'}
    )

@mho_staff_bp.route('/view-request/<int:request_id>')
@admin_required
def view_request(request_id):
    """View detailed request information"""
    request_obj = VehicleRequest.query.get_or_404(request_id)
    
    # Get sidebar data
    stats = MHOStaffService.get_dashboard_statistics()
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)
    
    return render_template('admin/dashboards/mho_staff/view_request.html',
                         title=f'Request Details #{request_id}',
                         request=request_obj,
                         pending_scheduling=stats['pending_scheduling'],
                         active_dispatches=stats.get('active_dispatches', 0),
                         unread_count=unread_count)

def _build_schedule_assignment(sched, person):
    """Prefer schedule notes, then vehicle code, then shift label."""
    if sched.notes and str(sched.notes).strip():
        return str(sched.notes).strip()
    if person.assigned_vehicle_id:
        amb = Ambulance.query.get(person.assigned_vehicle_id)
        if amb and amb.vehicle_id:
            return amb.vehicle_id
    if person.current_assignment and str(person.current_assignment).strip():
        return str(person.current_assignment).strip()
    labels = {
        'morning': 'Morning shift',
        'afternoon': 'Afternoon shift',
        'night': 'Night shift',
        'full_day': 'Full day',
    }
    return labels.get((sched.shift_type or '').lower(), sched.shift_type or '—')


def _today_dispatch_requests():
    """Vehicle requests scheduled or in transit for calendar today."""
    today = date.today()
    return VehicleRequest.query.filter(
        VehicleRequest.status.in_(['scheduled', 'in_transit']),
        VehicleRequest.scheduled_date.isnot(None),
        func.date(VehicleRequest.scheduled_date) == today
    ).order_by(VehicleRequest.scheduled_date.asc()).all()


def _merge_today_personnel_panel(today_scheds):
    """Combine shift schedules + today's dispatch crew names."""
    seen = set()
    panel = []

    def add_entry(name, role, assignment, t):
        if not name or not str(name).strip():
            return
        key = (str(name).strip().lower(), str(assignment or ''))
        if key in seen:
            return
        seen.add(key)
        panel.append({
            'role': role or 'staff',
            'name': str(name).strip(),
            'assignment': assignment or '—',
            'time': t
        })

    for sched, person in today_scheds:
        add_entry(
            person.get_full_name(),
            person.role,
            _build_schedule_assignment(sched, person),
            sched.start_time
        )

    for vr in _today_dispatch_requests():
        t = vr.scheduled_date.time() if vr.scheduled_date else None
        if vr.driver_name:
            add_entry(vr.driver_name, 'driver', f'Dispatch #{vr.id}', t)
        if vr.nurse_name:
            add_entry(vr.nurse_name, 'nurse', f'Dispatch #{vr.id}', t)

    return panel


def _on_duty_today_count(today_scheds):
    """Unique active staff: scheduled shifts today + names on today's dispatch."""
    ids = set()
    for sched, person in today_scheds:
        ids.add(person.id)
    active = MedicalPersonnel.query.filter_by(is_active=True).all()
    by_name = {}
    for p in active:
        by_name[p.get_full_name().strip().lower()] = p.id
    for vr in _today_dispatch_requests():
        for nm in (vr.driver_name, vr.nurse_name):
            if not nm:
                continue
            pid = by_name.get(nm.strip().lower())
            if pid:
                ids.add(pid)
    return len(ids)


def _parse_time_field(s):
    """Parse HTML time input value to datetime.time."""
    if not s or not str(s).strip():
        return None
    s = str(s).strip()
    for fmt in ('%H:%M:%S', '%H:%M'):
        try:
            return datetime.strptime(s, fmt).time()
        except ValueError:
            continue
    return None


def _redirect_after_schedule_action():
    """Preserve list filters after add/update/cancel."""
    q = {}
    for form_key, arg in (
        ('return_date', 'date'),
        ('return_role', 'role'),
        ('return_status', 'status'),
    ):
        v = (request.form.get(form_key) or '').strip()
        if v:
            q[arg] = v
    pg = request.form.get('return_page', type=int)
    if pg and pg > 1:
        q['page'] = pg
    return redirect(url_for('mho_staff.personnel_schedule', **q))


ALLOWED_SHIFT_TYPES = frozenset({'morning', 'afternoon', 'night', 'full_day'})


@mho_staff_bp.route('/personnel-schedule', methods=['GET'])
@admin_required
def personnel_schedule():
    """Personnel Schedule page - staff schedules, assignments, and availability"""
    # Filters
    date_str = (request.args.get('date') or '').strip()
    role_filter = (request.args.get('role') or '').strip().lower()
    status_filter = (request.args.get('status') or '').strip().lower()

    page = request.args.get('page', 1, type=int)
    per_page = 10

    query = db.session.query(PersonnelSchedule, MedicalPersonnel).join(
        MedicalPersonnel, PersonnelSchedule.personnel_id == MedicalPersonnel.id
    )

    if date_str:
        try:
            d = datetime.strptime(date_str, '%Y-%m-%d').date()
            query = query.filter(PersonnelSchedule.date == d)
        except ValueError:
            pass

    if role_filter:
        if role_filter == 'nurse':
            query = query.filter(func.lower(MedicalPersonnel.role).in_(['nurse', 'paramedic']))
        else:
            query = query.filter(func.lower(MedicalPersonnel.role) == role_filter)

    if status_filter:
        if status_filter in ('on duty', 'assigned'):
            query = query.filter(PersonnelSchedule.status == 'scheduled')
        elif status_filter == 'completed':
            query = query.filter(PersonnelSchedule.status == 'completed')
        elif status_filter == 'cancelled':
            query = query.filter(PersonnelSchedule.status == 'cancelled')
        elif status_filter in ('off duty', 'no show', 'no_show'):
            query = query.filter(PersonnelSchedule.status == 'no_show')

    pagination = query.order_by(
        PersonnelSchedule.date.desc(),
        PersonnelSchedule.start_time.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)

    schedule_rows = []
    for sched, person in pagination.items:
        assignment = _build_schedule_assignment(sched, person)
        schedule_rows.append({
            'date': sched.date,
            'time': sched.start_time,
            'end_time': sched.end_time,
            'personnel_name': person.get_full_name(),
            'role': person.role,
            'assignment': assignment,
            'status': sched.status,
            'personnel_id': person.id,
            'schedule_id': sched.id,
            'shift_type': sched.shift_type,
            'notes': sched.notes or '',
        })

    # KPIs
    total_schedules = PersonnelSchedule.query.count()
    today_scheds = db.session.query(PersonnelSchedule, MedicalPersonnel).join(
        MedicalPersonnel, PersonnelSchedule.personnel_id == MedicalPersonnel.id
    ).filter(
        PersonnelSchedule.date == date.today(),
        PersonnelSchedule.status == 'scheduled'
    ).order_by(PersonnelSchedule.start_time.asc()).all()

    on_duty_today = _on_duty_today_count(today_scheds)
    available_today = MedicalPersonnel.query.filter(
        MedicalPersonnel.is_active == True,
        MedicalPersonnel.current_status == 'available'
    ).count()
    off_duty = MedicalPersonnel.query.filter(
        MedicalPersonnel.is_active == True,
        MedicalPersonnel.current_status.in_(['off_duty', 'on_leave'])
    ).count()

    today_personnel = _merge_today_personnel_panel(today_scheds)

    # Role distribution for charts
    role_counts_raw = db.session.query(
        func.lower(MedicalPersonnel.role),
        func.count(MedicalPersonnel.id)
    ).filter(
        MedicalPersonnel.is_active == True
    ).group_by(func.lower(MedicalPersonnel.role)).all()
    role_counts = {'doctor': 0, 'nurse': 0, 'driver': 0, 'staff': 0}
    for role, count in role_counts_raw:
        if role in ['doctor']:
            role_counts['doctor'] += count
        elif role in ['nurse', 'paramedic']:
            role_counts['nurse'] += count
        elif role in ['driver']:
            role_counts['driver'] += count
        else:
            role_counts['staff'] += count

    stats = MHOStaffService.get_dashboard_statistics()
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)

    all_personnel = MedicalPersonnel.query.filter(
        MedicalPersonnel.is_active == True
    ).order_by(MedicalPersonnel.last_name.asc(), MedicalPersonnel.first_name.asc()).all()

    return render_template(
        'admin/dashboards/mho_staff/personnel_schedule.html',
        title='Personnel Schedule',
        schedule_rows=schedule_rows,
        pagination=pagination,
        filters={'date': date_str, 'role': role_filter, 'status': status_filter},
        summary={
            'total_schedules': total_schedules,
            'on_duty_today': on_duty_today,
            'available_today': available_today,
            'off_duty': off_duty
        },
        today_personnel=today_personnel,
        role_counts=role_counts,
        all_personnel=all_personnel,
        pending_scheduling=stats.get('pending_scheduling', 0),
        active_dispatches=stats.get('active_dispatches', 0),
        unread_count=unread_count
    )


@mho_staff_bp.route('/personnel-schedule/add', methods=['POST'])
@admin_required
def personnel_schedule_add():
    personnel_id = request.form.get('personnel_id', type=int)
    schedule_date_str = (request.form.get('schedule_date') or '').strip()
    shift_type = (request.form.get('shift_type') or 'morning').strip().lower()
    start_s = (request.form.get('start_time') or '').strip()
    end_s = (request.form.get('end_time') or '').strip()
    notes = (request.form.get('notes') or '').strip() or None
    if shift_type not in ALLOWED_SHIFT_TYPES:
        shift_type = 'morning'
    if not personnel_id or not schedule_date_str:
        flash('Please select personnel and schedule date.', 'danger')
        return _redirect_after_schedule_action()
    start_time = _parse_time_field(start_s)
    end_time = _parse_time_field(end_s)
    if not start_time or not end_time:
        flash('Please provide valid start and end times.', 'danger')
        return _redirect_after_schedule_action()
    try:
        schedule_date = datetime.strptime(schedule_date_str, '%Y-%m-%d').date()
    except ValueError:
        flash('Invalid date.', 'danger')
        return _redirect_after_schedule_action()
    ok, msg = MHOStaffService.create_personnel_schedule(
        personnel_id, schedule_date, shift_type, start_time, end_time,
        created_by=current_user.id, notes=notes
    )
    flash(msg, 'success' if ok else 'danger')
    return _redirect_after_schedule_action()


@mho_staff_bp.route('/personnel-schedule/<int:sid>/update', methods=['POST'])
@admin_required
def personnel_schedule_update(sid):
    personnel_id = request.form.get('personnel_id', type=int)
    schedule_date_str = (request.form.get('schedule_date') or '').strip()
    shift_type = (request.form.get('shift_type') or 'morning').strip().lower()
    start_s = (request.form.get('start_time') or '').strip()
    end_s = (request.form.get('end_time') or '').strip()
    notes = (request.form.get('notes') or '').strip() or None
    if shift_type not in ALLOWED_SHIFT_TYPES:
        shift_type = 'morning'
    if not personnel_id or not schedule_date_str:
        flash('Please select personnel and schedule date.', 'danger')
        return _redirect_after_schedule_action()
    start_time = _parse_time_field(start_s)
    end_time = _parse_time_field(end_s)
    if not start_time or not end_time:
        flash('Please provide valid start and end times.', 'danger')
        return _redirect_after_schedule_action()
    try:
        schedule_date = datetime.strptime(schedule_date_str, '%Y-%m-%d').date()
    except ValueError:
        flash('Invalid date.', 'danger')
        return _redirect_after_schedule_action()
    ok, msg = MHOStaffService.update_personnel_schedule(
        sid, personnel_id, schedule_date, shift_type, start_time, end_time, notes=notes
    )
    flash(msg, 'success' if ok else 'danger')
    return _redirect_after_schedule_action()


@mho_staff_bp.route('/personnel-schedule/<int:sid>/cancel', methods=['POST'])
@admin_required
def personnel_schedule_cancel(sid):
    ok, msg = MHOStaffService.cancel_personnel_schedule(sid)
    flash(msg, 'success' if ok else 'danger')
    return _redirect_after_schedule_action()


@mho_staff_bp.route('/personnel-schedule/<int:sid>/edit-data')
@admin_required
def personnel_schedule_edit_data(sid):
    sched = PersonnelSchedule.query.get_or_404(sid)
    person = MedicalPersonnel.query.get_or_404(sched.personnel_id)
    return jsonify({
        'id': sched.id,
        'personnel_id': sched.personnel_id,
        'personnel_name': person.get_full_name(),
        'date': sched.date.isoformat(),
        'shift_type': sched.shift_type,
        'start_time': sched.start_time.strftime('%H:%M'),
        'end_time': sched.end_time.strftime('%H:%M'),
        'notes': sched.notes or '',
        'status': sched.status,
    })


# API Endpoints for AJAX requests

@mho_staff_bp.route('/api/available-personnel/<role>')
@admin_required
def api_available_personnel(role):
    """API endpoint to get available personnel by role"""
    personnel = MHOStaffService.get_available_personnel_by_role(role)
    
    return jsonify([{
        'id': p.id,
        'name': p.get_full_name(),
        'employee_id': p.employee_id,
        'status': p.current_status
    } for p in personnel])

@mho_staff_bp.route('/api/available-ambulances')
@admin_required
def api_available_ambulances():
    """API endpoint to get available ambulances"""
    ambulances = MHOStaffService.get_available_ambulances()
    
    return jsonify([{
        'id': a.id,
        'vehicle_id': a.vehicle_id,
        'plate_number': a.plate_number,
        'vehicle_type': a.vehicle_type,
        'status': a.status
    } for a in ambulances])

@mho_staff_bp.route('/api/dashboard-stats')
@admin_required
def api_dashboard_stats():
    """API endpoint to get dashboard statistics for real-time updates"""
    stats = MHOStaffService.get_dashboard_statistics()
    return jsonify(stats)

@mho_staff_bp.route('/dispatch-monitoring')
@admin_required
def dispatch_monitoring():
    """Dispatch Management - filters, KPIs, and monitoring"""

    # Filters
    status_filter = (request.args.get('status') or '').strip()
    date_filter = (request.args.get('date') or '').strip()  # YYYY-MM-DD
    search = (request.args.get('search') or '').strip()

    dispatch_query = VehicleRequest.query.filter(
        VehicleRequest.status.in_(['scheduled', 'in_transit', 'completed'])
    )

    if status_filter:
        dispatch_query = dispatch_query.filter(VehicleRequest.status == status_filter)

    if date_filter:
        try:
            parsed_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            dispatch_query = dispatch_query.filter(func.date(VehicleRequest.scheduled_date) == parsed_date)
        except ValueError:
            pass

    if search:
        like = f"%{search}%"
        dispatch_query = dispatch_query.filter(
            or_(
                VehicleRequest.patient_name.ilike(like),
                VehicleRequest.requester_name.ilike(like),
                VehicleRequest.driver_name.ilike(like),
                VehicleRequest.destination.ilike(like)
            )
        )

    # MariaDB/MySQL doesn't support "NULLS LAST" syntax.
    # Emulate it by sorting NULL scheduled_date rows last.
    page = request.args.get('page', 1, type=int)
    per_page = 15
    pagination = dispatch_query.order_by(
        (VehicleRequest.scheduled_date.is_(None)).asc(),
        VehicleRequest.scheduled_date.desc(),
        VehicleRequest.id.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)

    # Build table rows with ambulance lookup (current page only)
    dispatch_rows = []
    for req in pagination.items:
        ambulance_unit = 'Not assigned'
        ambulance = Ambulance.query.filter_by(current_request_id=req.id).first()
        if ambulance:
            ambulance_unit = ambulance.vehicle_id
        else:
            activity = MedicalActivity.query.filter_by(
                request_id=req.id,
                activity_type='scheduled'
            ).order_by(MedicalActivity.start_time.desc()).first()
            if activity and activity.ambulance_id:
                amb = Ambulance.query.get(activity.ambulance_id)
                if amb:
                    ambulance_unit = amb.vehicle_id

        dispatch_rows.append({
            'request_id': req.id,
            'dispatch_id': f"D-{req.scheduled_date.strftime('%Y') if req.scheduled_date else datetime.utcnow().strftime('%Y')}-{str(req.id).zfill(4)}",
            'request_code': f"VR-{str(req.id).zfill(4)}",
            'ambulance': ambulance_unit,
            'driver': req.driver_name or 'Not assigned',
            'nurse': req.nurse_name or 'Not assigned',
            'patient': req.patient_name or req.requester_name,
            'contact_number': req.contact_number,
            'pickup_location': getattr(req, 'pickup_location', None) or getattr(req, 'address', None),
            'destination': req.destination,
            'dispatch_time': req.scheduled_date,
            'status': req.status,
            'request_obj': req
        })

    # KPIs (overall, not filtered)
    total_dispatch = VehicleRequest.query.filter(VehicleRequest.status.in_(['scheduled', 'in_transit', 'completed'])).count()
    pending_dispatch = VehicleRequest.query.filter_by(status='scheduled').count()
    active_dispatch = VehicleRequest.query.filter_by(status='in_transit').count()
    completed_dispatch = VehicleRequest.query.filter_by(status='completed').count()

    # Ambulance status tracking
    ambulance_status_counts = {
        'available': Ambulance.query.filter_by(is_active=True, status='available').count(),
        'in_use': Ambulance.query.filter_by(is_active=True, status='in_use').count(),
        'maintenance': Ambulance.query.filter_by(is_active=True, status='maintenance').count()
    }

    # Get available ambulances for status updates table
    ambulances = Ambulance.query.filter_by(is_active=True).order_by(Ambulance.vehicle_id.asc()).all()

    # Sidebar data
    stats = MHOStaffService.get_dashboard_statistics()
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)

    return render_template(
        'admin/dashboards/mho_staff/dispatch_monitoring.html',
        title='Dispatch Management',
        dispatch_rows=dispatch_rows,
        pagination=pagination,
        filters={'status': status_filter, 'date': date_filter, 'search': search},
        kpis={
            'total': total_dispatch,
            'pending': pending_dispatch,
            'active': active_dispatch,
            'completed': completed_dispatch
        },
        ambulance_status_counts=ambulance_status_counts,
        ambulances=ambulances,
        pending_scheduling=stats.get('pending_scheduling', 0),
        active_dispatches=stats.get('active_dispatches', 0),
        unread_count=unread_count
    )


@mho_staff_bp.route('/dispatch-details/<int:request_id>')
@admin_required
def dispatch_details(request_id):
    """Dispatch Details page for a vehicle request dispatch"""
    req = VehicleRequest.query.get_or_404(request_id)

    # Ambulance lookup
    ambulance_unit = 'Not assigned'
    ambulance = Ambulance.query.filter_by(current_request_id=req.id).first()
    if ambulance:
        ambulance_unit = ambulance.vehicle_id
    else:
        activity = MedicalActivity.query.filter_by(
            request_id=req.id,
            activity_type='scheduled'
        ).order_by(MedicalActivity.start_time.desc()).first()
        if activity and activity.ambulance_id:
            amb = Ambulance.query.get(activity.ambulance_id)
            if amb:
                ambulance_unit = amb.vehicle_id

    # Timeline (best-effort using MedicalActivity)
    dispatched_at = None
    arrived_at = None
    completed_at = req.completed_date

    dispatched_activity = MedicalActivity.query.filter_by(request_id=req.id, activity_type='on_the_way').order_by(MedicalActivity.timestamp.desc()).first()
    if dispatched_activity:
        dispatched_at = dispatched_activity.timestamp

    arrived_activity = MedicalActivity.query.filter_by(request_id=req.id, activity_type='arrived').order_by(MedicalActivity.timestamp.desc()).first()
    if arrived_activity:
        arrived_at = arrived_activity.timestamp

    dispatch_id = f"D-{req.scheduled_date.strftime('%Y') if req.scheduled_date else datetime.utcnow().strftime('%Y')}-{str(req.id).zfill(4)}"
    request_code = f"VR-{str(req.id).zfill(4)}"

    # Sidebar data
    stats = MHOStaffService.get_dashboard_statistics()
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)

    return render_template(
        'admin/dashboards/mho_staff/dispatch_details.html',
        title=f'Dispatch Details {dispatch_id}',
        dispatch={
            'dispatch_id': dispatch_id,
            'request_code': request_code,
            'request_id': req.id,
            'patient_name': req.patient_name or req.requester_name,
            'contact_number': req.contact_number,
            'pickup_location': getattr(req, 'pickup_location', None) or getattr(req, 'address', None),
            'destination': req.destination,
            'ambulance': ambulance_unit,
            'driver': req.driver_name or 'Not assigned',
            'nurse': req.nurse_name or 'Not assigned',
            'dispatch_time': req.scheduled_date,
            'arrival_time': arrived_at,
            'completion_time': completed_at,
            'current_status': req.status,
            'request_obj': req
        },
        pending_scheduling=stats.get('pending_scheduling', 0),
        active_dispatches=stats.get('active_dispatches', 0),
        unread_count=unread_count
    )


@mho_staff_bp.route('/verify-vehicle-request/<int:request_id>', methods=['POST'])
@admin_required
def verify_vehicle_request(request_id):
    """Verify a pending vehicle request (Submitted -> For Verification)"""
    try:
        req = VehicleRequest.query.get_or_404(request_id)
        if req.status != 'pending':
            flash('Only pending requests can be verified.', 'warning')
            return redirect(url_for('mho_staff.mho_scheduling'))

        req.status = 'under_review'
        req.approved_date = datetime.utcnow()
        req.assigned_to = current_user.id

        # Notify citizen (optional)
        if req.citizen:
            NotificationManager.create_notification(
                citizen_id=req.citizen.id,
                title='Vehicle Request Verified',
                message=f'Your vehicle request (VR-{str(req.id).zfill(4)}) has been verified and is with the Municipal Administrator for approval.',
                notification_type='vehicle_request',
                priority='normal',
                related_id=req.id
            )

        db.session.commit()
        flash('Request verified successfully.', 'success')
        return redirect(url_for('mho_staff.mho_scheduling'))
    except Exception as e:
        db.session.rollback()
        flash(f'Error verifying request: {str(e)}', 'danger')
        return redirect(url_for('mho_staff.mho_scheduling'))

@mho_staff_bp.route('/update-dispatch-status/<int:request_id>', methods=['POST'])
@admin_required
def update_dispatch_status(request_id):
    """Update dispatch status (On the Way, Arrived, Completed)"""
    try:
        data = request.get_json() if request.is_json else request.form
        new_status = data.get('status')
        notes = data.get('notes', '')
        driver_name = data.get('driver_name', '')
        nurse_name = data.get('nurse_name', '')
        
        if not new_status:
            return jsonify({'success': False, 'message': 'Status is required'}), 400
        
        request_obj = VehicleRequest.query.get_or_404(request_id)
        
        # Update status based on action
        if new_status == 'on_the_way':
            if request_obj.status != 'scheduled':
                return jsonify({'success': False, 'message': 'Only scheduled requests can be marked as on the way'}), 400
            request_obj.status = 'in_transit'
            message = "Ambulance is on the way"
            
        elif new_status == 'arrived':
            if request_obj.status != 'in_transit':
                return jsonify({'success': False, 'message': 'Only in-transit requests can be marked as arrived'}), 400
            message = "Ambulance has arrived at pickup location"
            # Status remains 'in_transit' but we log the arrival
            # Update driver and nurse names if provided
            if driver_name:
                request_obj.driver_name = driver_name
            if nurse_name:
                request_obj.nurse_name = nurse_name
            
        elif new_status == 'notes':
            # Just add notes without changing status - don't create activity log for notes only
            if notes:
                request_obj.admin_notes = (request_obj.admin_notes or "") + f"\n{datetime.utcnow().strftime('%Y-%m-%d %H:%M')}: {notes}"
            db.session.commit()
            if request.is_json:
                return jsonify({'success': True, 'message': 'Notes added successfully'})
            else:
                flash('Notes added successfully', 'success')
                return redirect(url_for('mho_staff.dispatch_monitoring'))
            
        elif new_status == 'completed':
            if request_obj.status not in ['in_transit', 'scheduled']:
                return jsonify({'success': False, 'message': 'Invalid status for completion'}), 400
            
            success, completion_message = MHOStaffService.complete_request(
                request_id=request_id,
                outcome_notes=notes,
                current_user_id=current_user.id
            )
            
            if not success:
                return jsonify({'success': False, 'message': completion_message}), 400
            
            if request.is_json:
                return jsonify({'success': True, 'message': completion_message})
            else:
                flash(completion_message, 'success')
                return redirect(url_for('mho_staff.dispatch_monitoring'))
        else:
            return jsonify({'success': False, 'message': 'Invalid status'}), 400
        
        # Update driver and nurse names if provided (for on_the_way status)
        if new_status == 'on_the_way':
            if driver_name:
                request_obj.driver_name = driver_name
            if nurse_name:
                request_obj.nurse_name = nurse_name
        
        # Add notes
        if notes and new_status != 'completed':
            request_obj.admin_notes = (request_obj.admin_notes or "") + f"\n{datetime.utcnow().strftime('%Y-%m-%d %H:%M')}: {notes}"
        
        # Create activity log (skip for completed as it's already logged in complete_request)
        if new_status != 'completed':
            activity = MedicalActivity(
                request_id=request_id,
                activity_type=new_status,
                description=message + (f": {notes}" if notes else ""),
                patient_name=request_obj.patient_name or request_obj.requester_name,
                activity_status='ongoing' if new_status != 'completed' else 'completed',
                created_by=current_user.id
            )
            db.session.add(activity)
        
        # Send notification to citizen
        if request_obj.citizen:
            NotificationManager.create_notification(
                citizen_id=request_obj.citizen.id,
                title=f"Service Update - {message}",
                message=f"Request #{request_id}: {message}",
                notification_type='service_update',
                priority='high',
                related_id=request_id
            )
        
        db.session.commit()
        
        if request.is_json:
            return jsonify({'success': True, 'message': message})
        else:
            flash(message, 'success')
            return redirect(url_for('mho_staff.dispatch_monitoring'))
            
    except Exception as e:
        db.session.rollback()
        if request.is_json:
            return jsonify({'success': False, 'message': f'Error: {str(e)}'}), 500
        else:
            flash(f'Error: {str(e)}', 'danger')
            return redirect(url_for('mho_staff.dispatch_monitoring'))

@mho_staff_bp.route('/notify-personnel/<int:request_id>', methods=['POST'])
@admin_required
def notify_personnel(request_id):
    """Notify assigned driver/nurse about dispatch"""
    try:
        data = request.get_json() if request.is_json else request.form
        notification_type = data.get('type', 'sms')  # sms or email
        message = data.get('message', '')
        
        request_obj = VehicleRequest.query.get_or_404(request_id)
        
        if request_obj.status != 'scheduled':
            return jsonify({'success': False, 'message': 'Only scheduled requests can notify personnel'}), 400
        
        # Get assigned personnel from the request
        driver_name = request_obj.driver_name
        nurse_name = request_obj.nurse_name
        
        # Find personnel by name
        driver = None
        nurse = None
        
        if driver_name:
            # Try to find driver by name
            drivers = MedicalPersonnel.query.filter_by(role='driver', is_active=True).all()
            for d in drivers:
                if driver_name.lower() in d.get_full_name().lower():
                    driver = d
                    break
        
        if nurse_name:
            nurses = MedicalPersonnel.query.filter(
                MedicalPersonnel.role.in_(['nurse', 'paramedic']),
                MedicalPersonnel.is_active == True
            ).all()
            for n in nurses:
                if nurse_name.lower() in n.get_full_name().lower():
                    nurse = n
                    break
        
        # Create default message if not provided
        if not message:
            message = f"Dispatch notification for Request #{request_id}. Patient: {request_obj.patient_name or request_obj.requester_name}. Scheduled: {request_obj.scheduled_date.strftime('%Y-%m-%d %H:%M') if request_obj.scheduled_date else 'TBD'}"
        
        # Send notifications (in a real system, this would send SMS/Email)
        notification_sent = []
        
        if driver:
            # In production, send actual SMS/Email here
            notification_sent.append(f"Driver {driver.get_full_name()}")
        
        if nurse:
            notification_sent.append(f"Nurse {nurse.get_full_name()}")
        
        if not notification_sent:
            return jsonify({'success': False, 'message': 'No personnel assigned to notify'}), 400
        
        # Create activity log
        activity = MedicalActivity(
            request_id=request_id,
            activity_type='notification_sent',
            description=f"Notification sent to: {', '.join(notification_sent)}",
            patient_name=request_obj.patient_name or request_obj.requester_name,
            activity_status='completed',
            created_by=current_user.id
        )
        db.session.add(activity)
        db.session.commit()
        
        success_message = f"Notification sent to {', '.join(notification_sent)}"
        
        if request.is_json:
            return jsonify({'success': True, 'message': success_message})
        else:
            flash(success_message, 'success')
            return redirect(url_for('mho_staff.dispatch_monitoring'))
            
    except Exception as e:
        db.session.rollback()
        if request.is_json:
            return jsonify({'success': False, 'message': f'Error: {str(e)}'}), 500
        else:
            flash(f'Error: {str(e)}', 'danger')
            return redirect(url_for('mho_staff.dispatch_monitoring'))

@mho_staff_bp.route('/update-vehicle-status/<int:ambulance_id>', methods=['POST'])
@admin_required
def update_vehicle_status(ambulance_id):
    """Update vehicle status (Available / Maintenance)"""
    try:
        data = request.get_json() if request.is_json else request.form
        new_status = data.get('status')
        notes = data.get('notes', '')
        
        success, message = MHOStaffService.update_ambulance_status(
            ambulance_id=ambulance_id,
            new_status=new_status,
            notes=notes
        )
        
        if request.is_json:
            return jsonify({'success': success, 'message': message})
        else:
            if success:
                flash(message, 'success')
            else:
                flash(message, 'danger')
            return redirect(url_for('mho_staff.dispatch_monitoring'))
            
    except Exception as e:
        if request.is_json:
            return jsonify({'success': False, 'message': f'Error: {str(e)}'}), 500
        else:
            flash(f'Error: {str(e)}', 'danger')
            return redirect(url_for('mho_staff.dispatch_monitoring'))
