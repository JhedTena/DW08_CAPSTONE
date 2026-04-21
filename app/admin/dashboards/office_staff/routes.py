"""
Office Staff Dashboard Routes
Municipal Government of Nagcarlan - DW08_CAPSTONE
For managing appointments for specific municipal offices
"""

import csv
import io

from flask import (
    render_template,
    request,
    flash,
    redirect,
    url_for,
    jsonify,
    current_app,
    Response,
    abort,
)
from flask_login import login_required, current_user
from app.admin.dashboards.office_staff import office_staff_bp
from app.models import User, Citizen, Appointment, db
from app.utils.decorators import admin_required
from app.utils.notifications import NotificationManager
from app.public.routes import OFFICE_SERVICES
from datetime import datetime, date, timedelta, time as time_cls
from calendar import monthrange
from sqlalchemy import or_, and_, func

PER_PAGE_REQUESTS = 15
PER_PAGE_REPORTS = 25


def get_office_name(office_key):
    """Get the display name for an office key"""
    return OFFICE_SERVICES.get(office_key, {}).get('name', office_key.replace('_', ' ').title())


def _report_filter_clause(office_key, date_from, date_to, status, service):
    clauses = [Appointment.office == office_key]
    if date_from:
        clauses.append(Appointment.appointment_date >= date_from)
    if date_to:
        clauses.append(Appointment.appointment_date <= date_to)
    if status and status != 'all':
        clauses.append(Appointment.status == status)
    if service and service != 'all':
        clauses.append(Appointment.service == service)
    return and_(*clauses)


def _parse_report_dates():
    """Default: current month through today."""
    today = datetime.now().date()
    raw_from = request.args.get('date_from', '').strip()
    raw_to = request.args.get('date_to', '').strip()
    try:
        date_from = datetime.strptime(raw_from, '%Y-%m-%d').date() if raw_from else today.replace(day=1)
    except ValueError:
        date_from = today.replace(day=1)
    try:
        date_to = datetime.strptime(raw_to, '%Y-%m-%d').date() if raw_to else today
    except ValueError:
        date_to = today
    if date_from > date_to:
        date_from, date_to = date_to, date_from
    return date_from, date_to


def _slot_times_workday():
    """9:00 AM–4:00 PM start times, 30-minute steps, skip 12:00 and 12:30 (lunch)."""
    slots = []
    d = date.today()
    t = datetime.combine(d, time_cls(9, 0))
    last_start = datetime.combine(d, time_cls(16, 0))
    while t <= last_start:
        cur = t.time()
        if cur.hour == 12 and cur.minute in (0, 30):
            t += timedelta(minutes=30)
            continue
        slots.append(cur)
        t += timedelta(minutes=30)
    return slots


def _appointment_overlaps_slot(appt, day, slot_start, slot_minutes=30):
    """Whether appointment overlaps [slot_start, slot_start + slot_minutes) on `day`."""
    if appt.appointment_date != day:
        return False
    a_start = datetime.combine(day, appt.appointment_time)
    dur = appt.duration_minutes or 30
    a_end = a_start + timedelta(minutes=dur)
    s_start = datetime.combine(day, slot_start)
    s_end = s_start + timedelta(minutes=slot_minutes)
    return a_start < s_end and a_end > s_start


def _appointments_for_slots(appointments, day, slot_times):
    """Map each slot time (string key HH:MM) to appointments overlapping that slot."""
    slot_map = {st.strftime('%H:%M'): [] for st in slot_times}
    for appt in appointments:
        for st in slot_times:
            if _appointment_overlaps_slot(appt, day, st):
                key = st.strftime('%H:%M')
                if appt not in slot_map[key]:
                    slot_map[key].append(appt)
    return slot_map


@office_staff_bp.route('/dashboard')
@admin_required
def dashboard():
    """Office Staff Dashboard - Manage appointments for their office"""
    
    try:
        # Ensure user is office_staff and has an office assigned
        if current_user.role != 'office_staff':
            flash('Access denied. This dashboard is only for office staff.', 'danger')
            return redirect(url_for('admin.dashboard'))
        
        # Check if office attribute exists (in case migration wasn't run)
        if not hasattr(current_user, 'office') or not current_user.office:
            flash('Access denied. Your account is not assigned to an office. Please contact the system administrator.', 'danger')
            return redirect(url_for('admin.dashboard'))
        
        office_key = current_user.office
        office_name = get_office_name(office_key)
        today = datetime.now().date()
        
        # Get filter parameters
        search_query = request.args.get('search', '').strip()
        status_filter = request.args.get('status', 'all')
        date_filter = request.args.get('date', 'all')  # today, upcoming, past, all
        
        # Build query for appointments in this office
        query = Appointment.query.filter_by(office=office_key)
        
        # Apply search filter
        if search_query:
            search_pattern = f'%{search_query}%'
            query = query.filter(
                or_(
                    Appointment.appointment_number.like(search_pattern),
                    Appointment.citizen_name.like(search_pattern),
                    Appointment.service.like(search_pattern),
                    Appointment.contact_number.like(search_pattern)
                )
            )
        
        # Apply status filter
        if status_filter != 'all':
            query = query.filter_by(status=status_filter)
        
        # Apply date filter
        if date_filter == 'today':
            query = query.filter_by(appointment_date=today)
        elif date_filter == 'upcoming':
            query = query.filter(Appointment.appointment_date > today)
        elif date_filter == 'past':
            query = query.filter(Appointment.appointment_date < today)
        
        # Get all appointments
        appointments = query.order_by(
            Appointment.appointment_date.asc(),
            Appointment.appointment_time.asc()
        ).all()
        
        # Calculate statistics
        total_appointments = Appointment.query.filter_by(office=office_key).count()
        pending_count = Appointment.query.filter_by(office=office_key, status='pending').count()
        confirmed_count = Appointment.query.filter_by(office=office_key, status='confirmed').count()
        today_count = Appointment.query.filter_by(office=office_key, appointment_date=today).count()
        upcoming_count = Appointment.query.filter(
            Appointment.office == office_key,
            Appointment.appointment_date > today,
            Appointment.status.in_(['pending', 'confirmed'])
        ).count()
        completed_count = Appointment.query.filter_by(office=office_key, status='completed').count()
        cancelled_count = Appointment.query.filter_by(office=office_key, status='cancelled').count()
        no_show_count = Appointment.query.filter_by(office=office_key, status='no_show').count()
        cancelled_noshow_total = cancelled_count + no_show_count

        # Weekly trend (Mon–Fri, current ISO week) — by scheduled appointment_date
        monday = today - timedelta(days=today.weekday())
        weekly_labels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']
        weekly_counts = []
        for i in range(5):
            d = monday + timedelta(days=i)
            weekly_counts.append(
                Appointment.query.filter_by(office=office_key, appointment_date=d).count()
            )

        # Alerts / notifications
        cutoff_new = datetime.utcnow() - timedelta(hours=48)
        new_requests_count = Appointment.query.filter(
            Appointment.office == office_key,
            Appointment.status == 'pending',
            Appointment.submitted_date >= cutoff_new
        ).count()
        no_show_today_count = Appointment.query.filter(
            Appointment.office == office_key,
            Appointment.appointment_date == today,
            Appointment.status == 'no_show'
        ).count()

        # Performance (last 30 days by appointment_date)
        thirty_ago = today - timedelta(days=30)
        volume_30d = Appointment.query.filter(
            Appointment.office == office_key,
            Appointment.appointment_date >= thirty_ago,
            Appointment.appointment_date <= today
        ).count()
        avg_appointments_per_day = round(volume_30d / 30, 1) if volume_30d else 0.0
        terminal = completed_count + cancelled_count + no_show_count
        completion_rate_pct = round(100 * completed_count / terminal, 1) if terminal else 0.0
        no_show_rate_pct = round(100 * no_show_count / total_appointments, 1) if total_appointments else 0.0

        # Get today's appointments
        today_appointments = Appointment.query.filter_by(
            office=office_key,
            appointment_date=today
        ).order_by(Appointment.appointment_time.asc()).all()

        # Upcoming preview (next 14 days, all active statuses)
        next_two_weeks = today + timedelta(days=14)
        upcoming_appointments = Appointment.query.filter(
            Appointment.office == office_key,
            Appointment.appointment_date > today,
            Appointment.appointment_date <= next_two_weeks,
            Appointment.status.in_(['pending', 'confirmed'])
        ).order_by(
            Appointment.appointment_date.asc(),
            Appointment.appointment_time.asc()
        ).limit(25).all()

        return render_template(
            'admin/dashboards/office_staff/dashboard.html',
            title=f'{office_name} - Appointment Management',
            office_key=office_key,
            office_name=office_name,
            appointments=appointments,
            today_appointments=today_appointments,
            upcoming_appointments=upcoming_appointments,
            total_appointments=total_appointments,
            pending_count=pending_count,
            confirmed_count=confirmed_count,
            today_count=today_count,
            upcoming_count=upcoming_count,
            completed_count=completed_count,
            cancelled_count=cancelled_count,
            no_show_count=no_show_count,
            cancelled_noshow_total=cancelled_noshow_total,
            weekly_labels=weekly_labels,
            weekly_counts=weekly_counts,
            new_requests_count=new_requests_count,
            no_show_today_count=no_show_today_count,
            avg_appointments_per_day=avg_appointments_per_day,
            completion_rate_pct=completion_rate_pct,
            no_show_rate_pct=no_show_rate_pct,
            search_query=search_query,
            status_filter=status_filter,
            date_filter=date_filter,
            today=today
        )
    except AttributeError as e:
        flash(f'Error: Office assignment not found. Please contact system administrator. Error: {str(e)}', 'danger')
        return redirect(url_for('admin.dashboard'))
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'danger')
        return redirect(url_for('admin.dashboard'))


@office_staff_bp.route('/appointment-requests')
@admin_required
def appointment_requests():
    """Dedicated appointment requests list with pagination and filters."""
    try:
        if current_user.role != 'office_staff':
            flash('Access denied. This area is only for office staff.', 'danger')
            return redirect(url_for('admin.dashboard'))
        if not hasattr(current_user, 'office') or not current_user.office:
            flash('Access denied. Your account is not assigned to an office.', 'danger')
            return redirect(url_for('admin.dashboard'))

        office_key = current_user.office
        office_name = get_office_name(office_key)
        today = datetime.now().date()

        search_query = request.args.get('search', '').strip()
        status_filter = request.args.get('status', 'all')
        date_filter = request.args.get('date', 'all')
        page = request.args.get('page', 1, type=int)

        query = Appointment.query.filter_by(office=office_key)
        if search_query:
            search_pattern = f'%{search_query}%'
            query = query.filter(
                or_(
                    Appointment.appointment_number.like(search_pattern),
                    Appointment.citizen_name.like(search_pattern),
                    Appointment.service.like(search_pattern),
                    Appointment.contact_number.like(search_pattern)
                )
            )
        if status_filter != 'all':
            query = query.filter_by(status=status_filter)
        if date_filter == 'today':
            query = query.filter_by(appointment_date=today)
        elif date_filter == 'upcoming':
            query = query.filter(Appointment.appointment_date > today)
        elif date_filter == 'past':
            query = query.filter(Appointment.appointment_date < today)

        pagination = query.order_by(
            Appointment.appointment_date.desc(),
            Appointment.appointment_time.desc()
        ).paginate(page=page, per_page=PER_PAGE_REQUESTS, error_out=False)

        total_appointments = Appointment.query.filter_by(office=office_key).count()
        pending_count = Appointment.query.filter_by(office=office_key, status='pending').count()
        confirmed_count = Appointment.query.filter_by(office=office_key, status='confirmed').count()
        completed_count = Appointment.query.filter_by(office=office_key, status='completed').count()
        cancelled_count = Appointment.query.filter_by(office=office_key, status='cancelled').count()
        no_show_count = Appointment.query.filter_by(office=office_key, status='no_show').count()
        cancelled_noshow_total = cancelled_count + no_show_count

        cutoff_new = datetime.utcnow() - timedelta(hours=48)
        new_requests_count = Appointment.query.filter(
            Appointment.office == office_key,
            Appointment.status == 'pending',
            Appointment.submitted_date >= cutoff_new
        ).count()
        pending_confirmations = pending_count

        recent_notifications = NotificationManager.get_user_notifications(
            user_id=current_user.id, limit=8
        )

        return render_template(
            'admin/dashboards/office_staff/appointment_requests.html',
            title=f'{office_name} — Appointment requests',
            office_key=office_key,
            office_name=office_name,
            appointments=pagination.items,
            pagination=pagination,
            total_appointments=total_appointments,
            pending_count=pending_count,
            confirmed_count=confirmed_count,
            completed_count=completed_count,
            cancelled_noshow_total=cancelled_noshow_total,
            cancelled_count=cancelled_count,
            no_show_count=no_show_count,
            search_query=search_query,
            status_filter=status_filter,
            date_filter=date_filter,
            today=today,
            new_requests_count=new_requests_count,
            pending_confirmations=pending_confirmations,
            recent_notifications=recent_notifications
        )
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'danger')
        return redirect(url_for('office_staff.dashboard'))


def _pairwise_time_conflicts(appointments):
    """Detect overlapping pending/confirmed appointments on the same calendar day."""
    active = [a for a in appointments if a.status in ('pending', 'confirmed')]
    conflicts = []
    for i, a in enumerate(active):
        for b in active[i + 1:]:
            if a.appointment_date != b.appointment_date:
                continue
            a_start = datetime.combine(a.appointment_date, a.appointment_time)
            a_end = a_start + timedelta(minutes=a.duration_minutes or 30)
            b_start = datetime.combine(b.appointment_date, b.appointment_time)
            b_end = b_start + timedelta(minutes=b.duration_minutes or 30)
            if a_start < b_end and b_start < a_end:
                conflicts.append((a, b))
    return conflicts


@office_staff_bp.route('/schedule')
@admin_required
def schedule_calendar():
    """Day or week calendar with time slots."""
    try:
        if current_user.role != 'office_staff':
            flash('Access denied. This area is only for office staff.', 'danger')
            return redirect(url_for('admin.dashboard'))
        if not hasattr(current_user, 'office') or not current_user.office:
            flash('Access denied. Your account is not assigned to an office.', 'danger')
            return redirect(url_for('admin.dashboard'))

        office_key = current_user.office
        office_name = get_office_name(office_key)
        today = datetime.now().date()

        view_mode = request.args.get('view', 'day')
        if view_mode not in ('day', 'week'):
            view_mode = 'day'

        date_str = request.args.get('date')
        if date_str:
            try:
                selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                selected_date = today
        else:
            selected_date = today

        slot_times = _slot_times_workday()

        if view_mode == 'day':
            day_appts = Appointment.query.filter_by(
                office=office_key,
                appointment_date=selected_date
            ).order_by(Appointment.appointment_time.asc()).all()
            slot_map = _appointments_for_slots(day_appts, selected_date, slot_times)
            week_days = None
            week_slot_maps = None
            conflicts = _pairwise_time_conflicts(day_appts)
            display_calendar_date = selected_date
        else:
            monday = selected_date - timedelta(days=selected_date.weekday())
            week_days = [monday + timedelta(days=i) for i in range(5)]
            week_appts = Appointment.query.filter(
                Appointment.office == office_key,
                Appointment.appointment_date >= week_days[0],
                Appointment.appointment_date <= week_days[-1]
            ).order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc()).all()
            week_slot_maps = {}
            all_conflicts = []
            for d in week_days:
                d_appts = [a for a in week_appts if a.appointment_date == d]
                week_slot_maps[d] = _appointments_for_slots(d_appts, d, slot_times)
                all_conflicts.extend(_pairwise_time_conflicts(d_appts))
            slot_map = None
            day_appts = None
            conflicts = all_conflicts
            display_calendar_date = monday

        upcoming_side = Appointment.query.filter(
            Appointment.office == office_key,
            Appointment.appointment_date >= today,
            Appointment.appointment_date <= today + timedelta(days=14),
            Appointment.status.in_(['pending', 'confirmed'])
        ).order_by(
            Appointment.appointment_date.asc(),
            Appointment.appointment_time.asc()
        ).limit(18).all()

        return render_template(
            'admin/dashboards/office_staff/schedule_calendar.html',
            title=f'{office_name} — Schedule',
            office_key=office_key,
            office_name=office_name,
            view_mode=view_mode,
            picker_date=selected_date,
            display_calendar_date=display_calendar_date,
            today=today,
            slot_times=slot_times,
            slot_map=slot_map,
            day_appts=day_appts,
            week_days=week_days,
            week_slot_maps=week_slot_maps,
            schedule_conflicts=conflicts,
            upcoming_side=upcoming_side
        )
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'danger')
        return redirect(url_for('office_staff.dashboard'))


@office_staff_bp.route('/reports')
@admin_required
def reports():
    """Appointment analytics, charts, export, and paginated table."""
    try:
        if current_user.role != 'office_staff':
            flash('Access denied. This area is only for office staff.', 'danger')
            return redirect(url_for('admin.dashboard'))
        if not hasattr(current_user, 'office') or not current_user.office:
            flash('Access denied. Your account is not assigned to an office.', 'danger')
            return redirect(url_for('admin.dashboard'))

        office_key = current_user.office
        office_name = get_office_name(office_key)
        today = datetime.now().date()
        date_from, date_to = _parse_report_dates()
        status_filter = request.args.get('status', 'all')
        service_filter = request.args.get('service', 'all')
        page = request.args.get('page', 1, type=int)

        svc_filter = db.session.query(Appointment.service).filter_by(office=office_key).distinct().order_by(
            Appointment.service.asc()
        ).all()
        service_options = [row[0] for row in svc_filter if row[0]]

        f_all = _report_filter_clause(office_key, date_from, date_to, status_filter, service_filter)

        total_appointments = Appointment.query.filter(f_all).count()
        pending_count = Appointment.query.filter(f_all).filter_by(status='pending').count()
        confirmed_count = Appointment.query.filter(f_all).filter_by(status='confirmed').count()
        completed_count = Appointment.query.filter(f_all).filter_by(status='completed').count()
        cancelled_count = Appointment.query.filter(f_all).filter_by(status='cancelled').count()
        no_show_count = Appointment.query.filter(f_all).filter_by(status='no_show').count()

        cancelled_noshow_total = cancelled_count + no_show_count

        # Performance metrics: date range + service only (ignore status filter)
        f_rate = _report_filter_clause(office_key, date_from, date_to, 'all', service_filter)
        tc = Appointment.query.filter(f_rate).count()
        comp_c = Appointment.query.filter(f_rate).filter_by(status='completed').count()
        can_c = Appointment.query.filter(f_rate).filter_by(status='cancelled').count()
        ns_c = Appointment.query.filter(f_rate).filter_by(status='no_show').count()
        terminal = comp_c + can_c + ns_c
        completion_rate_pct = round(100 * comp_c / terminal, 1) if terminal else 0.0
        no_show_rate_pct = round(100 * ns_c / tc, 1) if tc else 0.0
        days_span = max(1, (date_to - date_from).days + 1)
        avg_per_day = round(tc / days_span, 1)

        # Per-service summary (date range + service filter; all statuses)
        f_svc = _report_filter_clause(office_key, date_from, date_to, 'all', service_filter)
        svc_rows = (
            db.session.query(Appointment.service, func.count(Appointment.id))
            .filter(f_svc)
            .group_by(Appointment.service)
            .order_by(func.count(Appointment.id).desc())
            .all()
        )
        service_breakdown = [{'name': n or 'Unknown', 'count': c} for n, c in svc_rows]
        if len(service_breakdown) > 4:
            rest = sum(x['count'] for x in service_breakdown[4:])
            top_services = service_breakdown[:4] + [{'name': 'Others', 'count': rest}]
        else:
            top_services = service_breakdown

        # Charts: same filters as main table (include status)
        f_chart = f_all
        chart_services = (
            db.session.query(Appointment.service, func.count(Appointment.id))
            .filter(f_chart)
            .group_by(Appointment.service)
            .all()
        )
        chart_service_labels = [r[0] or 'Unknown' for r in chart_services]
        chart_service_data = [r[1] for r in chart_services]

        ym_expr = func.date_format(Appointment.appointment_date, '%Y-%m')
        trend_rows = (
            db.session.query(
                ym_expr.label('ym'),
                func.count(Appointment.id),
            )
            .filter(f_chart)
            .group_by(ym_expr)
            .order_by(ym_expr)
            .all()
        )
        chart_trend_labels = [r[0] for r in trend_rows]
        chart_trend_data = [r[1] for r in trend_rows]

        chart_status_data = [
            Appointment.query.filter(f_chart).filter_by(status=s).count()
            for s in ['pending', 'confirmed', 'completed', 'cancelled', 'no_show']
        ]

        anchor = date_to
        monday = anchor - timedelta(days=anchor.weekday())
        chart_bar_labels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']
        chart_bar_data = []
        for i in range(5):
            d = monday + timedelta(days=i)
            if d < date_from or d > date_to:
                chart_bar_data.append(0)
            else:
                chart_bar_data.append(
                    Appointment.query.filter(f_chart).filter_by(appointment_date=d).count()
                )

        # Grouped counts (for optional section)
        by_status = {s: Appointment.query.filter(f_chart).filter_by(status=s).count() for s in [
            'pending', 'confirmed', 'completed', 'cancelled', 'no_show'
        ]}

        table_query = Appointment.query.filter(f_all).order_by(
            Appointment.appointment_date.desc(),
            Appointment.appointment_time.desc()
        )
        pagination = table_query.paginate(page=page, per_page=PER_PAGE_REPORTS, error_out=False)

        return render_template(
            'admin/dashboards/office_staff/reports.html',
            title=f'{office_name} — Reports',
            office_key=office_key,
            office_name=office_name,
            date_from=date_from,
            date_to=date_to,
            status_filter=status_filter,
            service_filter=service_filter,
            service_options=service_options,
            total_appointments=total_appointments,
            pending_count=pending_count,
            confirmed_count=confirmed_count,
            completed_count=completed_count,
            cancelled_count=cancelled_count,
            no_show_count=no_show_count,
            cancelled_noshow_total=cancelled_noshow_total,
            completion_rate_pct=completion_rate_pct,
            no_show_rate_pct=no_show_rate_pct,
            avg_per_day=avg_per_day,
            top_services=top_services,
            service_breakdown=service_breakdown,
            appointments=pagination.items,
            pagination=pagination,
            today=today,
            chart_service_labels=chart_service_labels,
            chart_service_data=chart_service_data,
            chart_trend_labels=chart_trend_labels,
            chart_trend_data=chart_trend_data,
            chart_status_data=chart_status_data,
            chart_bar_labels=chart_bar_labels,
            chart_bar_data=chart_bar_data,
            by_status=by_status,
        )
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'danger')
        return redirect(url_for('office_staff.dashboard'))


@office_staff_bp.route('/reports/export')
@admin_required
def reports_export():
    """CSV download (opens in Excel). Same filters as reports page."""
    if current_user.role != 'office_staff' or not getattr(current_user, 'office', None):
        abort(403)
    office_key = current_user.office
    office_name = get_office_name(office_key)
    date_from, date_to = _parse_report_dates()
    status_filter = request.args.get('status', 'all')
    service_filter = request.args.get('service', 'all')
    f_all = _report_filter_clause(office_key, date_from, date_to, status_filter, service_filter)
    rows = (
        Appointment.query.filter(f_all)
        .order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc())
        .all()
    )

    buf = io.StringIO()
    buf.write('\ufeff')
    w = csv.writer(buf)
    w.writerow(
        [
            'Report',
            'Office staff appointments',
            '',
            '',
            '',
            '',
            '',
            '',
            '',
        ]
    )
    w.writerow(['Office', office_name, '', '', '', '', '', '', ''])
    w.writerow(
        [
            'Date range',
            f"{date_from.isoformat()} to {date_to.isoformat()}",
            '',
            '',
            '',
            '',
            '',
            '',
            '',
        ]
    )
    w.writerow(['Total (filtered)', len(rows), '', '', '', '', '', '', ''])
    w.writerow([])
    w.writerow(
        [
            'Appointment number',
            'Citizen name',
            'Contact',
            'Service',
            'Office',
            'Date',
            'Time',
            'Status',
            'Purpose',
        ]
    )
    for a in rows:
        w.writerow(
            [
                a.appointment_number,
                a.citizen_name,
                a.contact_number,
                a.service,
                a.office_name,
                a.appointment_date.isoformat(),
                a.appointment_time.strftime('%H:%M'),
                a.status,
                (a.purpose or '').replace('\n', ' '),
            ]
        )

    fn = f'appointments_report_{date_from}_{date_to}.csv'
    return Response(
        buf.getvalue(),
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename={fn}'},
    )

@office_staff_bp.route('/appointments/<int:appointment_id>')
@admin_required
def view_appointment(appointment_id):
    """View appointment details"""
    appointment = Appointment.query.get_or_404(appointment_id)
    
    # Ensure appointment belongs to user's office
    if current_user.role != 'office_staff' or appointment.office != current_user.office:
        flash('You do not have permission to view this appointment.', 'danger')
        return redirect(url_for('office_staff.appointment_requests'))
    
    # Get citizen information
    citizen = Citizen.query.get(appointment.citizen_id) if appointment.citizen_id else None
    
    return render_template(
        'admin/dashboards/office_staff/view_appointment.html',
        title='Appointment Details',
        appointment=appointment,
        citizen=citizen,
        office_name=get_office_name(appointment.office)
    )

@office_staff_bp.route('/appointments/<int:appointment_id>/confirm', methods=['POST'])
@admin_required
def confirm_appointment(appointment_id):
    """Confirm an appointment"""
    appointment = Appointment.query.get_or_404(appointment_id)
    
    # Ensure appointment belongs to user's office
    if current_user.role != 'office_staff' or appointment.office != current_user.office:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    if appointment.status != 'pending':
        return jsonify({'success': False, 'error': f'Appointment is already {appointment.status}'}), 400
    
    appointment.status = 'confirmed'
    appointment.confirmed_by = current_user.id
    appointment.confirmed_date = datetime.utcnow()
    db.session.commit()
    
    # Create notification for citizen
    try:
        NotificationManager.create_appointment_notification(appointment, 'confirmed')
    except Exception as e:
        current_app.logger.warning(f"Failed to create notification for appointment {appointment.id}: {str(e)}")
    
    flash('Appointment confirmed successfully.', 'success')
    return jsonify({'success': True, 'message': 'Appointment confirmed'})

@office_staff_bp.route('/appointments/<int:appointment_id>/complete', methods=['POST'])
@admin_required
def complete_appointment(appointment_id):
    """Mark an appointment as completed"""
    appointment = Appointment.query.get_or_404(appointment_id)
    
    # Ensure appointment belongs to user's office
    if current_user.role != 'office_staff' or appointment.office != current_user.office:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    if appointment.status not in ['pending', 'confirmed']:
        return jsonify({'success': False, 'error': f'Cannot complete appointment with status: {appointment.status}'}), 400
    
    appointment.status = 'completed'
    appointment.completed_date = datetime.utcnow()
    appointment.completed_by = current_user.id
    db.session.commit()
    
    # Create notification for citizen
    try:
        NotificationManager.create_appointment_notification(appointment, 'completed')
    except Exception as e:
        current_app.logger.warning(f"Failed to create notification for appointment {appointment.id}: {str(e)}")
    
    flash('Appointment marked as completed.', 'success')
    return jsonify({'success': True, 'message': 'Appointment completed'})

@office_staff_bp.route('/appointments/<int:appointment_id>/cancel', methods=['POST'])
@admin_required
def cancel_appointment(appointment_id):
    """Cancel an appointment (office staff can cancel)"""
    appointment = Appointment.query.get_or_404(appointment_id)
    
    # Ensure appointment belongs to user's office
    if current_user.role != 'office_staff' or appointment.office != current_user.office:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    data = request.get_json()
    cancellation_reason = data.get('reason', 'Cancelled by office staff')
    
    if appointment.status == 'cancelled':
        return jsonify({'success': False, 'error': 'Appointment is already cancelled'}), 400
    
    appointment.status = 'cancelled'
    appointment.cancelled_by = current_user.id
    appointment.cancelled_date = datetime.utcnow()
    appointment.cancellation_reason = cancellation_reason
    db.session.commit()
    
    # Create notifications for citizen and office staff
    try:
        NotificationManager.create_appointment_notification(appointment, 'cancelled')
        # Office staff are already aware since they cancelled it, but notify other staff members
        NotificationManager.notify_office_staff_appointment_cancelled(appointment, cancelled_by_citizen=False)
    except Exception as e:
        current_app.logger.warning(f"Failed to create notification for appointment {appointment.id}: {str(e)}")
    
    flash('Appointment cancelled successfully.', 'success')
    return jsonify({'success': True, 'message': 'Appointment cancelled'})

@office_staff_bp.route('/appointments/<int:appointment_id>/no-show', methods=['POST'])
@admin_required
def mark_no_show(appointment_id):
    """Mark an appointment as no-show"""
    appointment = Appointment.query.get_or_404(appointment_id)
    
    # Ensure appointment belongs to user's office
    if current_user.role != 'office_staff' or appointment.office != current_user.office:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    if appointment.status not in ['pending', 'confirmed']:
        return jsonify({'success': False, 'error': f'Cannot mark no-show for appointment with status: {appointment.status}'}), 400
    
    appointment.status = 'no_show'
    appointment.no_show_date = datetime.utcnow()
    db.session.commit()
    
    # Create notification for citizen
    try:
        NotificationManager.create_appointment_notification(appointment, 'no_show')
    except Exception as e:
        current_app.logger.warning(f"Failed to create notification for appointment {appointment.id}: {str(e)}")
    
    flash('Appointment marked as no-show.', 'warning')
    return jsonify({'success': True, 'message': 'Appointment marked as no-show'})

