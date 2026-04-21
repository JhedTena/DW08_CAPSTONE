from flask import render_template, redirect, url_for, flash, request, current_app, jsonify
from flask_login import login_required, current_user, login_user, logout_user
from werkzeug.urls import url_parse
from app.admin import bp
from app.models import User, Citizen, FAQ, Announcement, db, MunicipalService, Complaint, FacilityRequest, VehicleRequest
from app.forms import LoginForm, ForgotPasswordForm, ResetPasswordForm, FAQForm
from app.utils.email import send_citizen_verification_email, send_password_reset_email
from app.utils.decorators import admin_required
from datetime import datetime, timedelta
from app.utils.notifications import NotificationManager
import psutil
import time
import os

@bp.route('/login', methods=['GET', 'POST'])
def login():
    """Redirect to main login; admin staff use the same login as everyone else."""
    next_url = request.args.get('next') or url_for('admin.dashboard')
    return redirect(url_for('auth.login', next=next_url))

@bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('auth.login'))

@bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for('admin.dashboard'))
    
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.is_active:
            token = user.generate_reset_token()
            db.session.commit()
            
            try:
                send_password_reset_email(user.email, token, 'admin')
                flash('Password reset instructions have been sent to your email.', 'info')
            except Exception as e:
                flash('Error sending email. Please try again later.', 'danger')
                current_app.logger.error(f'Email error: {e}')
            
            return redirect(url_for('auth.login'))
        else:
            # Don't reveal if email exists or not for security
            flash('If an account with that email exists, password reset instructions have been sent.', 'info')
            return redirect(url_for('auth.login'))
    
    return render_template('admin/forgot_password.html', title='Forgot Password', form=form)

@bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for('admin.dashboard'))
    
    user = User.query.filter_by(reset_token=token).first()
    if not user or not user.is_reset_token_valid():
        flash('Invalid or expired reset token. Please request a new password reset.', 'danger')
        return redirect(url_for('admin.forgot_password'))
    
    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        user.clear_reset_token()
        db.session.commit()
        flash('Your password has been reset successfully. You can now log in.', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('admin/reset_password.html', title='Reset Password', form=form, token=token)

@bp.route('/dashboard')
@admin_required
def dashboard():
    """Route to appropriate dashboard based on user role and username"""
    
    # Check if current_user is a Citizen (should not happen with @admin_required)
    if current_user.__class__.__name__ == 'Citizen':
        flash('Access denied. Citizens cannot access admin dashboard.', 'danger')
        return redirect(url_for('citizen.dashboard'))
    
    # Get dashboard data based on user role
    username = current_user.username
    
    # Route to specific dashboard based on user role
    user_role = current_user.role
    
    if user_role == 'system_admin':
        return redirect(url_for('system_admin.dashboard'))
    elif user_role == 'municipal_admin':
        return redirect(url_for('municipal_admin.dashboard'))
    elif user_role == 'secretary':
        return redirect(url_for('secretary.dashboard'))
    elif user_role == 'mho_staff':
        return redirect(url_for('mho_staff.dashboard'))
    elif user_role == 'office_staff':
        return redirect(url_for('office_staff.dashboard'))
    else:
        # Default dashboard for other users
        total_citizens = Citizen.query.count()
        total_users = User.query.count()
        total_vehicle_requests = VehicleRequest.query.count()
        
        dashboard_data = {
            'total_citizens': total_citizens,
            'total_users': total_users,
            'total_vehicle_requests': total_vehicle_requests,
            'pending_vehicle_requests': VehicleRequest.query.filter_by(status='pending').count()
        }
        return render_template('admin/dashboard.html', **dashboard_data)

@bp.route('/admin-dashboard')
@admin_required
def admin_dashboard():
    """Admin-only dashboard with full system statistics"""
    # Get counts for admin dashboard
    total_citizens = Citizen.query.count()
    pending_citizens = Citizen.query.filter_by(is_verified=False).count()
    total_users = User.query.count()
    admin_users = User.query.filter_by(role='admin').count()
    sub_admin_users = User.query.filter_by(role='sub_admin').count()
    
    # Get citizen services statistics
    total_complaints = Complaint.query.count()
    
    return render_template('admin/admin_dashboard.html', title='Admin Dashboard',
                         total_citizens=total_citizens,
                         pending_citizens=pending_citizens,
                         total_users=total_users,
                         admin_users=admin_users,
                         sub_admin_users=sub_admin_users,
                         total_complaints=total_complaints)

# User management routes are now handled in user_management.py

# Citizen management routes are now handled in sub_admin.py

# Citizen management routes are now handled in sub_admin.py

@bp.route('/faqs')
@admin_required
def faqs():
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # Get search and filter parameters
    search = request.args.get('search', '', type=str)
    category = request.args.get('category', '', type=str)
    status = request.args.get('status', '', type=str)
    
    # Build query
    query = FAQ.query
    
    if search:
        query = query.filter(
            db.or_(
                FAQ.question.contains(search),
                FAQ.answer.contains(search)
            )
        )
    
    if category:
        query = query.filter(FAQ.category == category)
    
    if status:
        if status == 'active':
            query = query.filter(FAQ.is_active == True)
        elif status == 'inactive':
            query = query.filter(FAQ.is_active == False)
    
    # Paginate results
    faqs = query.order_by(FAQ.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Get category choices for filter
    categories = [
        ('general', 'General'),
        ('services', 'Municipal Services'),
        ('permits', 'Permits & Licenses'),
        ('taxes', 'Taxes & Fees'),
        ('complaints', 'Complaints & Concerns'),
        ('other', 'Other')
    ]
    
    return render_template('admin/faqs.html', 
                         title='FAQ Management', 
                         faqs=faqs,
                         categories=categories,
                         current_search=search,
                         current_category=category,
                         current_status=status)

@bp.route('/faqs/add', methods=['GET', 'POST'])
@admin_required
def add_faq():
    form = FAQForm()
    if form.validate_on_submit():
        faq = FAQ(
            question=form.question.data,
            answer=form.answer.data,
            category=form.category.data,
            created_by=current_user.id
        )
        db.session.add(faq)
        db.session.commit()
        flash('FAQ has been created successfully!', 'success')
        return redirect(url_for('admin.faqs'))
    
    return render_template('admin/add_faq.html', title='Add FAQ', form=form)

@bp.route('/faqs/edit/<int:id>', methods=['GET', 'POST'])
@admin_required
def edit_faq(id):
    faq = FAQ.query.get_or_404(id)
    form = FAQForm(obj=faq)
    
    if form.validate_on_submit():
        faq.question = form.question.data
        faq.answer = form.answer.data
        faq.category = form.category.data
        faq.updated_at = datetime.utcnow()
        db.session.commit()
        flash('FAQ has been updated successfully!', 'success')
        return redirect(url_for('admin.faqs'))
    
    return render_template('admin/edit_faq.html', title='Edit FAQ', form=form, faq=faq)

@bp.route('/faqs/delete/<int:id>', methods=['POST'])
@admin_required
def delete_faq(id):
    faq = FAQ.query.get_or_404(id)
    db.session.delete(faq)
    db.session.commit()
    flash('FAQ has been deleted successfully!', 'success')
    return redirect(url_for('admin.faqs'))

@bp.route('/faqs/toggle/<int:id>', methods=['POST'])
@admin_required
def toggle_faq_status(id):
    faq = FAQ.query.get_or_404(id)
    faq.is_active = not faq.is_active
    db.session.commit()
    
    status = 'activated' if faq.is_active else 'deactivated'
    flash(f'FAQ has been {status} successfully!', 'success')
    return redirect(url_for('admin.faqs'))

@bp.route('/faqs/view/<int:id>')
@admin_required
def view_faq(id):
    faq = FAQ.query.get_or_404(id)
    return render_template('admin/view_faq.html', title='View FAQ', faq=faq)

@bp.route('/announcements')
@admin_required
def announcements():
    """View all announcements - accessible by both admin and sub-admin"""
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # Get search and filter parameters
    search = request.args.get('search', '', type=str)
    status = request.args.get('status', '', type=str)
    
    # Build query
    query = Announcement.query
    
    if search:
        query = query.filter(
            db.or_(
                Announcement.title.contains(search),
                Announcement.content.contains(search)
            )
        )
    
    if status:
        if status == 'active':
            query = query.filter(Announcement.is_active == True)
        elif status == 'inactive':
            query = query.filter(Announcement.is_active == False)
    
    # Paginate results
    announcements = query.order_by(Announcement.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('admin/announcements.html', 
                         title='Announcement Management', 
                         announcements=announcements,
                         current_search=search,
                         current_status=status)

@bp.route('/announcements/add', methods=['GET', 'POST'])
@admin_required
def add_announcement():
    """Create a new announcement - accessible by both admin and sub-admin"""
    from app.forms import AnnouncementForm
    
    form = AnnouncementForm()
    if form.validate_on_submit():
        announcement = Announcement(
            title=form.title.data,
            content=form.content.data,
            created_by=current_user.id
        )
        db.session.add(announcement)
        db.session.commit()
        flash('Announcement has been created successfully!', 'success')
        return redirect(url_for('admin.announcements'))
    
    return render_template('admin/add_announcement.html', title='Add Announcement', form=form)

@bp.route('/announcements/edit/<int:id>', methods=['GET', 'POST'])
@admin_required
def edit_announcement(id):
    """Edit an announcement - accessible by both admin and sub-admin"""
    from app.forms import AnnouncementForm
    
    announcement = Announcement.query.get_or_404(id)
    form = AnnouncementForm(obj=announcement)
    
    if form.validate_on_submit():
        announcement.title = form.title.data
        announcement.content = form.content.data
        announcement.updated_at = datetime.utcnow()
        db.session.commit()
        flash('Announcement has been updated successfully!', 'success')
        return redirect(url_for('admin.announcements'))
    
    return render_template('admin/edit_announcement.html', title='Edit Announcement', form=form, announcement=announcement)

@bp.route('/announcements/delete/<int:id>', methods=['POST'])
@admin_required
def delete_announcement(id):
    """Delete an announcement - accessible by both admin and sub-admin"""
    announcement = Announcement.query.get_or_404(id)
    db.session.delete(announcement)
    db.session.commit()
    flash('Announcement has been deleted successfully!', 'success')
    return redirect(url_for('admin.announcements'))

@bp.route('/announcements/toggle/<int:id>', methods=['POST'])
@admin_required
def toggle_announcement_status(id):
    """Toggle announcement active status - accessible by both admin and sub-admin"""
    announcement = Announcement.query.get_or_404(id)
    announcement.is_active = not announcement.is_active
    db.session.commit()
    
    status = 'activated' if announcement.is_active else 'deactivated'
    flash(f'Announcement has been {status} successfully!', 'success')
    return redirect(url_for('admin.announcements'))

@bp.route('/announcements/view/<int:id>')
@admin_required
def view_announcement(id):
    """View announcement details - accessible by both admin and sub-admin"""
    announcement = Announcement.query.get_or_404(id)
    return render_template('admin/view_announcement.html', title='View Announcement', announcement=announcement)

@bp.route('/reports')
@admin_required
def reports():
    # Get statistics for reports
    total_citizens = Citizen.query.count()
    verified_citizens = Citizen.query.filter_by(is_verified=True).count()
    pending_citizens = Citizen.query.filter_by(is_verified=False).count()
    active_citizens = Citizen.query.filter_by(is_active=True).count()
    
    return render_template('admin/reports.html', title='Reports',
                         total_citizens=total_citizens,
                         verified_citizens=verified_citizens,
                         pending_citizens=pending_citizens,
                         active_citizens=active_citizens)

# Citizen Services Management Routes

def _emayor_service_groups_with_urls():
    """Attach resolved portal URLs for each E-Mayor catalog item (matches citizen_services.html)."""
    from app.utils.emayor_services import EMAYOR_SERVICE_GROUPS

    groups = []
    for g in EMAYOR_SERVICE_GROUPS:
        items = []
        for it in g['items']:
            items.append({**it, 'portal_url': url_for(it['portal_endpoint'])})
        groups.append({**g, 'items': items})
    return groups


@bp.route('/municipal-services')
@admin_required
def municipal_services():
    services = MunicipalService.query.order_by(MunicipalService.category, MunicipalService.service_name).all()
    emayor_service_groups = _emayor_service_groups_with_urls()
    citizen_services_url = url_for('public.citizen_services')
    return render_template(
        'admin/municipal_services.html',
        title='Municipal Services Management',
        services=services,
        emayor_service_groups=emayor_service_groups,
        citizen_services_url=citizen_services_url,
    )

@bp.route('/municipal-services/add', methods=['GET', 'POST'])
@admin_required
def add_municipal_service():
    if request.method == 'POST':
        service = MunicipalService(
            service_name=request.form['service_name'],
            category=request.form['category'],
            description=request.form['description'],
            office_responsible=request.form['office_responsible'],
            contact_number=request.form['contact_number'],
            email=request.form['email'],
            office_hours=request.form['office_hours'],
            requirements=request.form['requirements'],
            fees=request.form['fees'],
            processing_time=request.form['processing_time']
        )
        db.session.add(service)
        db.session.commit()
        flash('Municipal service added successfully!', 'success')
        return redirect(url_for('admin.municipal_services'))
    
    return render_template('admin/add_municipal_service.html', title='Add Municipal Service')

@bp.route('/municipal-services/edit/<int:service_id>', methods=['GET', 'POST'])
@admin_required
def edit_municipal_service(service_id):
    service = MunicipalService.query.get_or_404(service_id)
    
    if request.method == 'POST':
        service.service_name = request.form['service_name']
        service.category = request.form['category']
        service.description = request.form['description']
        service.office_responsible = request.form['office_responsible']
        service.contact_number = request.form['contact_number']
        service.email = request.form['email']
        service.office_hours = request.form['office_hours']
        service.requirements = request.form['requirements']
        service.fees = request.form['fees']
        service.processing_time = request.form['processing_time']
        service.is_active = 'is_active' in request.form
        
        db.session.commit()
        flash('Municipal service updated successfully!', 'success')
        return redirect(url_for('admin.municipal_services'))
    
    return render_template('admin/edit_municipal_service.html', title='Edit Municipal Service', service=service)

@bp.route('/municipal-services/delete/<int:service_id>')
@admin_required
def delete_municipal_service(service_id):
    service = MunicipalService.query.get_or_404(service_id)
    db.session.delete(service)
    db.session.commit()
    flash('Municipal service deleted successfully!', 'success')
    return redirect(url_for('admin.municipal_services'))

# Service management routes are now handled in sub_admin.py

# Complaint management routes are now handled in sub_admin.py

# Permit management routes are now handled in sub_admin.py

# Other service management routes are now handled in sub_admin.py

# Citizen Services Routes - Added for dashboard access

@bp.route('/complaints')
@admin_required
def complaints():
    """View all complaints - accessible by both admin and sub-admin"""
    complaints = Complaint.query.order_by(Complaint.submitted_date.desc()).all()
    return render_template('admin/complaints.html', title='Complaint Management', complaints=complaints)


# View routes for individual citizen services

@bp.route('/complaints/view/<int:complaint_id>')
@admin_required
def view_complaint(complaint_id):
    """View complaint details - accessible by both admin and sub-admin"""
    complaint = Complaint.query.get_or_404(complaint_id)
    return render_template('admin/view_complaint.html', title='Complaint Details', complaint=complaint)


@bp.route('/notifications')
@login_required
@admin_required
def notifications():
    """Admin notifications page"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    # Get notifications for the current admin user
    notifications = NotificationManager.get_user_notifications(
        user_id=current_user.id, 
        limit=per_page, 
        unread_only=False
    )
    
    # Get unread count
    unread_count = NotificationManager.get_unread_count(user_id=current_user.id)
    
    return render_template('admin/notifications.html', 
                         notifications=notifications,
                         unread_count=unread_count)

@bp.route('/notifications/mark-read/<int:notification_id>', methods=['POST'])
@login_required
@admin_required
def mark_notification_read(notification_id):
    """Mark a notification as read"""
    try:
        success = NotificationManager.mark_notification_read(notification_id)
        if success:
            flash('Notification marked as read', 'success')
        else:
            flash('Notification not found', 'error')
    except Exception as e:
        current_app.logger.error(f"Error marking notification as read: {e}")
        flash('An error occurred while marking notification as read', 'error')
    
    return redirect(url_for('admin.notifications'))

@bp.route('/notifications/mark-all-read', methods=['POST'])
@login_required
@admin_required
def mark_all_notifications_read():
    """Mark all notifications as read"""
    count = NotificationManager.mark_all_read(user_id=current_user.id)
    flash(f'{count} notifications marked as read', 'success')
    return redirect(url_for('admin.notifications'))

@bp.route('/notifications/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_notification():
    """Create a new notification"""
    if request.method == 'POST':
        title = request.form.get('title')
        message = request.form.get('message')
        notification_type = request.form.get('notification_type')
        priority = request.form.get('priority')
        target_type = request.form.get('target_type')  # all, admin, citizen, specific
        
        if not all([title, message, notification_type, priority, target_type]):
            flash('All fields are required', 'error')
            return redirect(url_for('admin.create_notification'))
        
        try:
            if target_type == 'all':
                # Create system-wide notification
                notifications = NotificationManager.create_system_notification(
                    title=title,
                    message=message,
                    priority=priority
                )
                flash(f'System notification created for {len(notifications)} users', 'success')
            elif target_type == 'admin':
                # Create notification for all admin users
                from app.models import User
                admin_users = User.query.filter_by(is_active=True).all()
                for user in admin_users:
                    NotificationManager.create_admin_notification(
                        user_id=user.id,
                        title=title,
                        message=message,
                        notification_type=notification_type,
                        priority=priority
                    )
                flash(f'Notification created for {len(admin_users)} admin users', 'success')
            elif target_type == 'citizen':
                # Create notification for all verified citizens
                from app.models import Citizen
                citizens = Citizen.query.filter_by(is_active=True, is_verified=True).all()
                for citizen in citizens:
                    NotificationManager.create_notification(
                        citizen_id=citizen.id,
                        title=title,
                        message=message,
                        notification_type=notification_type,
                        priority=priority
                    )
                flash(f'Notification created for {len(citizens)} citizens', 'success')
            elif target_type == 'specific':
                # Create notification for specific user/citizen
                user_id = request.form.get('user_id')
                citizen_id = request.form.get('citizen_id')
                
                if user_id:
                    NotificationManager.create_admin_notification(
                        user_id=int(user_id),
                        title=title,
                        message=message,
                        notification_type=notification_type,
                        priority=priority
                    )
                    flash('Notification created for specific admin user', 'success')
                elif citizen_id:
                    NotificationManager.create_notification(
                        citizen_id=int(citizen_id),
                        title=title,
                        message=message,
                        notification_type=notification_type,
                        priority=priority
                    )
                    flash('Notification created for specific citizen', 'success')
                else:
                    flash('Please specify a user or citizen ID', 'error')
                    return redirect(url_for('admin.create_notification'))
            
            return redirect(url_for('admin.notifications'))
            
        except Exception as e:
            flash(f'Error creating notification: {str(e)}', 'error')
            return redirect(url_for('admin.create_notification'))
    
    # Get users and citizens for specific targeting
    from app.models import User, Citizen
    users = User.query.filter_by(is_active=True).all()
    citizens = Citizen.query.filter_by(is_active=True, is_verified=True).all()
    
    return render_template('admin/create_notification.html', 
                         users=users, 
                         citizens=citizens)

# Update routes for citizen services

@bp.route('/complaints/update/<int:complaint_id>', methods=['POST'])
@admin_required
def update_complaint_status(complaint_id):
    """Update complaint status - accessible by both admin and sub-admin"""
    complaint = Complaint.query.get_or_404(complaint_id)
    
    if request.method == 'POST':
        status = request.form.get('status')
        resolution_notes = request.form.get('resolution_notes')
        
        if status:
            complaint.status = status
            if status == 'resolved':
                complaint.resolved_date = datetime.utcnow()
            complaint.resolution_notes = resolution_notes
            db.session.commit()
            
            # Notify the affected citizen about the status change
            try:
                NotificationManager.create_complaint_notification(
                    citizen_id=complaint.citizen_id,
                    complaint_type=complaint.complaint_type,
                    status=status
                )
            except Exception:
                pass
            flash('Complaint status updated successfully.', 'success')
        else:
            flash('Status is required.', 'error')
    
    return redirect(url_for('admin.view_complaint', complaint_id=complaint_id))

# Vehicle Request Management Routes
@bp.route('/vehicle-requests')
@admin_required
def vehicle_requests():
    """View all vehicle requests - accessible by both admin and sub-admin"""
    # System admins should not access vehicle requests
    if current_user.role == 'system_admin':
        flash('Access denied. System administrators do not have access to vehicle requests.', 'warning')
        return redirect(url_for('system_admin.dashboard'))
    
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    # Get filter parameters
    status_filter = request.args.get('status', '', type=str)
    vehicle_type_filter = request.args.get('vehicle_type', '', type=str)
    search = request.args.get('search', '', type=str)
    
    # Build query
    query = VehicleRequest.query
    
    if status_filter:
        query = query.filter(VehicleRequest.status == status_filter)
    
    if vehicle_type_filter:
        query = query.filter(VehicleRequest.vehicle_type == vehicle_type_filter)
    
    if search:
        query = query.join(Citizen).filter(
            db.or_(
                Citizen.first_name.contains(search),
                Citizen.last_name.contains(search),
                VehicleRequest.requester_name.contains(search),
                VehicleRequest.destination.contains(search)
            )
        )
    
    # Paginate results
    requests = query.order_by(VehicleRequest.submitted_date.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Use different templates based on user role
    if current_user.role == 'municipal_admin':
        return render_template('admin/dashboards/municipal_admin/vehicle_requests.html', 
                             title='Vehicle Requests Management', 
                             requests=requests.items,
                             pagination=requests,
                             current_status=status_filter,
                             current_vehicle_type=vehicle_type_filter,
                             current_search=search)
    else:
        return render_template('admin/vehicle_requests.html', 
                             title='Vehicle Requests Management', 
                             requests=requests.items,
                             pagination=requests,
                             current_status=status_filter,
                             current_vehicle_type=vehicle_type_filter,
                             current_search=search)

@bp.route('/vehicle-requests/view/<int:request_id>')
@admin_required
def view_vehicle_request(request_id):
    """View vehicle request details - accessible by both admin and sub-admin"""
    # System admins should not access vehicle requests
    if current_user.role == 'system_admin':
        flash('Access denied. System administrators do not have access to vehicle requests.', 'warning')
        return redirect(url_for('system_admin.dashboard'))
    
    vehicle_req = VehicleRequest.query.get_or_404(request_id)
    return render_template('admin/view_vehicle_request.html', 
                         title='Vehicle Request Details', 
                         request=vehicle_req)

@bp.route('/vehicle-requests/manage/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def manage_vehicle_request(request_id):
    """Manage vehicle request - accessible by both admin and sub-admin"""
    # System admins should not access vehicle requests
    if current_user.role == 'system_admin':
        flash('Access denied. System administrators do not have access to vehicle requests.', 'warning')
        return redirect(url_for('system_admin.dashboard'))
    
    from app.forms import VehicleRequestActionForm
    
    vehicle_req = VehicleRequest.query.get_or_404(request_id)
    form = VehicleRequestActionForm()
    
    if form.validate_on_submit():
        action = form.action.data
        
        if action == 'approve':
            vehicle_req.status = 'approved'
            vehicle_req.approved_date = datetime.utcnow()
            vehicle_req.assigned_to = current_user.id
            vehicle_req.driver_name = form.driver_name.data
            vehicle_req.nurse_name = form.nurse_name.data
            vehicle_req.admin_notes = form.admin_notes.data
            
            # Notify citizen
            try:
                NotificationManager.create_notification(
                    citizen_id=vehicle_req.citizen_id,
                    title='Vehicle Request Approved',
                    message=f'Your {vehicle_req.vehicle_type.replace("_", " ").title()} request has been approved.',
                    notification_type='vehicle_request',
                    priority='high'
                )
            except Exception:
                pass
                
        elif action == 'reject':
            vehicle_req.status = 'rejected'
            vehicle_req.rejection_reason = form.rejection_reason.data
            vehicle_req.admin_notes = form.admin_notes.data
            
            # Notify citizen
            try:
                NotificationManager.create_notification(
                    citizen_id=vehicle_req.citizen_id,
                    title='Vehicle Request Rejected',
                    message=f'Your {vehicle_req.vehicle_type.replace("_", " ").title()} request has been rejected.',
                    notification_type='vehicle_request',
                    priority='normal'
                )
            except Exception:
                pass
                
        elif action == 'schedule':
            vehicle_req.status = 'scheduled'
            vehicle_req.scheduled_date = datetime.utcnow()
            vehicle_req.driver_name = form.driver_name.data
            vehicle_req.nurse_name = form.nurse_name.data
            vehicle_req.admin_notes = form.admin_notes.data
            
            # Notify citizen
            try:
                NotificationManager.create_notification(
                    citizen_id=vehicle_req.citizen_id,
                    title='Vehicle Scheduled',
                    message=f'Your {vehicle_req.vehicle_type.replace("_", " ").title()} has been scheduled.',
                    notification_type='vehicle_request',
                    priority='high'
                )
            except Exception:
                pass
                
        elif action == 'complete':
            vehicle_req.status = 'completed'
            vehicle_req.completed_date = datetime.utcnow()
            vehicle_req.admin_notes = form.admin_notes.data
            
            # Notify citizen
            try:
                NotificationManager.create_notification(
                    citizen_id=vehicle_req.citizen_id,
                    title='Vehicle Request Completed',
                    message=f'Your {vehicle_req.vehicle_type.replace("_", " ").title()} request has been completed.',
                    notification_type='vehicle_request',
                    priority='normal'
                )
            except Exception:
                pass
        
        db.session.commit()
        flash(f'Vehicle request {action}ed successfully.', 'success')
        return redirect(url_for('admin.vehicle_requests'))
    
    return render_template('admin/manage_vehicle_request.html', 
                         title='Manage Vehicle Request', 
                         request=vehicle_req, 
                         form=form)

# Facility Request Management Routes
@bp.route('/facility-requests')
@admin_required
def facility_requests():
    """View all facility requests - accessible by both admin and sub-admin"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    # Get filter parameters
    status_filter = request.args.get('status', '', type=str)
    facility_type_filter = request.args.get('facility_type', '', type=str)
    search = request.args.get('search', '', type=str)
    
    # Build query
    query = FacilityRequest.query
    
    if status_filter:
        query = query.filter(FacilityRequest.status == status_filter)
    
    if facility_type_filter:
        query = query.filter(FacilityRequest.facility_type == facility_type_filter)
    
    if search:
        query = query.join(Citizen).filter(
            db.or_(
                Citizen.first_name.contains(search),
                Citizen.last_name.contains(search),
                FacilityRequest.requester_name.contains(search),
                FacilityRequest.purpose.contains(search)
            )
        )
    
    # Paginate results
    requests = query.order_by(FacilityRequest.submitted_date.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Use different templates based on user role
    if current_user.role == 'municipal_admin':
        return render_template('admin/dashboards/municipal_admin/facility_requests.html', 
                             title='Facility Requests Management', 
                             requests=requests.items,
                             pagination=requests,
                             current_status=status_filter,
                             current_facility_type=facility_type_filter,
                             current_search=search)
    else:
        return render_template('admin/facility_requests.html', 
                             title='Facility Requests Management', 
                             requests=requests.items,
                             pagination=requests,
                             current_status=status_filter,
                             current_facility_type=facility_type_filter,
                             current_search=search)

@bp.route('/facility-requests/view/<int:request_id>')
@admin_required
def view_facility_request(request_id):
    """View facility request details - accessible by both admin and sub-admin"""
    facility_req = FacilityRequest.query.get_or_404(request_id)
    return render_template('admin/view_facility_request.html', 
                         title='Facility Request Details', 
                         request=facility_req)

@bp.route('/facility-requests/manage/<int:request_id>', methods=['GET', 'POST'])
@admin_required
def manage_facility_request(request_id):
    """Manage facility request - accessible by both admin and sub-admin"""
    from app.forms import FacilityRequestActionForm
    
    facility_req = FacilityRequest.query.get_or_404(request_id)
    form = FacilityRequestActionForm()
    
    if form.validate_on_submit():
        action = form.action.data
        
        if action == 'approve':
            facility_req.status = 'approved'
            facility_req.approved_date = datetime.utcnow()
            facility_req.assigned_to = current_user.id
            facility_req.fees = form.fees.data
            facility_req.admin_notes = form.admin_notes.data
            
            # Notify citizen
            try:
                NotificationManager.create_notification(
                    citizen_id=facility_req.citizen_id,
                    title='Facility Request Approved',
                    message=f'Your {facility_req.facility_type.replace("_", " ").title()} request has been approved.',
                    notification_type='facility_request',
                    priority='normal'
                )
            except Exception:
                pass
                
        elif action == 'reject':
            facility_req.status = 'rejected'
            facility_req.rejection_reason = form.rejection_reason.data
            facility_req.admin_notes = form.admin_notes.data
            
            # Notify citizen
            try:
                NotificationManager.create_notification(
                    citizen_id=facility_req.citizen_id,
                    title='Facility Request Rejected',
                    message=f'Your {facility_req.facility_type.replace("_", " ").title()} request has been rejected.',
                    notification_type='facility_request',
                    priority='normal'
                )
            except Exception:
                pass
                
        elif action == 'complete':
            facility_req.status = 'completed'
            facility_req.completed_date = datetime.utcnow()
            facility_req.admin_notes = form.admin_notes.data
            
            # Notify citizen
            try:
                NotificationManager.create_notification(
                    citizen_id=facility_req.citizen_id,
                    title='Facility Request Completed',
                    message=f'Your {facility_req.facility_type.replace("_", " ").title()} request has been completed.',
                    notification_type='facility_request',
                    priority='normal'
                )
            except Exception:
                pass
        
        db.session.commit()
        flash(f'Facility request {action}ed successfully.', 'success')
        return redirect(url_for('admin.facility_requests'))
    
    return render_template('admin/manage_facility_request.html', 
                         title='Manage Facility Request', 
                         request=facility_req, 
                         form=form)

# Additional dashboard-specific routes
@bp.route('/users')
@admin_required
def users():
    """User management - admin only"""
    users = User.query.all()
    return render_template('admin/users.html', title='User Management', users=users)

@bp.route('/settings')
@admin_required
def settings():
    """System settings - admin only"""
    return render_template('admin/settings.html', title='System Settings')

@bp.route('/database')
@admin_required
def database():
    """Database administration - admin only"""
    return render_template('admin/database.html', title='Database Administration')

@bp.route('/mho-scheduling')
@admin_required
def mho_scheduling():
    """MHO scheduling interface"""
    # System admins should not access vehicle requests
    if current_user.role == 'system_admin':
        flash('Access denied. System administrators do not have access to vehicle requests.', 'warning')
        return redirect(url_for('system_admin.dashboard'))
    
    # Redirect to MHO Staff Dashboard for proper MHO functionality
    return redirect(url_for('mho_staff.mho_scheduling'))

@bp.route('/assign-personnel')
@admin_required
def assign_personnel():
    """Personnel assignment interface"""
    return render_template('admin/assign_personnel.html', title='Assign Personnel')

@bp.route('/vehicle-management')
@admin_required
def vehicle_management():
    """Vehicle management interface"""
    # System admins should not access vehicle management
    if current_user.role == 'system_admin':
        flash('Access denied. System administrators do not have access to vehicle management.', 'warning')
        return redirect(url_for('system_admin.dashboard'))
    
    return render_template('admin/vehicle_management.html', title='Vehicle Management')

@bp.route('/medical-reports')
@admin_required
def medical_reports():
    """Medical reports interface"""
    return render_template('admin/medical_reports.html', title='Medical Reports')

@bp.route('/nurse-assignments')
@admin_required
def nurse_assignments():
    """Nurse assignments interface"""
    return render_template('admin/nurse_assignments.html', title='Nurse Assignments')

@bp.route('/emergency-care')
@admin_required
def emergency_care():
    """Emergency care interface"""
    return render_template('admin/emergency_care.html', title='Emergency Care')

@bp.route('/medical-equipment')
@admin_required
def medical_equipment():
    """Medical equipment interface"""
    return render_template('admin/medical_equipment.html', title='Medical Equipment')

@bp.route('/nurse-reports')
@admin_required
def nurse_reports():
    """Nurse reports interface"""
    return render_template('admin/nurse_reports.html', title='Nurse Reports')

@bp.route('/backup-approvals')
@admin_required
def backup_approvals():
    """Backup approval interface"""
    pending_requests = VehicleRequest.query.filter_by(status='pending').all()
    return render_template('admin/backup_approvals.html', title='Backup Approvals', requests=pending_requests)

@bp.route('/emergency-override')
@admin_required
def emergency_override():
    """Emergency override interface"""
    return render_template('admin/emergency_override.html', title='Emergency Override')

@bp.route('/administrative-tasks')
@admin_required
def administrative_tasks():
    """Administrative tasks interface"""
    return render_template('admin/administrative_tasks.html', title='Administrative Tasks')

@bp.route('/backup-reports')
@admin_required
def backup_reports():
    """Backup reports interface"""
    return render_template('admin/backup_reports.html', title='Backup Reports')

@bp.route('/assistant-tasks')
@admin_required
def assistant_tasks():
    """Assistant tasks interface"""
    return render_template('admin/assistant_tasks.html', title='Assistant Tasks')

@bp.route('/data-entry')
@admin_required
def data_entry():
    """Data entry interface"""
    return render_template('admin/data_entry.html', title='Data Entry')

@bp.route('/assistant-reports')
@admin_required
def assistant_reports():
    """Assistant reports interface"""
    return render_template('admin/assistant_reports.html', title='Assistant Reports')

@bp.route('/schedule-vehicle-request/<int:request_id>')
@admin_required
def schedule_vehicle_request(request_id):
    """Schedule vehicle request"""
    # System admins should not access vehicle requests
    if current_user.role == 'system_admin':
        flash('Access denied. System administrators do not have access to vehicle requests.', 'warning')
        return redirect(url_for('system_admin.dashboard'))
    
    request = VehicleRequest.query.get_or_404(request_id)
    return render_template('admin/schedule_vehicle_request.html', title='Schedule Vehicle Request', request=request)

@bp.route('/backup-approve-request/<int:request_id>')
@admin_required
def backup_approve_request(request_id):
    """Backup approve request"""
    # System admins should not access vehicle requests
    if current_user.role == 'system_admin':
        flash('Access denied. System administrators do not have access to vehicle requests.', 'warning')
        return redirect(url_for('system_admin.dashboard'))
    
    request = VehicleRequest.query.get_or_404(request_id)
    return render_template('admin/backup_approve_request.html', title='Backup Approve Request', request=request)

@bp.route('/nurse-care-update/<int:assignment_id>')
@admin_required
def nurse_care_update(assignment_id):
    """Nurse care update"""
    return render_template('admin/nurse_care_update.html', title='Nurse Care Update', assignment_id=assignment_id)

@bp.route('/assistant-task-detail/<int:task_id>')
@admin_required
def assistant_task_detail(task_id):
    """Assistant task detail"""
    return render_template('admin/assistant_task_detail.html', title='Assistant Task Detail', task_id=task_id)

@bp.route('/citizen-communication')
@admin_required
def citizen_communication():
    """Citizen communication interface"""
    return render_template('admin/citizen_communication.html', title='Citizen Communication')

@bp.route('/system-status')
@admin_required
def system_status():
    """System Status and Performance Monitoring Dashboard"""
    try:
        # System Performance Metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        # Database Health Check
        db_health = check_database_health()
        
        # System Uptime
        boot_time = datetime.fromtimestamp(psutil.boot_time())
        uptime = datetime.now() - boot_time
        
        # Application Metrics
        app_metrics = get_application_metrics()
        
        # Performance Reports Data
        performance_data = get_performance_reports()
        
        return render_template('admin/system_status.html', 
                             title='System Status',
                             cpu_percent=cpu_percent,
                             memory=memory,
                             disk=disk,
                             db_health=db_health,
                             uptime=uptime,
                             app_metrics=app_metrics,
                             performance_data=performance_data)
    except Exception as e:
        current_app.logger.error(f'Error in system_status: {e}')
        flash('Error loading system status. Please try again.', 'error')
        return render_template('admin/system_status.html', 
                             title='System Status',
                             error=str(e))

def check_database_health():
    """Check database connection and performance"""
    try:
        start_time = time.time()
        
        # Test database connection
        db.session.execute('SELECT 1')
        
        # Get connection time
        connection_time = (time.time() - start_time) * 1000  # Convert to milliseconds
        
        # Get database size and table counts
        db_size = get_database_size()
        table_counts = get_table_counts()
        
        # Check for slow queries (simplified)
        slow_queries = check_slow_queries()
        
        return {
            'status': 'healthy',
            'connection_time': round(connection_time, 2),
            'db_size': db_size,
            'table_counts': table_counts,
            'slow_queries': slow_queries,
            'last_check': datetime.now()
        }
    except Exception as e:
        return {
            'status': 'error',
            'error': str(e),
            'last_check': datetime.now()
        }

def get_database_size():
    """Get database size in MB"""
    try:
        result = db.session.execute("""
            SELECT ROUND(SUM(data_length + index_length) / 1024 / 1024, 2) AS 'DB Size in MB'
            FROM information_schema.tables 
            WHERE table_schema = DATABASE()
        """).fetchone()
        return result[0] if result else 0
    except:
        return 0

def get_table_counts():
    """Get record counts for main tables"""
    try:
        return {
            'users': User.query.count(),
            'citizens': Citizen.query.count(),
            'complaints': Complaint.query.count(),
            'facility_requests': FacilityRequest.query.count(),
            'vehicle_requests': VehicleRequest.query.count(),
            'announcements': Announcement.query.count(),
            'faqs': FAQ.query.count()
        }
    except:
        return {}

def check_slow_queries():
    """Check for potential slow queries (simplified)"""
    try:
        # This is a simplified check - in production, you'd use MySQL's slow query log
        return []
    except:
        return []

def get_application_metrics():
    """Get application-specific metrics"""
    try:
        # Recent activity metrics
        now = datetime.now()
        last_24h = now - timedelta(hours=24)
        last_7d = now - timedelta(days=7)
        
        return {
            'recent_citizens': Citizen.query.filter(Citizen.created_at >= last_24h).count(),
            'recent_complaints': Complaint.query.filter(Complaint.submitted_date >= last_24h).count(),
            'recent_requests': (FacilityRequest.query.filter(FacilityRequest.submitted_date >= last_24h).count() + 
                              VehicleRequest.query.filter(VehicleRequest.submitted_date >= last_24h).count()),
            'weekly_citizens': Citizen.query.filter(Citizen.created_at >= last_7d).count(),
            'weekly_complaints': Complaint.query.filter(Complaint.submitted_date >= last_7d).count(),
            'active_users': User.query.filter_by(is_active=True).count(),
            'verified_citizens': Citizen.query.filter_by(is_verified=True).count()
        }
    except:
        return {}

def get_performance_reports():
    """Generate performance reports data"""
    try:
        # Get performance trends over time
        now = datetime.now()
        
        # Daily metrics for the last 7 days
        daily_metrics = []
        for i in range(7):
            date = now - timedelta(days=i)
            start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
            end_of_day = start_of_day + timedelta(days=1)
            
            daily_metrics.append({
                'date': start_of_day.strftime('%Y-%m-%d'),
                'citizens': Citizen.query.filter(
                    Citizen.created_at >= start_of_day,
                    Citizen.created_at < end_of_day
                ).count(),
                'complaints': Complaint.query.filter(
                    Complaint.submitted_date >= start_of_day,
                    Complaint.submitted_date < end_of_day
                ).count(),
                'requests': (FacilityRequest.query.filter(
                    FacilityRequest.submitted_date >= start_of_day,
                    FacilityRequest.submitted_date < end_of_day
                ).count() + VehicleRequest.query.filter(
                    VehicleRequest.submitted_date >= start_of_day,
                    VehicleRequest.submitted_date < end_of_day
                ).count())
            })
        
        # System performance trends
        performance_trends = {
            'cpu_usage': psutil.cpu_percent(interval=0.1),
            'memory_usage': psutil.virtual_memory().percent,
            'disk_usage': psutil.disk_usage('/').percent
        }
        
        return {
            'daily_metrics': daily_metrics,
            'performance_trends': performance_trends,
            'generated_at': datetime.now()
        }
    except Exception as e:
        current_app.logger.error(f'Error generating performance reports: {e}')
        return {}

@bp.route('/api/system-metrics')
@admin_required
def system_metrics_api():
    """API endpoint for real-time system metrics"""
    try:
        metrics = {
            'timestamp': datetime.now().isoformat(),
            'cpu_percent': psutil.cpu_percent(interval=0.1),
            'memory': {
                'percent': psutil.virtual_memory().percent,
                'available': psutil.virtual_memory().available,
                'total': psutil.virtual_memory().total
            },
            'disk': {
                'percent': psutil.disk_usage('/').percent,
                'free': psutil.disk_usage('/').free,
                'total': psutil.disk_usage('/').total
            },
            'database': check_database_health()
        }
        return jsonify(metrics)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

 
