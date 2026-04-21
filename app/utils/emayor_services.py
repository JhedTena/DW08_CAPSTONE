"""
E-Mayor service catalog — mirrors the Mayor's Office + Others sections on
public/citizen_services.html. Used by admin Municipal Services Management for display.
"""

EMAYOR_SERVICE_GROUPS = (
    {
        'badge': 'For Mayor',
        'title': "Mayor's Office Services",
        'lead': 'Services managed directly by the Office of the Municipal Mayor (E-Mayor portal).',
        'items': (
            {
                'service_name': 'Facility Requests',
                'category': 'E-Mayor',
                'description': (
                    'Request municipal facilities such as covered courts, evacuation centers, '
                    'or community halls.'
                ),
                'office_responsible': "Mayor's Office",
                'processing_time': 'Varies by request',
                'office_hours': 'Municipal office hours',
                'icon': 'building',
                'portal_endpoint': 'public.facility_request',
            },
            {
                'service_name': 'Vehicle & Ambulance',
                'category': 'E-Mayor',
                'description': (
                    'Request ambulances or government vehicles for medical emergencies, events, '
                    'or official municipal use.'
                ),
                'office_responsible': "Mayor's Office",
                'processing_time': 'Varies by request',
                'office_hours': 'Municipal office hours',
                'icon': 'truck',
                'portal_endpoint': 'public.vehicle_request',
            },
            {
                'service_name': "Mayor's Clearance",
                'category': 'E-Mayor',
                'description': "Apply for official Mayor's Clearance.",
                'office_responsible': "Mayor's Office",
                'processing_time': 'Per office schedule',
                'office_hours': 'Municipal office hours',
                'icon': 'file-earmark-check',
                'portal_endpoint': 'public.mayors_clearance',
            },
            {
                'service_name': 'Marriage Application',
                'category': 'E-Mayor',
                'description': 'Apply for solemnization of marriage by the Municipal Mayor.',
                'office_responsible': "Mayor's Office",
                'processing_time': 'Per office schedule',
                'office_hours': 'Municipal office hours',
                'icon': 'heart',
                'portal_endpoint': 'public.marriage_application',
            },
        ),
    },
    {
        'badge': 'Others',
        'title': 'Other Services',
        'lead': 'Additional municipal services on the E-Mayor citizen portal.',
        'items': (
            {
                'service_name': 'Online Appointment',
                'category': 'E-Mayor',
                'description': (
                    'Schedule an appointment with any municipal office for various services.'
                ),
                'office_responsible': 'Municipal offices',
                'processing_time': 'Varies',
                'office_hours': 'Municipal office hours',
                'icon': 'calendar-check',
                'portal_endpoint': 'public.book_appointment',
            },
        ),
    },
)
