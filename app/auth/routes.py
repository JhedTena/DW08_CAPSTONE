from flask import render_template, redirect, url_for, flash, request, current_app, session
from flask_login import login_user, logout_user, current_user
from werkzeug.urls import url_parse
from app.auth import bp
from app.models import User, Citizen
from app.forms import LoginForm, ForgotPasswordForm, ResetCodeForm, ResetPasswordForm, UnifiedLoginForm
from app.utils.email import send_password_reset_email
from datetime import datetime

@bp.route('/login', methods=['GET', 'POST'])
def login():
    """Main unified login route for the entire system"""
    if current_user.is_authenticated:
        # Redirect based on user type
        if current_user.__class__.__name__ == 'User':  # Admin user
            # Route to appropriate dashboard based on role
            if current_user.role == 'system_admin':
                return redirect(url_for('system_admin.dashboard'))
            elif current_user.role == 'municipal_admin':
                return redirect(url_for('municipal_admin.dashboard'))
            elif current_user.role == 'secretary':
                return redirect(url_for('secretary.dashboard'))
            elif current_user.role == 'mho_staff':
                return redirect(url_for('mho_staff.dashboard'))
            else:
                return redirect(url_for('admin.dashboard'))
        else:  # Citizen user
            return redirect(url_for('chatbot.chat_page'))
    
    form = UnifiedLoginForm()
    if form.validate_on_submit():
        email_or_username = form.email.data.strip()
        password = form.password.data
        
        # Determine if it's an email or username
        if '@' in email_or_username:
            # Try citizen login
            citizen = Citizen.find_by_email(email_or_username)
            if citizen and citizen.check_password(password):
                if not citizen.is_active:
                    flash('Your account has been deactivated. Please contact the administrator.', 'warning')
                    return redirect(url_for('auth.login'))
                
                # Check email verification
                if not citizen.email_verified:
                    flash('Please verify your email address before logging in. Check your email for the confirmation code.', 'warning')
                    return redirect(url_for('citizen.verify_email_code', email=citizen.email))
                
                # Note: Admin verification is no longer required - citizens are auto-verified upon registration
                
                login_user(citizen, remember=form.remember_me.data)
                citizen.last_login = datetime.utcnow()
                citizen.save()
                
                next_page = request.args.get('next')
                if not next_page or url_parse(next_page).netloc != '':
                    next_page = url_for('chatbot.chat_page')
                
                flash(f'Welcome back, {citizen.get_full_name()}!', 'success')
                return redirect(next_page)
        else:
            # Try admin login
            user = User.find_by_username(email_or_username)
            if user and user.check_password(password):
                if not user.is_active:
                    flash('Account is deactivated. Please contact administrator.', 'warning')
                    return redirect(url_for('auth.login'))
                
                login_user(user, remember=form.remember_me.data)
                user.last_login = datetime.utcnow()
                user.save()
                
                next_page = request.args.get('next')
                if not next_page or url_parse(next_page).netloc != '':
                    # Route to appropriate dashboard based on role
                    if user.role == 'system_admin':
                        next_page = url_for('system_admin.dashboard')
                    elif user.role == 'municipal_admin':
                        next_page = url_for('municipal_admin.dashboard')
                    elif user.role == 'secretary':
                        next_page = url_for('secretary.dashboard')
                    elif user.role == 'mho_staff':
                        next_page = url_for('mho_staff.dashboard')
                    else:
                        next_page = url_for('admin.dashboard')
                
                flash(f'Welcome back, {user.first_name or user.username}!', 'success')
                return redirect(next_page)
        
        # If we get here, login failed
        flash('Invalid email/username or password', 'danger')
        return redirect(url_for('auth.login'))
    
    return render_template('auth/login.html', title='Sign In', form=form)

@bp.route('/logout')
def logout():
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('auth.login'))

@bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        # Redirect based on user type
        if current_user.__class__.__name__ == 'User':  # Admin user
            # Route to appropriate dashboard based on role
            if current_user.role == 'system_admin':
                return redirect(url_for('system_admin.dashboard'))
            elif current_user.role == 'municipal_admin':
                return redirect(url_for('municipal_admin.dashboard'))
            elif current_user.role == 'secretary':
                return redirect(url_for('secretary.dashboard'))
            elif current_user.role == 'mho_staff':
                return redirect(url_for('mho_staff.dashboard'))
            else:
                return redirect(url_for('admin.dashboard'))
        else:  # Citizen user
            return redirect(url_for('chatbot.chat_page'))
    
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        value = form.email.data.strip()
        # Staff: try email and username (case-insensitive). Citizens: email only.
        account = None
        account_type = None  # 'user' or 'citizen'
        if '@' in value:
            account = User.find_by_email_insensitive(value) or User.find_by_username_insensitive(value)
            if account:
                account_type = 'user'
            else:
                account = Citizen.find_by_email_insensitive(value)
                if account:
                    account_type = 'citizen'
        else:
            account = User.find_by_username_insensitive(value) or User.find_by_email_insensitive(value)
            account_type = 'user' if account else None
        if account and getattr(account, 'is_active', True):
            code = account.generate_reset_code()
            account.save()
            email_to_send = account.email
            user_type_email = 'admin' if account_type == 'user' else 'citizen'
            try:
                send_password_reset_email(email_to_send, code, user_type_email)
                flash('A 6-digit reset code has been sent to your email (Zoho Mail).', 'info')
                session['reset_account_type'] = account_type
                session.permanent = False
                return redirect(url_for('auth.enter_reset_code', email=email_to_send))
            except Exception as e:
                flash('Error sending email. Please try again later.', 'danger')
                current_app.logger.error(f'Email error: {e}')
        else:
            flash('No active account found with that email or username.', 'warning')
    return render_template('auth/forgot_password.html', title='Forgot Password', form=form)


@bp.route('/enter-reset-code', methods=['GET', 'POST'])
def enter_reset_code():
    if current_user.is_authenticated:
        if current_user.__class__.__name__ == 'User':
            if current_user.role == 'system_admin':
                return redirect(url_for('system_admin.dashboard'))
            elif current_user.role == 'municipal_admin':
                return redirect(url_for('municipal_admin.dashboard'))
            elif current_user.role == 'secretary':
                return redirect(url_for('secretary.dashboard'))
            elif current_user.role == 'mho_staff':
                return redirect(url_for('mho_staff.dashboard'))
            else:
                return redirect(url_for('admin.dashboard'))
        else:
            return redirect(url_for('chatbot.chat_page'))
    email = request.args.get('email', '')
    form = ResetCodeForm()
    if request.method == 'GET' and email:
        form.email.data = email
    if form.validate_on_submit():
        email_val = form.email.data.strip()
        code_val = form.code.data.strip()
        user = User.find_by_email_and_reset_code(email_val, code_val)
        if user:
            session['reset_user_id'] = user.id
            session.pop('reset_citizen_id', None)
            session.pop('reset_account_type', None)
            session.permanent = False
            return redirect(url_for('auth.reset_password'))
        citizen = Citizen.find_by_email_and_reset_code(email_val, code_val)
        if citizen:
            session['reset_citizen_id'] = citizen.id
            session.pop('reset_user_id', None)
            session['reset_account_type'] = 'citizen'
            session.permanent = False
            return redirect(url_for('auth.reset_password'))
        flash('Invalid or expired code. Please check the code and try again, or request a new one.', 'danger')
    return render_template('auth/enter_reset_code.html', title='Enter Reset Code', form=form)


@bp.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    if current_user.is_authenticated:
        # Redirect based on user type
        if current_user.__class__.__name__ == 'User':  # Admin user
            # Route to appropriate dashboard based on role
            if current_user.role == 'system_admin':
                return redirect(url_for('system_admin.dashboard'))
            elif current_user.role == 'municipal_admin':
                return redirect(url_for('municipal_admin.dashboard'))
            elif current_user.role == 'secretary':
                return redirect(url_for('secretary.dashboard'))
            elif current_user.role == 'mho_staff':
                return redirect(url_for('mho_staff.dashboard'))
            else:
                return redirect(url_for('admin.dashboard'))
        else:
            return redirect(url_for('chatbot.chat_page'))
    user_id = session.get('reset_user_id')
    citizen_id = session.get('reset_citizen_id')
    if user_id:
        account = User.query.get(user_id)
    elif citizen_id:
        account = Citizen.query.get(citizen_id)
    else:
        flash('Please enter your reset code first.', 'info')
        return redirect(url_for('auth.enter_reset_code'))
    if not account or not account.is_reset_token_valid():
        session.pop('reset_user_id', None)
        session.pop('reset_citizen_id', None)
        session.pop('reset_account_type', None)
        flash('Session expired or invalid. Please request a new reset code.', 'danger')
        return redirect(url_for('auth.forgot_password'))
    form = ResetPasswordForm()
    if form.validate_on_submit():
        account.set_password(form.password.data)
        account.clear_reset_token()
        account.save()
        session.pop('reset_user_id', None)
        session.pop('reset_citizen_id', None)
        session.pop('reset_account_type', None)
        flash('Your password has been reset successfully. You can now log in.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/reset_password.html', title='Reset Password', form=form)

