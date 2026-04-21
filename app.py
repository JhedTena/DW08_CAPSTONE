from app import create_app
from app.utils.notifications import NotificationManager
from flask import jsonify
from flask_login import login_required, current_user

app = create_app()

@app.route('/api/notifications/count')
@login_required
def get_notread_count():
    """Get unread notification count for AJAX requests"""
    if current_user.__class__.__name__ == 'Citizen':
        count = NotificationManager.get_unread_count(citizen_id=current_user.id)
    else:
        count = NotificationManager.get_unread_count(user_id=current_user.id)
    
    return jsonify({'count': count})

@app.route('/api/notifications/mark-read/<int:notification_id>', methods=['POST'])
@login_required
def api_mark_notification_read(notification_id):
    """Mark notification as read via AJAX. Only the owner of the notification can mark it read."""
    try:
        from app.models import Notification
        notification = Notification.query.get(notification_id)
        if not notification:
            return jsonify({'success': False, 'message': 'Notification not found'}), 404
        # Authorization: ensure notification belongs to current user
        is_citizen = current_user.__class__.__name__ == 'Citizen'
        if is_citizen:
            if notification.citizen_id != current_user.id:
                return jsonify({'success': False, 'message': 'Forbidden'}), 403
        else:
            if notification.user_id != current_user.id:
                return jsonify({'success': False, 'message': 'Forbidden'}), 403
        success = NotificationManager.mark_notification_read(notification_id)
        if success:
            return jsonify({'success': True, 'message': 'Notification marked as read'})
        return jsonify({'success': False, 'message': 'Notification not found'}), 404
    except Exception as e:
        app.logger.exception(e)
        return jsonify({'success': False, 'message': 'An error occurred'}), 500

@app.route('/api/notifications/recent')
@login_required
def get_recent_notifications():
    """Get recent notifications for AJAX requests"""
    if current_user.__class__.__name__ == 'Citizen':
        notifications = NotificationManager.get_user_notifications(
            citizen_id=current_user.id, 
            limit=5, 
            unread_only=True
        )
    else:
        notifications = NotificationManager.get_user_notifications(
            user_id=current_user.id, 
            limit=5, 
            unread_only=True
        )
    
    notification_data = []
    for notification in notifications:
        notification_data.append({
            'id': notification.id,
            'title': notification.title,
            'message': notification.message,
            'type': notification.notification_type,
            'priority': notification.priority,
            'created_at': notification.created_at.strftime('%Y-%m-%d %H:%M'),
            'is_read': notification.is_read 
        })
    
    return jsonify({'notifications': notification_data})

if __name__ == '__main__':
    import os
    # Enable debug mode by default in development (auto-reload on file changes)
    debug_mode = os.environ.get('FLASK_DEBUG', 'True').lower() in ['true', '1', 'on']
    app.run(debug=debug_mode, host='0.0.0.0', port=5000, use_reloader=True)
