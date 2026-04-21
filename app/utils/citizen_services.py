"""
Shared helpers for citizen services (e.g. progress summary for chatbot).
"""
from datetime import datetime
from flask import url_for

# Import models inside function to avoid circular import at module load
def get_citizen_progress(citizen_id):
    """
    Build services progress summary for a citizen (complaints, facility/vehicle requests,
    mayor's clearance, marriage applications, appointments).
    Returns dict: status_counts, recent_services (up to 10), total_services.
    """
    from app.models import (
        Complaint, FacilityRequest, VehicleRequest,
        MayorsClearance, MarriageApplication, Appointment,
    )

    complaints = Complaint.query.filter_by(citizen_id=citizen_id).order_by(Complaint.submitted_date.desc()).all()
    facility_requests = FacilityRequest.query.filter_by(citizen_id=citizen_id).order_by(FacilityRequest.submitted_date.desc()).all()
    vehicle_requests = VehicleRequest.query.filter_by(citizen_id=citizen_id).order_by(VehicleRequest.submitted_date.desc()).all()

    all_services = []

    for c in complaints:
        all_services.append({
            'type': 'Complaint',
            'title': c.complaint_type.replace('_', ' ').title(),
            'description': c.title,
            'status': c.status,
            'date': c.submitted_date,
        })
    for r in facility_requests:
        all_services.append({
            'type': 'Facility Request',
            'title': r.facility_type.replace('_', ' ').title(),
            'description': r.purpose,
            'status': r.status,
            'date': r.submitted_date,
        })
    for r in vehicle_requests:
        all_services.append({
            'type': 'Vehicle Request',
            'title': r.vehicle_type.replace('_', ' ').title(),
            'description': r.purpose or (f"Transport to {r.destination}" if r.destination else 'Vehicle request'),
            'status': r.status,
            'date': r.submitted_date,
        })

    clearance_requests = MayorsClearance.query.filter_by(citizen_id=citizen_id).order_by(MayorsClearance.submitted_date.desc()).all()
    for c in clearance_requests:
        all_services.append({
            'type': "Mayor's Clearance",
            'title': c.request_id,
            'description': "Mayor's Clearance Request",
            'status': c.status,
            'date': c.submitted_date,
        })

    try:
        marriage_apps = MarriageApplication.query.filter_by(citizen_id=citizen_id).order_by(MarriageApplication.submitted_date.desc()).all()
        for m in marriage_apps:
            all_services.append({
                'type': 'Marriage Application',
                'title': m.request_id,
                'description': f'Marriage - {getattr(m, "groom_name", "")} & {getattr(m, "bride_name", "")}',
                'status': m.status,
                'date': m.submitted_date,
            })
    except Exception:
        pass

    try:
        appointments = Appointment.query.filter_by(citizen_id=citizen_id).order_by(Appointment.submitted_date.desc()).all()
        for a in appointments:
            all_services.append({
                'type': 'Appointment',
                'title': a.appointment_number or f"APT-{a.id}",
                'description': f'{getattr(a, "service", "Appointment") or "Appointment"} - {getattr(a, "office_name", "Municipal Office") or "Municipal Office"}',
                'status': a.status,
                'date': a.submitted_date or getattr(a, "appointment_date", None) or datetime.utcnow(),
            })
    except Exception:
        pass

    status_priority = {
        'submitted': 1, 'pending': 1,
        'under_review': 2, 'in_progress': 2, 'under_investigation': 2, 'processing': 2, 'scheduled': 2,
        'paid': 3, 'approved': 3, 'resolved': 3, 'ready': 3, 'delivered': 3, 'confirmed': 3,
        'solemnized': 4, 'released': 4, 'completed': 4,
        'rejected': 5, 'cancelled': 5, 'closed': 5, 'expired': 5, 'no_show': 5, 'overdue': 5,
    }
    all_services.sort(key=lambda x: (status_priority.get(x['status'], 5), x['date']), reverse=True)

    total = len(all_services)
    submitted_count = len([s for s in all_services if s['status'] in ['submitted', 'pending']])
    under_review_count = len([s for s in all_services if s['status'] in ['under_review', 'in_progress', 'under_investigation', 'processing', 'scheduled']])
    accepted_count = len([s for s in all_services if s['status'] in ['approved', 'completed', 'resolved', 'ready', 'delivered', 'confirmed', 'paid']])
    rejected_count = len([s for s in all_services if s['status'] in ['rejected', 'cancelled', 'closed', 'expired', 'no_show', 'overdue']])

    status_counts = {
        'total': total,
        'submitted': submitted_count,
        'under_review': under_review_count,
        'accepted': accepted_count,
        'rejected': rejected_count,
    }

    # Serialize dates for JSON
    recent = all_services[:10]
    for s in recent:
        if hasattr(s['date'], 'isoformat'):
            s['date'] = s['date'].isoformat()
        elif s['date']:
            s['date'] = str(s['date'])

    return {
        'status_counts': status_counts,
        'recent_services': recent,
        'total_services': total,
    }
