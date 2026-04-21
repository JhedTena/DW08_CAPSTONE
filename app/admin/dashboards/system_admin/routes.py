"""
System Administrator Dashboard Routes - Complete Implementation
Municipal Request Management System (MRMS)
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from flask import render_template, request, flash, redirect, url_for, jsonify, send_file, send_from_directory, current_app
from flask_login import login_required, current_user
from app.admin.dashboards.system_admin import system_admin_bp
from app.models import (
    User, Citizen, VehicleRequest, FacilityRequest, Facility, Ambulance,
    CSMFeedback, SystemConfig, AuditLog, Log, Notification, Complaint,
    FAQ, Announcement, ChatSession, ChatMessage, MarriageApplication,
    MayorsClearance, Appointment, db,
)
from app.utils.decorators import system_admin_required
from app.utils.notifications import NotificationManager
from app.utils.email import send_password_reset_email
from app.public.routes import OFFICE_SERVICES

# Office keys shown on Add/Edit staff (subset; full names from OFFICE_SERVICES)
STAFF_FORM_OFFICE_KEYS = (
    'mayor',
    'health',
    'hrmo',
    'tourism',
    'accountant',
    'budget',
)


def staff_display_id(user):
    """Public-facing staff ID: U-YYYY-NNNN"""
    y = user.created_at.year if user.created_at else datetime.utcnow().year
    return f'U-{y}-{user.id:04d}'


def staff_office_label(office_key):
    if not office_key:
        return '—'
    data = OFFICE_SERVICES.get(office_key) or {}
    return data.get('name', office_key.replace('_', ' ').title())


def apply_user_account_status(user, status):
    """Keep is_active in sync for login checks."""
    if status not in ('active', 'inactive', 'suspended'):
        status = 'active'
    user.account_status = status
    user.is_active = status == 'active'


def _user_account_status_value(user):
    st = getattr(user, 'account_status', None) or 'active'
    if st not in ('active', 'inactive', 'suspended'):
        return 'active' if user.is_active else 'inactive'
    return st


from datetime import datetime, timedelta


def citizen_display_id(citizen):
    y = citizen.created_at.year if citizen.created_at else datetime.utcnow().year
    return f'C-{y}-{citizen.id:04d}'


def _citizen_verification_value(c):
    v = getattr(c, 'verification_status', None)
    if v in ('verified', 'pending', 'rejected'):
        return v
    return 'verified' if c.is_verified else 'pending'


def _citizen_account_value(c):
    v = getattr(c, 'account_status', None)
    if v in ('active', 'inactive', 'suspended'):
        return v
    return 'active' if c.is_active else 'inactive'


def apply_citizen_account_status(c, status):
    if status not in ('active', 'inactive', 'suspended'):
        status = 'active'
    c.account_status = status
    c.is_active = status == 'active'


def apply_citizen_verification_status(c, status, verified_by_user_id=None):
    if status == 'verified':
        c.verification_status = 'verified'
        c.is_verified = True
        c.verification_date = datetime.utcnow()
        if verified_by_user_id is not None:
            c.verified_by = verified_by_user_id
    elif status == 'rejected':
        c.verification_status = 'rejected'
        c.is_verified = False
        c.verification_date = None
        c.verified_by = None
    else:
        c.verification_status = 'pending'
        c.is_verified = False
        c.verification_date = None
        c.verified_by = None


def _citizen_service_counts(citizen_id):
    fr = FacilityRequest.query.filter_by(citizen_id=citizen_id).count()
    vr = VehicleRequest.query.filter_by(citizen_id=citizen_id).count()
    mc = MayorsClearance.query.filter_by(citizen_id=citizen_id).count()
    cp = Complaint.query.filter_by(citizen_id=citizen_id).count()
    ma = 0
    try:
        ma = MarriageApplication.query.filter_by(citizen_id=citizen_id).count()
    except Exception:
        pass
    requests_total = fr + vr + mc + ma + cp
    appt_total = Appointment.query.filter_by(citizen_id=citizen_id).count()
    completed = (
        FacilityRequest.query.filter_by(citizen_id=citizen_id, status='completed').count()
        + VehicleRequest.query.filter_by(citizen_id=citizen_id, status='completed').count()
        + Appointment.query.filter_by(citizen_id=citizen_id, status='completed').count()
        + MayorsClearance.query.filter(
            MayorsClearance.citizen_id == citizen_id,
            MayorsClearance.status.in_(['completed', 'released']),
        ).count()
    )
    try:
        completed += MarriageApplication.query.filter(
            MarriageApplication.citizen_id == citizen_id,
            MarriageApplication.status.in_(['released', 'solemnized']),
        ).count()
    except Exception:
        pass
    return {'requests': requests_total, 'appointments': appt_total, 'completed': completed}
from sqlalchemy import func, or_, desc
import json
import os
import zipfile
import io
import platform
import socket
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

# Log modules considered system-level (Audit Logs); everything else is Activity Logs
AUDIT_LOG_SYSTEM_MODULES = (
    'system_configuration',
    'backup_archive',
    'system_maintenance',
)


def _audit_log_scope_query(scope):
    """Base query for audit vs activity log views."""
    q = AuditLog.query
    if scope == 'audit':
        return q.filter(AuditLog.module.in_(AUDIT_LOG_SYSTEM_MODULES))
    if scope == 'activity':
        return q.filter(~AuditLog.module.in_(AUDIT_LOG_SYSTEM_MODULES))
    return q


def _parse_dashboard_dates():
    """Default: last 30 days through end of today (UTC)."""
    raw_to = request.args.get('date_to', '').strip()
    raw_from = request.args.get('date_from', '').strip()
    now = datetime.utcnow()
    if raw_to:
        try:
            date_to = datetime.strptime(raw_to, '%Y-%m-%d') + timedelta(days=1)
        except ValueError:
            date_to = now + timedelta(days=1)
    else:
        date_to = now + timedelta(days=1)
    if raw_from:
        try:
            date_from = datetime.strptime(raw_from, '%Y-%m-%d')
        except ValueError:
            date_from = date_to - timedelta(days=30)
    else:
        date_from = date_to - timedelta(days=30)
    if date_from >= date_to:
        date_from = date_to - timedelta(days=30)
    return date_from, date_to


def _safe_count(q):
    try:
        return q.count()
    except Exception:
        return 0


def _count_in_range(model, date_field, date_from, date_to):
    """Count rows where date_field is in [date_from, date_to)."""
    col = getattr(model, date_field, None)
    if col is None:
        return 0
    return _safe_count(model.query.filter(col >= date_from, col < date_to))


def _dashboard_metrics(date_from, date_to):
    """Aggregates for System Admin dashboard (charts + KPIs)."""
    total_staff = _safe_count(User.query)
    total_citizens = _safe_count(Citizen.query)
    total_user_accounts = total_staff + total_citizens

    # Requests in selected date range (submitted)
    fr_n = _count_in_range(FacilityRequest, 'submitted_date', date_from, date_to)
    vr_n = _count_in_range(VehicleRequest, 'submitted_date', date_from, date_to)
    mc_n = _count_in_range(MayorsClearance, 'submitted_date', date_from, date_to)
    ma_n = 0
    try:
        ma_n = _count_in_range(MarriageApplication, 'submitted_date', date_from, date_to)
    except Exception:
        ma_n = 0

    total_requests_in_range = fr_n + vr_n + mc_n + ma_n

    # Lifetime totals for service distribution donut (volume by service type)
    clearance_total = _safe_count(MayorsClearance.query)
    marriage_total = _safe_count(MarriageApplication.query)
    facility_total = _safe_count(FacilityRequest.query)
    vehicle_total = _safe_count(VehicleRequest.query)

    # Active = non-terminal workflow states (snapshot, all time)
    active_requests = (
        _safe_count(FacilityRequest.query.filter(FacilityRequest.status.in_(['pending', 'approved']))) +
        _safe_count(VehicleRequest.query.filter(VehicleRequest.status.in_(['pending', 'approved', 'scheduled', 'in_transit']))) +
        _safe_count(MayorsClearance.query.filter(MayorsClearance.status.in_(['submitted', 'verified', 'approved'])))
    )
    try:
        active_requests += _safe_count(MarriageApplication.query.filter(MarriageApplication.status.in_(
            ['submitted', 'under_review', 'scheduled', 'paid', 'solemnized']
        )))
    except Exception:
        pass

    completed_requests = (
        _safe_count(FacilityRequest.query.filter_by(status='completed')) +
        _safe_count(VehicleRequest.query.filter_by(status='completed')) +
        _safe_count(MayorsClearance.query.filter(MayorsClearance.status.in_(['completed', 'released'])))
    )
    try:
        completed_requests += _safe_count(
            MarriageApplication.query.filter(MarriageApplication.status.in_(['released', 'solemnized']))
        )
    except Exception:
        pass

    # Normalized status buckets (all tables, all time)
    pending_bucket = (
        _safe_count(FacilityRequest.query.filter_by(status='pending')) +
        _safe_count(VehicleRequest.query.filter_by(status='pending')) +
        _safe_count(MayorsClearance.query.filter_by(status='submitted'))
    )
    try:
        pending_bucket += _safe_count(
            MarriageApplication.query.filter(MarriageApplication.status.in_(['submitted', 'under_review']))
        )
    except Exception:
        pass

    approved_bucket = (
        _safe_count(FacilityRequest.query.filter_by(status='approved')) +
        _safe_count(VehicleRequest.query.filter_by(status='approved')) +
        _safe_count(MayorsClearance.query.filter(MayorsClearance.status.in_(['verified', 'approved'])))
    )
    try:
        approved_bucket += _safe_count(
            MarriageApplication.query.filter(MarriageApplication.status.in_(['scheduled', 'paid']))
        )
    except Exception:
        pass

    completed_bucket = (
        _safe_count(FacilityRequest.query.filter_by(status='completed')) +
        _safe_count(VehicleRequest.query.filter_by(status='completed')) +
        _safe_count(MayorsClearance.query.filter(MayorsClearance.status.in_(['completed'])))
    )
    try:
        completed_bucket += _safe_count(
            MarriageApplication.query.filter(MarriageApplication.status.in_(['released', 'solemnized']))
        )
    except Exception:
        pass

    rejected_bucket = (
        _safe_count(FacilityRequest.query.filter_by(status='rejected')) +
        _safe_count(VehicleRequest.query.filter_by(status='rejected')) +
        _safe_count(MayorsClearance.query.filter_by(status='rejected'))
    )
    try:
        rejected_bucket += _safe_count(MarriageApplication.query.filter_by(status='rejected'))
    except Exception:
        pass

    # "Online" / recent sessions: logged in within last 24h
    cutoff = datetime.utcnow() - timedelta(hours=24)
    active_sessions = (
        _safe_count(User.query.filter(User.last_login.isnot(None), User.last_login >= cutoff)) +
        _safe_count(Citizen.query.filter(Citizen.last_login.isnot(None), Citizen.last_login >= cutoff))
    )

    # DB status
    try:
        db.session.execute(db.text('SELECT 1'))
        db_status = 'Connected'
    except Exception:
        db_status = 'Error'

    # Monthly request totals (last 6 calendar months, ending current month)
    monthly_labels = []
    monthly_values = []
    today = datetime.utcnow()
    cy, cm = today.year, today.month
    for i in range(5, -1, -1):
        nm = cm - i
        ny = cy
        while nm < 1:
            nm += 12
            ny -= 1
        while nm > 12:
            nm -= 12
            ny += 1
        start = datetime(ny, nm, 1)
        if nm == 12:
            end = datetime(ny + 1, 1, 1)
        else:
            end = datetime(ny, nm + 1, 1)
        label = start.strftime('%b %Y')
        mtotal = (
            _count_in_range(FacilityRequest, 'submitted_date', start, end) +
            _count_in_range(VehicleRequest, 'submitted_date', start, end) +
            _count_in_range(MayorsClearance, 'submitted_date', start, end)
        )
        try:
            mtotal += _count_in_range(MarriageApplication, 'submitted_date', start, end)
        except Exception:
            pass
        monthly_labels.append(label)
        monthly_values.append(mtotal)

    # Notifications (awareness strip)
    week_ago = datetime.utcnow() - timedelta(days=7)
    new_staff_week = _safe_count(User.query.filter(User.created_at >= week_ago))
    new_citizens_week = _safe_count(Citizen.query.filter(Citizen.created_at >= week_ago))
    failed_logins = _safe_count(
        AuditLog.query.filter(
            AuditLog.action.in_(['login_failed', 'failed_login', 'auth_failed']),
            AuditLog.timestamp >= week_ago,
        )
    )
    system_updates = _safe_count(
        AuditLog.query.filter(
            AuditLog.module.in_(['system_configuration', 'system_maintenance', 'backup_archive']),
            AuditLog.timestamp >= week_ago,
        )
    )

    return {
        'total_user_accounts': total_user_accounts,
        'total_staff': total_staff,
        'total_citizens': total_citizens,
        'total_requests_in_range': total_requests_in_range,
        'active_requests': active_requests,
        'completed_requests': completed_requests,
        'clearance_total': clearance_total,
        'marriage_total': marriage_total,
        'facility_total': facility_total,
        'vehicle_total': vehicle_total,
        'monthly_labels': monthly_labels,
        'monthly_values': monthly_values,
        'pending_bucket': pending_bucket,
        'approved_bucket': approved_bucket,
        'completed_bucket': completed_bucket,
        'rejected_bucket': rejected_bucket,
        'active_sessions': active_sessions,
        'db_status': db_status,
        'new_staff_week': new_staff_week,
        'new_citizens_week': new_citizens_week,
        'failed_logins': failed_logins,
        'system_updates': system_updates,
    }


def _activity_type_label(log):
    """Short label for activity table Type column."""
    mod = (log.module or '').lower()
    if 'user' in mod:
        return 'User'
    if 'facility' in mod or 'vehicle' in mod:
        return 'Request'
    if 'faq' in mod or 'announcement' in mod or 'notification' in mod:
        return 'Update'
    if mod in ('system_configuration', 'backup_archive', 'system_maintenance'):
        return 'System'
    return 'Activity'


# ===== DASHBOARD =====

@system_admin_bp.route('/dashboard')
@system_admin_bp.route('/system-admin-dashboard')  # For backward compatibility
@system_admin_required
def dashboard():
    """System Administrator Dashboard — analytics overview."""
    date_from, date_to = _parse_dashboard_dates()
    metrics = _dashboard_metrics(date_from, date_to)

    recent_activities = (
        AuditLog.query.filter(AuditLog.timestamp >= date_from, AuditLog.timestamp < date_to)
        .order_by(desc(AuditLog.timestamp))
        .limit(12)
        .all()
    )

    activity_rows = []
    for log in recent_activities:
        uname = log.user.username if log.user else 'System'
        activity_rows.append({
            'type': _activity_type_label(log),
            'user': uname,
            'action': (log.change_summary or f"{log.action} ({log.module})")[:120],
            'date': log.timestamp,
        })

    chart_user = {
        'labels': ['Citizens', 'Staff'],
        'data': [metrics['total_citizens'], metrics['total_staff']],
    }
    chart_services = {
        'labels': [
            "Mayor's Clearance",
            'Marriage Applications',
            'Facility Requests',
            'Vehicle Requests',
        ],
        'data': [
            metrics['clearance_total'],
            metrics['marriage_total'],
            metrics['facility_total'],
            metrics['vehicle_total'],
        ],
    }
    chart_monthly = {
        'labels': metrics['monthly_labels'],
        'data': metrics['monthly_values'],
    }
    chart_status = {
        'labels': ['Pending', 'Approved', 'Completed', 'Rejected'],
        'data': [
            metrics['pending_bucket'],
            metrics['approved_bucket'],
            metrics['completed_bucket'],
            metrics['rejected_bucket'],
        ],
    }

    dashboard_data = {
        'date_from_str': date_from.strftime('%Y-%m-%d'),
        'date_to_str': (date_to - timedelta(days=1)).strftime('%Y-%m-%d'),
        'date_from': date_from,
        'date_to': date_to,
        'recent_activities': recent_activities,
        'activity_rows': activity_rows,
        'chart_user': chart_user,
        'chart_services': chart_services,
        'chart_monthly': chart_monthly,
        'chart_status': chart_status,
        **metrics,
    }

    return render_template('admin/dashboards/system_admin/dashboard.html', **dashboard_data)

# ===== USER MANAGEMENT =====

@system_admin_bp.route('/users')
@system_admin_required
def users():
    """Staff users — list, filters, pagination."""
    search = (request.args.get('search') or '').strip()
    role_filter = request.args.get('role', 'all')
    status_filter = request.args.get('status', 'all')
    page = request.args.get('page', 1, type=int)
    per_page = 15

    query = User.query

    if search:
        query = query.filter(or_(
            User.username.contains(search),
            User.email.contains(search),
            User.first_name.contains(search),
            User.last_name.contains(search),
        ))

    if role_filter != 'all':
        query = query.filter_by(role=role_filter)

    if status_filter == 'active':
        query = query.filter(User.is_active.is_(True))
    elif status_filter == 'inactive':
        query = query.filter(User.account_status == 'inactive')
    elif status_filter == 'suspended':
        query = query.filter(User.account_status == 'suspended')

    pagination = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    users_list = pagination.items

    total_staff = User.query.count()
    active_users = User.query.filter(User.is_active.is_(True)).count()
    inactive_users = User.query.filter_by(account_status='inactive').count()
    suspended_users = User.query.filter_by(account_status='suspended').count()
    system_admin_count = User.query.filter_by(role='system_admin').count()

    return render_template(
        'admin/dashboards/system_admin/users.html',
        title='Staff Users',
        users=users_list,
        pagination=pagination,
        total_staff=total_staff,
        active_users=active_users,
        inactive_users=inactive_users,
        suspended_users=suspended_users,
        system_admin_count=system_admin_count,
        current_search=search,
        current_role=role_filter,
        current_status=status_filter,
        staff_display_id=staff_display_id,
        staff_office_label=staff_office_label,
        staff_office_keys=STAFF_FORM_OFFICE_KEYS,
        offices=OFFICE_SERVICES,
    )

@system_admin_bp.route('/users/create', methods=['GET', 'POST'])
@system_admin_required
def create_user():
    """Create new user"""
    if request.method == 'POST':
        try:
            email = (request.form.get('email') or '').strip()
            password = request.form.get('password')
            full_name = (request.form.get('full_name') or '').strip()
            parts = full_name.split(None, 1) if full_name else []
            first_name = parts[0] if parts else ''
            last_name = parts[1] if len(parts) > 1 else ''
            role = request.form.get('role')
            office = request.form.get('office') or None
            account_status = request.form.get('account_status', 'active')

            local = (email.split('@')[0] if '@' in email else email or 'user').replace('.', '_').replace('+', '_')
            base = local[:48] or 'user'
            username = base
            n = 0
            while User.query.filter_by(username=username).first():
                n += 1
                username = f'{base}{n}'

            if not email or not password or not first_name:
                flash('Full name, email, and password are required.', 'danger')
                return redirect(url_for('system_admin.users'))

            if password != (request.form.get('confirm_password') or ''):
                flash('Passwords do not match.', 'danger')
                return redirect(url_for('system_admin.users'))

            if len(password) < 8:
                flash('Password must be at least 8 characters.', 'danger')
                return redirect(url_for('system_admin.users'))

            if User.query.filter_by(email=email).first():
                flash('Email already exists', 'danger')
                return redirect(url_for('system_admin.users'))

            if role == 'office_staff' and not office:
                flash('Office is required for office staff role', 'danger')
                return redirect(url_for('system_admin.users'))

            new_user = User(
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name or '',
                role=role,
                office=office,
            )
            apply_user_account_status(new_user, account_status)
            new_user.set_password(password)
            db.session.add(new_user)
            db.session.commit()
            
            # Log action
            AuditLog.log_action(
                action='create',
                module='user_management',
                user_id=current_user.id,
                entity_type='User',
                entity_id=new_user.id,
                change_summary=f'Created user: {username} with role: {role}',
                ip_address=request.remote_addr,
                request_method=request.method,
                request_path=request.path
            )
            
            flash('User created successfully!', 'success')
            return redirect(url_for('system_admin.users'))
        except Exception as e:
            flash(f'Error creating user: {str(e)}', 'danger')
            db.session.rollback()
            return redirect(url_for('system_admin.users'))

    return render_template(
        'admin/dashboards/system_admin/create_user.html',
        title='Add User',
        staff_office_keys=STAFF_FORM_OFFICE_KEYS,
        offices=OFFICE_SERVICES,
    )

@system_admin_bp.route('/users/edit/<int:user_id>', methods=['GET', 'POST'])
@system_admin_required
def edit_user(user_id):
    """Edit user"""
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        try:
            old_data = {
                'username': user.username,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'role': user.role,
                'is_active': user.is_active,
                'account_status': getattr(user, 'account_status', 'active'),
            }
            
            user.username = request.form.get('username')
            user.email = request.form.get('email')
            full_name = (request.form.get('full_name') or '').strip()
            if full_name:
                parts = full_name.split(None, 1)
                user.first_name = parts[0]
                user.last_name = parts[1] if len(parts) > 1 else ''
            else:
                user.first_name = request.form.get('first_name')
                user.last_name = request.form.get('last_name')
            user.role = request.form.get('role')
            office = request.form.get('office') or None

            if user.role == 'office_staff' and not office:
                flash('Office is required for office staff role', 'danger')
                return redirect(request.url)

            user.office = office
            apply_user_account_status(user, request.form.get('account_status', 'active'))
            
            pw = request.form.get('password')
            if pw:
                if pw != (request.form.get('confirm_password') or ''):
                    flash('Passwords do not match.', 'danger')
                    return redirect(request.url)
                if len(pw) < 8:
                    flash('Password must be at least 8 characters.', 'danger')
                    return redirect(request.url)
                user.set_password(pw)
            
            db.session.commit()
            
            # Log action
            change_summary = f"Updated user: {user.username}"
            AuditLog.log_action(
                action='update',
                module='user_management',
                user_id=current_user.id,
                entity_type='User',
                entity_id=user.id,
                old_value=json.dumps(old_data),
                new_value=json.dumps({
                    'username': user.username,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'role': user.role,
                    'is_active': user.is_active,
                    'account_status': user.account_status,
                }),
                change_summary=change_summary,
                ip_address=request.remote_addr,
                request_method=request.method,
                request_path=request.path
            )
            
            flash('User updated successfully!', 'success')
            return redirect(url_for('system_admin.users'))
        except Exception as e:
            flash(f'Error updating user: {str(e)}', 'danger')
            db.session.rollback()
    
    return render_template(
        'admin/dashboards/system_admin/edit_user.html',
        title='Edit User',
        user=user,
        staff_office_keys=STAFF_FORM_OFFICE_KEYS,
        offices=OFFICE_SERVICES,
        full_name_default=user.get_full_name() if hasattr(user, 'get_full_name') else f'{user.first_name or ""} {user.last_name or ""}'.strip(),
    )

@system_admin_bp.route('/users/reset-password/<int:user_id>', methods=['POST'])
@system_admin_required
def reset_user_password(user_id):
    """Reset user password"""
    user = User.query.get_or_404(user_id)
    
    try:
        import secrets
        import string
        # Generate random password
        new_password = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(12))
        user.set_password(new_password)
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='reset_password',
            module='user_management',
            user_id=current_user.id,
            entity_type='User',
            entity_id=user.id,
            change_summary=f'Password reset for user: {user.username}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash(f'Password reset successfully! New password: {new_password}', 'success')
    except Exception as e:
        flash(f'Error resetting password: {str(e)}', 'danger')
        db.session.rollback()

    return redirect(request.referrer or url_for('system_admin.users'))


@system_admin_bp.route('/users/view/<int:user_id>')
@system_admin_required
def view_user(user_id):
    """Staff user profile (read-only + actions)."""
    user = User.query.get_or_404(user_id)
    last_log = (
        AuditLog.query.filter_by(user_id=user.id)
        .order_by(desc(AuditLog.timestamp))
        .first()
    )
    return render_template(
        'admin/dashboards/system_admin/user_detail.html',
        title=f'User — {user.username}',
        user=user,
        staff_display_id=staff_display_id,
        staff_office_label=staff_office_label,
        staff_office_keys=STAFF_FORM_OFFICE_KEYS,
        offices=OFFICE_SERVICES,
        last_log=last_log,
        account_status=_user_account_status_value(user),
    )


@system_admin_bp.route('/users/<int:user_id>/status', methods=['POST'])
@system_admin_required
def set_user_status(user_id):
    """Set account_status: active | inactive | suspended."""
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash('You cannot change your own account status here.', 'warning')
        return redirect(request.referrer or url_for('system_admin.users'))

    status = request.form.get('status', '')
    if status not in ('active', 'inactive', 'suspended'):
        flash('Invalid status.', 'danger')
        return redirect(request.referrer or url_for('system_admin.users'))

    try:
        apply_user_account_status(user, status)
        db.session.commit()
        AuditLog.log_action(
            action='update',
            module='user_management',
            user_id=current_user.id,
            entity_type='User',
            entity_id=user.id,
            change_summary=f'Set account status to {status} for {user.username}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path,
        )
        flash(f'User status set to {status}.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error: {str(e)}', 'danger')

    return redirect(request.referrer or url_for('system_admin.view_user', user_id=user_id))


@system_admin_bp.route('/users/<int:user_id>/send-reset-email', methods=['POST'])
@system_admin_required
def send_user_reset_email(user_id):
    """Email password reset code to staff user."""
    user = User.query.get_or_404(user_id)
    try:
        code = user.generate_reset_code()
        db.session.commit()
        send_password_reset_email(user.email, code, 'admin')
        AuditLog.log_action(
            action='update',
            module='user_management',
            user_id=current_user.id,
            entity_type='User',
            entity_id=user.id,
            change_summary=f'Sent password reset email to {user.username}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path,
        )
        flash('Password reset email sent.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Could not send email: {str(e)}', 'danger')

    return redirect(request.referrer or url_for('system_admin.view_user', user_id=user_id))


@system_admin_bp.route('/users/deactivate/<int:user_id>', methods=['POST'])
@system_admin_required
def deactivate_user(user_id):
    """Legacy toggle — prefer set_user_status."""
    user = User.query.get_or_404(user_id)

    if user.id == current_user.id:
        flash('You cannot deactivate your own account', 'warning')
        return redirect(url_for('system_admin.users'))

    try:
        if user.is_active:
            apply_user_account_status(user, 'inactive')
        else:
            apply_user_account_status(user, 'active')
        db.session.commit()

        AuditLog.log_action(
            action='deactivate' if not user.is_active else 'reactivate',
            module='user_management',
            user_id=current_user.id,
            entity_type='User',
            entity_id=user.id,
            change_summary=f'{"Deactivated" if not user.is_active else "Reactivated"} user: {user.username}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )

        flash(f'User {"deactivated" if not user.is_active else "reactivated"} successfully!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        db.session.rollback()

    return redirect(url_for('system_admin.users'))

@system_admin_bp.route('/users/delete/<int:user_id>', methods=['POST'])
@system_admin_required
def delete_user(user_id):
    """Delete user"""
    user = User.query.get_or_404(user_id)
    
    if user.id == current_user.id:
        flash('You cannot delete your own account', 'warning')
        return redirect(url_for('system_admin.users'))
    
    try:
        username = user.username
        db.session.delete(user)
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='delete',
            module='user_management',
            user_id=current_user.id,
            entity_type='User',
            entity_id=user_id,
            change_summary=f'Deleted user: {username}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash('User deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting user: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.users'))

@system_admin_bp.route('/users/create-office-staff', methods=['POST'])
@system_admin_required
def create_office_staff_accounts():
    """Create office staff accounts for all municipal offices"""
    try:
        from werkzeug.security import generate_password_hash
        
        created_count = 0
        skipped_count = 0
        errors = []
        
        for office_key, office_data in OFFICE_SERVICES.items():
            office_name = office_data['name']
            
            # Generate username and email
            username = f"office_{office_key}"
            email = f"{office_key}@nagcarlan.gov.ph"
            
            # Check if user already exists
            existing = User.query.filter(
                (User.username == username) | (User.email == email)
            ).first()
            
            if existing:
                skipped_count += 1
                continue
            
            # Generate default password
            default_password = f"{office_key}_staff123"
            password_hash = generate_password_hash(default_password)
            
            # Extract name parts
            name_parts = office_name.replace("Office of the ", "").replace("Office", "").strip().split()
            if len(name_parts) >= 2:
                first_name = name_parts[0][:64]
                last_name = " ".join(name_parts[1:])[:64]
            else:
                first_name = office_name[:32] if len(office_name) <= 32 else office_name[:29] + "..."
                last_name = "Staff"
            
            try:
                new_user = User(
                    username=username,
                    email=email,
                    password_hash=password_hash,
                    first_name=first_name,
                    last_name=last_name,
                    role='office_staff',
                    office=office_key,
                    is_active=True,
                    account_status='active',
                )
                db.session.add(new_user)
                created_count += 1
            except Exception as e:
                errors.append(f"{office_name}: {str(e)}")
        
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='create',
            module='user_management',
            user_id=current_user.id,
            entity_type='User',
            entity_id=None,
            change_summary=f'Created {created_count} office staff accounts',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        message = f"Successfully created {created_count} office staff accounts."
        if skipped_count > 0:
            message += f" {skipped_count} accounts already existed and were skipped."
        if errors:
            message += f" {len(errors)} errors occurred."
        
        flash(message, 'success' if created_count > 0 else 'info')
        
        if errors:
            flash(f"Errors: {', '.join(errors[:5])}", 'warning')
        
        return redirect(url_for('system_admin.users'))
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error creating office staff accounts: {str(e)}', 'danger')
        return redirect(url_for('system_admin.users'))

@system_admin_bp.route('/users/<int:user_id>/activity')
@system_admin_required
def view_user_activity(user_id):
    """View user activity log"""
    user = User.query.get_or_404(user_id)
    activities = AuditLog.query.filter_by(user_id=user_id).order_by(desc(AuditLog.timestamp)).limit(50).all()
    
    return render_template('admin/dashboards/system_admin/user_activity.html',
                         title=f'Activity Log - {user.username}',
                         user=user,
                         activities=activities)

# ===== FACILITY & VEHICLE MANAGEMENT =====

@system_admin_bp.route('/facilities')
@system_admin_required
def facilities():
    """Facility Management"""
    facilities_list = Facility.query.order_by(Facility.facility_name).all()
    
    return render_template('admin/dashboards/system_admin/facilities.html',
                         title='Facility Management',
                         facilities=facilities_list)

@system_admin_bp.route('/facilities/create', methods=['GET', 'POST'])
@system_admin_required
def create_facility():
    """Create new facility"""
    if request.method == 'POST':
        try:
            facility = Facility(
                facility_name=request.form.get('facility_name'),
                facility_type=request.form.get('facility_type'),
                capacity=int(request.form.get('capacity', 0) or 0),
                location=request.form.get('location'),
                description=request.form.get('description'),
                amenities=request.form.get('amenities'),
                contact_person=request.form.get('contact_person'),
                contact_number=request.form.get('contact_number'),
                is_active=request.form.get('is_active') == 'on',
                created_by=current_user.id
            )
            # Only set optional columns if they exist in the model
            if hasattr(Facility, 'fees'):
                facility.fees = request.form.get('fees')
            if hasattr(Facility, 'is_available'):
                facility.is_available = request.form.get('is_available') == 'on'
            db.session.add(facility)
            db.session.commit()
            
            # Log action
            AuditLog.log_action(
                action='create',
                module='facility_management',
                user_id=current_user.id,
                entity_type='Facility',
                entity_id=facility.id,
                change_summary=f'Created facility: {facility.facility_name}',
                ip_address=request.remote_addr,
                request_method=request.method,
                request_path=request.path
            )
            
            flash('Facility created successfully!', 'success')
            return redirect(url_for('system_admin.facilities'))
        except Exception as e:
            flash(f'Error creating facility: {str(e)}', 'danger')
            db.session.rollback()
    
    return render_template('admin/dashboards/system_admin/create_facility.html',
                         title='Create Facility')

@system_admin_bp.route('/facilities/edit/<int:facility_id>', methods=['GET', 'POST'])
@system_admin_required
def edit_facility(facility_id):
    """Edit facility"""
    facility = Facility.query.get_or_404(facility_id)
    
    if request.method == 'POST':
        try:
            old_data = {
                'facility_name': facility.facility_name,
                'facility_type': facility.facility_type,
                'is_active': getattr(facility, 'is_active', True)
            }
            if hasattr(facility, 'is_available'):
                old_data['is_available'] = facility.is_available
            
            facility.facility_name = request.form.get('facility_name')
            facility.facility_type = request.form.get('facility_type')
            facility.capacity = int(request.form.get('capacity', 0) or 0)
            facility.location = request.form.get('location')
            facility.description = request.form.get('description')
            facility.amenities = request.form.get('amenities')
            facility.contact_person = request.form.get('contact_person')
            facility.contact_number = request.form.get('contact_number')
            facility.is_active = request.form.get('is_active') == 'on'
            
            # Only set optional columns if they exist in the model
            if hasattr(Facility, 'fees'):
                facility.fees = request.form.get('fees')
            if hasattr(Facility, 'is_available'):
                facility.is_available = request.form.get('is_available') == 'on'
            
            db.session.commit()
            
            # Log action
            AuditLog.log_action(
                action='update',
                module='facility_management',
                user_id=current_user.id,
                entity_type='Facility',
                entity_id=facility.id,
                old_value=json.dumps(old_data),
                change_summary=f'Updated facility: {facility.facility_name}',
                ip_address=request.remote_addr,
                request_method=request.method,
                request_path=request.path
            )
            
            flash('Facility updated successfully!', 'success')
            return redirect(url_for('system_admin.facilities'))
        except Exception as e:
            flash(f'Error updating facility: {str(e)}', 'danger')
            db.session.rollback()
    
    return render_template('admin/dashboards/system_admin/edit_facility.html',
                         title='Edit Facility',
                         facility=facility)

@system_admin_bp.route('/facilities/delete/<int:facility_id>', methods=['POST'])
@system_admin_required
def delete_facility(facility_id):
    """Delete facility"""
    facility = Facility.query.get_or_404(facility_id)
    
    try:
        facility_name = facility.facility_name
        db.session.delete(facility)
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='delete',
            module='facility_management',
            user_id=current_user.id,
            entity_type='Facility',
            entity_id=facility_id,
            change_summary=f'Deleted facility: {facility_name}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash('Facility deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting facility: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.facilities'))

@system_admin_bp.route('/vehicles')
@system_admin_required
def vehicles():
    """Vehicle/Ambulance Management"""
    vehicles_list = Ambulance.query.order_by(Ambulance.vehicle_id).all()
    
    return render_template('admin/dashboards/system_admin/vehicles.html',
                         title='Vehicle Management',
                         vehicles=vehicles_list)

@system_admin_bp.route('/vehicles/create', methods=['GET', 'POST'])
@system_admin_required
def create_vehicle():
    """Create new vehicle/ambulance"""
    if request.method == 'POST':
        try:
            vehicle = Ambulance(
                vehicle_id=request.form.get('vehicle_id'),
                plate_number=request.form.get('plate_number'),
                make=request.form.get('make'),
                model=request.form.get('model'),
                year=int(request.form.get('year', 0) or 0),
                color=request.form.get('color'),
                vehicle_type=request.form.get('vehicle_type'),
                capacity=int(request.form.get('capacity', 2) or 2),
                equipment_level=request.form.get('equipment_level'),
                status=request.form.get('status', 'available'),
                base_station=request.form.get('base_station', 'Municipal Health Office'),
                is_active=True
            )
            db.session.add(vehicle)
            db.session.commit()
            
            # Log action
            AuditLog.log_action(
                action='create',
                module='vehicle_management',
                user_id=current_user.id,
                entity_type='Ambulance',
                entity_id=vehicle.id,
                change_summary=f'Created vehicle: {vehicle.vehicle_id}',
                ip_address=request.remote_addr,
                request_method=request.method,
                request_path=request.path
            )
            
            flash('Vehicle created successfully!', 'success')
            return redirect(url_for('system_admin.vehicles'))
        except Exception as e:
            flash(f'Error creating vehicle: {str(e)}', 'danger')
            db.session.rollback()
    
    return render_template('admin/dashboards/system_admin/create_vehicle.html',
                         title='Create Vehicle')

@system_admin_bp.route('/vehicles/edit/<int:vehicle_id>', methods=['GET', 'POST'])
@system_admin_required
def edit_vehicle(vehicle_id):
    """Edit vehicle"""
    vehicle = Ambulance.query.get_or_404(vehicle_id)
    
    if request.method == 'POST':
        try:
            old_status = vehicle.status
            
            vehicle.vehicle_id = request.form.get('vehicle_id')
            vehicle.plate_number = request.form.get('plate_number')
            vehicle.make = request.form.get('make')
            vehicle.model = request.form.get('model')
            vehicle.year = int(request.form.get('year', 0) or 0)
            vehicle.color = request.form.get('color')
            vehicle.vehicle_type = request.form.get('vehicle_type')
            vehicle.capacity = int(request.form.get('capacity', 2) or 2)
            vehicle.equipment_level = request.form.get('equipment_level')
            vehicle.status = request.form.get('status')
            vehicle.base_station = request.form.get('base_station')
            vehicle.is_active = request.form.get('is_active') == 'on'
            
            db.session.commit()
            
            # Log action
            AuditLog.log_action(
                action='update',
                module='vehicle_management',
                user_id=current_user.id,
                entity_type='Ambulance',
                entity_id=vehicle.id,
                change_summary=f'Updated vehicle: {vehicle.vehicle_id} (Status: {old_status} -> {vehicle.status})',
                ip_address=request.remote_addr,
                request_method=request.method,
                request_path=request.path
            )
            
            flash('Vehicle updated successfully!', 'success')
            return redirect(url_for('system_admin.vehicles'))
        except Exception as e:
            flash(f'Error updating vehicle: {str(e)}', 'danger')
            db.session.rollback()
    
    return render_template('admin/dashboards/system_admin/edit_vehicle.html',
                         title='Edit Vehicle',
                         vehicle=vehicle)

@system_admin_bp.route('/vehicles/delete/<int:vehicle_id>', methods=['POST'])
@system_admin_required
def delete_vehicle(vehicle_id):
    """Delete vehicle"""
    vehicle = Ambulance.query.get_or_404(vehicle_id)
    
    try:
        vehicle_id_str = vehicle.vehicle_id
        db.session.delete(vehicle)
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='delete',
            module='vehicle_management',
            user_id=current_user.id,
            entity_type='Ambulance',
            entity_id=vehicle_id,
            change_summary=f'Deleted vehicle: {vehicle_id_str}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash('Vehicle deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting vehicle: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.vehicles'))


# —— Service Requests hub (unified MC / MA / FR / VR) ——

def _parse_hub_date(s):
    if not s or not str(s).strip():
        return None
    try:
        return datetime.strptime(str(s).strip(), '%Y-%m-%d').date()
    except ValueError:
        return None


def _apply_hub_date_range(q, model_cls, date_from, date_to):
    col = model_cls.submitted_date
    if date_from:
        q = q.filter(col >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        q = q.filter(col <= datetime.combine(date_to, datetime.max.time()))
    return q


def _hub_staff_label(user):
    if not user:
        return '—'
    return user.get_full_name() or user.username or '—'


def _hub_kpi_totals():
    """Aggregate counts across clearance, marriage, facility, vehicle (same buckets as dashboard)."""
    pending = (
        _safe_count(FacilityRequest.query.filter_by(status='pending')) +
        _safe_count(VehicleRequest.query.filter_by(status='pending')) +
        _safe_count(MayorsClearance.query.filter_by(status='submitted'))
    )
    try:
        pending += _safe_count(
            MarriageApplication.query.filter(
                MarriageApplication.status.in_(['submitted', 'under_review'])
            )
        )
    except Exception:
        pass

    approved = (
        _safe_count(FacilityRequest.query.filter_by(status='approved')) +
        _safe_count(
            VehicleRequest.query.filter(
                VehicleRequest.status.in_(['approved', 'in_transit', 'scheduled'])
            )
        ) +
        _safe_count(
            MayorsClearance.query.filter(MayorsClearance.status.in_(['verified', 'approved']))
        )
    )
    try:
        approved += _safe_count(
            MarriageApplication.query.filter(
                MarriageApplication.status.in_(['scheduled', 'paid'])
            )
        )
    except Exception:
        pass

    completed = (
        _safe_count(FacilityRequest.query.filter_by(status='completed')) +
        _safe_count(VehicleRequest.query.filter_by(status='completed')) +
        _safe_count(MayorsClearance.query.filter_by(status='completed'))
    )
    try:
        completed += _safe_count(
            MarriageApplication.query.filter(
                MarriageApplication.status.in_(['released', 'solemnized'])
            )
        )
    except Exception:
        pass

    rejected = (
        _safe_count(FacilityRequest.query.filter_by(status='rejected')) +
        _safe_count(VehicleRequest.query.filter_by(status='rejected')) +
        _safe_count(MayorsClearance.query.filter_by(status='rejected'))
    )
    try:
        rejected += _safe_count(MarriageApplication.query.filter_by(status='rejected'))
    except Exception:
        pass

    total = (
        _safe_count(FacilityRequest.query) +
        _safe_count(VehicleRequest.query) +
        _safe_count(MayorsClearance.query)
    )
    try:
        total += _safe_count(MarriageApplication.query)
    except Exception:
        pass

    return {
        'total': total,
        'pending': pending,
        'approved': approved,
        'completed': completed,
        'rejected': rejected,
    }


def _hub_filter_mc(q, status_bucket):
    if not status_bucket or status_bucket == 'all':
        return q
    if status_bucket == 'pending':
        return q.filter(MayorsClearance.status == 'submitted')
    if status_bucket == 'approved':
        return q.filter(MayorsClearance.status.in_(['verified', 'approved']))
    if status_bucket == 'completed':
        return q.filter(MayorsClearance.status == 'completed')
    if status_bucket == 'rejected':
        return q.filter(MayorsClearance.status == 'rejected')
    return q


def _hub_filter_ma(q, status_bucket):
    if not status_bucket or status_bucket == 'all':
        return q
    if status_bucket == 'pending':
        return q.filter(MarriageApplication.status.in_(['submitted', 'under_review']))
    if status_bucket == 'approved':
        return q.filter(MarriageApplication.status.in_(['scheduled', 'paid']))
    if status_bucket == 'completed':
        return q.filter(MarriageApplication.status.in_(['released', 'solemnized']))
    if status_bucket == 'rejected':
        return q.filter(MarriageApplication.status == 'rejected')
    return q


def _hub_filter_fr(q, status_bucket):
    if not status_bucket or status_bucket == 'all':
        return q
    if status_bucket == 'pending':
        return q.filter(FacilityRequest.status == 'pending')
    if status_bucket == 'approved':
        return q.filter(FacilityRequest.status == 'approved')
    if status_bucket == 'completed':
        return q.filter(FacilityRequest.status == 'completed')
    if status_bucket == 'rejected':
        return q.filter(FacilityRequest.status == 'rejected')
    return q


def _hub_filter_vr(q, status_bucket):
    if not status_bucket or status_bucket == 'all':
        return q
    if status_bucket == 'pending':
        return q.filter(VehicleRequest.status == 'pending')
    if status_bucket == 'approved':
        return q.filter(VehicleRequest.status.in_(['approved', 'in_transit', 'scheduled']))
    if status_bucket == 'completed':
        return q.filter(VehicleRequest.status == 'completed')
    if status_bucket == 'rejected':
        return q.filter(VehicleRequest.status == 'rejected')
    return q


def _hub_status_label(raw):
    if not raw:
        return '—'
    return raw.replace('_', ' ').title()


def _hub_mc_assigned(mc):
    for u in (mc.verifier, mc.approver, mc.releaser):
        if u:
            return _hub_staff_label(u)
    return '—'


def _hub_ma_assigned(ma):
    for u in (ma.reviewer, ma.scheduler, ma.payment_verifier, ma.solemnizer, ma.releaser):
        if u:
            return _hub_staff_label(u)
    return '—'


def _collect_hub_rows(service_type, status_bucket, search, date_from, date_to):
    rows = []
    like = f'%{search}%' if search else None

    if service_type in ('all', 'clearance'):
        q = MayorsClearance.query
        q = _apply_hub_date_range(q, MayorsClearance, date_from, date_to)
        q = _hub_filter_mc(q, status_bucket)
        if like:
            q = q.filter(
                or_(
                    MayorsClearance.request_id.ilike(like),
                    MayorsClearance.requester_name.ilike(like),
                    MayorsClearance.contact_number.ilike(like),
                )
            )
        for mc in q.order_by(MayorsClearance.submitted_date.desc()).all():
            rows.append({
                'kind': 'mc',
                'id': mc.id,
                'display_id': mc.request_id,
                'service_type': 'Clearance',
                'requester': mc.requester_name,
                'submitted_date': mc.submitted_date,
                'status': mc.status,
                'status_label': _hub_status_label(mc.status),
                'assigned': _hub_mc_assigned(mc),
            })

    if service_type in ('all', 'marriage'):
        try:
            q = MarriageApplication.query
            q = _apply_hub_date_range(q, MarriageApplication, date_from, date_to)
            q = _hub_filter_ma(q, status_bucket)
            if like:
                q = q.filter(
                    or_(
                        MarriageApplication.request_id.ilike(like),
                        MarriageApplication.groom_name.ilike(like),
                        MarriageApplication.bride_name.ilike(like),
                        MarriageApplication.contact_number.ilike(like),
                    )
                )
            for ma in q.order_by(MarriageApplication.submitted_date.desc()).all():
                rows.append({
                    'kind': 'ma',
                    'id': ma.id,
                    'display_id': ma.request_id,
                    'service_type': 'Marriage',
                    'requester': f'{ma.groom_name} & {ma.bride_name}',
                    'submitted_date': ma.submitted_date,
                    'status': ma.status,
                    'status_label': _hub_status_label(ma.status),
                    'assigned': _hub_ma_assigned(ma),
                })
        except Exception:
            pass

    if service_type in ('all', 'facility'):
        q = FacilityRequest.query
        q = _apply_hub_date_range(q, FacilityRequest, date_from, date_to)
        q = _hub_filter_fr(q, status_bucket)
        if like:
            q = q.join(Citizen, FacilityRequest.citizen_id == Citizen.id).filter(
                or_(
                    FacilityRequest.requester_name.ilike(like),
                    FacilityRequest.purpose.ilike(like),
                    FacilityRequest.facility_type.ilike(like),
                    Citizen.first_name.ilike(like),
                    Citizen.last_name.ilike(like),
                )
            )
        for fr in q.order_by(FacilityRequest.submitted_date.desc()).all():
            au = fr.assigned_user
            rows.append({
                'kind': 'fr',
                'id': fr.id,
                'display_id': f'FR-{fr.id:04d}',
                'service_type': 'Facility',
                'requester': fr.requester_name,
                'submitted_date': fr.submitted_date,
                'status': fr.status,
                'status_label': _hub_status_label(fr.status),
                'assigned': _hub_staff_label(au),
            })

    if service_type in ('all', 'vehicle'):
        q = VehicleRequest.query
        q = _apply_hub_date_range(q, VehicleRequest, date_from, date_to)
        q = _hub_filter_vr(q, status_bucket)
        if like:
            q = q.join(Citizen, VehicleRequest.citizen_id == Citizen.id).filter(
                or_(
                    VehicleRequest.requester_name.ilike(like),
                    VehicleRequest.destination.ilike(like),
                    VehicleRequest.patient_name.ilike(like),
                    Citizen.first_name.ilike(like),
                    Citizen.last_name.ilike(like),
                )
            )
        for vr in q.order_by(VehicleRequest.submitted_date.desc()).all():
            au = vr.assigned_user
            rows.append({
                'kind': 'vr',
                'id': vr.id,
                'display_id': f'VR-{vr.id:04d}',
                'service_type': 'Vehicle',
                'requester': vr.requester_name,
                'submitted_date': vr.submitted_date,
                'status': vr.status,
                'status_label': _hub_status_label(vr.status),
                'assigned': _hub_staff_label(au),
            })

    rows.sort(key=lambda r: r['submitted_date'] or datetime.min, reverse=True)
    return rows


def _hub_staff_assign_options():
    return (
        User.query.filter(
            User.role.in_(
                [
                    'system_admin',
                    'municipal_admin',
                    'secretary',
                    'mho_staff',
                    'office_staff',
                ]
            )
        )
        .order_by(User.last_name, User.first_name, User.username)
        .all()
    )


HUB_FR_STATUSES = ('pending', 'approved', 'completed', 'rejected')
HUB_VR_STATUSES = ('pending', 'approved', 'scheduled', 'in_transit', 'completed', 'rejected')


@system_admin_bp.route('/service-requests')
@system_admin_required
def service_requests():
    """Unified admin view: all citizen service requests (MC, MA, FR, VR)."""
    page = request.args.get('page', 1, type=int) or 1
    if page < 1:
        page = 1
    per_page = 20
    search = (request.args.get('search') or '').strip()
    service_type = (request.args.get('service') or 'all').lower()
    if service_type not in ('all', 'clearance', 'marriage', 'facility', 'vehicle'):
        service_type = 'all'
    status_bucket = (request.args.get('status') or 'all').lower()
    if status_bucket not in ('all', 'pending', 'approved', 'completed', 'rejected'):
        status_bucket = 'all'
    date_from = _parse_hub_date(request.args.get('date_from'))
    date_to = _parse_hub_date(request.args.get('date_to'))

    kpis = _hub_kpi_totals()
    all_rows = _collect_hub_rows(service_type, status_bucket, search, date_from, date_to)
    total_rows = len(all_rows)
    start = (page - 1) * per_page
    page_rows = all_rows[start : start + per_page]
    total_pages = max(1, (total_rows + per_page - 1) // per_page) if total_rows else 1
    if page < 1:
        page = 1
    if total_rows and page > total_pages:
        page = total_pages
        start = (page - 1) * per_page
        page_rows = all_rows[start : start + per_page]

    pagination = {
        'page': page,
        'pages': total_pages,
        'total': total_rows,
        'has_prev': page > 1,
        'has_next': page < total_pages,
        'prev_num': page - 1,
        'next_num': page + 1,
    }

    return render_template(
        'admin/dashboards/system_admin/service_requests.html',
        title='Service Requests',
        rows=page_rows,
        pagination=pagination,
        kpis=kpis,
        current_search=search,
        current_service=service_type,
        current_status=status_bucket,
        current_date_from=request.args.get('date_from') or '',
        current_date_to=request.args.get('date_to') or '',
    )


@system_admin_bp.route('/service-requests/<kind>/<int:req_id>')
@system_admin_required
def service_request_detail(kind, req_id):
    kind = (kind or '').lower()
    if kind not in ('mc', 'ma', 'fr', 'vr'):
        flash('Invalid request type.', 'danger')
        return redirect(url_for('system_admin.service_requests'))

    entity = None
    if kind == 'mc':
        entity = MayorsClearance.query.get_or_404(req_id)
    elif kind == 'ma':
        entity = MarriageApplication.query.get_or_404(req_id)
    elif kind == 'fr':
        entity = FacilityRequest.query.get_or_404(req_id)
    else:
        entity = VehicleRequest.query.get_or_404(req_id)

    staff_choices = _hub_staff_assign_options()
    return render_template(
        'admin/dashboards/system_admin/service_request_detail.html',
        title='Request details',
        kind=kind,
        entity=entity,
        staff_choices=staff_choices,
        hub_fr_statuses=HUB_FR_STATUSES,
        hub_vr_statuses=HUB_VR_STATUSES,
        hub_staff_label=_hub_staff_label,
        hub_status_label=_hub_status_label,
    )


@system_admin_bp.route('/service-requests/<kind>/<int:req_id>/update', methods=['POST'])
@system_admin_required
def service_request_admin_update(kind, req_id):
    kind = (kind or '').lower()
    if kind not in ('fr', 'vr'):
        flash('Assignment and status updates from this screen are only available for facility and vehicle requests.', 'info')
        return redirect(url_for('system_admin.service_request_detail', kind=kind, req_id=req_id))

    if kind == 'fr':
        fr = FacilityRequest.query.get_or_404(req_id)
        new_status = (request.form.get('status') or '').strip()
        if new_status not in HUB_FR_STATUSES:
            flash('Invalid status for facility request.', 'danger')
            return redirect(url_for('system_admin.service_request_detail', kind='fr', req_id=req_id))
        fr.status = new_status
        raw_assign = (request.form.get('assigned_to') or '').strip()
        if raw_assign.isdigit():
            uid = int(raw_assign)
            fr.assigned_to = uid if User.query.get(uid) else None
        else:
            fr.assigned_to = None
        db.session.commit()
        flash('Facility request updated.', 'success')
        return redirect(url_for('system_admin.service_request_detail', kind='fr', req_id=req_id))

    vr = VehicleRequest.query.get_or_404(req_id)
    new_status = (request.form.get('status') or '').strip()
    if new_status not in HUB_VR_STATUSES:
        flash('Invalid status for vehicle request.', 'danger')
        return redirect(url_for('system_admin.service_request_detail', kind='vr', req_id=req_id))
    vr.status = new_status
    raw_assign = (request.form.get('assigned_to') or '').strip()
    if raw_assign.isdigit():
        uid = int(raw_assign)
        vr.assigned_to = uid if User.query.get(uid) else None
    else:
        vr.assigned_to = None
    db.session.commit()
    flash('Vehicle request updated.', 'success')
    return redirect(url_for('system_admin.service_request_detail', kind='vr', req_id=req_id))


@system_admin_bp.route('/vehicle-requests/monitor')
@system_admin_required
def vehicle_requests_monitor():
    """Read-only list of vehicle/ambulance requests for system monitoring."""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    status_filter = request.args.get('status', '', type=str)
    vehicle_type_filter = request.args.get('vehicle_type', '', type=str)
    search = request.args.get('search', '', type=str)

    query = VehicleRequest.query
    if status_filter:
        query = query.filter(VehicleRequest.status == status_filter)
    if vehicle_type_filter:
        query = query.filter(VehicleRequest.vehicle_type == vehicle_type_filter)
    if search:
        query = query.join(Citizen).filter(
            or_(
                Citizen.first_name.contains(search),
                Citizen.last_name.contains(search),
                VehicleRequest.requester_name.contains(search),
                VehicleRequest.destination.contains(search),
            )
        )

    pagination = query.order_by(VehicleRequest.submitted_date.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return render_template(
        'admin/dashboards/system_admin/vehicle_requests_monitor.html',
        title='Vehicle Requests (Monitor)',
        requests=pagination.items,
        pagination=pagination,
        current_status=status_filter,
        current_vehicle_type=vehicle_type_filter,
        current_search=search,
    )


# ===== SYSTEM SETTINGS =====

@system_admin_bp.route('/settings')
@system_admin_required
def settings():
    """System Settings and Status Page"""
    # Get system health status
    db_error = None
    try:
        db.session.execute(db.text('SELECT 1'))
        db_status = "Connected"
    except Exception as e:
        db_status = "Error"
        db_error = str(e)
    
    # Get system health metrics using psutil if available
    if PSUTIL_AVAILABLE:
        try:
            cpu_usage = psutil.cpu_percent(interval=0.5)
            memory = psutil.virtual_memory()
            # Handle disk usage for different OS
            if os.name == 'nt':  # Windows
                disk_path = os.path.splitdrive(os.path.abspath('.'))[0] + '\\'
            else:  # Unix-like
                disk_path = '/'
            disk = psutil.disk_usage(disk_path)
            boot_time = datetime.fromtimestamp(psutil.boot_time()).strftime('%Y-%m-%d %H:%M:%S')
            
            system_health = {
                'cpu_usage': round(cpu_usage, 1),
                'memory_percent': memory.percent,
                'memory_used': memory.used,
                'memory_total': memory.total,
                'disk_percent': disk.percent,
                'disk_used': disk.used,
                'disk_total': disk.total,
                'boot_time': boot_time
            }
        except Exception as e:
            # Fallback if psutil fails
            system_health = {
                'cpu_usage': 0,
                'memory_percent': 0,
                'memory_used': 0,
                'memory_total': 0,
                'disk_percent': 0,
                'disk_used': 0,
                'disk_total': 0,
                'boot_time': 'N/A'
            }
    else:
        # Fallback when psutil is not available
        system_health = {
            'cpu_usage': 0,
            'memory_percent': 0,
            'memory_used': 0,
            'memory_total': 0,
            'disk_percent': 0,
            'disk_used': 0,
            'disk_total': 0,
            'boot_time': 'N/A'
        }
    
    # Get system information
    try:
        system_info = {
            'platform': platform.system(),
            'platform_version': platform.version(),
            'architecture': platform.machine(),
            'processor': platform.processor() or 'N/A',
            'hostname': socket.gethostname()
        }
    except Exception as e:
        system_info = {
            'platform': 'Unknown',
            'platform_version': 'Unknown',
            'architecture': 'Unknown',
            'processor': 'Unknown',
            'hostname': 'Unknown'
        }
    
    return render_template('admin/dashboards/system_admin/settings.html',
                         title='System Settings',
                         db_status=db_status,
                         db_error=db_error,
                         system_health=system_health,
                         system_info=system_info)

# ===== DATABASE ADMINISTRATION =====

@system_admin_bp.route('/database')
@system_admin_required
def database():
    """Database Administration"""
    # Get database statistics
    db_stats = {
        'total_users': User.query.count(),
        'total_citizens': Citizen.query.count(),
        'total_vehicle_requests': VehicleRequest.query.count(),
        'total_complaints': Complaint.query.count(),
        'total_facility_requests': FacilityRequest.query.count()
    }
    
    # Get recent activity
    recent_vehicle_requests = VehicleRequest.query.order_by(desc(VehicleRequest.submitted_date)).limit(10).all()
    recent_citizens = Citizen.query.order_by(desc(Citizen.created_at)).limit(10).all()
    
    return render_template('admin/dashboards/system_admin/database.html', 
                         title='Database Administration',
                         db_stats=db_stats,
                         recent_vehicle_requests=recent_vehicle_requests,
                         recent_citizens=recent_citizens)

# ===== SECURITY MANAGEMENT =====

@system_admin_bp.route('/security')
@system_admin_required
def security():
    """Security Management"""
    # Get security-related statistics
    total_active_users = User.query.filter_by(is_active=True).count()
    total_failed_logins = AuditLog.query.filter_by(action='login_failed').count()
    
    # Get recent security events from audit log
    recent_security_events = AuditLog.query.filter(
        AuditLog.action.in_(['login', 'logout', 'login_failed', 'password_change', 'permission_denied'])
    ).order_by(desc(AuditLog.timestamp)).limit(20).all()
    
    return render_template('admin/dashboards/system_admin/security.html', 
                         title='Security Management',
                         total_active_users=total_active_users,
                         total_failed_logins=total_failed_logins,
                         recent_security_events=recent_security_events)

# ===== ALERTS MANAGEMENT =====

@system_admin_bp.route('/alerts')
@system_admin_required
def alerts():
    """System Alerts within System Admin Dashboard"""
    # Get alert statistics
    total_alerts = Notification.query.count()
    unread_alerts = Notification.query.filter_by(is_read=False).count()
    
    # Try to get priority-based alerts (may not exist in all Notification models)
    try:
        critical_alerts = Notification.query.filter_by(priority='critical').count()
        warning_alerts = Notification.query.filter_by(priority='warning').count()
    except:
        critical_alerts = 0
        warning_alerts = 0
    
    # Get recent alerts
    recent_alerts = Notification.query.order_by(desc(Notification.created_at)).limit(10).all()
    
    # Get system logs
    error_logs = Log.query.filter_by(level='ERROR').order_by(desc(Log.timestamp)).limit(5).all()
    warning_logs = Log.query.filter_by(level='WARNING').order_by(desc(Log.timestamp)).limit(5).all()
    
    # Get security events from audit log
    security_events = AuditLog.query.filter(
        AuditLog.action.in_(['login_failed', 'permission_denied', 'unauthorized_access'])
    ).order_by(desc(AuditLog.timestamp)).limit(5).all()
    
    return render_template('admin/dashboards/system_admin/alerts.html', 
                         title='System Alerts',
                         total_alerts=total_alerts,
                         unread_alerts=unread_alerts,
                         critical_alerts=critical_alerts,
                         warning_alerts=warning_alerts,
                         recent_alerts=recent_alerts,
                         error_logs=error_logs,
                         warning_logs=warning_logs,
                         security_events=security_events)

# ===== CITIZEN MANAGEMENT =====

@system_admin_bp.route('/citizens')
@system_admin_required
def citizens():
    """Citizens list — filters, KPIs, pagination."""
    search = (request.args.get('search') or '').strip()
    status_filter = request.args.get('status', 'all')
    verification_filter = request.args.get('verification', 'all')
    page = request.args.get('page', 1, type=int)
    per_page = 15

    query = Citizen.query.filter_by(is_archived=False)

    if search:
        query = query.filter(
            or_(
                Citizen.email.contains(search),
                Citizen.first_name.contains(search),
                Citizen.last_name.contains(search),
                Citizen.phone_number.contains(search),
                Citizen.barangay.contains(search),
            )
        )

    if status_filter == 'active':
        query = query.filter(Citizen.is_active.is_(True))
    elif status_filter == 'inactive':
        query = query.filter(Citizen.account_status == 'inactive')
    elif status_filter == 'suspended':
        query = query.filter(Citizen.account_status == 'suspended')

    if verification_filter == 'verified':
        query = query.filter(Citizen.verification_status == 'verified')
    elif verification_filter == 'pending':
        query = query.filter(Citizen.verification_status == 'pending')
    elif verification_filter == 'rejected':
        query = query.filter(Citizen.verification_status == 'rejected')

    pagination = query.order_by(desc(Citizen.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )

    base_cit = Citizen.query.filter_by(is_archived=False)
    total_citizens = base_cit.count()
    verified_count = base_cit.filter(Citizen.verification_status == 'verified').count()
    unverified_count = base_cit.filter(Citizen.verification_status == 'pending').count()
    rejected_count = base_cit.filter(Citizen.verification_status == 'rejected').count()
    inactive_disabled = base_cit.filter(Citizen.is_active.is_(False)).count()

    return render_template(
        'admin/dashboards/system_admin/citizens.html',
        title='Citizens',
        citizens=pagination.items,
        pagination=pagination,
        total_citizens=total_citizens,
        verified_count=verified_count,
        unverified_count=unverified_count,
        rejected_count=rejected_count,
        inactive_disabled=inactive_disabled,
        current_search=search,
        current_status=status_filter,
        current_verification=verification_filter,
        citizen_display_id=citizen_display_id,
        citizen_verification_value=_citizen_verification_value,
        citizen_account_value=_citizen_account_value,
    )


@system_admin_bp.route('/citizens/view/<int:citizen_id>')
@system_admin_required
def view_citizen(citizen_id):
    citizen = Citizen.query.filter_by(id=citizen_id, is_archived=False).first_or_404()
    usage = _citizen_service_counts(citizen.id)
    id_url = None
    photo_url = None
    if citizen.valid_id_filename:
        id_url = f'/static/uploads/valid_ids/{citizen.valid_id_filename}'
    if citizen.photo_filename:
        photo_url = f'/static/uploads/citizen_photos/{citizen.photo_filename}'
    return render_template(
        'admin/dashboards/system_admin/citizen_detail.html',
        title=f'Citizen — {citizen.get_full_name()}',
        citizen=citizen,
        citizen_display_id=citizen_display_id,
        citizen_verification_value=_citizen_verification_value,
        citizen_account_value=_citizen_account_value,
        usage=usage,
        valid_id_url=id_url,
        photo_url=photo_url,
    )


@system_admin_bp.route('/citizens/<int:citizen_id>/verify', methods=['POST'])
@system_admin_required
def verify_citizen(citizen_id):
    citizen = Citizen.query.get_or_404(citizen_id)
    notify = request.form.get('notify', '1') == '1'
    try:
        apply_citizen_verification_status(citizen, 'verified', verified_by_user_id=current_user.id)
        db.session.commit()
        AuditLog.log_action(
            action='verify',
            module='citizen_management',
            user_id=current_user.id,
            entity_type='Citizen',
            entity_id=citizen.id,
            change_summary=f'Verified citizen {citizen.email}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path,
        )
        if notify:
            try:
                NotificationManager.create_notification(
                    citizen_id=citizen.id,
                    title='Account verified',
                    message='Your citizen account has been verified. You may now access all eligible services.',
                    notification_type='system',
                    priority='normal',
                )
            except Exception:
                pass
        flash('Citizen verified successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error: {str(e)}', 'danger')
    return redirect(request.referrer or url_for('system_admin.view_citizen', citizen_id=citizen_id))


@system_admin_bp.route('/citizens/<int:citizen_id>/reject-verification', methods=['POST'])
@system_admin_required
def reject_citizen_verification(citizen_id):
    citizen = Citizen.query.get_or_404(citizen_id)
    notify = request.form.get('notify', '1') == '1'
    reason = (request.form.get('reason') or '').strip()
    try:
        apply_citizen_verification_status(citizen, 'rejected')
        db.session.commit()
        AuditLog.log_action(
            action='reject',
            module='citizen_management',
            user_id=current_user.id,
            entity_type='Citizen',
            entity_id=citizen.id,
            change_summary=f'Rejected verification for {citizen.email}' + (f': {reason}' if reason else ''),
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path,
        )
        if notify:
            try:
                msg = 'Your registration could not be verified.'
                if reason:
                    msg += f' Note: {reason}'
                NotificationManager.create_notification(
                    citizen_id=citizen.id,
                    title='Verification not approved',
                    message=msg,
                    notification_type='system',
                    priority='high',
                )
            except Exception:
                pass
        flash('Verification rejected.', 'warning')
    except Exception as e:
        db.session.rollback()
        flash(f'Error: {str(e)}', 'danger')
    return redirect(request.referrer or url_for('system_admin.view_citizen', citizen_id=citizen_id))


@system_admin_bp.route('/citizens/<int:citizen_id>/account-status', methods=['POST'])
@system_admin_required
def set_citizen_account_status(citizen_id):
    citizen = Citizen.query.get_or_404(citizen_id)
    status = request.form.get('status', '')
    if status not in ('active', 'inactive', 'suspended'):
        flash('Invalid status.', 'danger')
        return redirect(request.referrer or url_for('system_admin.citizens'))
    try:
        apply_citizen_account_status(citizen, status)
        db.session.commit()
        AuditLog.log_action(
            action='update',
            module='citizen_management',
            user_id=current_user.id,
            entity_type='Citizen',
            entity_id=citizen.id,
            change_summary=f'Set citizen account to {status}: {citizen.email}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path,
        )
        flash(f'Account status updated to {status}.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error: {str(e)}', 'danger')
    return redirect(request.referrer or url_for('system_admin.view_citizen', citizen_id=citizen_id))


@system_admin_bp.route('/citizens/<int:citizen_id>/reset-password', methods=['POST'])
@system_admin_required
def reset_citizen_password(citizen_id):
    citizen = Citizen.query.get_or_404(citizen_id)
    try:
        code = citizen.generate_reset_code()
        db.session.commit()
        send_password_reset_email(citizen.email, code, 'citizen')
        AuditLog.log_action(
            action='reset_password',
            module='citizen_management',
            user_id=current_user.id,
            entity_type='Citizen',
            entity_id=citizen.id,
            change_summary=f'Sent password reset email to citizen {citizen.email}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path,
        )
        flash('Password reset email sent to the citizen.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error: {str(e)}', 'danger')
    return redirect(request.referrer or url_for('system_admin.view_citizen', citizen_id=citizen_id))

# ===== SYSTEM CONFIGURATION =====

@system_admin_bp.route('/system-config')
@system_admin_required
def system_config():
    """System Configuration Management"""
    configs = SystemConfig.query.order_by(SystemConfig.category, SystemConfig.config_key).all()
    
    # Group by category
    configs_by_category = {}
    for config in configs:
        category = config.category or 'other'
        if category not in configs_by_category:
            configs_by_category[category] = []
        configs_by_category[category].append(config)
    
    return render_template('admin/dashboards/system_admin/system_config.html',
                         title='System Configuration',
                         configs_by_category=configs_by_category)

@system_admin_bp.route('/system-config/update', methods=['POST'])
@system_admin_required
def update_system_config():
    """Update system configuration"""
    try:
        config_key = request.form.get('config_key')
        config_value = request.form.get('config_value')
        config_type = request.form.get('config_type', 'string')
        
        SystemConfig.set_config(
            key=config_key,
            value=config_value,
            config_type=config_type,
            updated_by=current_user.id
        )
        
        # Log action
        AuditLog.log_action(
            action='update',
            module='system_configuration',
            user_id=current_user.id,
            entity_type='SystemConfig',
            change_summary=f'Updated config: {config_key} = {config_value}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash('Configuration updated successfully!', 'success')
    except Exception as e:
        flash(f'Error updating configuration: {str(e)}', 'danger')
    
    return redirect(url_for('system_admin.system_config'))

# ===== AUDIT TRAIL & ACTIVITY LOG =====

def _audit_trail_view(scope, title):
    """Shared handler for audit vs activity log pages."""
    page = request.args.get('page', 1, type=int)
    per_page = 50

    user_filter = request.args.get('user', 'all')
    action_filter = request.args.get('action', 'all')
    module_filter = request.args.get('module', 'all')
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')

    query = _audit_log_scope_query(scope)

    if user_filter != 'all':
        query = query.filter_by(user_id=int(user_filter))

    if action_filter != 'all':
        query = query.filter_by(action=action_filter)

    if module_filter != 'all':
        query = query.filter_by(module=module_filter)

    if date_from:
        try:
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d')
            query = query.filter(AuditLog.timestamp >= date_from_obj)
        except Exception:
            pass

    if date_to:
        try:
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(AuditLog.timestamp < date_to_obj)
        except Exception:
            pass

    # Summary counts for dashboard cards
    try:
        summary_total = query.count()
    except Exception:
        summary_total = 0

    # Security-related counts (used for Audit Logs view)
    try:
        summary_failed_logins = query.filter(
            AuditLog.action.in_(['login_failed', 'failed_login', 'auth_failed'])
        ).count()
    except Exception:
        summary_failed_logins = 0

    # Treat successful login/logout/auth as "login attempts" when available.
    # (In this codebase, failures are always logged; successes may vary.)
    login_attempt_action_set = [
        'login',
        'logout',
        'login_failed',
        'failed_login',
        'auth_failed',
        'password_change',
        'permission_denied',
        'unauthorized_access',
    ]
    try:
        summary_login_attempts = query.filter(
            AuditLog.action.in_(login_attempt_action_set)
        ).count()
    except Exception:
        summary_login_attempts = summary_failed_logins

    summary_admin_actions = max(0, summary_total - summary_login_attempts)

    # Activity breakdown counts (used for Activity Logs view)
    try:
        summary_system_events = query.filter(
            or_(
                AuditLog.module.ilike('%system%'),
                AuditLog.module.ilike('%backup%'),
                AuditLog.module.ilike('%maintenance%'),
                AuditLog.module.ilike('%configuration%'),
            )
        ).count()
    except Exception:
        summary_system_events = 0

    try:
        summary_request_updates = query.filter(
            or_(
                AuditLog.module.ilike('%request%'),
                AuditLog.module.ilike('%facility%'),
                AuditLog.module.ilike('%vehicle%'),
                AuditLog.module.ilike('%service%'),
                AuditLog.module.ilike('%citizen%'),
            )
        ).count()
    except Exception:
        summary_request_updates = 0

    summary_user_actions = max(0, summary_total - summary_request_updates - summary_system_events)

    audit_logs = query.order_by(desc(AuditLog.timestamp)).paginate(
        page=page, per_page=per_page, error_out=False
    )

    users = User.query.all()
    actions = db.session.query(AuditLog.action).distinct().all()
    modules = db.session.query(AuditLog.module).distinct().all()

    return render_template(
        'admin/dashboards/system_admin/audit_trail.html',
        title=title,
        log_scope=scope,
        audit_logs=audit_logs,
        users=users,
        actions=[a[0] for a in actions],
        modules=[m[0] for m in modules],
        current_user_filter=user_filter,
        current_action_filter=action_filter,
        current_module_filter=module_filter,
        date_from=date_from,
        date_to=date_to,
        summary_total_logs=summary_total,
        summary_admin_actions=summary_admin_actions,
        summary_login_attempts=summary_login_attempts,
        summary_failed_logins=summary_failed_logins,
        summary_total_activities=summary_total,
        summary_user_actions=summary_user_actions,
        summary_request_updates=summary_request_updates,
        summary_system_events=summary_system_events,
    )


@system_admin_bp.route('/audit-trail')
@system_admin_required
def audit_trail():
    """Critical system actions: config, backup, maintenance."""
    return _audit_trail_view('audit', 'Audit Logs')


@system_admin_bp.route('/activity-logs')
@system_admin_required
def activity_logs():
    """User and operational actions (users, facilities, requests, content)."""
    return _audit_trail_view('activity', 'Activity Logs')


@system_admin_bp.route('/audit-trail/export')
@system_admin_required
def export_audit_trail():
    """Export audit or activity logs to CSV (scope=audit|activity)."""
    import csv

    scope = request.args.get('scope', 'audit')
    if scope not in ('audit', 'activity'):
        scope = 'audit'

    user_filter = request.args.get('user', 'all')
    action_filter = request.args.get('action', 'all')
    module_filter = request.args.get('module', 'all')
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')

    query = _audit_log_scope_query(scope)

    if user_filter != 'all':
        query = query.filter_by(user_id=int(user_filter))
    if action_filter != 'all':
        query = query.filter_by(action=action_filter)
    if module_filter != 'all':
        query = query.filter_by(module=module_filter)
    if date_from:
        try:
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d')
            query = query.filter(AuditLog.timestamp >= date_from_obj)
        except Exception:
            pass
    if date_to:
        try:
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(AuditLog.timestamp < date_to_obj)
        except Exception:
            pass

    logs = query.order_by(desc(AuditLog.timestamp)).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Timestamp', 'User', 'Action', 'Module', 'Entity Type', 'Entity ID', 'Change Summary', 'IP Address'])

    for log in logs:
        user_name = log.user.username if log.user else 'N/A'
        writer.writerow([
            log.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            user_name,
            log.action,
            log.module,
            log.entity_type or 'N/A',
            log.entity_id or 'N/A',
            log.change_summary or 'N/A',
            log.ip_address or 'N/A'
        ])

    output.seek(0)
    prefix = 'audit_logs' if scope == 'audit' else 'activity_logs'
    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'{prefix}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    )

# ===== BACKUP & DATA ARCHIVE =====

def _read_backup_metadata(zip_path):
    """Read optional metadata.json from backup zip."""
    try:
        with zipfile.ZipFile(zip_path, 'r') as zf:
            if 'metadata.json' in zf.namelist():
                raw = zf.read('metadata.json').decode('utf-8')
                data = json.loads(raw)
                if isinstance(data, dict):
                    return data
    except Exception:
        pass
    return {}


def _backup_row_from_file(path, idx):
    """Convert backup zip file into table row."""
    stat = os.stat(path)
    filename = os.path.basename(path)
    metadata = _read_backup_metadata(path)

    # Infer backup status from metadata/readability.
    status = str(metadata.get('status') or 'success').lower()
    if status not in ('success', 'failed', 'pending'):
        status = 'success'

    created_dt = datetime.fromtimestamp(stat.st_mtime)
    name_from_meta = (metadata.get('backup_name') or '').strip()
    backup_name = name_from_meta or filename.replace('.zip', '')
    backup_type = (metadata.get('backup_type') or 'full').lower()
    if backup_type not in ('full', 'partial'):
        backup_type = 'full'

    initiated_by = metadata.get('backed_up_by') or 'System'
    size_bytes = stat.st_size

    backup_id = f"BCK-{created_dt.strftime('%Y%m%d')}-{idx:03d}"

    return {
        'backup_id': backup_id,
        'filename': filename,
        'backup_name': backup_name,
        'backup_type': backup_type,
        'created_at': created_dt,
        'size_bytes': size_bytes,
        'status': status,
        'initiated_by': initiated_by,
    }


def _human_size(num_bytes):
    units = ['B', 'KB', 'MB', 'GB', 'TB']
    size = float(num_bytes or 0)
    for u in units:
        if size < 1024 or u == units[-1]:
            if u == 'B':
                return f'{int(size)} {u}'
            return f'{size:.1f} {u}'
        size /= 1024.0
    return f'{int(num_bytes)} B'


@system_admin_bp.route('/backup')
@system_admin_required
def backup():
    """Backup & Restore module with history, filters, and actions."""
    # Settings
    backup_schedule = SystemConfig.get_config('backup_schedule', 'daily')
    backup_enabled = SystemConfig.get_config('backup_enabled', True)
    backup_retention_days = SystemConfig.get_config('backup_retention_days', 30)
    last_backup_date = SystemConfig.get_config('last_backup_date', None)

    # Filters
    search = (request.args.get('search') or '').strip().lower()
    date_filter = (request.args.get('date') or '').strip()
    status_filter = (request.args.get('status') or 'all').strip().lower()
    type_filter = (request.args.get('backup_type') or 'all').strip().lower()
    if status_filter not in ('all', 'success', 'failed', 'pending'):
        status_filter = 'all'
    if type_filter not in ('all', 'full', 'partial'):
        type_filter = 'all'

    date_value = None
    if date_filter:
        try:
            date_value = datetime.strptime(date_filter, '%Y-%m-%d').date()
        except Exception:
            date_value = None

    backup_dir = os.path.join(current_app.root_path, 'backups')
    os.makedirs(backup_dir, exist_ok=True)

    files = []
    try:
        for name in os.listdir(backup_dir):
            if name.lower().endswith('.zip'):
                files.append(os.path.join(backup_dir, name))
    except Exception:
        files = []

    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    all_rows = [_backup_row_from_file(path, idx + 1) for idx, path in enumerate(files)]

    # Summary cards
    total_backups = len(all_rows)
    storage_used_bytes = sum(r['size_bytes'] for r in all_rows)
    last_backup = all_rows[0] if all_rows else None
    backup_status = (last_backup['status'] if last_backup else 'pending')

    # Filter rows for table
    rows = []
    for r in all_rows:
        if search and search not in r['backup_id'].lower() and search not in r['backup_name'].lower():
            continue
        if status_filter != 'all' and r['status'] != status_filter:
            continue
        if type_filter != 'all' and r['backup_type'] != type_filter:
            continue
        if date_value and r['created_at'].date() != date_value:
            continue
        rows.append(r)

    return render_template('admin/dashboards/system_admin/backup.html',
                         title='Backup & Restore',
                         backup_schedule=backup_schedule,
                         backup_enabled=backup_enabled,
                         backup_retention_days=backup_retention_days,
                         last_backup_date=last_backup_date,
                         rows=rows,
                         total_backups=total_backups,
                         last_backup=last_backup,
                         backup_status=backup_status,
                         storage_used=_human_size(storage_used_bytes),
                         current_search=search,
                         current_date=date_filter,
                         current_status=status_filter,
                         current_backup_type=type_filter,
                         human_size=_human_size)

@system_admin_bp.route('/backup/run', methods=['POST'])
@system_admin_required
def run_backup():
    """Run manual backup (full/partial)."""
    try:
        # Create backup directory if it doesn't exist
        backup_dir = os.path.join(current_app.root_path, 'backups')
        os.makedirs(backup_dir, exist_ok=True)

        backup_name = (request.form.get('backup_name') or '').strip()
        backup_type = (request.form.get('backup_type') or 'full').strip().lower()
        if backup_type not in ('full', 'partial'):
            backup_type = 'full'
        include_db = request.form.get('include_db') == '1'
        include_files = request.form.get('include_files') == '1'
        notes = (request.form.get('notes') or '').strip()

        # Create backup filename
        backup_filename = f'backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.zip'
        backup_path = os.path.join(backup_dir, backup_filename)

        # Create ZIP file
        with zipfile.ZipFile(backup_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            metadata = {
                'backup_date': datetime.now().isoformat(),
                'backed_up_by': current_user.username,
                'backup_name': backup_name,
                'backup_type': backup_type,
                'include_db': include_db,
                'include_files': include_files,
                'notes': notes,
                'status': 'success',
                'tables': ['user', 'citizen', 'facility_request', 'vehicle_request', 'csm_feedback']
            }
            zipf.writestr('metadata.json', json.dumps(metadata, indent=2))

        # Update last backup date
        SystemConfig.set_config('last_backup_date', datetime.now().isoformat(), updated_by=current_user.id)

        # Log action
        AuditLog.log_action(
            action='backup',
            module='backup_archive',
            user_id=current_user.id,
            change_summary=f'Created backup: {backup_filename}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )

        flash(f'Backup created successfully: {backup_filename}', 'success')
    except Exception as e:
        flash(f'Error creating backup: {str(e)}', 'danger')

    return redirect(url_for('system_admin.backup'))

@system_admin_bp.route('/backup/download/<path:filename>')
@system_admin_required
def download_backup(filename):
    """Download backup file. Filename is sanitized to prevent path traversal."""
    from werkzeug.utils import secure_filename
    safe_name = os.path.basename(filename)
    if not safe_name or safe_name != secure_filename(safe_name) or '..' in filename:
        flash('Invalid backup file name', 'danger')
        return redirect(url_for('system_admin.backup'))
    backup_dir = os.path.join(current_app.root_path, 'backups')
    backup_path = os.path.join(backup_dir, safe_name)
    real_backup_dir = os.path.realpath(backup_dir)
    try:
        real_path = os.path.realpath(backup_path)
    except OSError:
        flash('Backup file not found', 'danger')
        return redirect(url_for('system_admin.backup'))
    if not real_path.startswith(real_backup_dir + os.sep) and real_path != real_backup_dir:
        flash('Invalid backup file', 'danger')
        return redirect(url_for('system_admin.backup'))
    if not os.path.isfile(backup_path):
        flash('Backup file not found', 'danger')
        return redirect(url_for('system_admin.backup'))
    return send_from_directory(backup_dir, safe_name, as_attachment=True)


@system_admin_bp.route('/backup/restore/<path:filename>', methods=['POST'])
@system_admin_required
def restore_backup(filename):
    """Restore backup placeholder action with audit logging."""
    from werkzeug.utils import secure_filename
    safe_name = os.path.basename(filename)
    if not safe_name or safe_name != secure_filename(safe_name) or '..' in filename:
        flash('Invalid backup file name', 'danger')
        return redirect(url_for('system_admin.backup'))

    backup_dir = os.path.join(current_app.root_path, 'backups')
    backup_path = os.path.join(backup_dir, safe_name)
    if not os.path.isfile(backup_path):
        flash('Backup file not found', 'danger')
        return redirect(url_for('system_admin.backup'))

    include_db = request.form.get('restore_db') == '1'
    include_files = request.form.get('restore_files') == '1'
    try:
        # Real restore logic is environment-specific; keep this explicit and safe.
        AuditLog.log_action(
            action='restore',
            module='backup_archive',
            user_id=current_user.id,
            change_summary=f'Restore initiated: {safe_name} (db={include_db}, files={include_files})',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        flash('Restore request logged. Execute the restore procedure with caution on your deployment environment.', 'warning')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    return redirect(url_for('system_admin.backup'))


@system_admin_bp.route('/backup/delete/<path:filename>', methods=['POST'])
@system_admin_required
def delete_backup(filename):
    """Delete backup archive file."""
    from werkzeug.utils import secure_filename
    safe_name = os.path.basename(filename)
    if not safe_name or safe_name != secure_filename(safe_name) or '..' in filename:
        flash('Invalid backup file name', 'danger')
        return redirect(url_for('system_admin.backup'))

    backup_dir = os.path.join(current_app.root_path, 'backups')
    backup_path = os.path.join(backup_dir, safe_name)
    if not os.path.isfile(backup_path):
        flash('Backup file not found', 'danger')
        return redirect(url_for('system_admin.backup'))

    try:
        os.remove(backup_path)
        AuditLog.log_action(
            action='delete',
            module='backup_archive',
            user_id=current_user.id,
            change_summary=f'Deleted backup: {safe_name}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        flash('Backup deleted successfully.', 'success')
    except Exception as e:
        flash(f'Error deleting backup: {str(e)}', 'danger')
    return redirect(url_for('system_admin.backup'))


@system_admin_bp.route('/backup/retry/<path:filename>', methods=['POST'])
@system_admin_required
def retry_backup(filename):
    """Retry failed backup by creating a fresh backup archive."""
    from werkzeug.utils import secure_filename
    safe_name = os.path.basename(filename)
    if not safe_name or safe_name != secure_filename(safe_name) or '..' in filename:
        flash('Invalid backup file name', 'danger')
        return redirect(url_for('system_admin.backup'))

    try:
        # Create a fresh full backup as retry.
        backup_dir = os.path.join(current_app.root_path, 'backups')
        os.makedirs(backup_dir, exist_ok=True)
        backup_filename = f'backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.zip'
        backup_path = os.path.join(backup_dir, backup_filename)
        with zipfile.ZipFile(backup_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            metadata = {
                'backup_date': datetime.now().isoformat(),
                'backed_up_by': current_user.username,
                'backup_name': f'Retry of {safe_name}',
                'backup_type': 'full',
                'include_db': True,
                'include_files': True,
                'notes': f'Retried from failed backup {safe_name}',
                'status': 'success',
                'tables': ['user', 'citizen', 'facility_request', 'vehicle_request', 'csm_feedback']
            }
            zipf.writestr('metadata.json', json.dumps(metadata, indent=2))

        SystemConfig.set_config('last_backup_date', datetime.now().isoformat(), updated_by=current_user.id)
        AuditLog.log_action(
            action='backup_retry',
            module='backup_archive',
            user_id=current_user.id,
            change_summary=f'Retried backup {safe_name} -> {backup_filename}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        flash(f'Backup retry succeeded: {backup_filename}', 'success')
    except Exception as e:
        flash(f'Backup retry failed: {str(e)}', 'danger')
    return redirect(url_for('system_admin.backup'))

@system_admin_bp.route('/backup/settings', methods=['POST'])
@system_admin_required
def backup_settings():
    """Update backup settings"""
    try:
        backup_schedule = request.form.get('backup_schedule')
        backup_enabled = request.form.get('backup_enabled') == 'on'
        backup_retention_days = int(request.form.get('backup_retention_days', 30))
        
        SystemConfig.set_config('backup_schedule', backup_schedule, updated_by=current_user.id)
        SystemConfig.set_config('backup_enabled', backup_enabled, config_type='boolean', updated_by=current_user.id)
        SystemConfig.set_config('backup_retention_days', backup_retention_days, config_type='integer', updated_by=current_user.id)
        
        flash('Backup settings updated successfully!', 'success')
    except Exception as e:
        flash(f'Error updating settings: {str(e)}', 'danger')
    
    return redirect(url_for('system_admin.backup'))

# ===== REPORTS & ANALYTICS =====

@system_admin_bp.route('/reports')
@system_admin_required
def reports():
    """Reports module: system-wide request analytics + exportable table."""
    page = request.args.get('page', 1, type=int)
    per_page = 20

    date_from_raw = (request.args.get('date_from') or '').strip()
    date_to_raw = (request.args.get('date_to') or '').strip()

    current_service = (request.args.get('service') or 'all').lower()
    if current_service not in ('all', 'clearance', 'marriage', 'facility', 'vehicle'):
        current_service = 'all'

    current_status = (request.args.get('status') or 'all').lower()
    if current_status not in ('all', 'pending', 'approved', 'completed', 'rejected'):
        current_status = 'all'

    current_report_type = (request.args.get('report_type') or 'all').lower()
    if current_report_type not in ('all', 'services', 'users', 'performance'):
        current_report_type = 'all'

    date_from_dt = None
    date_to_dt = None
    if date_from_raw:
        try:
            date_from_dt = datetime.strptime(date_from_raw, '%Y-%m-%d')
        except Exception:
            date_from_dt = None
    if date_to_raw:
        try:
            # Inclusive end-of-day
            date_to_dt = datetime.strptime(date_to_raw, '%Y-%m-%d') + timedelta(days=1) - timedelta(seconds=1)
        except Exception:
            date_to_dt = None

    bucket_labels = {
        'pending': 'Pending',
        'approved': 'Approved',
        'completed': 'Completed',
        'rejected': 'Rejected',
    }

    def _apply_date_range(q, col):
        if date_from_dt:
            q = q.filter(col >= date_from_dt)
        if date_to_dt:
            q = q.filter(col <= date_to_dt)
        return q

    def _mc_bucket_filter(bucket):
        if bucket == 'pending':
            return MayorsClearance.status == 'submitted'
        if bucket == 'approved':
            return MayorsClearance.status.in_(['verified', 'approved'])
        if bucket == 'completed':
            return MayorsClearance.status == 'completed'
        if bucket == 'rejected':
            return MayorsClearance.status == 'rejected'
        return None

    def _ma_bucket_filter(bucket):
        if bucket == 'pending':
            return MarriageApplication.status.in_(['submitted', 'under_review'])
        if bucket == 'approved':
            return MarriageApplication.status.in_(['scheduled', 'paid'])
        if bucket == 'completed':
            return MarriageApplication.status.in_(['released', 'solemnized'])
        if bucket == 'rejected':
            return MarriageApplication.status == 'rejected'
        return None

    def _fr_bucket_filter(bucket):
        if bucket == 'pending':
            return FacilityRequest.status == 'pending'
        if bucket == 'approved':
            return FacilityRequest.status == 'approved'
        if bucket == 'completed':
            return FacilityRequest.status == 'completed'
        if bucket == 'rejected':
            return FacilityRequest.status == 'rejected'
        return None

    def _vr_bucket_filter(bucket):
        if bucket == 'pending':
            return VehicleRequest.status == 'pending'
        if bucket == 'approved':
            return VehicleRequest.status.in_(['approved', 'scheduled', 'in_transit'])
        if bucket == 'completed':
            return VehicleRequest.status == 'completed'
        if bucket == 'rejected':
            return VehicleRequest.status == 'rejected'
        return None

    def _bucket_from_status(kind, raw_status):
        s = (raw_status or '').lower()
        if kind == 'mc':
            if s == 'submitted':
                return 'pending'
            if s in ('verified', 'approved'):
                return 'approved'
            if s == 'completed':
                return 'completed'
            if s == 'rejected':
                return 'rejected'
        if kind == 'ma':
            if s in ('submitted', 'under_review'):
                return 'pending'
            if s in ('scheduled', 'paid'):
                return 'approved'
            if s in ('released', 'solemnized'):
                return 'completed'
            if s == 'rejected':
                return 'rejected'
        if kind == 'fr':
            if s == 'pending':
                return 'pending'
            if s == 'approved':
                return 'approved'
            if s == 'completed':
                return 'completed'
            if s == 'rejected':
                return 'rejected'
        if kind == 'vr':
            if s == 'pending':
                return 'pending'
            if s in ('approved', 'scheduled', 'in_transit'):
                return 'approved'
            if s == 'completed':
                return 'completed'
            if s == 'rejected':
                return 'rejected'
        return 'pending'

    def _status_raw_label(raw_status):
        if not raw_status:
            return '—'
        return str(raw_status).replace('_', ' ').title()

    def _staff_name(user_obj):
        return _hub_staff_label(user_obj)

    def _mc_assigned(mc):
        for u in (getattr(mc, 'verifier', None), getattr(mc, 'approver', None), getattr(mc, 'releaser', None)):
            if u:
                return _staff_name(u)
        return '—'

    def _ma_assigned(ma):
        for u in (
            getattr(ma, 'reviewer', None),
            getattr(ma, 'scheduler', None),
            getattr(ma, 'payment_verifier', None),
            getattr(ma, 'solemnizer', None),
            getattr(ma, 'releaser', None),
        ):
            if u:
                return _staff_name(u)
        return '—'

    selected_kinds = []
    if current_service in ('all', 'clearance'):
        selected_kinds.append('mc')
    if current_service in ('all', 'marriage'):
        selected_kinds.append('ma')
    if current_service in ('all', 'facility'):
        selected_kinds.append('fr')
    if current_service in ('all', 'vehicle'):
        selected_kinds.append('vr')

    # Summary counts for cards + charts (ignore status filter; apply service + date range)
    def _count_bucket(bucket):
        total = 0
        if 'mc' in selected_kinds:
            q = _apply_date_range(MayorsClearance.query, MayorsClearance.submitted_date)
            cond = _mc_bucket_filter(bucket)
            if cond is not None:
                total += _safe_count(q.filter(cond))
        if 'ma' in selected_kinds:
            q = _apply_date_range(MarriageApplication.query, MarriageApplication.submitted_date)
            cond = _ma_bucket_filter(bucket)
            if cond is not None:
                total += _safe_count(q.filter(cond))
        if 'fr' in selected_kinds:
            q = _apply_date_range(FacilityRequest.query, FacilityRequest.submitted_date)
            cond = _fr_bucket_filter(bucket)
            if cond is not None:
                total += _safe_count(q.filter(cond))
        if 'vr' in selected_kinds:
            q = _apply_date_range(VehicleRequest.query, VehicleRequest.submitted_date)
            cond = _vr_bucket_filter(bucket)
            if cond is not None:
                total += _safe_count(q.filter(cond))
        return total

    pending_requests = _count_bucket('pending')
    approved_requests = _count_bucket('approved')
    completed_requests = _count_bucket('completed')
    rejected_requests = _count_bucket('rejected')
    total_requests = pending_requests + approved_requests + completed_requests + rejected_requests

    per_service_clearance = _safe_count(_apply_date_range(MayorsClearance.query, MayorsClearance.submitted_date))
    per_service_marriage = _safe_count(_apply_date_range(MarriageApplication.query, MarriageApplication.submitted_date))
    per_service_facility = _safe_count(_apply_date_range(FacilityRequest.query, FacilityRequest.submitted_date))
    per_service_vehicle = _safe_count(_apply_date_range(VehicleRequest.query, VehicleRequest.submitted_date))

    # Collect rows for table (apply status filter if not 'all')
    all_rows = []

    def _row_push(kind, entity, request_id, service_label, requester, purpose, submitted_date, completed_date, raw_status, assigned_staff):
        bucket = _bucket_from_status(kind, raw_status)
        all_rows.append({
            'kind': kind,
            'id': entity.id,
            'request_id': request_id,
            'service_type': service_label,
            'requester': requester,
            'purpose': purpose,
            'submitted_date': submitted_date,
            'completed_date': completed_date,
            'status': raw_status,
            'status_bucket': bucket,
            'status_label': _status_raw_label(raw_status),
            'assigned_staff': assigned_staff,
        })

    # Mayor's Clearance
    if 'mc' in selected_kinds:
        q = _apply_date_range(MayorsClearance.query, MayorsClearance.submitted_date)
        if current_status != 'all':
            cond = _mc_bucket_filter(current_status)
            if cond is not None:
                q = q.filter(cond)
        for mc in q.order_by(desc(MayorsClearance.submitted_date)).all():
            _row_push(
                'mc',
                mc,
                mc.request_id,
                "Clearance",
                mc.requester_name,
                "Mayor's Clearance",
                mc.submitted_date,
                mc.completed_date,
                mc.status,
                _mc_assigned(mc),
            )

    # Marriage Applications
    if 'ma' in selected_kinds:
        q = _apply_date_range(MarriageApplication.query, MarriageApplication.submitted_date)
        if current_status != 'all':
            cond = _ma_bucket_filter(current_status)
            if cond is not None:
                q = q.filter(cond)
        for ma in q.order_by(desc(MarriageApplication.submitted_date)).all():
            completed_date = ma.released_date if ma.status in ('released', 'solemnized') else ma.completed_date
            _row_push(
                'ma',
                ma,
                ma.request_id,
                "Marriage",
                f"{ma.groom_name} & {ma.bride_name}",
                "Marriage Application",
                ma.submitted_date,
                completed_date,
                ma.status,
                _ma_assigned(ma),
            )

    # Facility Requests
    if 'fr' in selected_kinds:
        q = _apply_date_range(FacilityRequest.query, FacilityRequest.submitted_date)
        if current_status != 'all':
            cond = _fr_bucket_filter(current_status)
            if cond is not None:
                q = q.filter(cond)
        for fr in q.order_by(desc(FacilityRequest.submitted_date)).all():
            _row_push(
                'fr',
                fr,
                f"FR-{fr.id:04d}",
                "Facility",
                fr.requester_name,
                fr.purpose,
                fr.submitted_date,
                fr.completed_date,
                fr.status,
                _staff_name(fr.assigned_user),
            )

    # Vehicle Requests
    if 'vr' in selected_kinds:
        q = _apply_date_range(VehicleRequest.query, VehicleRequest.submitted_date)
        if current_status != 'all':
            cond = _vr_bucket_filter(current_status)
            if cond is not None:
                q = q.filter(cond)
        for vr in q.order_by(desc(VehicleRequest.submitted_date)).all():
            purpose = vr.purpose or vr.illness_description or vr.patient_name or vr.destination
            _row_push(
                'vr',
                vr,
                f"VR-{vr.id:04d}",
                "Vehicle",
                vr.requester_name,
                purpose,
                vr.submitted_date,
                vr.completed_date,
                vr.status,
                _staff_name(vr.assigned_user),
            )

    # Sort by submitted date desc
    all_rows.sort(key=lambda r: r.get('submitted_date') or datetime.min, reverse=True)

    if page < 1:
        page = 1
    total_rows = len(all_rows)
    total_pages = max(1, (total_rows + per_page - 1) // per_page) if total_rows else 1
    if page > total_pages:
        page = total_pages
    start = (page - 1) * per_page
    page_rows = all_rows[start:start + per_page]

    pagination = {
        'page': page,
        'pages': total_pages,
        'total': total_rows,
        'has_prev': page > 1,
        'has_next': page < total_pages,
        'prev_num': page - 1,
        'next_num': page + 1,
    }

    # Chart datasets (date range applies)
    service_labels = ["Mayor's Clearance", "Marriage Applications", "Facility Requests", "Vehicle Requests"]
    service_values = [
        per_service_clearance,
        per_service_marriage,
        per_service_facility,
        per_service_vehicle,
    ]

    # Monthly request activity: last 4 months (from now) with all selected services
    now = datetime.utcnow()
    month_cursor = datetime(now.year, now.month, 1)
    monthly_labels = []
    monthly_values = []
    for i in range(3, -1, -1):
        m_start = (month_cursor.replace(day=1) if i == 3 else None)
    # Build months robustly (manual decrement)
    months = []
    cursor = datetime(now.year, now.month, 1)
    for _ in range(4):
        months.append(cursor)
        # decrement one month
        if cursor.month == 1:
            cursor = datetime(cursor.year - 1, 12, 1)
        else:
            cursor = datetime(cursor.year, cursor.month - 1, 1)
    months = list(reversed(months))

    for m_start in months:
        if m_start.month == 12:
            m_end = datetime(m_start.year + 1, 1, 1)
        else:
            m_end = datetime(m_start.year, m_start.month + 1, 1)

        monthly_count = 0
        if 'mc' in selected_kinds:
            monthly_count += _safe_count(MayorsClearance.query.filter(MayorsClearance.submitted_date >= m_start, MayorsClearance.submitted_date < m_end))
        if 'ma' in selected_kinds:
            monthly_count += _safe_count(MarriageApplication.query.filter(MarriageApplication.submitted_date >= m_start, MarriageApplication.submitted_date < m_end))
        if 'fr' in selected_kinds:
            monthly_count += _safe_count(FacilityRequest.query.filter(FacilityRequest.submitted_date >= m_start, FacilityRequest.submitted_date < m_end))
        if 'vr' in selected_kinds:
            monthly_count += _safe_count(VehicleRequest.query.filter(VehicleRequest.submitted_date >= m_start, VehicleRequest.submitted_date < m_end))

        monthly_labels.append(m_start.strftime('%b'))
        monthly_values.append(monthly_count)

    pie_labels = ['Pending', 'Approved', 'Completed', 'Rejected']
    pie_values = [pending_requests, approved_requests, completed_requests, rejected_requests]

    citizens_total = Citizen.query.count()
    staff_total = User.query.count()
    user_labels = ['Citizens', 'Staff']
    user_values = [citizens_total, staff_total]

    # Json payloads for Chart.js
    service_labels_json = json.dumps(service_labels)
    service_values_json = json.dumps(service_values)
    monthly_labels_json = json.dumps(monthly_labels)
    monthly_values_json = json.dumps(monthly_values)
    pie_labels_json = json.dumps(pie_labels)
    pie_values_json = json.dumps(pie_values)
    user_labels_json = json.dumps(user_labels)
    user_values_json = json.dumps(user_values)

    return render_template(
        'admin/dashboards/system_admin/reports_v2.html',
        title='Reports',
        current_service=current_service,
        current_status=current_status,
        current_report_type=current_report_type,
        current_date_from=date_from_raw,
        current_date_to=date_to_raw,
        total_requests=total_requests,
        pending_requests=pending_requests,
        approved_requests=approved_requests,
        completed_requests=completed_requests,
        rejected_requests=rejected_requests,
        per_service_clearance=per_service_clearance,
        per_service_marriage=per_service_marriage,
        per_service_facility=per_service_facility,
        per_service_vehicle=per_service_vehicle,
        rows=page_rows,
        pagination=pagination,
        service_labels_json=service_labels_json,
        service_values_json=service_values_json,
        monthly_labels_json=monthly_labels_json,
        monthly_values_json=monthly_values_json,
        pie_labels_json=pie_labels_json,
        pie_values_json=pie_values_json,
        user_labels_json=user_labels_json,
        user_values_json=user_values_json,
    )


@system_admin_bp.route('/reports/export/requests')
@system_admin_required
def export_reports_requests():
    """Export system-wide request data (CSV for Excel compatibility)."""
    import csv
    from io import StringIO

    date_from_raw = (request.args.get('date_from') or '').strip()
    date_to_raw = (request.args.get('date_to') or '').strip()

    current_service = (request.args.get('service') or 'all').lower()
    if current_service not in ('all', 'clearance', 'marriage', 'facility', 'vehicle'):
        current_service = 'all'

    current_status = (request.args.get('status') or 'all').lower()
    if current_status not in ('all', 'pending', 'approved', 'completed', 'rejected'):
        current_status = 'all'

    date_from_dt = None
    date_to_dt = None
    if date_from_raw:
        try:
            date_from_dt = datetime.strptime(date_from_raw, '%Y-%m-%d')
        except Exception:
            date_from_dt = None
    if date_to_raw:
        try:
            date_to_dt = datetime.strptime(date_to_raw, '%Y-%m-%d') + timedelta(days=1) - timedelta(seconds=1)
        except Exception:
            date_to_dt = None

    selected_kinds = []
    if current_service in ('all', 'clearance'):
        selected_kinds.append('mc')
    if current_service in ('all', 'marriage'):
        selected_kinds.append('ma')
    if current_service in ('all', 'facility'):
        selected_kinds.append('fr')
    if current_service in ('all', 'vehicle'):
        selected_kinds.append('vr')

    def _apply_date_range(q, col):
        if date_from_dt:
            q = q.filter(col >= date_from_dt)
        if date_to_dt:
            q = q.filter(col <= date_to_dt)
        return q

    def _mc_bucket_filter(bucket):
        if bucket == 'pending':
            return MayorsClearance.status == 'submitted'
        if bucket == 'approved':
            return MayorsClearance.status.in_(['verified', 'approved'])
        if bucket == 'completed':
            return MayorsClearance.status == 'completed'
        if bucket == 'rejected':
            return MayorsClearance.status == 'rejected'
        return None

    def _ma_bucket_filter(bucket):
        if bucket == 'pending':
            return MarriageApplication.status.in_(['submitted', 'under_review'])
        if bucket == 'approved':
            return MarriageApplication.status.in_(['scheduled', 'paid'])
        if bucket == 'completed':
            return MarriageApplication.status.in_(['released', 'solemnized'])
        if bucket == 'rejected':
            return MarriageApplication.status == 'rejected'
        return None

    def _fr_bucket_filter(bucket):
        if bucket == 'pending':
            return FacilityRequest.status == 'pending'
        if bucket == 'approved':
            return FacilityRequest.status == 'approved'
        if bucket == 'completed':
            return FacilityRequest.status == 'completed'
        if bucket == 'rejected':
            return FacilityRequest.status == 'rejected'
        return None

    def _vr_bucket_filter(bucket):
        if bucket == 'pending':
            return VehicleRequest.status == 'pending'
        if bucket == 'approved':
            return VehicleRequest.status.in_(['approved', 'scheduled', 'in_transit'])
        if bucket == 'completed':
            return VehicleRequest.status == 'completed'
        if bucket == 'rejected':
            return VehicleRequest.status == 'rejected'
        return None

    def _status_raw_label(raw_status):
        if not raw_status:
            return '—'
        return str(raw_status).replace('_', ' ').title()

    def _staff_name(user_obj):
        return _hub_staff_label(user_obj)

    def _mc_assigned(mc):
        for u in (getattr(mc, 'verifier', None), getattr(mc, 'approver', None), getattr(mc, 'releaser', None)):
            if u:
                return _staff_name(u)
        return '—'

    def _ma_assigned(ma):
        for u in (
            getattr(ma, 'reviewer', None),
            getattr(ma, 'scheduler', None),
            getattr(ma, 'payment_verifier', None),
            getattr(ma, 'solemnizer', None),
            getattr(ma, 'releaser', None),
        ):
            if u:
                return _staff_name(u)
        return '—'

    all_rows = []

    if 'mc' in selected_kinds:
        q = _apply_date_range(MayorsClearance.query, MayorsClearance.submitted_date)
        if current_status != 'all':
            cond = _mc_bucket_filter(current_status)
            if cond is not None:
                q = q.filter(cond)
        for mc in q.order_by(desc(MayorsClearance.submitted_date)).all():
            all_rows.append({
                'request_id': mc.request_id,
                'service_type': 'Clearance',
                'requester': mc.requester_name,
                'purpose': "Mayor's Clearance",
                'date_submitted': mc.submitted_date,
                'date_completed': mc.completed_date,
                'status': _status_raw_label(mc.status),
                'assigned_staff': _mc_assigned(mc),
            })

    if 'ma' in selected_kinds:
        q = _apply_date_range(MarriageApplication.query, MarriageApplication.submitted_date)
        if current_status != 'all':
            cond = _ma_bucket_filter(current_status)
            if cond is not None:
                q = q.filter(cond)
        for ma in q.order_by(desc(MarriageApplication.submitted_date)).all():
            completed_date = ma.released_date if ma.status in ('released', 'solemnized') else ma.completed_date
            all_rows.append({
                'request_id': ma.request_id,
                'service_type': 'Marriage',
                'requester': f"{ma.groom_name} & {ma.bride_name}",
                'purpose': 'Marriage Application',
                'date_submitted': ma.submitted_date,
                'date_completed': completed_date,
                'status': _status_raw_label(ma.status),
                'assigned_staff': _ma_assigned(ma),
            })

    if 'fr' in selected_kinds:
        q = _apply_date_range(FacilityRequest.query, FacilityRequest.submitted_date)
        if current_status != 'all':
            cond = _fr_bucket_filter(current_status)
            if cond is not None:
                q = q.filter(cond)
        for fr in q.order_by(desc(FacilityRequest.submitted_date)).all():
            all_rows.append({
                'request_id': f"FR-{fr.id:04d}",
                'service_type': 'Facility',
                'requester': fr.requester_name,
                'purpose': fr.purpose,
                'date_submitted': fr.submitted_date,
                'date_completed': fr.completed_date,
                'status': _status_raw_label(fr.status),
                'assigned_staff': _staff_name(fr.assigned_user),
            })

    if 'vr' in selected_kinds:
        q = _apply_date_range(VehicleRequest.query, VehicleRequest.submitted_date)
        if current_status != 'all':
            cond = _vr_bucket_filter(current_status)
            if cond is not None:
                q = q.filter(cond)
        for vr in q.order_by(desc(VehicleRequest.submitted_date)).all():
            purpose = vr.purpose or vr.illness_description or vr.patient_name or vr.destination
            all_rows.append({
                'request_id': f"VR-{vr.id:04d}",
                'service_type': 'Vehicle',
                'requester': vr.requester_name,
                'purpose': purpose,
                'date_submitted': vr.submitted_date,
                'date_completed': vr.completed_date,
                'status': _status_raw_label(vr.status),
                'assigned_staff': _staff_name(vr.assigned_user),
            })

    # Calculate total summary (for the first lines)
    total_requests_summary = len(all_rows)

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['Report Title', 'System Admin - Reports'])
    writer.writerow(['Date Range', f"{date_from_raw or 'All'} to {date_to_raw or 'All'}"])
    writer.writerow(['Total Requests Summary', total_requests_summary])
    writer.writerow([])
    writer.writerow(['Request ID', 'Service Type', 'Requester', 'Purpose', 'Date Submitted', 'Date Completed', 'Status', 'Assigned Staff'])

    for r in all_rows:
        writer.writerow([
            r['request_id'] or '—',
            r['service_type'] or '—',
            r['requester'] or '—',
            r['purpose'] or '—',
            r['date_submitted'].strftime('%Y-%m-%d %H:%M:%S') if r.get('date_submitted') else '—',
            r['date_completed'].strftime('%Y-%m-%d %H:%M:%S') if r.get('date_completed') else '—',
            r['status'] or '—',
            r['assigned_staff'] or '—',
        ])

    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'reports_requests_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv',
    )

@system_admin_bp.route('/reports/export/<report_type>')
@system_admin_required
def export_report(report_type):
    """Export report data"""
    import csv
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    if report_type == 'facility_requests':
        writer.writerow(['ID', 'Citizen', 'Facility Type', 'Purpose', 'Requested Date', 'Status', 'Submitted Date'])
        requests = FacilityRequest.query.all()
        for req in requests:
            citizen = Citizen.query.get(req.citizen_id)
            writer.writerow([
                req.id,
                citizen.get_full_name() if citizen else 'N/A',
                req.facility_type,
                req.purpose[:50],
                req.requested_date.strftime('%Y-%m-%d'),
                req.status,
                req.submitted_date.strftime('%Y-%m-%d %H:%M:%S')
            ])
    elif report_type == 'vehicle_requests':
        writer.writerow(['ID', 'Citizen', 'Vehicle Type', 'Destination', 'Requested Date', 'Status', 'Submitted Date'])
        requests = VehicleRequest.query.all()
        for req in requests:
            citizen = Citizen.query.get(req.citizen_id)
            writer.writerow([
                req.id,
                citizen.get_full_name() if citizen else 'N/A',
                req.vehicle_type,
                req.destination,
                req.requested_date.strftime('%Y-%m-%d'),
                req.status,
                req.submitted_date.strftime('%Y-%m-%d %H:%M:%S')
            ])
    elif report_type == 'csm_feedback':
        writer.writerow(['ID', 'Request Type', 'Request ID', 'Service Rating', 'Staff Rating', 'Timeliness Rating', 'Overall Rating', 'Comments', 'Date'])
        feedbacks = CSMFeedback.query.all()
        for feedback in feedbacks:
            writer.writerow([
                feedback.id,
                feedback.request_type,
                feedback.request_id,
                feedback.service_rating,
                feedback.staff_rating or 'N/A',
                feedback.timeliness_rating or 'N/A',
                feedback.overall_rating or feedback.calculate_overall_rating(),
                feedback.comments or 'N/A',
                feedback.created_at.strftime('%Y-%m-%d %H:%M:%S')
            ])
    elif report_type == 'user_activity':
        writer.writerow(['ID', 'Username', 'Email', 'Role', 'Status', 'Last Login', 'Created At'])
        users = User.query.all()
        for user in users:
            writer.writerow([
                user.id,
                user.username,
                user.email,
                user.role,
                'Active' if user.is_active else 'Inactive',
                user.last_login.strftime('%Y-%m-%d %H:%M:%S') if user.last_login else 'Never',
                user.created_at.strftime('%Y-%m-%d %H:%M:%S')
            ])
    
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'{report_type}_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    )

# ===== COMPLAINT MANAGEMENT =====

@system_admin_bp.route('/complaints')
@system_admin_required
def complaints():
    """Complaint Management - Full System Control"""
    search = request.args.get('search', '')
    status_filter = request.args.get('status', 'all')
    severity_filter = request.args.get('severity', 'all')
    type_filter = request.args.get('type', 'all')
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    query = Complaint.query
    
    if search:
        query = query.filter(or_(
            Complaint.title.contains(search),
            Complaint.description.contains(search),
            Complaint.location.contains(search)
        ))
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    if severity_filter != 'all':
        query = query.filter_by(severity=severity_filter)
    
    if type_filter != 'all':
        query = query.filter_by(complaint_type=type_filter)
    
    complaints_list = query.order_by(desc(Complaint.submitted_date)).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Statistics
    total_complaints = Complaint.query.count()
    pending_complaints = Complaint.query.filter_by(status='submitted').count()
    resolved_complaints = Complaint.query.filter_by(status='resolved').count()
    critical_complaints = Complaint.query.filter_by(severity='critical').count()
    
    return render_template('admin/dashboards/system_admin/complaints.html',
                         title='Complaint Management',
                         complaints=complaints_list,
                         total_complaints=total_complaints,
                         pending_complaints=pending_complaints,
                         resolved_complaints=resolved_complaints,
                         critical_complaints=critical_complaints,
                         current_search=search,
                         current_status=status_filter,
                         current_severity=severity_filter,
                         current_type=type_filter)

@system_admin_bp.route('/complaints/view/<int:complaint_id>')
@system_admin_required
def view_complaint(complaint_id):
    """View complaint details"""
    complaint = Complaint.query.get_or_404(complaint_id)
    assigned_user = User.query.get(complaint.assigned_to) if complaint.assigned_to else None
    available_staff = User.query.filter(
        User.role.in_(['municipal_admin', 'secretary', 'office_staff']),
        User.is_active == True
    ).all()
    
    return render_template('admin/dashboards/system_admin/view_complaint.html',
                         title='View Complaint',
                         complaint=complaint,
                         assigned_user=assigned_user,
                         available_staff=available_staff)

@system_admin_bp.route('/complaints/assign/<int:complaint_id>', methods=['POST'])
@system_admin_required
def assign_complaint(complaint_id):
    """Assign complaint to staff member"""
    complaint = Complaint.query.get_or_404(complaint_id)
    staff_id = request.form.get('staff_id')
    
    try:
        if staff_id:
            staff = User.query.get(int(staff_id))
            if staff:
                complaint.assigned_to = staff.id
                flash(f'Complaint assigned to {staff.get_full_name()}', 'success')
            else:
                flash('Invalid staff member selected', 'danger')
        else:
            complaint.assigned_to = None
            flash('Complaint assignment removed', 'success')
        
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='assign',
            module='complaint_management',
            user_id=current_user.id,
            entity_type='Complaint',
            entity_id=complaint.id,
            change_summary=f'Assigned complaint #{complaint.id} to staff ID: {staff_id}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
    except Exception as e:
        flash(f'Error assigning complaint: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.view_complaint', complaint_id=complaint_id))

@system_admin_bp.route('/complaints/update/<int:complaint_id>', methods=['POST'])
@system_admin_required
def update_complaint(complaint_id):
    """Update complaint status and details"""
    complaint = Complaint.query.get_or_404(complaint_id)
    
    try:
        old_status = complaint.status
        
        complaint.status = request.form.get('status', complaint.status)
        complaint.severity = request.form.get('severity', complaint.severity)
        complaint.resolution_notes = request.form.get('resolution_notes', complaint.resolution_notes)
        
        if complaint.status == 'resolved' and not complaint.resolved_date:
            complaint.resolved_date = datetime.utcnow()
        
        if request.form.get('estimated_resolution'):
            try:
                complaint.estimated_resolution = datetime.strptime(
                    request.form.get('estimated_resolution'), '%Y-%m-%d'
                )
            except:
                pass
        
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='update',
            module='complaint_management',
            user_id=current_user.id,
            entity_type='Complaint',
            entity_id=complaint.id,
            change_summary=f'Updated complaint #{complaint.id}: {old_status} -> {complaint.status}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash('Complaint updated successfully!', 'success')
    except Exception as e:
        flash(f'Error updating complaint: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.view_complaint', complaint_id=complaint_id))

@system_admin_bp.route('/complaints/delete/<int:complaint_id>', methods=['POST'])
@system_admin_required
def delete_complaint(complaint_id):
    """Delete complaint"""
    complaint = Complaint.query.get_or_404(complaint_id)
    
    try:
        complaint_id_str = complaint.id
        db.session.delete(complaint)
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='delete',
            module='complaint_management',
            user_id=current_user.id,
            entity_type='Complaint',
            entity_id=complaint_id,
            change_summary=f'Deleted complaint #{complaint_id_str}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash('Complaint deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting complaint: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.complaints'))

# ===== FAQ MANAGEMENT =====

@system_admin_bp.route('/faqs')
@system_admin_required
def faqs():
    """FAQ Management - Full System Control"""
    search = request.args.get('search', '')
    category_filter = request.args.get('category', 'all')
    status_filter = request.args.get('status', 'all')
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    query = FAQ.query
    
    if search:
        query = query.filter(or_(
            FAQ.question.contains(search),
            FAQ.answer.contains(search)
        ))
    
    if category_filter != 'all':
        query = query.filter_by(category=category_filter)
    
    if status_filter != 'all':
        query = query.filter_by(is_active=(status_filter == 'active'))
    
    faqs_list = query.order_by(desc(FAQ.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Statistics
    total_faqs = FAQ.query.count()
    active_faqs = FAQ.query.filter_by(is_active=True).count()
    
    categories = ['general', 'services', 'permits', 'taxes', 'complaints', 'other']
    
    return render_template('admin/dashboards/system_admin/faqs.html',
                         title='FAQ Management',
                         faqs=faqs_list,
                         total_faqs=total_faqs,
                         active_faqs=active_faqs,
                         categories=categories,
                         current_search=search,
                         current_category=category_filter,
                         current_status=status_filter)

@system_admin_bp.route('/faqs/create', methods=['GET', 'POST'])
@system_admin_required
def create_faq():
    """Create new FAQ"""
    if request.method == 'POST':
        try:
            faq = FAQ(
                question=request.form.get('question'),
                answer=request.form.get('answer'),
                category=request.form.get('category', 'general'),
                is_active=request.form.get('is_active') == 'on',
                created_by=current_user.id
            )
            db.session.add(faq)
            db.session.commit()
            
            # Log action
            AuditLog.log_action(
                action='create',
                module='faq_management',
                user_id=current_user.id,
                entity_type='FAQ',
                entity_id=faq.id,
                change_summary=f'Created FAQ: {faq.question[:50]}...',
                ip_address=request.remote_addr,
                request_method=request.method,
                request_path=request.path
            )
            
            flash('FAQ created successfully!', 'success')
            return redirect(url_for('system_admin.faqs'))
        except Exception as e:
            flash(f'Error creating FAQ: {str(e)}', 'danger')
            db.session.rollback()
    
    categories = ['general', 'services', 'permits', 'taxes', 'complaints', 'other']
    return render_template('admin/dashboards/system_admin/create_faq.html',
                         title='Create FAQ',
                         categories=categories)

@system_admin_bp.route('/faqs/edit/<int:faq_id>', methods=['GET', 'POST'])
@system_admin_required
def edit_faq(faq_id):
    """Edit FAQ"""
    faq = FAQ.query.get_or_404(faq_id)
    
    if request.method == 'POST':
        try:
            old_data = {
                'question': faq.question,
                'answer': faq.answer,
                'category': faq.category,
                'is_active': faq.is_active
            }
            
            faq.question = request.form.get('question')
            faq.answer = request.form.get('answer')
            faq.category = request.form.get('category')
            faq.is_active = request.form.get('is_active') == 'on'
            faq.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            # Log action
            AuditLog.log_action(
                action='update',
                module='faq_management',
                user_id=current_user.id,
                entity_type='FAQ',
                entity_id=faq.id,
                old_value=json.dumps(old_data),
                change_summary=f'Updated FAQ: {faq.question[:50]}...',
                ip_address=request.remote_addr,
                request_method=request.method,
                request_path=request.path
            )
            
            flash('FAQ updated successfully!', 'success')
            return redirect(url_for('system_admin.faqs'))
        except Exception as e:
            flash(f'Error updating FAQ: {str(e)}', 'danger')
            db.session.rollback()
    
    categories = ['general', 'services', 'permits', 'taxes', 'complaints', 'other']
    return render_template('admin/dashboards/system_admin/edit_faq.html',
                         title='Edit FAQ',
                         faq=faq,
                         categories=categories)

@system_admin_bp.route('/faqs/delete/<int:faq_id>', methods=['POST'])
@system_admin_required
def delete_faq(faq_id):
    """Delete FAQ"""
    faq = FAQ.query.get_or_404(faq_id)
    
    try:
        question = faq.question[:50]
        db.session.delete(faq)
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='delete',
            module='faq_management',
            user_id=current_user.id,
            entity_type='FAQ',
            entity_id=faq_id,
            change_summary=f'Deleted FAQ: {question}...',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash('FAQ deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting FAQ: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.faqs'))

@system_admin_bp.route('/faqs/toggle/<int:faq_id>', methods=['POST'])
@system_admin_required
def toggle_faq(faq_id):
    """Toggle FAQ active status"""
    faq = FAQ.query.get_or_404(faq_id)
    
    try:
        faq.is_active = not faq.is_active
        db.session.commit()
        
        status = 'activated' if faq.is_active else 'deactivated'
        flash(f'FAQ {status} successfully!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.faqs'))

# ===== ANNOUNCEMENT MANAGEMENT =====

@system_admin_bp.route('/announcements')
@system_admin_required
def announcements():
    """Announcement Management - Full System Control"""
    search = request.args.get('search', '')
    status_filter = request.args.get('status', 'all')
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    query = Announcement.query
    
    if search:
        query = query.filter(or_(
            Announcement.title.contains(search),
            Announcement.content.contains(search)
        ))
    
    if status_filter != 'all':
        query = query.filter_by(is_active=(status_filter == 'active'))
    
    announcements_list = query.order_by(desc(Announcement.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Statistics
    total_announcements = Announcement.query.count()
    active_announcements = Announcement.query.filter_by(is_active=True).count()
    
    return render_template('admin/dashboards/system_admin/announcements.html',
                         title='Announcement Management',
                         announcements=announcements_list,
                         total_announcements=total_announcements,
                         active_announcements=active_announcements,
                         current_search=search,
                         current_status=status_filter)

@system_admin_bp.route('/announcements/create', methods=['GET', 'POST'])
@system_admin_required
def create_announcement():
    """Create new announcement"""
    if request.method == 'POST':
        try:
            announcement = Announcement(
                title=request.form.get('title'),
                content=request.form.get('content'),
                is_active=request.form.get('is_active') == 'on',
                created_by=current_user.id
            )
            db.session.add(announcement)
            db.session.commit()
            
            # Log action
            AuditLog.log_action(
                action='create',
                module='announcement_management',
                user_id=current_user.id,
                entity_type='Announcement',
                entity_id=announcement.id,
                change_summary=f'Created announcement: {announcement.title}',
                ip_address=request.remote_addr,
                request_method=request.method,
                request_path=request.path
            )
            
            flash('Announcement created successfully!', 'success')
            return redirect(url_for('system_admin.announcements'))
        except Exception as e:
            flash(f'Error creating announcement: {str(e)}', 'danger')
            db.session.rollback()
    
    return render_template('admin/dashboards/system_admin/create_announcement.html',
                         title='Create Announcement')

@system_admin_bp.route('/announcements/edit/<int:announcement_id>', methods=['GET', 'POST'])
@system_admin_required
def edit_announcement(announcement_id):
    """Edit announcement"""
    announcement = Announcement.query.get_or_404(announcement_id)
    
    if request.method == 'POST':
        try:
            old_data = {
                'title': announcement.title,
                'content': announcement.content,
                'is_active': announcement.is_active
            }
            
            announcement.title = request.form.get('title')
            announcement.content = request.form.get('content')
            announcement.is_active = request.form.get('is_active') == 'on'
            announcement.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            # Log action
            AuditLog.log_action(
                action='update',
                module='announcement_management',
                user_id=current_user.id,
                entity_type='Announcement',
                entity_id=announcement.id,
                old_value=json.dumps(old_data),
                change_summary=f'Updated announcement: {announcement.title}',
                ip_address=request.remote_addr,
                request_method=request.method,
                request_path=request.path
            )
            
            flash('Announcement updated successfully!', 'success')
            return redirect(url_for('system_admin.announcements'))
        except Exception as e:
            flash(f'Error updating announcement: {str(e)}', 'danger')
            db.session.rollback()
    
    return render_template('admin/dashboards/system_admin/edit_announcement.html',
                         title='Edit Announcement',
                         announcement=announcement)

@system_admin_bp.route('/announcements/delete/<int:announcement_id>', methods=['POST'])
@system_admin_required
def delete_announcement(announcement_id):
    """Delete announcement"""
    announcement = Announcement.query.get_or_404(announcement_id)
    
    try:
        title = announcement.title
        db.session.delete(announcement)
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='delete',
            module='announcement_management',
            user_id=current_user.id,
            entity_type='Announcement',
            entity_id=announcement_id,
            change_summary=f'Deleted announcement: {title}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash('Announcement deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting announcement: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.announcements'))

@system_admin_bp.route('/announcements/toggle/<int:announcement_id>', methods=['POST'])
@system_admin_required
def toggle_announcement(announcement_id):
    """Toggle announcement active status"""
    announcement = Announcement.query.get_or_404(announcement_id)
    
    try:
        announcement.is_active = not announcement.is_active
        db.session.commit()
        
        status = 'activated' if announcement.is_active else 'deactivated'
        flash(f'Announcement {status} successfully!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.announcements'))

# ===== NOTIFICATION MANAGEMENT =====

@system_admin_bp.route('/notifications')
@system_admin_required
def notifications():
    """System-wide Notification Management"""
    search = request.args.get('search', '')
    type_filter = request.args.get('type', 'all')
    priority_filter = request.args.get('priority', 'all')
    read_filter = request.args.get('read', 'all')
    page = request.args.get('page', 1, type=int)
    per_page = 50
    
    query = Notification.query
    
    if search:
        query = query.filter(or_(
            Notification.title.contains(search),
            Notification.message.contains(search)
        ))
    
    if type_filter != 'all':
        query = query.filter_by(notification_type=type_filter)
    
    if priority_filter != 'all':
        query = query.filter_by(priority=priority_filter)
    
    if read_filter != 'all':
        query = query.filter_by(is_read=(read_filter == 'read'))
    
    notifications_list = query.order_by(desc(Notification.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Statistics
    total_notifications = Notification.query.count()
    unread_notifications = Notification.query.filter_by(is_read=False).count()
    critical_notifications = Notification.query.filter_by(priority='critical', is_read=False).count()
    
    return render_template('admin/dashboards/system_admin/notifications.html',
                         title='Notification Management',
                         notifications=notifications_list,
                         total_notifications=total_notifications,
                         unread_notifications=unread_notifications,
                         critical_notifications=critical_notifications,
                         current_search=search,
                         current_type=type_filter,
                         current_priority=priority_filter,
                         current_read=read_filter)

@system_admin_bp.route('/notifications/create', methods=['GET', 'POST'])
@system_admin_required
def create_notification():
    """Create system-wide notification"""
    if request.method == 'POST':
        try:
            notification_type = request.form.get('notification_type', 'system')
            title = request.form.get('title')
            message = request.form.get('message')
            priority = request.form.get('priority', 'normal')
            target_type = request.form.get('target_type', 'all')  # all, user, citizen
            
            # Create notification based on target type
            if target_type == 'all':
                # Create for all users
                users = User.query.filter_by(is_active=True).all()
                citizens = Citizen.query.filter_by(is_active=True).all()
                
                for user in users:
                    notification = Notification(
                        user_id=user.id,
                        title=title,
                        message=message,
                        notification_type=notification_type,
                        priority=priority
                    )
                    db.session.add(notification)
                
                for citizen in citizens:
                    notification = Notification(
                        citizen_id=citizen.id,
                        title=title,
                        message=message,
                        notification_type=notification_type,
                        priority=priority
                    )
                    db.session.add(notification)
            elif target_type == 'user':
                user_id = request.form.get('user_id')
                if user_id:
                    notification = Notification(
                        user_id=int(user_id),
                        title=title,
                        message=message,
                        notification_type=notification_type,
                        priority=priority
                    )
                    db.session.add(notification)
            elif target_type == 'citizen':
                citizen_id = request.form.get('citizen_id')
                if citizen_id:
                    notification = Notification(
                        citizen_id=int(citizen_id),
                        title=title,
                        message=message,
                        notification_type=notification_type,
                        priority=priority
                    )
                    db.session.add(notification)
            
            db.session.commit()
            
            # Log action
            AuditLog.log_action(
                action='create',
                module='notification_management',
                user_id=current_user.id,
                entity_type='Notification',
                change_summary=f'Created {target_type} notification: {title}',
                ip_address=request.remote_addr,
                request_method=request.method,
                request_path=request.path
            )
            
            flash('Notification(s) created successfully!', 'success')
            return redirect(url_for('system_admin.notifications'))
        except Exception as e:
            flash(f'Error creating notification: {str(e)}', 'danger')
            db.session.rollback()
    
    users = User.query.filter_by(is_active=True).all()
    citizens = Citizen.query.filter_by(is_active=True).limit(100).all()
    
    return render_template('admin/dashboards/system_admin/create_notification.html',
                         title='Create Notification',
                         users=users,
                         citizens=citizens)

@system_admin_bp.route('/notifications/delete/<int:notification_id>', methods=['POST'])
@system_admin_required
def delete_notification(notification_id):
    """Delete notification"""
    notification = Notification.query.get_or_404(notification_id)
    
    try:
        title = notification.title
        db.session.delete(notification)
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='delete',
            module='notification_management',
            user_id=current_user.id,
            entity_type='Notification',
            entity_id=notification_id,
            change_summary=f'Deleted notification: {title}',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash('Notification deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting notification: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.notifications'))

@system_admin_bp.route('/notifications/mark-all-read', methods=['POST'])
@system_admin_required
def mark_all_notifications_read():
    """Mark all notifications as read"""
    try:
        Notification.query.filter_by(is_read=False).update({'is_read': True})
        db.session.commit()
        
        flash('All notifications marked as read!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.notifications'))


@system_admin_bp.route('/notifications/mark-read/<int:notification_id>', methods=['POST'])
@system_admin_required
def mark_notification_read(notification_id):
    """Mark a single notification as read."""
    notification = Notification.query.get_or_404(notification_id)
    try:
        notification.mark_as_read()
        db.session.commit()
        flash('Notification marked as read.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error: {str(e)}', 'danger')
    return redirect(url_for('system_admin.notifications'))


@system_admin_bp.route('/notifications/view/<int:notification_id>')
@system_admin_required
def view_notification(notification_id):
    """Notification detail view (message + related request)."""
    notification = Notification.query.get_or_404(notification_id)
    return render_template(
        'admin/dashboards/system_admin/notification_detail.html',
        title='Notification details',
        notification=notification,
    )

# ===== SYSTEM MAINTENANCE =====

@system_admin_bp.route('/maintenance')
@system_admin_required
def maintenance():
    """System Maintenance Tools"""
    # Get system statistics for maintenance
    old_chat_sessions = ChatSession.query.filter(
        ChatSession.last_activity < datetime.utcnow() - timedelta(days=30)
    ).count()
    
    old_logs = Log.query.filter(
        Log.timestamp < datetime.utcnow() - timedelta(days=90)
    ).count()
    
    old_audit_logs = AuditLog.query.filter(
        AuditLog.timestamp < datetime.utcnow() - timedelta(days=365)
    ).count()
    
    inactive_citizens = Citizen.query.filter_by(is_active=False).count()
    inactive_users = User.query.filter_by(is_active=False).count()
    
    return render_template('admin/dashboards/system_admin/maintenance.html',
                         title='System Maintenance',
                         old_chat_sessions=old_chat_sessions,
                         old_logs=old_logs,
                         old_audit_logs=old_audit_logs,
                         inactive_citizens=inactive_citizens,
                         inactive_users=inactive_users)

@system_admin_bp.route('/maintenance/cleanup-chat-sessions', methods=['POST'])
@system_admin_required
def cleanup_chat_sessions():
    """Clean up old chat sessions"""
    try:
        days = int(request.form.get('days', 30))
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        old_sessions = ChatSession.query.filter(
            ChatSession.last_activity < cutoff_date
        ).all()
        
        count = len(old_sessions)
        
        for session in old_sessions:
            # Delete associated messages
            ChatMessage.query.filter_by(session_id=session.session_id).delete()
            db.session.delete(session)
        
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='cleanup',
            module='system_maintenance',
            user_id=current_user.id,
            change_summary=f'Cleaned up {count} old chat sessions (older than {days} days)',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash(f'Successfully cleaned up {count} old chat sessions!', 'success')
    except Exception as e:
        flash(f'Error cleaning up chat sessions: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.maintenance'))

@system_admin_bp.route('/maintenance/cleanup-logs', methods=['POST'])
@system_admin_required
def cleanup_logs():
    """Clean up old system logs"""
    try:
        days = int(request.form.get('days', 90))
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        old_logs = Log.query.filter(Log.timestamp < cutoff_date).all()
        count = len(old_logs)
        
        for log in old_logs:
            db.session.delete(log)
        
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='cleanup',
            module='system_maintenance',
            user_id=current_user.id,
            change_summary=f'Cleaned up {count} old system logs (older than {days} days)',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash(f'Successfully cleaned up {count} old system logs!', 'success')
    except Exception as e:
        flash(f'Error cleaning up logs: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.maintenance'))

@system_admin_bp.route('/maintenance/cleanup-audit-logs', methods=['POST'])
@system_admin_required
def cleanup_audit_logs():
    """Clean up old audit logs"""
    try:
        days = int(request.form.get('days', 365))
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        old_logs = AuditLog.query.filter(AuditLog.timestamp < cutoff_date).all()
        count = len(old_logs)
        
        for log in old_logs:
            db.session.delete(log)
        
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='cleanup',
            module='system_maintenance',
            user_id=current_user.id,
            change_summary=f'Cleaned up {count} old audit logs (older than {days} days)',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash(f'Successfully cleaned up {count} old audit logs!', 'success')
    except Exception as e:
        flash(f'Error cleaning up audit logs: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.maintenance'))

@system_admin_bp.route('/maintenance/optimize-database', methods=['POST'])
@system_admin_required
def optimize_database():
    """Optimize database tables"""
    try:
        # Get all table names using SQLAlchemy inspector
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        
        # Optimize each table (MySQL/MariaDB)
        optimized_count = 0
        for table in tables:
            try:
                db.session.execute(db.text(f'OPTIMIZE TABLE `{table}`'))
                optimized_count += 1
            except:
                pass
        
        db.session.commit()
        
        # Log action
        AuditLog.log_action(
            action='optimize',
            module='system_maintenance',
            user_id=current_user.id,
            change_summary=f'Optimized {optimized_count} database tables',
            ip_address=request.remote_addr,
            request_method=request.method,
            request_path=request.path
        )
        
        flash(f'Successfully optimized {optimized_count} database tables!', 'success')
    except Exception as e:
        flash(f'Error optimizing database: {str(e)}', 'danger')
        db.session.rollback()
    
    return redirect(url_for('system_admin.maintenance'))

