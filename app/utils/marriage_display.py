"""Display labels for marriage application workflow (Citizen Charter wording)."""


def marriage_status_display(status):
    if not status:
        return ''
    s = (status or '').lower()
    labels = {
        'submitted': 'Submitted',
        'under_review': 'For Verification',
        'scheduled': 'Scheduled',
        'paid': 'Payment Verified',
        'solemnized': 'Solemnized',
        'released': 'Released',
        'completed': 'Completed',
        'rejected': 'Rejected',
        'payment_pending': 'Payment Pending',
        'for_verification': 'For Verification',
        'verified': 'For Verification',
    }
    return labels.get(s, (status or '').replace('_', ' ').title())
