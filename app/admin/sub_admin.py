from flask import render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from app.admin import bp
from app.models import Citizen, Complaint, User, db, FacilityRequest, VehicleRequest
from app.forms import CitizenApprovalForm, RolePromotionForm, FacilityRequestActionForm, VehicleRequestActionForm
from app.utils.decorators import admin_required
from app.utils.email import send_citizen_verification_email
from datetime import datetime

@bp.route('/citizens/pending')
@admin_required
def pending_citizens():
    """View pending citizen registrations - accessible by both admin and sub-admin"""
    citizens = Citizen.query.filter_by(is_verified=False).order_by(Citizen.created_at.desc()).all()
    return render_template('admin/pending_citizens.html', title='Pending Citizen Verification', citizens=citizens)

@bp.route('/citizens/approve/<int:citizen_id>', methods=['GET', 'POST'])
@admin_required
def approve_citizen(citizen_id):
    """Approve citizen registration - accessible by both admin and sub-admin"""
    citizen = Citizen.query.get_or_404(citizen_id)
    
    if citizen.is_verified:
        flash('This citizen is already verified.', 'info')
        return redirect(url_for('admin.pending_citizens'))
    
    form = CitizenApprovalForm()
    
    if form.validate_on_submit():
        if form.action.data == 'approve':
            citizen.is_verified = True
            if hasattr(citizen, 'verification_status'):
                citizen.verification_status = 'verified'
            citizen.verification_date = datetime.utcnow()
            citizen.verified_by = current_user.id
            
            # Send verification email
            try:
                send_citizen_verification_email(citizen)
                flash(f'Citizen {citizen.get_full_name()} has been approved successfully. Verification email sent.', 'success')
            except Exception as e:
                flash(f'Citizen {citizen.get_full_name()} has been approved successfully, but verification email failed to send.', 'warning')
                current_app.logger.error(f'Email error: {e}')
        else:
            # Reject citizen
            citizen.is_active = False
            if hasattr(citizen, 'verification_status'):
                citizen.verification_status = 'rejected'
            if hasattr(citizen, 'account_status'):
                citizen.account_status = 'inactive'
            flash(f'Citizen {citizen.get_full_name()} has been rejected.', 'warning')
        
        db.session.commit()
        return redirect(url_for('admin.pending_citizens'))
    
    return render_template('admin/citizen_approval.html', title='Citizen Approval', form=form, citizen=citizen)

@bp.route('/citizens')
@admin_required
def citizens():
    """View all citizens - accessible by both admin and sub-admin"""
    # Get filter parameter
    filter_type = request.args.get('filter', 'all')
    
    if filter_type == 'archived':
        citizens = Citizen.query.filter_by(is_archived=True).order_by(Citizen.created_at.desc()).all()
        title = 'Archived Citizens'
    elif filter_type == 'pending':
        citizens = Citizen.query.filter_by(is_verified=False, is_archived=False).order_by(Citizen.created_at.desc()).all()
        title = 'Pending Citizen Verification'
    elif filter_type == 'active':
        citizens = Citizen.query.filter_by(is_active=True, is_verified=True, is_archived=False).order_by(Citizen.created_at.desc()).all()
        title = 'Active Citizens'
    else:  # 'all'
        citizens = Citizen.query.filter_by(is_archived=False).order_by(Citizen.created_at.desc()).all()
        title = 'Citizen Management'
    
    # Get counts for different categories
    total_citizens = Citizen.query.filter_by(is_archived=False).count()
    pending_citizens = Citizen.query.filter_by(is_verified=False, is_archived=False).count()
    active_citizens = Citizen.query.filter_by(is_active=True, is_verified=True, is_archived=False).count()
    inactive_citizens = Citizen.query.filter_by(is_active=False, is_archived=False).count()
    archived_citizens = Citizen.query.filter_by(is_archived=True).count()
    
    return render_template('admin/citizens.html', 
                         title=title,
                         citizens=citizens, 
                         pending_citizens=pending_citizens,
                         total_citizens=total_citizens,
                         active_citizens=active_citizens,
                         inactive_citizens=inactive_citizens,
                         archived_citizens=archived_citizens,
                         current_filter=filter_type)

@bp.route('/citizens/view/<int:citizen_id>')
@admin_required
def view_citizen(citizen_id):
    """View citizen details - accessible by both admin and sub-admin"""
    try:
        # Get citizen with all relationships loaded
        citizen = Citizen.query.get_or_404(citizen_id)
        
        # Ensure relationships are loaded (lazy loading might cause issues)
        # This will trigger the relationships to be loaded if they exist
        _ = citizen.complaints
        
        return render_template('admin/view_citizen.html', title='Citizen Details', citizen=citizen)
    except Exception as e:
        current_app.logger.error(f"Error viewing citizen {citizen_id}: {e}")
        flash('Error loading citizen details. Please try again.', 'danger')
        return redirect(url_for('admin.citizens'))

@bp.route('/citizens/activate/<int:citizen_id>')
@admin_required
def activate_citizen(citizen_id):
    """Activate citizen - accessible by both admin and sub-admin"""
    citizen = Citizen.query.get_or_404(citizen_id)
    
    if citizen.is_active:
        flash('This citizen is already active.', 'info')
        return redirect(url_for('admin.citizens'))
    
    citizen.is_active = True
    db.session.commit()
    
    flash(f'Citizen {citizen.get_full_name()} has been activated successfully.', 'success')
    return redirect(url_for('admin.citizens'))

@bp.route('/citizens/deactivate/<int:citizen_id>')
@admin_required
def deactivate_citizen(citizen_id):
    """Deactivate citizen - accessible by both admin and sub-admin"""
    citizen = Citizen.query.get_or_404(citizen_id)
    
    if not citizen.is_active:
        flash('This citizen is already deactivated.', 'info')
        return redirect(url_for('admin.citizens'))
    
    citizen.is_active = False
    db.session.commit()
    
    flash(f'Citizen {citizen.get_full_name()} has been deactivated successfully.', 'success')
    return redirect(url_for('admin.citizens'))

# Citizen Promotion - Admin can promote citizens to sub-admin
@bp.route('/citizens/promote/<int:citizen_id>', methods=['GET', 'POST'])
@admin_required
def promote_citizen(citizen_id):
    """Promote citizen to sub-admin role - accessible by both admin and sub-admin"""
    citizen = Citizen.query.get_or_404(citizen_id)
    
    # Check if citizen is already a user
    existing_user = User.query.filter_by(email=citizen.email).first()
    
    if existing_user:
        flash('This citizen already has a user account.', 'info')
        return redirect(url_for('admin.view_citizen', citizen_id=citizen_id))
    
    form = RolePromotionForm()
    
    if form.validate_on_submit():
        # Create new user account for the citizen
        new_user = User(
            username=citizen.email.split('@')[0],  # Use email prefix as username
            email=citizen.email,
            first_name=citizen.first_name,
            last_name=citizen.last_name,
            role=form.new_role.data,
            is_active=True,
            created_at=datetime.utcnow()
        )
        
        # Set a default password (citizen will need to change it)
        new_user.set_password('changeme123')
        
        db.session.add(new_user)
        db.session.commit()
        
        flash(f'Citizen {citizen.get_full_name()} has been promoted to {form.new_role.data}. Default password: changeme123', 'success')
        return redirect(url_for('admin.view_citizen', citizen_id=citizen_id))
    
    return render_template('admin/promote_citizen.html', title='Promote Citizen', form=form, citizen=citizen)

# Citizen Unpromote - Remove sub-admin role from citizen
@bp.route('/citizens/unpromote/<int:citizen_id>')
@admin_required
def unpromote_citizen(citizen_id):
    """Remove sub-admin role from citizen - accessible by both admin and sub-admin"""
    citizen = Citizen.query.get_or_404(citizen_id)
    
    # Check if citizen has a user account
    existing_user = User.query.filter_by(email=citizen.email).first()
    
    if not existing_user:
        flash('This citizen does not have a user account to unpromote.', 'info')
        return redirect(url_for('admin.view_citizen', citizen_id=citizen_id))
    
    # Remove the user account
    db.session.delete(existing_user)
    db.session.commit()
    
    flash(f'Citizen {citizen.get_full_name()} has been unpromoted successfully. User account removed.', 'success')
    return redirect(url_for('admin.view_citizen', citizen_id=citizen_id))

# Citizen Archive (Soft Delete) - Move citizen to archive
@bp.route('/citizens/archive/<int:citizen_id>')
@admin_required
def archive_citizen(citizen_id):
    """Archive citizen (soft delete) - accessible by both admin and sub-admin"""
    citizen = Citizen.query.get_or_404(citizen_id)
    
    if citizen.is_archived:
        flash('This citizen is already archived.', 'info')
        return redirect(url_for('admin.view_citizen', citizen_id=citizen_id))
    
    # Archive the citizen (soft delete)
    citizen.is_archived = True
    citizen.is_active = False  # Also deactivate when archiving
    
    # If citizen has a user account, deactivate it too
    existing_user = User.query.filter_by(email=citizen.email).first()
    if existing_user:
        existing_user.is_active = False
    
    db.session.commit()
    
    flash(f'Citizen {citizen.get_full_name()} has been archived successfully.', 'success')
    return redirect(url_for('admin.citizens'))

# Citizen Restore - Restore citizen from archive
@bp.route('/citizens/restore/<int:citizen_id>')
@admin_required
def restore_citizen(citizen_id):
    """Restore citizen from archive - accessible by both admin and sub-admin"""
    citizen = Citizen.query.get_or_404(citizen_id)
    
    if not citizen.is_archived:
        flash('This citizen is not archived.', 'info')
        return redirect(url_for('admin.view_citizen', citizen_id=citizen_id))
    
    # Restore the citizen
    citizen.is_archived = False
    citizen.is_active = True
    
    # If citizen has a user account, reactivate it too
    existing_user = User.query.filter_by(email=citizen.email).first()
    if existing_user:
        existing_user.is_active = True
    
    db.session.commit()
    
    flash(f'Citizen {citizen.get_full_name()} has been restored successfully.', 'success')
    return redirect(url_for('admin.view_citizen', citizen_id=citizen_id))

# Citizen Hard Delete - Permanently delete archived citizen
@bp.route('/citizens/delete/<int:citizen_id>')
@admin_required
def delete_citizen(citizen_id):
    """Permanently delete archived citizen - accessible by both admin and sub-admin"""
    citizen = Citizen.query.get_or_404(citizen_id)
    
    if not citizen.is_archived:
        flash('Only archived citizens can be permanently deleted.', 'warning')
        return redirect(url_for('admin.view_citizen', citizen_id=citizen_id))
    
    # Check if citizen has any active services/records
    has_active_records = (
        citizen.complaints
    )
    
    if has_active_records:
        flash('Cannot delete citizen with active service records. Please archive instead.', 'warning')
        return redirect(url_for('admin.view_citizen', citizen_id=citizen_id))
    
    # Permanently delete the citizen
    db.session.delete(citizen)
    
    # Also delete the user account if it exists
    existing_user = User.query.filter_by(email=citizen.email).first()
    if existing_user:
        db.session.delete(existing_user)
    
    db.session.commit()
    
    flash(f'Citizen {citizen.get_full_name()} has been permanently deleted.', 'success')
    return redirect(url_for('admin.citizens'))

# All other routes (facility requests, vehicle requests, etc.) are handled in main admin routes.py
# to avoid duplication and route conflicts
