from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.users import bp
from app.models import User, db

@bp.route('/profile')
@login_required
def profile():
    # Choose template based on user role
    if current_user.role == 'municipal_admin':
        template = 'users/profile_municipal_admin.html'
    elif current_user.role == 'system_admin':
        template = 'users/profile_system_admin.html'
    elif current_user.role == 'mho_staff':
        template = 'users/profile_mho_staff.html'
    else:
        template = 'users/profile.html'
    
    return render_template(template, title='Profile')

@bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    from app.forms import ChangePasswordForm
    form = ChangePasswordForm()
    
    if form.validate_on_submit():
        if current_user.check_password(form.current_password.data):
            current_user.set_password(form.new_password.data)
            db.session.commit()
            flash('Your password has been changed successfully.', 'success')
            return redirect(url_for('users.profile'))
        else:
            flash('Current password is incorrect.', 'danger')
    
    # Choose template based on user role
    if current_user.role == 'municipal_admin':
        template = 'users/change_password_municipal_admin.html'
    elif current_user.role == 'system_admin':
        template = 'users/change_password_system_admin.html'
    elif current_user.role == 'mho_staff':
        template = 'users/change_password_mho_staff.html'
    else:
        template = 'users/change_password.html'
    
    return render_template(template, title='Change Password', form=form)

@bp.route('/edit-profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    from app.forms import ProfileForm
    form = ProfileForm(obj=current_user)
    
    if form.validate_on_submit():
        current_user.first_name = form.first_name.data
        current_user.last_name = form.last_name.data
        current_user.email = form.email.data
        db.session.commit()
        flash('Your profile has been updated successfully.', 'success')
        return redirect(url_for('users.profile'))
    
    # Choose template based on user role
    if current_user.role == 'municipal_admin':
        template = 'users/edit_profile_municipal_admin.html'
    elif current_user.role == 'system_admin':
        template = 'users/edit_profile_system_admin.html'
    elif current_user.role == 'mho_staff':
        template = 'users/edit_profile_mho_staff.html'
    else:
        template = 'users/edit_profile.html'
    
    return render_template(template, title='Edit Profile', form=form)
