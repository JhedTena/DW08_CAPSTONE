from datetime import datetime
from app import db
from app.models import Notification, User, Citizen
from app.utils.email import send_mho_service_alert_email

class NotificationManager:
    """Utility class for managing notifications"""
    
    @staticmethod
    def create_notification(user_id=None, citizen_id=None, title="", message="", 
                          notification_type="system", priority="normal", related_id=None):
        """
        Create a new notification
        
        Args:
            user_id: ID of admin user (if None, citizen_id must be provided)
            citizen_id: ID of citizen user (if None, user_id must be provided)
            title: Notification title
            message: Notification message
            notification_type: Type of notification
            priority: Priority level (low, normal, high, urgent)
            related_id: ID of related request/complaint/etc.
        """
        if not user_id and not citizen_id:
            raise ValueError("Either user_id or citizen_id must be provided")
        
        notification = Notification(
            user_id=user_id,
            citizen_id=citizen_id,
            title=title,
            message=message,
            notification_type=notification_type,
            priority=priority,
            related_id=related_id
        )
        
        db.session.add(notification)
        db.session.commit()
        return notification
    
    
    @staticmethod
    def create_complaint_notification(citizen_id, complaint_type, status, complaint_id=None):
        """Create notification for complaint status changes"""
        title = f"Complaint Update - {complaint_type.title()}"
        
        if status == 'submitted':
            message = f"Your {complaint_type.replace('_', ' ')} complaint has been submitted and is under review."
            priority = "normal"
        elif status == 'under_investigation':
            message = f"Your {complaint_type.replace('_', ' ')} complaint is now under investigation."
            priority = "high"
        elif status == 'resolved':
            message = f"Your {complaint_type.replace('_', ' ')} complaint has been resolved."
            priority = "normal"
        elif status == 'closed':
            message = f"Your {complaint_type.replace('_', ' ')} complaint has been closed."
            priority = "normal"
        else:
            message = f"Your {complaint_type.replace('_', ' ')} complaint status has been updated to: {status}"
            priority = "normal"
        
        return NotificationManager.create_notification(
            citizen_id=citizen_id,
            title=title,
            message=message,
            notification_type="complaint",
            priority=priority,
            related_id=complaint_id
        )
    
    
    @staticmethod
    def create_admin_notification(user_id, title, message, notification_type="system", priority="normal", related_id=None):
        """Create notification for admin users"""
        return NotificationManager.create_notification(
            user_id=user_id,
            title=title,
            message=message,
            notification_type=notification_type,
            priority=priority,
            related_id=related_id
        )
    
    @staticmethod
    def create_system_notification(title, message, priority="normal"):
        """Create system-wide notification for all users"""
        # Get all active users and citizens
        users = User.query.filter_by(is_active=True).all()
        citizens = Citizen.query.filter_by(is_active=True, is_verified=True).all()
        
        notifications = []
        
        # Create notifications for admin users
        for user in users:
            notification = NotificationManager.create_notification(
                user_id=user.id,
                title=title,
                message=message,
                notification_type="system",
                priority=priority
            )
            notifications.append(notification)
        
        # Create notifications for verified citizens
        for citizen in citizens:
            notification = NotificationManager.create_notification(
                citizen_id=citizen.id,
                title=title,
                message=message,
                notification_type="system",
                priority=priority
            )
            notifications.append(notification)
        
        return notifications
    
    @staticmethod
    def get_user_notifications(user_id=None, citizen_id=None, limit=10, offset=0, unread_only=False):
        """Get notifications for a specific user (paginated)."""
        query = Notification.query.filter_by(is_active=True)

        if user_id:
            query = query.filter_by(user_id=user_id)
        elif citizen_id:
            query = query.filter_by(citizen_id=citizen_id)

        if unread_only:
            query = query.filter_by(is_read=False)

        return query.order_by(Notification.created_at.desc()).offset(offset).limit(limit).all()

    @staticmethod
    def get_notifications_count(user_id=None, citizen_id=None, unread_only=False):
        """Get total count of notifications for a user (for pagination)."""
        query = Notification.query.filter_by(is_active=True)

        if user_id:
            query = query.filter_by(user_id=user_id)
        elif citizen_id:
            query = query.filter_by(citizen_id=citizen_id)

        if unread_only:
            query = query.filter_by(is_read=False)

        return query.count()
    
    @staticmethod
    def get_unread_count(user_id=None, citizen_id=None):
        """Get count of unread notifications for a user"""
        query = Notification.query.filter_by(is_active=True, is_read=False)
        
        if user_id:
            query = query.filter_by(user_id=user_id)
        elif citizen_id:
            query = query.filter_by(citizen_id=citizen_id)
        
        return query.count()
    
    @staticmethod
    def mark_notification_read(notification_id):
        """Mark a specific notification as read"""
        try:
            notification = Notification.query.get(notification_id)
            if notification:
                notification.mark_as_read()
                db.session.commit()
                return True
            return False
        except Exception as e:
            db.session.rollback()
            import traceback
            traceback.print_exc()
            return False
    
    @staticmethod
    def mark_all_read(user_id=None, citizen_id=None):
        """Mark all notifications as read for a user"""
        query = Notification.query.filter_by(is_active=True, is_read=False)
        
        if user_id:
            query = query.filter_by(user_id=user_id)
        elif citizen_id:
            query = query.filter_by(citizen_id=citizen_id)
        
        notifications = query.all()
        for notification in notifications:
            notification.mark_as_read()
        
        db.session.commit()
        return len(notifications)
    
    @staticmethod
    def create_mho_service_alert_notification(request_type, request_id, citizen_name, details):
        """
        Create notification for MHO staff when a service request is approved
        
        Args:
            request_type: Type of request (facility_request, vehicle_request)
            request_id: ID of the approved request
            citizen_name: Name of the citizen who made the request
            details: Additional details about the request
        """
        # Get all MHO staff users
        mho_staff = User.query.filter_by(role='mho_staff', is_active=True).all()
        
        notifications = []
        
        if request_type == 'vehicle_request':
            title = "🚑 New Approved Vehicle Request"
            message = f"Vehicle request from {citizen_name} has been approved and requires MHO attention. {details}"
            notification_type = "vehicle_request"
            priority = "high"
        elif request_type == 'facility_request':
            title = "🏢 New Approved Facility Request"
            message = f"Facility request from {citizen_name} has been approved and requires MHO attention. {details}"
            notification_type = "facility_request"
            priority = "normal"
        else:
            title = "📋 New Approved Service Request"
            message = f"Service request from {citizen_name} has been approved and requires MHO attention. {details}"
            notification_type = "service_request"
            priority = "normal"
        
        # Create notifications for all MHO staff
        for staff in mho_staff:
            notification = NotificationManager.create_notification(
                user_id=staff.id,
                title=title,
                message=message,
                notification_type=notification_type,
                priority=priority,
                related_id=request_id
            )
            notifications.append(notification)
            
            # Send email notification to MHO staff
            try:
                send_mho_service_alert_email(
                    mho_staff=staff,
                    request_type=request_type,
                    citizen_name=citizen_name,
                    details=details,
                    request_id=request_id
                )
            except Exception as e:
                # Log error but don't fail the notification creation
                import logging
                logging.error(f"Failed to send email notification to MHO staff {staff.id}: {e}")
        
        return notifications
    
    @staticmethod
    def create_vehicle_request_mho_notification(vehicle_request):
        """Create specific notification for vehicle requests requiring MHO attention"""
        if vehicle_request.citizen and hasattr(vehicle_request.citizen, 'get_full_name'):
            citizen_name = vehicle_request.citizen.get_full_name()
        else:
            citizen_name = (vehicle_request.requester_name or 'Citizen').strip() or 'Citizen'
        
        if vehicle_request.vehicle_type == 'ambulance':
            details = f"Ambulance needed for {vehicle_request.patient_name} - {vehicle_request.illness_description}. Destination: {vehicle_request.destination}. Requested: {vehicle_request.requested_date} at {vehicle_request.requested_time}"
            priority = "urgent"
        else:
            details = f"Service vehicle needed for: {vehicle_request.purpose}. Destination: {vehicle_request.destination}. Requested: {vehicle_request.requested_date} at {vehicle_request.requested_time}"
            priority = "high"
        
        return NotificationManager.create_mho_service_alert_notification(
            request_type='vehicle_request',
            request_id=vehicle_request.id,
            citizen_name=citizen_name,
            details=details
        )
    
    @staticmethod
    def create_facility_request_mho_notification(facility_request):
        """Create specific notification for facility requests requiring MHO attention"""
        citizen_name = facility_request.citizen.get_full_name()
        details = f"Facility: {facility_request.facility_type.replace('_', ' ').title()}. Purpose: {facility_request.purpose}. Requested: {facility_request.requested_date} at {facility_request.requested_time} for {facility_request.duration_hours} hours"
        
        return NotificationManager.create_mho_service_alert_notification(
            request_type='facility_request',
            request_id=facility_request.id,
            citizen_name=citizen_name,
            details=details
        )
    
    @staticmethod
    def create_appointment_notification(appointment, event_type, message=None):
        """
        Create notification for appointment events
        
        Args:
            appointment: Appointment object
            event_type: Type of event (booked, confirmed, cancelled, completed, no_show, reminder)
            message: Custom message (optional)
        """
        from app.models import Appointment
        
        # Default messages based on event type
        if event_type == 'booked':
            title = 'Appointment Booked'
            default_message = f'Your appointment with {appointment.office_name} for {appointment.service} has been booked. Appointment Number: {appointment.appointment_number}'
            priority = 'normal'
        elif event_type == 'confirmed':
            title = 'Appointment Confirmed'
            default_message = f'Your appointment with {appointment.office_name} on {appointment.appointment_date.strftime("%B %d, %Y")} at {appointment.appointment_time.strftime("%I:%M %p")} has been confirmed.'
            priority = 'normal'
        elif event_type == 'cancelled':
            title = 'Appointment Cancelled'
            reason = appointment.cancellation_reason or 'No reason provided'
            default_message = f'Your appointment with {appointment.office_name} ({appointment.appointment_number}) has been cancelled. Reason: {reason}'
            priority = 'normal'
        elif event_type == 'completed':
            title = 'Appointment Completed'
            default_message = f'Your appointment with {appointment.office_name} has been marked as completed.'
            priority = 'normal'
        elif event_type == 'no_show':
            title = 'Appointment Marked as No-Show'
            default_message = f'Your appointment with {appointment.office_name} on {appointment.appointment_date.strftime("%B %d, %Y")} at {appointment.appointment_time.strftime("%I:%M %p")} has been marked as no-show. Please contact the office to reschedule.'
            priority = 'high'
        elif event_type == 'reminder':
            title = 'Appointment Reminder'
            default_message = f'Reminder: You have an appointment with {appointment.office_name} tomorrow ({appointment.appointment_date.strftime("%B %d, %Y")}) at {appointment.appointment_time.strftime("%I:%M %p")}.'
            priority = 'normal'
        else:
            title = 'Appointment Update'
            default_message = message or f'Your appointment with {appointment.office_name} has been updated.'
            priority = 'normal'
        
        # Create notification for citizen
        return NotificationManager.create_notification(
            citizen_id=appointment.citizen_id,
            title=title,
            message=message or default_message,
            notification_type='appointment',
            priority=priority,
            related_id=appointment.id
        )
    
    @staticmethod
    def notify_office_staff_new_appointment(appointment):
        """
        Notify office staff when a new appointment is booked
        
        Args:
            appointment: Appointment object
        """
        from app.models import User
        
        # Get office staff for this office
        office_staff = User.query.filter_by(
            role='office_staff',
            office=appointment.office,
            is_active=True
        ).all()
        
        notifications = []
        
        for staff in office_staff:
            notification = NotificationManager.create_notification(
                user_id=staff.id,
                title=f'📅 New Appointment - {appointment.office_name}',
                message=f'New appointment booked: {appointment.citizen_name} on {appointment.appointment_date.strftime("%B %d, %Y")} at {appointment.appointment_time.strftime("%I:%M %p")} for {appointment.service}. Appointment Number: {appointment.appointment_number}',
                notification_type='appointment',
                priority='normal',
                related_id=appointment.id
            )
            notifications.append(notification)
        
        return notifications
    
    @staticmethod
    def notify_office_staff_appointment_cancelled(appointment, cancelled_by_citizen=False):
        """
        Notify office staff when an appointment is cancelled
        
        Args:
            appointment: Appointment object
            cancelled_by_citizen: True if cancelled by citizen, False if cancelled by staff
        """
        from app.models import User
        
        # Get office staff for this office
        office_staff = User.query.filter_by(
            role='office_staff',
            office=appointment.office,
            is_active=True
        ).all()
        
        notifications = []
        
        cancelled_by = 'citizen' if cancelled_by_citizen else 'office staff'
        reason = appointment.cancellation_reason or 'No reason provided'
        
        for staff in office_staff:
            notification = NotificationManager.create_notification(
                user_id=staff.id,
                title=f'❌ Appointment Cancelled - {appointment.office_name}',
                message=f'Appointment {appointment.appointment_number} with {appointment.citizen_name} has been cancelled by {cancelled_by}. Reason: {reason}',
                notification_type='appointment',
                priority='normal',
                related_id=appointment.id
            )
            notifications.append(notification)
        
        return notifications