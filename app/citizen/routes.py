from flask import render_template, redirect, url_for, flash, request, current_app
from flask_login import login_user, logout_user, login_required, current_user
from app import db
from app.citizen import bp
from app.forms import (
    CitizenRegistrationForm, CitizenLoginForm, CitizenForgotPasswordForm,
    CitizenResetPasswordForm, CitizenProfileForm, CitizenChangePasswordForm,
    FacilityRequestForm, VehicleRequestForm, EmailConfirmationForm,
    MayorsClearanceForm, MarriageReceiptUploadForm
)
from app.models import Citizen, User, Complaint, FacilityRequest, VehicleRequest, Notification, MayorsClearance, MarriageApplication, Announcement, Appointment
from app.utils.email import send_password_reset_email, send_email_verification_email, send_confirmation_code_email
from app.utils.photo import save_photo, delete_photo, save_valid_id_file, delete_valid_id_file
from werkzeug.utils import secure_filename
import os
from datetime import datetime
from app.utils.notifications import NotificationManager

@bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('citizen.dashboard'))
    
    form = CitizenRegistrationForm()
    if form.validate_on_submit():
        citizen = Citizen(
            email=form.email.data,
            first_name=form.first_name.data,
            middle_name=form.middle_name.data or '',
            last_name=form.last_name.data,
            birth_date=None,  # Will be filled later in profile
            gender='',      # Will be filled later in profile
            civil_status='', # Will be filled later in profile
            barangay='',     # Will be filled later in profile
            valid_id_type='pending',  # Will be updated during profile completion
            valid_id_number=f'PENDING_{form.email.data}'  # Temporary placeholder, will be updated during profile completion
        )
        citizen.set_password(form.password.data)
        
        # Auto-verify citizen upon registration (no admin verification needed)
        citizen.is_verified = True
        citizen.verification_status = 'verified'
        citizen.verification_date = datetime.utcnow()
        
        # Generate confirmation code and send via Zoho Mail
        confirmation_code = citizen.generate_confirmation_code()
        
        db.session.add(citizen)
        db.session.commit()
        
        # Send confirmation code email via Zoho Mail
        email_sent = send_confirmation_code_email(citizen, confirmation_code)
        if email_sent:
            flash('Registration successful! Please check your email for the confirmation code to verify your account.', 'success')
            return redirect(url_for('citizen.verify_email_code', email=citizen.email))
        else:
            # Keep registration usable even if SMTP is temporarily unavailable.
            current_app.logger.error(
                f"Failed to send confirmation code to {citizen.email} during registration; "
                "applying auto-verification fallback."
            )
            citizen.email_verified = True
            citizen.clear_confirmation_code()
            db.session.commit()
            flash(
                'Registration successful. Email service is currently unavailable, '
                'so your account was verified automatically. You can log in now.',
                'warning'
            )
            return redirect(url_for('auth.login'))
    
    return render_template('citizen/register.html', title='Citizen Registration', form=form)

@bp.route('/login')
def login():
    """Redirect to unified login system"""
    return redirect(url_for('auth.login'))

@bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('auth.login'))

@bp.route('/dashboard')
@login_required
def dashboard():
    # Get counts for dashboard overview
    if current_user.__class__.__name__ == 'Citizen':
        citizen_id = current_user.id
        
        # Get all requests for status calculations
        facility_requests = FacilityRequest.query.filter_by(citizen_id=citizen_id).all()
        vehicle_requests = VehicleRequest.query.filter_by(citizen_id=citizen_id).all()
        clearance_requests = MayorsClearance.query.filter_by(citizen_id=citizen_id).all()
        try:
            marriage_requests = MarriageApplication.query.filter_by(citizen_id=citizen_id).all()
        except Exception:
            marriage_requests = []
        
        all_requests = []
        # Combine all requests
        for req in facility_requests:
            all_requests.append({
                'id': req.id,
                'type': 'Facility Request',
                'reference': f'FR-{req.id:04d}',
                'name': req.facility_type.replace('_', ' ').title() if req.facility_type else 'Facility Request',
                'date': req.submitted_date,
                'status': req.status,
                'url': url_for('citizen.view_facility_request', request_id=req.id)
            })
        
        for req in vehicle_requests:
            all_requests.append({
                'id': req.id,
                'type': 'Vehicle Request',
                'reference': f'VR-{req.id:04d}',
                'name': req.vehicle_type.replace('_', ' ').title() if req.vehicle_type else 'Vehicle Request',
                'date': req.submitted_date,
                'status': req.status,
                'url': url_for('citizen.view_vehicle_request', request_id=req.id)
            })
        
        for req in clearance_requests:
            all_requests.append({
                'id': req.id,
                'type': "Mayor's Clearance",
                'reference': req.request_id if req.request_id else f'MC-{req.id:04d}',
                'name': "Mayor's Clearance",
                'date': req.submitted_date,
                'status': req.status,
                'url': url_for('citizen.view_mayors_clearance', clearance_id=req.id)
            })
        
        for req in marriage_requests:
            all_requests.append({
                'id': req.id,
                'type': 'Marriage Application',
                'reference': req.request_id if req.request_id else f'MA-{req.id:04d}',
                'name': f'{req.groom_name} & {req.bride_name}' if req.groom_name and req.bride_name else 'Marriage Application',
                'date': req.submitted_date,
                'status': req.status,
                'url': url_for('citizen.view_marriage_application', application_id=req.id)
            })
        
        # Sort by date (most recent first)
        all_requests.sort(key=lambda x: x['date'], reverse=True)
        
        # Calculate status counts
        submitted_count = len([r for r in all_requests if r['status'] in ['submitted', 'pending']])
        under_review_count = len([r for r in all_requests if r['status'] in ['under_review', 'in_progress', 'under_investigation', 'processing', 'scheduled', 'verified']])
        needs_correction_count = len([r for r in all_requests if r['status'] in ['needs_correction', 'revision_required']])
        approved_count = len([r for r in all_requests if r['status'] in ['approved', 'completed', 'resolved', 'ready', 'delivered', 'confirmed', 'paid', 'solemnized', 'released']])
        completed_count = len([r for r in all_requests if r['status'] in ['completed', 'resolved', 'released', 'solemnized']])
        
        # Active requests (all non-rejected)
        active_requests = len([r for r in all_requests if r['status'] not in ['rejected', 'cancelled', 'closed']])
        
        # Pending actions (needs correction or under review)
        pending_actions = needs_correction_count + under_review_count
        
        # Get recent requests (last 5)
        recent_requests = all_requests[:5]
        
        # Get announcements
        announcements = Announcement.query.filter_by(is_active=True).order_by(Announcement.created_at.desc()).limit(3).all()
        
        # Get unread notification count
        unread_count = NotificationManager.get_unread_count(citizen_id=citizen_id)
        
        dashboard_stats = {
            'active_requests': active_requests,
            'pending_actions': pending_actions,
            'completed_services': completed_count,
            'new_notifications': unread_count,
            'submitted_count': submitted_count,
            'under_review_count': under_review_count,
            'needs_correction_count': needs_correction_count,
            'approved_count': approved_count,
            'recent_requests': recent_requests
        }
    else:
        dashboard_stats = {
            'active_requests': 0,
            'pending_actions': 0,
            'completed_services': 0,
            'new_notifications': 0,
            'submitted_count': 0,
            'under_review_count': 0,
            'needs_correction_count': 0,
            'approved_count': 0,
            'recent_requests': []
        }
        unread_count = 0
        announcements = []
    
    return render_template('citizen/dashboard.html', 
                         title='Citizen Dashboard', 
                         stats=dashboard_stats, 
                         unread_count=unread_count,
                         announcements=announcements)

@bp.route('/services-progress')
@login_required
def services_progress():
    """View all citizen services with their statuses"""
    # Pagination settings
    page = request.args.get('page', 1, type=int)
    per_page = 10

    # Get all citizen services with their statuses
    complaints = Complaint.query.filter_by(citizen_id=current_user.id).order_by(Complaint.submitted_date.desc()).all()
    facility_requests = FacilityRequest.query.filter_by(citizen_id=current_user.id).order_by(FacilityRequest.submitted_date.desc()).all()
    vehicle_requests = VehicleRequest.query.filter_by(citizen_id=current_user.id).order_by(VehicleRequest.submitted_date.desc()).all()
    
    # Combine all services into a single list with type information
    all_services = []
    
    # Add complaints
    for complaint in complaints:
        all_services.append({
            'id': complaint.id,
            'type': 'Complaint',
            'title': complaint.complaint_type.replace('_', ' ').title(),
            'description': complaint.title,
            'status': complaint.status,
            'date': complaint.submitted_date,
            'priority': complaint.severity,
            'url': url_for('citizen.my_complaints')
        })
    
    
    # Add facility requests
    for facility_req in facility_requests:
        all_services.append({
            'id': facility_req.id,
            'type': 'Facility Request',
            'title': facility_req.facility_type.replace('_', ' ').title(),
            'description': facility_req.purpose,
            'status': facility_req.status,
            'date': facility_req.submitted_date,
            'priority': 'medium',
            'url': url_for('citizen.view_facility_request', request_id=facility_req.id)
        })
    
    # Add vehicle requests
    for vehicle_req in vehicle_requests:
        all_services.append({
            'id': vehicle_req.id,
            'type': 'Vehicle Request',
            'title': vehicle_req.vehicle_type.replace('_', ' ').title(),
            'description': vehicle_req.purpose or f"Transport to {vehicle_req.destination}",
            'status': vehicle_req.status,
            'date': vehicle_req.submitted_date,
            'priority': 'high' if vehicle_req.vehicle_type == 'ambulance' else 'medium',
            'url': url_for('citizen.my_vehicle_requests')
        })
    
    # Add Mayor's Clearance requests
    clearance_requests = MayorsClearance.query.filter_by(citizen_id=current_user.id).order_by(MayorsClearance.submitted_date.desc()).all()
    for clearance in clearance_requests:
        all_services.append({
            'id': clearance.id,
            'type': 'Mayor\'s Clearance',
            'title': clearance.request_id,
            'description': 'Mayor\'s Clearance Request',
            'status': clearance.status,
            'date': clearance.submitted_date,
            'priority': 'medium',
            'url': url_for('citizen.view_mayors_clearance', clearance_id=clearance.id)
        })
    
    # Add Marriage Applications
    try:
        marriage_applications = MarriageApplication.query.filter_by(citizen_id=current_user.id).order_by(MarriageApplication.submitted_date.desc()).all()
        for application in marriage_applications:
            all_services.append({
                'id': application.id,
                'type': 'Marriage Application',
                'title': application.request_id,
                'description': f'Marriage Application - {application.groom_name} & {application.bride_name}',
                'status': application.status,
                'date': application.submitted_date,
                'priority': 'high',
                'url': url_for('citizen.my_marriage_applications')
            })
    except Exception:
        # Database migration required - skip marriage applications
        pass
    
    # Add Appointments
    try:
        appointments = Appointment.query.filter_by(citizen_id=current_user.id).order_by(Appointment.submitted_date.desc()).all()
        for appointment in appointments:
            # Handle appointments that might have None values
            appointment_number = appointment.appointment_number or f"APT-{appointment.id}"
            service = appointment.service or "Appointment"
            office_name = appointment.office_name or "Municipal Office"
            
            all_services.append({
                'id': appointment.id,
                'type': 'Appointment',
                'title': appointment_number,
                'description': f'{service} - {office_name}',
                'status': appointment.status,
                'date': appointment.submitted_date or appointment.appointment_date or datetime.utcnow(),
                'priority': 'normal',
                'url': url_for('citizen.view_appointment', appointment_id=appointment.id)
            })
    except Exception as e:
        # Log error but don't fail
        current_app.logger.error(f"Error loading appointments for services progress: {str(e)}")
        import traceback
        current_app.logger.error(traceback.format_exc())
    
    # Sort services by status priority: submitted/pending, under_review/in_progress, approved/completed, rejected/cancelled
    status_priority = {
        'submitted': 1, 'pending': 1,
        'under_review': 2, 'in_progress': 2, 'under_investigation': 2, 'processing': 2, 'scheduled': 2,
        'paid': 3, 'approved': 3, 'resolved': 3, 'ready': 3, 'delivered': 3, 'confirmed': 3,
        'solemnized': 4, 'released': 4, 'completed': 4,
        'rejected': 5, 'cancelled': 5, 'closed': 5, 'expired': 5, 'no_show': 5, 'overdue': 5
    }
    
    all_services.sort(key=lambda x: (status_priority.get(x['status'], 5), x['date']), reverse=True)

    # Status counts (for header and filters) based on all services
    total_services = len(all_services)
    submitted_count = len([s for s in all_services if s['status'] in ['submitted', 'pending']])
    under_review_count = len([s for s in all_services if s['status'] in ['under_review', 'in_progress', 'under_investigation', 'processing', 'scheduled']])
    accepted_count = len([s for s in all_services if s['status'] in ['approved', 'completed', 'resolved', 'ready', 'delivered', 'confirmed', 'paid']])
    rejected_count = len([s for s in all_services if s['status'] in ['rejected', 'cancelled', 'closed', 'expired', 'no_show', 'overdue']])

    status_counts = {
        'total': total_services,
        'submitted': submitted_count,
        'under_review': under_review_count,
        'accepted': accepted_count,
        'rejected': rejected_count,
    }

    # Manual pagination for the combined list
    if total_services == 0:
        total_pages = 1
        paginated_services = []
    else:
        total_pages = (total_services + per_page - 1) // per_page
        # Clamp page within valid range
        if page < 1:
            page = 1
        if page > total_pages:
            page = total_pages
        start = (page - 1) * per_page
        end = start + per_page
        paginated_services = all_services[start:end]

    return render_template(
        'citizen/services_progress.html',
        title='My Services Progress',
        all_services=paginated_services,
        status_counts=status_counts,
        page=page,
        total_pages=total_pages,
        per_page=per_page,
        total_services=total_services,
    )

@bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    # Check if current user is a Citizen
    if current_user.__class__.__name__ != 'Citizen':
        flash('Access denied. This page is for citizens only.', 'danger')
        return redirect(url_for('admin.dashboard'))
    
    form = CitizenProfileForm()
    
    if request.method == 'GET':
        # Populate form with current citizen data
        form.first_name.data = current_user.first_name
        form.last_name.data = current_user.last_name
        form.middle_name.data = current_user.middle_name
        form.birth_date.data = current_user.birth_date
        form.gender.data = current_user.gender
        form.civil_status.data = current_user.civil_status
        form.nationality.data = current_user.nationality
        form.house_number.data = current_user.house_number
        form.street.data = current_user.street
        form.barangay.data = current_user.barangay
        form.postal_code.data = current_user.postal_code
        form.phone_number.data = current_user.phone_number
        form.emergency_contact_name.data = current_user.emergency_contact_name
        form.emergency_contact_phone.data = current_user.emergency_contact_phone
        form.emergency_contact_relationship.data = current_user.emergency_contact_relationship
        form.occupation.data = current_user.occupation
        form.employer.data = current_user.employer
        form.monthly_income.data = current_user.monthly_income
    
    if form.validate_on_submit():
        # Handle photo upload
        if form.photo.data:
            # Delete old photo if exists
            if current_user.photo_filename:
                delete_photo(current_user.photo_filename, 'citizen_photos')
            
            # Save new photo
            photo_filename = save_photo(form.photo.data, 'citizen_photos')
            if photo_filename:
                current_user.photo_filename = photo_filename
        
        current_user.first_name = form.first_name.data
        current_user.last_name = form.last_name.data
        current_user.middle_name = form.middle_name.data
        current_user.birth_date = form.birth_date.data
        current_user.gender = form.gender.data
        current_user.civil_status = form.civil_status.data
        current_user.nationality = form.nationality.data
        current_user.house_number = form.house_number.data
        current_user.street = form.street.data
        current_user.barangay = form.barangay.data
        current_user.postal_code = form.postal_code.data
        current_user.phone_number = form.phone_number.data
        current_user.emergency_contact_name = form.emergency_contact_name.data
        current_user.emergency_contact_phone = form.emergency_contact_phone.data
        current_user.emergency_contact_relationship = form.emergency_contact_relationship.data
        current_user.occupation = form.occupation.data
        current_user.employer = form.employer.data
        current_user.monthly_income = form.monthly_income.data
        current_user.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash('Your profile has been updated successfully.', 'success')
        return redirect(url_for('citizen.profile'))
    
    return render_template('citizen/profile.html', title='Citizen Profile', form=form)

@bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    form = CitizenChangePasswordForm()
    
    if form.validate_on_submit():
        if not current_user.check_password(form.current_password.data):
            flash('Current password is incorrect.', 'error')
            return redirect(url_for('citizen.change_password'))
        
        current_user.set_password(form.new_password.data)
        db.session.commit()
        flash('Your password has been changed successfully.', 'success')
        return redirect(url_for('citizen.profile'))
    
    return render_template('citizen/change_password.html', title='Change Password', form=form)

@bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for('citizen.dashboard'))
    
    form = CitizenForgotPasswordForm()
    if form.validate_on_submit():
        citizen = Citizen.query.filter_by(email=form.email.data).first()
        if citizen:
            token = citizen.generate_reset_token()
            db.session.commit()
            
            try:
                send_password_reset_email(citizen.email, token, 'citizen')
                flash('Password reset instructions have been sent to your email.', 'info')
            except Exception as e:
                flash('An error occurred while sending the email. Please try again later.', 'error')
                current_app.logger.error(f'Failed to send password reset email: {e}')
        else:
            flash('If an account with that email exists, you will receive password reset instructions.', 'info')
        
        return redirect(url_for('auth.login'))
    
    return render_template('citizen/forgot_password.html', title='Forgot Password', form=form)

@bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for('citizen.dashboard'))
    
    citizen = Citizen.query.filter_by(reset_token=token).first()
    
    if not citizen or not citizen.is_reset_token_valid():
        flash('Invalid or expired password reset token.', 'error')
        return redirect(url_for('citizen.forgot_password'))
    
    form = CitizenResetPasswordForm()
    if form.validate_on_submit():
        citizen.set_password(form.password.data)
        citizen.clear_reset_token()
        db.session.commit()
        flash('Your password has been reset successfully. You can now log in.', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('citizen/reset_password.html', title='Reset Password', form=form)

@bp.route('/verify-email/<token>')
def verify_email(token):
    """Verify citizen email address"""
    if current_user.is_authenticated:
        return redirect(url_for('citizen.dashboard'))
    
    citizen = Citizen.query.filter_by(email_verification_token=token).first()
    
    if not citizen or not citizen.is_email_verification_token_valid():
        flash('Invalid or expired email verification link.', 'error')
        return redirect(url_for('auth.login'))
    
    # Mark email as verified
    citizen.email_verified = True
    citizen.clear_email_verification_token()
    db.session.commit()
    
    flash('Your email has been verified successfully! You can now log in to your account.', 'success')
    return redirect(url_for('auth.login'))

@bp.route('/verify-email-code', methods=['GET', 'POST'])
def verify_email_code():
    """Verify email using confirmation code sent via Zoho Mail"""
    if current_user.is_authenticated:
        return redirect(url_for('citizen.dashboard'))
    
    email = request.args.get('email') or request.form.get('email')
    if not email:
        flash('Email address is required.', 'error')
        return redirect(url_for('citizen.register'))
    
    citizen = Citizen.query.filter_by(email=email).first()
    if not citizen:
        flash('Invalid email address.', 'error')
        return redirect(url_for('citizen.register'))
    
    # If already verified, just allow login
    if citizen.email_verified:
        flash('Your email is already verified. You can log in now.', 'info')
        return redirect(url_for('auth.login'))
    
    form = EmailConfirmationForm()
    
    if form.validate_on_submit():
        confirmation_code = form.confirmation_code.data.strip()
        
        if citizen.is_confirmation_code_valid(confirmation_code):
            # Mark email as verified
            citizen.email_verified = True
            citizen.clear_confirmation_code()
            db.session.commit()
            
            flash('Your email has been verified successfully! You can now log in to your account.', 'success')
            return redirect(url_for('auth.login'))
        else:
            flash('Invalid or expired confirmation code. Please check your email and try again.', 'error')
    
    return render_template('citizen/verify_email_code.html', title='Verify Email', form=form, email=email)

@bp.route('/resend-confirmation-code', methods=['POST'])
def resend_confirmation_code():
    """Resend confirmation code to user's email"""
    if current_user.is_authenticated:
        return redirect(url_for('citizen.dashboard'))
    
    email = request.form.get('email')
    if not email:
        flash('Email address is required.', 'error')
        return redirect(url_for('citizen.register'))
    
    citizen = Citizen.query.filter_by(email=email).first()
    if not citizen:
        flash('Invalid email address.', 'error')
        return redirect(url_for('citizen.register'))
    
    # If already verified, redirect to name completion if needed, else login
    if citizen.email_verified:
        if not citizen.first_name or not citizen.last_name:
            return redirect(url_for('citizen.complete_name', email=citizen.email))
        flash('Your email is already verified. You can log in now.', 'info')
        return redirect(url_for('auth.login'))
    
    # Generate new confirmation code
    confirmation_code = citizen.generate_confirmation_code()
    db.session.commit()
    
    # Send confirmation code email via Zoho Mail
    if send_confirmation_code_email(citizen, confirmation_code):
        flash('A new confirmation code has been sent to your email. Please check your inbox.', 'success')
    else:
        flash('Failed to send confirmation code. Please check your email configuration or contact support. You can try again in a moment.', 'error')
        current_app.logger.error(f"Failed to resend confirmation code to {email}. Check Zoho Mail configuration.")
    
    return redirect(url_for('citizen.verify_email_code', email=email))

# Citizen Services Routes
@bp.route('/services')
@login_required
def services():
    """General information about municipal services"""
    return render_template('citizen/services.html', title='Municipal Services')


@bp.route('/my-requests')
@login_required
def my_requests():
    """View citizen's requests (complaints, facility requests, vehicle requests)"""
    complaints = Complaint.query.filter_by(citizen_id=current_user.id).order_by(Complaint.submitted_date.desc()).all()
    facility_requests = FacilityRequest.query.filter_by(citizen_id=current_user.id).order_by(FacilityRequest.submitted_date.desc()).all()
    vehicle_requests = VehicleRequest.query.filter_by(citizen_id=current_user.id).order_by(VehicleRequest.submitted_date.desc()).all()
    
    return render_template('citizen/my_requests.html', 
                         title='My Requests', 
                         complaints=complaints,
                         facility_requests=facility_requests,
                         vehicle_requests=vehicle_requests)

@bp.route('/complaint', methods=['GET', 'POST'])
@login_required
def submit_complaint():
    """Submit a Complaint has been removed. Redirect to E-mayor services."""
    return redirect(url_for('public.citizen_services'))

@bp.route('/my-complaints')
@login_required
def my_complaints():
    """View citizen's complaints"""
    complaints = Complaint.query.filter_by(citizen_id=current_user.id).order_by(Complaint.submitted_date.desc()).all()
    return render_template('citizen/my_complaints.html', title='My Complaints', complaints=complaints)


@bp.route('/notifications')
@login_required
def notifications():
    """Citizen notifications page"""
    page = request.args.get('page', 1, type=int)
    per_page = 10

    total_notifications = NotificationManager.get_notifications_count(
        citizen_id=current_user.id, unread_only=False
    )
    total_pages = max(1, (total_notifications + per_page - 1) // per_page)
    if page < 1:
        page = 1
    if page > total_pages:
        page = total_pages
    offset = (page - 1) * per_page

    notifications_list = NotificationManager.get_user_notifications(
        citizen_id=current_user.id,
        limit=per_page,
        offset=offset,
        unread_only=False
    )

    unread_count = NotificationManager.get_unread_count(citizen_id=current_user.id)

    return render_template(
        'citizen/notifications.html',
        notifications=notifications_list,
        unread_count=unread_count,
        total_notifications=total_notifications,
        page=page,
        total_pages=total_pages,
        per_page=per_page,
    )

@bp.route('/notifications/mark-read/<int:notification_id>', methods=['POST'])
@login_required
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
    
    return redirect(url_for('citizen.notifications'))

@bp.route('/notifications/mark-all-read', methods=['POST'])
@login_required
def mark_all_notifications_read():
    """Mark all notifications as read"""
    count = NotificationManager.mark_all_read(citizen_id=current_user.id)
    flash(f'{count} notifications marked as read', 'success')
    return redirect(url_for('citizen.notifications'))

@bp.route('/notifications/click/<int:notification_id>')
@login_required
def notification_click(notification_id):
    """Handle notification click and redirect to appropriate detail view"""
    notification = Notification.query.get_or_404(notification_id)
    
    # Ensure the notification belongs to the current user
    if notification.citizen_id != current_user.id:
        flash('You do not have permission to access this notification.', 'error')
        return redirect(url_for('citizen.notifications'))
    
    # Mark notification as read
    notification.mark_as_read()
    db.session.commit()
    
    # Get redirect URL
    redirect_url = notification.get_redirect_url()
    
    if redirect_url:
        return redirect(redirect_url)
    else:
        # If no specific redirect URL, go to notifications page
        flash('Notification details not available.', 'info')
        return redirect(url_for('citizen.notifications'))

# Facility Request Routes
@bp.route('/facility-request', methods=['GET', 'POST'])
@login_required
def facility_request():
    """Request for government facility use"""
    form = FacilityRequestForm()
    
    # Pre-fill with citizen information
    if request.method == 'GET':
        form.requester_name.data = current_user.get_full_name()
        form.contact_number.data = current_user.phone_number or ''
    
    if form.validate_on_submit():
        # Handle file upload for request letter
        request_letter_filename = None
        file = form.request_letter.data
        if file and hasattr(file, 'filename') and file.filename:
            filename = secure_filename(file.filename)
            if filename and filename.strip():  # Ensure filename is not empty
                # Create unique filename with timestamp
                timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                request_letter_filename = f"{timestamp}_{filename}"
                # Use absolute path from app root
                upload_path = os.path.join(current_app.root_path, 'static', 'uploads', 'facility_requests')
                os.makedirs(upload_path, exist_ok=True)
                file.save(os.path.join(upload_path, request_letter_filename))
        
        facility_req = FacilityRequest(
            citizen_id=current_user.id,
            requester_name=form.requester_name.data,
            contact_number=form.contact_number.data,
            facility_type=form.facility_type.data,
            purpose=form.purpose.data,
            requested_date=form.requested_date.data,
            requested_time=form.requested_time.data,
            duration_hours=form.duration_hours.data,
            request_letter_filename=request_letter_filename
        )
        db.session.add(facility_req)
        db.session.commit()
        
        # Create notifications
        NotificationManager.create_notification(
            citizen_id=current_user.id,
            title='Facility Request Submitted',
            message=f'Your request for {form.facility_type.data.replace("_", " ").title()} has been submitted successfully.',
            notification_type='facility_request',
            priority='normal',
            related_id=facility_req.id
        )
        
        # Notify admins
        try:
            admin_users = User.query.filter_by(is_active=True).all()
            for user in admin_users:
                NotificationManager.create_admin_notification(
                    user_id=user.id,
                    title=f"New Facility Request - {form.facility_type.data.replace('_', ' ').title()}",
                    message=f"A new facility request was submitted by {current_user.get_full_name()}.",
                    notification_type='facility_request',
                    priority='high'
                )
        except Exception:
            pass
        
        flash('Your facility request has been submitted successfully. You will be notified once it is reviewed.', 'success')
        return redirect(url_for('citizen.facility_request'))
    
    return render_template('citizen/facility_request.html', title='Request Government Facility', form=form)

@bp.route('/my-facility-requests')
@login_required
def my_facility_requests():
    """Legacy URL: facility list page removed; send users to the dashboard."""
    return redirect(url_for('citizen.dashboard'))

@bp.route('/facility-request/<int:request_id>')
@login_required
def view_facility_request(request_id):
    """View facility request details"""
    facility_req = FacilityRequest.query.get_or_404(request_id)
    
    # Ensure the request belongs to the current user
    if facility_req.citizen_id != current_user.id:
        flash('You do not have permission to view this request.', 'error')
        return redirect(url_for('citizen.dashboard'))
    
    return render_template('citizen/view_facility_request.html', title='Facility Request Details', request=facility_req)

# Vehicle/Ambulance Request Routes
@bp.route('/vehicle-request', methods=['GET', 'POST'])
@login_required
def vehicle_request():
    """Request for government vehicle/ambulance"""
    form = VehicleRequestForm()
    
    # Pre-fill with citizen information
    if request.method == 'GET':
        form.requester_name.data = current_user.get_full_name()
        form.contact_number.data = current_user.phone_number or ''
    
    if form.validate_on_submit():
        # Handle file uploads
        request_letter_filename = None
        indigency_cert_filename = None
        
        # Use absolute path from app root
        upload_path = os.path.join(current_app.root_path, 'static', 'uploads', 'vehicle_requests')
        os.makedirs(upload_path, exist_ok=True)
        
        file = form.request_letter.data
        if file and hasattr(file, 'filename') and file.filename:
            filename = secure_filename(file.filename)
            if filename and filename.strip():  # Ensure filename is not empty
                timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                request_letter_filename = f"letter_{timestamp}_{filename}"
                file.save(os.path.join(upload_path, request_letter_filename))
        
        file = form.indigency_cert.data
        if file and hasattr(file, 'filename') and file.filename:
            filename = secure_filename(file.filename)
            if filename and filename.strip():  # Ensure filename is not empty
                timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                indigency_cert_filename = f"indigency_{timestamp}_{filename}"
                file.save(os.path.join(upload_path, indigency_cert_filename))
        
        vehicle_req = VehicleRequest(
            citizen_id=current_user.id,
            requester_name=form.requester_name.data,
            contact_number=form.contact_number.data,
            vehicle_type=form.vehicle_type.data,
            patient_name=form.patient_name.data,
            illness_description=form.illness_description.data,
            destination=form.destination.data,
            purpose=form.purpose.data,
            requested_date=form.requested_date.data,
            requested_time=form.requested_time.data,
            request_letter_filename=request_letter_filename,
            indigency_cert_filename=indigency_cert_filename
        )
        db.session.add(vehicle_req)
        db.session.commit()
        
        # Create notifications
        NotificationManager.create_notification(
            citizen_id=current_user.id,
            title='Vehicle Request Submitted',
            message=f'Your request for {form.vehicle_type.data.replace("_", " ").title()} has been submitted successfully.',
            notification_type='vehicle_request',
            priority='normal',
            related_id=vehicle_req.id
        )
        
        # Notify admins
        try:
            admin_users = User.query.filter_by(is_active=True).all()
            for user in admin_users:
                NotificationManager.create_admin_notification(
                    user_id=user.id,
                    title=f"New Vehicle Request - {form.vehicle_type.data.replace('_', ' ').title()}",
                    message=f"A new vehicle request was submitted by {current_user.get_full_name()}.",
                    notification_type='vehicle_request',
                    priority='high' if form.vehicle_type.data == 'ambulance' else 'normal'
                )
        except Exception:
            pass
        
        flash('Your vehicle request has been submitted successfully. You will be notified once it is reviewed.', 'success')
        return redirect(url_for('citizen.vehicle_request'))
    
    return render_template('citizen/vehicle_request.html', title='Request Government Vehicle/Ambulance', form=form)

@bp.route('/my-vehicle-requests')
@login_required
def my_vehicle_requests():
    """View citizen's vehicle requests"""
    vehicle_requests = VehicleRequest.query.filter_by(citizen_id=current_user.id).order_by(VehicleRequest.submitted_date.desc()).all()
    return render_template('citizen/my_vehicle_requests.html', title='My Vehicle Requests', requests=vehicle_requests)

@bp.route('/vehicle-request/<int:request_id>')
@login_required
def view_vehicle_request(request_id):
    """View vehicle request details"""
    vehicle_req = VehicleRequest.query.get_or_404(request_id)
    
    # Ensure the request belongs to the current user
    if vehicle_req.citizen_id != current_user.id:
        flash('You do not have permission to view this request.', 'error')
        return redirect(url_for('citizen.my_vehicle_requests'))
    
    return render_template('citizen/view_vehicle_request.html', title='Vehicle Request Details', request=vehicle_req)

# Mayor's Clearance Routes
@bp.route('/mayors-clearance', methods=['GET', 'POST'])
@login_required
def mayors_clearance():
    """Request Mayor's Clearance"""
    form = MayorsClearanceForm()
    
    # Pre-fill with citizen information
    if request.method == 'GET':
        form.requester_name.data = current_user.get_full_name()
        form.contact_number.data = current_user.phone_number or ''
    
    if form.validate_on_submit():
        # Handle file uploads
        upload_path = os.path.join(current_app.root_path, 'static', 'uploads', 'mayors_clearance')
        os.makedirs(upload_path, exist_ok=True)
        
        police_clearance_filename = None
        barangay_clearance_filename = None
        official_receipt_filename = None
        
        # Upload Police Clearance
        file = form.police_clearance.data
        if file and hasattr(file, 'filename') and file.filename:
            filename = secure_filename(file.filename)
            if filename and filename.strip():
                timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                police_clearance_filename = f"police_{timestamp}_{filename}"
                file.save(os.path.join(upload_path, police_clearance_filename))
        
        # Upload Barangay Clearance
        file = form.barangay_clearance.data
        if file and hasattr(file, 'filename') and file.filename:
            filename = secure_filename(file.filename)
            if filename and filename.strip():
                timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                barangay_clearance_filename = f"barangay_{timestamp}_{filename}"
                file.save(os.path.join(upload_path, barangay_clearance_filename))
        
        # Upload Official Receipt
        file = form.official_receipt.data
        if file and hasattr(file, 'filename') and file.filename:
            filename = secure_filename(file.filename)
            if filename and filename.strip():
                timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                official_receipt_filename = f"receipt_{timestamp}_{filename}"
                file.save(os.path.join(upload_path, official_receipt_filename))
        
        # Create Mayor's Clearance request
        clearance = MayorsClearance(
            citizen_id=current_user.id,
            requester_name=form.requester_name.data,
            contact_number=form.contact_number.data,
            purpose=form.purpose.data,
            police_clearance_filename=police_clearance_filename,
            barangay_clearance_filename=barangay_clearance_filename,
            official_receipt_filename=official_receipt_filename,
            status='submitted'
        )
        
        # Generate unique request ID
        clearance.request_id = clearance.generate_request_id()
        
        db.session.add(clearance)
        db.session.commit()
        
        # Create notifications
        NotificationManager.create_notification(
            citizen_id=current_user.id,
            title='Mayor\'s Clearance Request Submitted',
            message=f'Your Mayor\'s Clearance request (ID: {clearance.request_id}) has been submitted successfully.',
            notification_type='mayors_clearance',
            priority='normal',
            related_id=clearance.id
        )
        
        # Notify Secretary and Mayor/Admin
        try:
            secretaries = User.query.filter_by(role='secretary', is_active=True).all()
            admins = User.query.filter_by(role='municipal_admin', is_active=True).all()
            
            for user in secretaries + admins:
                NotificationManager.create_admin_notification(
                    user_id=user.id,
                    title=f'New Mayor\'s Clearance Request - {clearance.request_id}',
                    message=f'A new Mayor\'s Clearance request was submitted by {current_user.get_full_name()}.',
                    notification_type='mayors_clearance',
                    priority='high',
                    related_id=clearance.id
                )
        except Exception:
            pass
        
        flash('Your Mayor\'s Clearance request has been submitted successfully. Request ID: ' + clearance.request_id, 'success')
        return redirect(url_for('citizen.dashboard'))
    
    return render_template('citizen/mayors_clearance.html', title='Request Mayor\'s Clearance', form=form)

@bp.route('/mayors-clearance/<int:clearance_id>')
@login_required
def view_mayors_clearance(clearance_id):
    """View Mayor's Clearance request details"""
    clearance = MayorsClearance.query.get_or_404(clearance_id)
    
    # Ensure the request belongs to the current user
    if clearance.citizen_id != current_user.id:
        flash('You do not have permission to view this request.', 'error')
        return redirect(url_for('citizen.dashboard'))
    
    return render_template('citizen/view_mayors_clearance.html', title='Mayor\'s Clearance Details', clearance=clearance)

@bp.route('/my-marriage-applications')
@login_required
def my_marriage_applications():
    """View citizen's Marriage Applications"""
    try:
        applications = MarriageApplication.query.filter_by(citizen_id=current_user.id).order_by(MarriageApplication.submitted_date.desc()).all()
    except Exception:
        flash('Database migration required. Please run RUN_THIS_MIGRATION.sql in phpMyAdmin.', 'warning')
        applications = []
    return render_template('citizen/my_marriage_applications.html', title='My Marriage Applications', applications=applications)

@bp.route('/marriage-application/<int:application_id>', methods=['GET', 'POST'])
@login_required
def view_marriage_application(application_id):
    """View Marriage Application details; POST to upload Official Receipt when scheduled"""
    try:
        application = MarriageApplication.query.get_or_404(application_id)
    except Exception:
        flash('Database migration required. Please run RUN_THIS_MIGRATION.sql in phpMyAdmin.', 'error')
        return redirect(url_for('citizen.my_marriage_applications'))
    
    if application.citizen_id != current_user.id:
        flash('You do not have permission to view this application.', 'error')
        return redirect(url_for('citizen.my_marriage_applications'))
    
    receipt_form = MarriageReceiptUploadForm()
    if request.method == 'POST' and application.status == 'scheduled':
        if receipt_form.validate_on_submit():
            file = receipt_form.official_receipt.data
            if file and hasattr(file, 'filename') and file.filename:
                upload_path = os.path.join(current_app.root_path, 'static', 'uploads', 'marriage_applications')
                os.makedirs(upload_path, exist_ok=True)
                filename = secure_filename(file.filename)
                if filename and filename.strip():
                    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                    official_receipt_filename = f"receipt_{timestamp}_{filename}"
                    file.save(os.path.join(upload_path, official_receipt_filename))
                    application.official_receipt_filename = official_receipt_filename
                    db.session.commit()
                    flash('Official Receipt uploaded successfully. The office will verify your payment.', 'success')
                    return redirect(url_for('citizen.view_marriage_application', application_id=application.id))
        else:
            for field, errors in receipt_form.errors.items():
                for err in errors:
                    flash(err, 'error')
    
    return render_template('citizen/view_marriage_application.html', title='Marriage Application Details', application=application, receipt_form=receipt_form)

# Appointment Routes
# Removed my_appointments route - appointments are now shown in services_progress
# Redirect any attempts to access /appointments to services_progress
@bp.route('/appointments')
@login_required
def my_appointments_redirect():
    """Redirect appointments page to services progress"""
    return redirect(url_for('citizen.services_progress'))

@bp.route('/appointments/<int:appointment_id>')
@login_required
def view_appointment(appointment_id):
    """View appointment details"""
    appointment = Appointment.query.get_or_404(appointment_id)
    
    # Ensure the appointment belongs to the current user
    if appointment.citizen_id != current_user.id:
        flash('You do not have permission to view this appointment.', 'error')
        return redirect(url_for('citizen.services_progress'))
    
    return render_template('citizen/view_appointment.html', title='Appointment Details', appointment=appointment)

@bp.route('/appointments/<int:appointment_id>/cancel', methods=['POST'])
@login_required
def cancel_appointment(appointment_id):
    """Cancel an appointment"""
    appointment = Appointment.query.get_or_404(appointment_id)
    
    # Ensure the appointment belongs to the current user
    if appointment.citizen_id != current_user.id:
        flash('You do not have permission to cancel this appointment.', 'error')
        return redirect(url_for('citizen.services_progress'))
    
    # Check if appointment can be cancelled
    if not appointment.can_be_cancelled():
        flash('This appointment cannot be cancelled. Please contact the office directly.', 'error')
        return redirect(url_for('citizen.view_appointment', appointment_id=appointment_id))
    
    # Get cancellation reason from form
    cancellation_reason = request.form.get('cancellation_reason', 'Cancelled by citizen')
    
    # Update appointment
    appointment.status = 'cancelled'
    appointment.cancelled_date = datetime.utcnow()
    appointment.cancellation_reason = cancellation_reason
    db.session.commit()
    
    # Create notifications for citizen and office staff
    try:
        NotificationManager.create_appointment_notification(appointment, 'cancelled')
        NotificationManager.notify_office_staff_appointment_cancelled(appointment, cancelled_by_citizen=True)
    except Exception as e:
        from flask import current_app
        current_app.logger.warning(f"Failed to create notification for appointment {appointment.id}: {str(e)}")
    
    flash('Appointment cancelled successfully.', 'success')
    return redirect(url_for('citizen.services_progress'))
