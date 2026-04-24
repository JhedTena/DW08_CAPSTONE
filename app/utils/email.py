from flask import current_app, render_template
from flask_mail import Message
from app import mail
import os

def _send_message_via_configured_smtp(msg):
    """Send EmailMessage via SMTP using app config."""
    import smtplib

    sender = (current_app.config.get('MAIL_USERNAME') or '').strip()
    password = (current_app.config.get('MAIL_PASSWORD') or '').strip()
    if not sender or not password:
        current_app.logger.error(
            "Mail not configured: set MAIL_USERNAME and MAIL_PASSWORD."
        )
        return False

    smtp_host = (current_app.config.get('MAIL_SERVER') or 'smtp.zoho.com').strip()
    smtp_port = int(current_app.config.get('MAIL_PORT', 587))
    use_tls = current_app.config.get('MAIL_USE_TLS', True)
    # Keep SMTP attempts short so web requests do not hit Gunicorn worker timeout.
    timeout = int(current_app.config.get('MAIL_TIMEOUT', 8))
    max_attempts = int(current_app.config.get('MAIL_MAX_ATTEMPTS', 1))

    attempts = [(smtp_port, bool(use_tls))]
    if smtp_port != 587:
        attempts.append((587, True))
    if smtp_port != 465:
        attempts.append((465, False))
    attempts = attempts[:max(1, max_attempts)]

    last_error = None
    for port, tls_mode in attempts:
        try:
            if tls_mode:
                with smtplib.SMTP(smtp_host, port, timeout=timeout) as server:
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
                    server.login(sender, password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP_SSL(smtp_host, port, timeout=timeout) as server:
                    server.login(sender, password)
                    server.send_message(msg)
            return True
        except Exception as e:
            last_error = e
            current_app.logger.warning(
                f"SMTP attempt failed host={smtp_host} port={port} tls={tls_mode}: {e}"
            )

    current_app.logger.error(f"SMTP send failed after all attempts: {last_error}")
    return False

def send_password_reset_email(email, code, user_type='admin'):
    """Send password reset code to user or citizen. Uses Zoho SMTP when configured (same as confirmation code)."""
    from email.message import EmailMessage
    from smtplib import SMTPAuthenticationError, SMTPException

    try:
        # Email content: send code instead of link
        if user_type == 'citizen':
            subject = "Password Reset Code - Nagcarlan Municipality Portal"
            body = f"""Hello,

You have requested to reset your password for the Nagcarlan Municipality Portal.

Your password reset code is:

{code}

Enter this code on the reset password page to set a new password.

If you did not request this password reset, please ignore this email.

This code will expire in 15 minutes.

Best regards,
Nagcarlan Municipality Portal Team"""
        else:
            subject = "Password Reset Code - Municipality of Nagcarlan"
            body = f"""Hello,

You have requested to reset your password for the Municipality of Nagcarlan E-NAGBot.

Your password reset code is:

{code}

Enter this code on the reset password page to set a new password.

If you did not request this password reset, please ignore this email.

This code will expire in 15 minutes.

Best regards,
Municipality of Nagcarlan Administration Team"""

        sender = current_app.config.get('MAIL_USERNAME')
        password = current_app.config.get('MAIL_PASSWORD')
        if not sender or not password:
            current_app.logger.error(
                "Mail not configured for password reset: set MAIL_USERNAME and MAIL_PASSWORD in .env (e.g. Zoho)."
            )
            return False

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = sender
        msg["To"] = email
        msg.set_content(body)

        current_app.logger.info(f"Sending password reset email to {msg['To']} via configured SMTP")
        sent = _send_message_via_configured_smtp(msg)
        if sent:
            current_app.logger.info("Password reset email sent successfully")
        return sent

    except SMTPAuthenticationError as e:
        current_app.logger.error(f"Password reset email: Zoho auth failed. Use App Password. {e}")
        return False
    except SMTPException as e:
        current_app.logger.error(f"Password reset email SMTP error: {e}")
        return False
    except Exception as e:
        current_app.logger.error(f"Failed to send password reset email: {e}")
        return False

def send_welcome_email(user, user_type='admin'):
    """Send welcome email to new user or citizen"""
    try:
        if user_type == 'citizen':
            subject = "Welcome to Nagcarlan Municipality Portal"
            body = f"""
            Hello {user.first_name or 'Citizen'},

            Welcome to the Nagcarlan Municipality Portal!

            Your account has been created successfully with the following details:
            Valid ID: {user.valid_id_type.replace('_', ' ').title()} - {user.valid_id_number}
            Email: {user.email}
            Full Name: {user.get_full_name()}

            Your account is currently pending verification. You will be able to log in once an administrator verifies your account.

            Best regards,
            Nagcarlan Municipality Portal Team
            """
        else:
            subject = "Welcome to Municipality of Nagcarlan E-NAGBot"
            body = f"""
            Hello {user.first_name or user.username},

            Welcome to the Municipality of Nagcarlan E-NAGBot!

            Your account has been created successfully with the following details:
            Username: {user.username}
            Email: {user.email}
            Role: {user.role}

            You can now log in to access the admin dashboard.

            Best regards,
            Municipality of Nagcarlan Administration Team
            """
        
        msg = Message(
            subject=subject,
            recipients=[user.email],
            body=body,
            sender=current_app.config.get('MAIL_DEFAULT_SENDER', 'noreply@nagcarlan.gov.ph')
        )
        
        mail.send(msg)
        return True
        
    except Exception as e:
        current_app.logger.error(f"Failed to send welcome email: {e}")
        return False

def send_citizen_verification_email(citizen):
    """Send verification email to citizen when account is verified"""
    try:
        subject = "Account Verified - Nagcarlan Municipality Portal"
        body = f"""
        Hello {citizen.first_name or 'Citizen'},

        Great news! Your account has been verified by our administration team.

        You can now log in to the Nagcarlan Municipality Portal using your email address and password.

        Valid ID: {citizen.valid_id_type.replace('_', ' ').title()} - {citizen.valid_id_number}
        Email: {citizen.email}

        Thank you for your patience during the verification process.

        Best regards,
        Nagcarlan Municipality Portal Team
        """
        
        msg = Message(
            subject=subject,
            recipients=[citizen.email],
            body=body,
            sender=current_app.config.get('MAIL_DEFAULT_SENDER', 'noreply@nagcarlan.gov.ph')
        )
        
        mail.send(msg)
        return True
        
    except Exception as e:
        current_app.logger.error(f"Failed to send verification email: {e}")
        return False

def send_email_verification_email(citizen, token):
    """Send email verification email to citizen"""
    try:
        verification_url = f"{current_app.config.get('BASE_URL', 'http://localhost:5000')}/citizen/verify-email/{token}"
        
        subject = "Verify Your Email - Nagcarlan Municipality Portal"
        body = f"""
        Hello {citizen.first_name or 'Citizen'},

        Thank you for registering with the Nagcarlan Municipality Portal!

        To complete your registration, please verify your email address by clicking the link below:
        {verification_url}

        If you did not create an account with us, please ignore this email.

        This verification link will expire in 24 hours.

        Best regards,
        Nagcarlan Municipality Portal Team
        """
        
        msg = Message(
            subject=subject,
            recipients=[citizen.email],
            body=body,
            sender=current_app.config.get('MAIL_DEFAULT_SENDER', 'noreply@nagcarlan.gov.ph')
        )
        
        mail.send(msg)
        return True
        
    except Exception as e:
        current_app.logger.error(f"Failed to send email verification: {e}")
        return False

def send_confirmation_code_email(citizen, code):
    """Send confirmation code email to citizen via Zoho Mail using direct SMTP_SSL"""
    from email.message import EmailMessage
    from smtplib import SMTPAuthenticationError, SMTPException
    
    try:
        # Get Zoho Mail configuration - no hardcoded credentials; require env in production
        sender = current_app.config.get('MAIL_USERNAME')
        password = current_app.config.get('MAIL_PASSWORD')
        recipient = citizen.email
        
        if not sender or not password:
            current_app.logger.error(
                "Zoho Mail not configured: set MAIL_USERNAME and MAIL_PASSWORD in .env. "
                "Do not hardcode credentials in code."
            )
            return False
        
        current_app.logger.info(f"Attempting to send confirmation code to {recipient} via Zoho Mail")
        current_app.logger.info(f"Using sender: {sender}")
        
        # Create email message
        msg = EmailMessage()
        msg["Subject"] = "Email Confirmation Code - Nagcarlan Municipality Portal"
        msg["From"] = sender
        msg["To"] = recipient
        
        email_body = f"""Hello {citizen.first_name or 'Citizen'},

Thank you for registering with the Nagcarlan Municipality Portal!

Your email confirmation code is:

{code}

Please enter this code on the verification page to complete your registration.

This code will expire in 15 minutes.

If you did not create an account, please ignore this email.

Best regards,
Nagcarlan Municipality Portal Team"""
        
        msg.set_content(email_body)
        
        # Send email using configured SMTP settings
        try:
            current_app.logger.info("Connecting via configured SMTP settings...")
            sent = _send_message_via_configured_smtp(msg)
            if sent:
                current_app.logger.info(f"Confirmation code email sent successfully to {recipient}")
                return True
            return False
        except SMTPAuthenticationError as auth_error:
            error_msg = f"Zoho Mail authentication failed. Please check your email and password. Error: {str(auth_error)}"
            current_app.logger.error(error_msg)
            current_app.logger.error("Make sure you're using an App Password, not your regular password")
            return False
        except SMTPException as smtp_error:
            error_msg = f"SMTP error while sending email: {str(smtp_error)}"
            current_app.logger.error(error_msg)
            return False
        except Exception as conn_error:
            error_msg = f"Connection error: {str(conn_error)}"
            current_app.logger.error(error_msg)
            current_app.logger.error("Check your internet connection and Zoho Mail server status")
            return False
        
    except Exception as e:
        error_msg = f"Failed to send confirmation code email to {citizen.email}: {str(e)}"
        current_app.logger.error(error_msg)
        current_app.logger.exception(e)  # Log full traceback
        return False

def send_mho_service_alert_email(mho_staff, request_type, citizen_name, details, request_id):
    """Send email notification to MHO staff about approved service requests using Zoho Mail"""
    from email.message import EmailMessage
    
    try:
        # Get Zoho Mail configuration - no hardcoded credentials
        sender = current_app.config.get('MAIL_USERNAME')
        password = current_app.config.get('MAIL_PASSWORD')
        recipient = mho_staff.email
        
        if not sender or not password or not recipient:
            current_app.logger.error(
                "Mail or recipient not configured: set MAIL_USERNAME and MAIL_PASSWORD in .env."
            )
            return False
        
        # Create email content based on request type
        if request_type == 'vehicle_request':
            subject = f"🚨 URGENT: Vehicle Request Approved - Action Required"
            if 'ambulance' in details.lower():
                priority_text = "URGENT - Ambulance Request"
            else:
                priority_text = "Vehicle Request"
            
            body = f"""Hello {mho_staff.first_name or 'MHO Staff'},

A vehicle request has been approved and requires your attention.

{priority_text}

Citizen: {citizen_name}
Details: {details}
Request ID: {request_id}

Please log in to the system to schedule and coordinate this service request.

Best regards,
Nagcarlan Municipality Portal"""
        else:
            subject = f"Service Request Approved - Action Required"
            body = f"""Hello {mho_staff.first_name or 'MHO Staff'},

A service request has been approved and requires your attention.

Request Type: {request_type.replace('_', ' ').title()}
Citizen: {citizen_name}
Details: {details}
Request ID: {request_id}

Please log in to the system to schedule and coordinate this service request.

Best regards,
Nagcarlan Municipality Portal"""
        
        # Create email message
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = sender
        msg["To"] = recipient
        msg.set_content(body)
        
        sent = _send_message_via_configured_smtp(msg)
        if sent:
            current_app.logger.info(f"MHO service alert email sent successfully to {recipient}")
        return sent
        
    except Exception as e:
        error_msg = f"Failed to send MHO service alert email to {mho_staff.email}: {str(e)}"
        current_app.logger.error(error_msg)
        current_app.logger.exception(e)  # Log full traceback
        return False