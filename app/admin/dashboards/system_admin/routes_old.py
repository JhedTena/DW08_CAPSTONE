"""
System Administrator Dashboard Routes
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from flask import render_template, request, flash, redirect, url_for
from flask_login import login_required, current_user
from app.admin.dashboards.system_admin import system_admin_bp
from app.models import User, Citizen, VehicleRequest, db
from app.utils.decorators import admin_required
from datetime import datetime

@system_admin_bp.route('/system-admin-dashboard')
@admin_required
def dashboard():
    """System Administrator Dashboard"""
    
    # Get system statistics
    total_users = User.query.count()
    active_citizens = Citizen.query.filter_by(is_active=True).count()
    total_vehicle_requests = VehicleRequest.query.count()
    
    # Get user role statistics
    admin_count = User.query.filter_by(role='admin').count()
    sub_admin_count = User.query.filter_by(role='sub_admin').count()
    
    # Get recent activity
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()
    recent_citizens = Citizen.query.order_by(Citizen.created_at.desc()).limit(5).all()
    
    # System health data (mock data for now)
    system_data = {
        'total_users': total_users,
        'active_citizens': active_citizens,
        'system_uptime': 99.5,
        'db_size': 125.6,
        'admin_count': admin_count,
        'sub_admin_count': sub_admin_count,
        'server_status': "Online",
        'db_status': "Connected",
        'memory_usage': 65,
        'cpu_usage': 45,
        'recent_users': recent_users,
        'recent_citizens': recent_citizens,
        'recent_activities': [
            {'timestamp': datetime.now(), 'user': 'system_admin', 'action': 'System check', 'status': 'success'},
            {'timestamp': datetime.now(), 'user': 'municipal_admin', 'action': 'Approved request', 'status': 'success'},
            {'timestamp': datetime.now(), 'user': 'secretary', 'action': 'Processed request', 'status': 'success'}
        ]
    }
    
    return render_template('admin/dashboards/system_admin/dashboard.html', **system_data)

@system_admin_bp.route('/users')
@admin_required
def users():
    """User Management Interface"""
    # Get user statistics
    total_users = User.query.count()
    active_users = User.query.filter_by(is_active=True).count()
    system_admins = User.query.filter_by(role='system_admin').count()
    municipal_admins = User.query.filter_by(role='municipal_admin').count()
    total_secretaries = User.query.filter_by(role='secretary').count()
    total_mho_staff = User.query.filter_by(role='mho_staff').count()
    
    users = User.query.all()
    return render_template('admin/dashboards/system_admin/users.html', 
                         title='User Management',
                         total_users=total_users,
                         active_users=active_users,
                         system_admins=system_admins,
                         municipal_admins=municipal_admins,
                         total_secretaries=total_secretaries,
                         total_mho_staff=total_mho_staff,
                         users=users)

@system_admin_bp.route('/users/create', methods=['GET', 'POST'])
@admin_required
def create_user():
    """Create new user"""
    if request.method == 'POST':
        # Handle user creation logic here
        flash('User created successfully!', 'success')
        return redirect(url_for('system_admin.users'))
    
    return render_template('admin/dashboards/system_admin/create_user.html', 
                         title='Create User')

@system_admin_bp.route('/users/edit/<int:user_id>', methods=['GET', 'POST'])
@admin_required
def edit_user(user_id):
    """Edit user"""
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        # Handle user update logic here
        flash('User updated successfully!', 'success')
        return redirect(url_for('system_admin.users'))
    
    return render_template('admin/dashboards/system_admin/edit_user.html', 
                         title='Edit User', 
                         user=user)

@system_admin_bp.route('/settings')
@admin_required
def settings():
    """System Settings and Health Monitoring"""
    # Get system health data
    import psutil
    import platform
    from datetime import datetime
    
    # System information
    system_info = {
        'platform': platform.system(),
        'platform_version': platform.version(),
        'architecture': platform.architecture()[0],
        'processor': platform.processor(),
        'hostname': platform.node()
    }
    
    # System resources
    cpu_percent = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    
    system_health = {
        'cpu_usage': cpu_percent,
        'memory_total': memory.total,
        'memory_used': memory.used,
        'memory_percent': memory.percent,
        'disk_total': disk.total,
        'disk_used': disk.used,
        'disk_percent': (disk.used / disk.total) * 100,
        'boot_time': datetime.fromtimestamp(psutil.boot_time()).strftime('%Y-%m-%d %H:%M:%S')
    }
    
    # Database health
    try:
        from app.models import db
        from sqlalchemy import text
        db.session.execute(text('SELECT 1'))
        db_status = 'Connected'
        db_error = None
    except Exception as e:
        db_status = 'Error'
        db_error = str(e)
    
    return render_template('admin/dashboards/system_admin/settings.html', 
                         title='System Settings',
                         system_info=system_info,
                         system_health=system_health,
                         db_status=db_status,
                         db_error=db_error)

@system_admin_bp.route('/database')
@admin_required
def database():
    """Database Administration"""
    from app.models import db, User, Citizen, VehicleRequest, Complaint, FacilityRequest
    
    # Get database statistics
    db_stats = {
        'total_users': User.query.count(),
        'total_citizens': Citizen.query.count(),
        'total_vehicle_requests': VehicleRequest.query.count(),
        'total_complaints': Complaint.query.count(),
        'total_facility_requests': FacilityRequest.query.count()
    }
    
    # Get recent activity
    recent_vehicle_requests = VehicleRequest.query.order_by(VehicleRequest.submitted_date.desc()).limit(10).all()
    recent_citizens = Citizen.query.order_by(Citizen.created_at.desc()).limit(10).all()
    
    return render_template('admin/dashboards/system_admin/database.html', 
                         title='Database Administration',
                         db_stats=db_stats,
                         recent_vehicle_requests=recent_vehicle_requests,
                         recent_citizens=recent_citizens)

@system_admin_bp.route('/reports')
@admin_required
def reports():
    """Performance Reports and Analytics"""
    from app.models import Complaint, FacilityRequest, VehicleRequest, User, Citizen
    from datetime import datetime, timedelta
    import psutil
    
    # Get date ranges for analytics
    now = datetime.now()
    last_week = now - timedelta(days=7)
    last_month = now - timedelta(days=30)
    
    # System Performance Metrics
    cpu_usage = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    
    # Database Performance
    total_users = User.query.count()
    total_citizens = Citizen.query.count()
    total_complaints = Complaint.query.count()
    total_facility_requests = FacilityRequest.query.count()
    total_vehicle_requests = VehicleRequest.query.count()
    
    # Recent Activity (last 7 days)
    recent_complaints = Complaint.query.filter(Complaint.submitted_date >= last_week).count()
    recent_facility_requests = FacilityRequest.query.filter(FacilityRequest.submitted_date >= last_week).count()
    recent_vehicle_requests = VehicleRequest.query.filter(VehicleRequest.submitted_date >= last_week).count()
    recent_citizens = Citizen.query.filter(Citizen.created_at >= last_week).count()
    
    # Monthly Activity (last 30 days)
    monthly_complaints = Complaint.query.filter(Complaint.submitted_date >= last_month).count()
    monthly_facility_requests = FacilityRequest.query.filter(FacilityRequest.submitted_date >= last_month).count()
    monthly_vehicle_requests = VehicleRequest.query.filter(VehicleRequest.submitted_date >= last_month).count()
    monthly_citizens = Citizen.query.filter(Citizen.created_at >= last_month).count()
    
    # Service Performance Metrics
    complaints_by_status = db.session.query(
        Complaint.status, 
        db.func.count(Complaint.id)
    ).group_by(Complaint.status).all()
    
    # Response Time Analysis (mock data for now)
    avg_response_times = {
        'complaints': 2.5,  # hours
        'facility_requests': 1.8,
        'vehicle_requests': 1.2
    }
    
    # System Health Score
    health_score = 100 - (cpu_usage * 0.3 + memory.percent * 0.3 + (disk.used / disk.total * 100) * 0.4)
    health_score = max(0, min(100, health_score))
    
    # Performance Trends (mock data for demonstration)
    performance_trends = {
        'cpu_trend': [45, 48, 42, 50, 47, 45, 43],
        'memory_trend': [65, 68, 62, 70, 67, 65, 63],
        'response_time_trend': [2.1, 2.3, 1.9, 2.5, 2.2, 2.0, 1.8]
    }
    
    # User Activity Patterns
    user_activity = {
        'peak_hours': [9, 10, 11, 14, 15, 16],  # Peak usage hours
        'daily_logins': 45,  # Average daily logins
        'active_sessions': 12  # Current active sessions
    }
    
    performance_data = {
        'system_health': {
            'cpu_usage': cpu_usage,
            'memory_usage': memory.percent,
            'disk_usage': (disk.used / disk.total) * 100,
            'health_score': round(health_score, 1)
        },
        'database_stats': {
            'total_users': total_users,
            'total_citizens': total_citizens,
            'total_complaints': total_complaints,
            'total_facility_requests': total_facility_requests,
            'total_vehicle_requests': total_vehicle_requests
        },
        'recent_activity': {
            'complaints': recent_complaints,
            'facility_requests': recent_facility_requests,
            'vehicle_requests': recent_vehicle_requests,
            'new_citizens': recent_citizens
        },
        'monthly_activity': {
            'complaints': monthly_complaints,
            'facility_requests': monthly_facility_requests,
            'vehicle_requests': monthly_vehicle_requests,
            'new_citizens': monthly_citizens
        },
        'service_metrics': {
            'complaints_by_status': dict(complaints_by_status),
            'avg_response_times': avg_response_times,
            'performance_trends': performance_trends
        },
        'user_activity': user_activity
    }
    
    return render_template('admin/dashboards/system_admin/reports.html', 
                         title='Performance Reports',
                         performance_data=performance_data)

@system_admin_bp.route('/security')
@admin_required
def security():
    """Security Management"""
    return render_template('admin/dashboards/system_admin/security.html', 
                         title='Security Management')

@system_admin_bp.route('/backup')
@admin_required
def backup():
    """Backup Management"""
    return render_template('admin/dashboards/system_admin/backup.html', 
                         title='Backup Management')

@system_admin_bp.route('/alerts')
@admin_required
def alerts():
    """System Alerts within System Admin Dashboard"""
    from app.models import Notification, Log, User
    
    # Get alert statistics
    total_alerts = Notification.query.count()
    unread_alerts = Notification.query.filter_by(is_read=False).count()
    critical_alerts = Notification.query.filter_by(priority='critical').count()
    warning_alerts = Notification.query.filter_by(priority='warning').count()
    
    # Get recent alerts
    recent_alerts = Notification.query.order_by(Notification.created_at.desc()).limit(10).all()
    
    # Get system logs
    error_logs = Log.query.filter_by(level='ERROR').order_by(Log.timestamp.desc()).limit(5).all()
    warning_logs = Log.query.filter_by(level='WARNING').order_by(Log.timestamp.desc()).limit(5).all()
    
    # Get security events
    security_events = Log.query.filter(Log.message.contains('security')).order_by(Log.timestamp.desc()).limit(5).all()
    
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

@system_admin_bp.route('/citizens')
@admin_required
def citizens():
    """Citizen Management within System Admin Dashboard"""
    from app.models import Citizen, Complaint, FacilityRequest, VehicleRequest
    
    # Get citizen statistics
    total_citizens = Citizen.query.count()
    active_citizens = Citizen.query.filter_by(is_active=True).count()
    pending_citizens = Citizen.query.filter_by(is_active=False).count()
    
    # Get service statistics
    total_complaints = Complaint.query.count()
    total_facility_requests = FacilityRequest.query.count()
    total_vehicle_requests = VehicleRequest.query.count()
    
    # Get recent citizens
    recent_citizens = Citizen.query.order_by(Citizen.created_at.desc()).limit(10).all()
    
    # Get pending citizens for verification
    pending_verification = Citizen.query.filter_by(is_active=False).order_by(Citizen.created_at.desc()).limit(5).all()
    
    return render_template('admin/dashboards/system_admin/citizens.html', 
                         title='Citizen Management',
                         total_citizens=total_citizens,
                         active_citizens=active_citizens,
                         pending_citizens=pending_citizens,
                         total_complaints=total_complaints,
                         total_facility_requests=total_facility_requests,
                         total_vehicle_requests=total_vehicle_requests,
                         recent_citizens=recent_citizens,
                         pending_verification=pending_verification)