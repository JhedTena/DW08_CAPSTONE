from flask import render_template, redirect, url_for, flash, request, current_app, jsonify
from flask_login import login_user, logout_user, current_user, login_required
from werkzeug.urls import url_parse
from app.public import bp
from app.models import User, Citizen, FacilityRequest, VehicleRequest, MayorsClearance, MarriageApplication, Facility, Ambulance, Appointment, Appointment
from app.forms import UnifiedLoginForm, FacilityRequestForm, VehicleRequestForm, MayorsClearanceForm, MarriageApplicationForm
from app import db
from werkzeug.utils import secure_filename
import os
from datetime import datetime, timedelta
from app.utils.notifications import NotificationManager
from app.utils.photo import save_photo
from sqlalchemy import and_, or_

@bp.route('/')
def homepage():
    """Redirect root route to chatbot"""
    return redirect(url_for('chatbot.chat_page'))

@bp.route('/about')
def about():
    return render_template('public/about.html', title='About')

@bp.route('/e-mayor-services')
def citizen_services():
    """E-mayor services landing page."""
    form = None
    # Prepare a facility request form instance so we can render
    # the floating form on the same page for logged-in users.
    if current_user.is_authenticated:
        form = FacilityRequestForm()
        # Optional: pre-fill with citizen information if available
        if current_user.__class__.__name__ == 'Citizen':
            form.requester_name.data = current_user.get_full_name()
            form.contact_number.data = current_user.phone_number or ''

    return render_template('public/citizen_services.html',
                           title='E-mayor Services',
                           form=form)

@bp.route('/e-mayor-services/facility-request', methods=['GET', 'POST'])
@login_required
def facility_request():
    """Request for government facility use - Public route"""
    # Ensure user is a citizen
    if not current_user.is_authenticated or current_user.__class__.__name__ != 'Citizen':
        flash('Please login as a citizen to access this service.', 'warning')
        return redirect(url_for('auth.login'))
    
    form = FacilityRequestForm()
    
    # Pre-fill with citizen information
    if request.method == 'GET':
        form.requester_name.data = current_user.get_full_name()
        form.contact_number.data = current_user.phone_number or ''
    
    if request.method == 'POST' and form.validate():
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
        # Return to E-mayor services landing so the facility modal can stay open with a success state
        return redirect(url_for(
            'public.citizen_services',
            service='facility',
            facility_submitted='1'
        ))

    if request.method == 'POST' and not form.validate():
        # Submitted from modal on /e-mayor-services — stay on landing page with errors
        ref = request.referrer or ''
        if '/e-mayor-services' in ref and '/e-mayor-services/facility-request' not in ref:
            flash('Please complete the form correctly before submitting.', 'danger')
            for field, errors in form.errors.items():
                for err in errors:
                    flash(f'{field}: {err}', 'danger')
            return redirect(url_for('public.citizen_services', service='facility'))
    
    return render_template('public/facility_request.html', title='Request Government Facility', form=form)

@bp.route('/e-mayor-services/vehicle-request', methods=['GET', 'POST'])
@login_required
def vehicle_request():
    """Request for government vehicle/ambulance - Public route"""
    # Ensure user is a citizen
    if not current_user.is_authenticated or current_user.__class__.__name__ != 'Citizen':
        flash('Please login as a citizen to access this service.', 'warning')
        return redirect(url_for('auth.login'))
    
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
        redirect_url = url_for('public.vehicle_request')
        if request.args.get('embed') or request.form.get('embed'):
            redirect_url = url_for('public.vehicle_request', embed=1, submitted=1)
        return redirect(redirect_url)
    
    kwargs = {'title': 'Request Government Vehicle/Ambulance', 'form': form}
    if request.args.get('embed'):
        kwargs['layout_template'] = 'layout_embed.html'
    return render_template('public/vehicle_request.html', **kwargs)

@bp.route('/e-mayor-services/complaint', methods=['GET', 'POST'])
def submit_complaint():
    """Complaints & Reports / Submit a Complaint has been removed. Redirect to E-mayor services."""
    return redirect(url_for('public.citizen_services'))

@bp.route('/e-mayor-services/mayors-clearance', methods=['GET', 'POST'])
@login_required
def mayors_clearance():
    """Request Mayor's Clearance - Public route"""
    # Ensure user is a citizen
    if not current_user.is_authenticated or current_user.__class__.__name__ != 'Citizen':
        flash('Please login as a citizen to access this service.', 'warning')
        return redirect(url_for('auth.login'))
    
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
        redirect_url = url_for('public.mayors_clearance')
        if request.args.get('embed') or request.form.get('embed'):
            redirect_url = url_for('public.mayors_clearance', embed=1, submitted=1)
        return redirect(redirect_url)
    
    kwargs = {'title': 'Request Mayor\'s Clearance', 'form': form}
    if request.args.get('embed'):
        kwargs['layout_template'] = 'layout_embed.html'
    return render_template('public/mayors_clearance.html', **kwargs)

@bp.route('/e-mayor-services/marriage-application', methods=['GET', 'POST'])
@login_required
def marriage_application():
    """Application for Solemnization of Marriage - Public route"""
    # Ensure user is a citizen
    if not current_user.is_authenticated or current_user.__class__.__name__ != 'Citizen':
        flash('Please login as a citizen to access this service.', 'warning')
        return redirect(url_for('auth.login'))
    
    form = MarriageApplicationForm()
    
    if form.validate_on_submit():
        # Handle file uploads
        upload_path = os.path.join(current_app.root_path, 'static', 'uploads', 'marriage_applications')
        os.makedirs(upload_path, exist_ok=True)
        
        marriage_license_filename = None
        sponsors_list_filename = None
        official_receipt_filename = None
        
        # Upload Marriage License
        file = form.marriage_license.data
        if file and hasattr(file, 'filename') and file.filename:
            filename = secure_filename(file.filename)
            if filename and filename.strip():
                timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                marriage_license_filename = f"license_{timestamp}_{filename}"
                file.save(os.path.join(upload_path, marriage_license_filename))
        
        # Upload Sponsors List
        file = form.sponsors_list.data
        if file and hasattr(file, 'filename') and file.filename:
            filename = secure_filename(file.filename)
            if filename and filename.strip():
                timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                sponsors_list_filename = f"sponsors_{timestamp}_{filename}"
                file.save(os.path.join(upload_path, sponsors_list_filename))
        
        # Upload Official Receipt
        file = form.official_receipt.data
        if file and hasattr(file, 'filename') and file.filename:
            filename = secure_filename(file.filename)
            if filename and filename.strip():
                timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                official_receipt_filename = f"receipt_{timestamp}_{filename}"
                file.save(os.path.join(upload_path, official_receipt_filename))
        
        # Create Marriage Application
        application = MarriageApplication(
            citizen_id=current_user.id,
            groom_name=form.groom_name.data,
            groom_address=form.groom_address.data,
            bride_name=form.bride_name.data,
            bride_address=form.bride_address.data,
            contact_number=form.contact_number.data,
            preferred_wedding_date=form.preferred_wedding_date.data,
            marriage_license_filename=marriage_license_filename,
            sponsors_list_filename=sponsors_list_filename,
            official_receipt_filename=official_receipt_filename,
            status='submitted'
        )
        
        # Generate unique request ID
        application.request_id = application.generate_request_id()
        
        db.session.add(application)
        db.session.commit()
        
        # Create notifications
        NotificationManager.create_notification(
            citizen_id=current_user.id,
            title='Marriage Application Submitted',
            message=f'Your marriage application (ID: {application.request_id}) has been submitted successfully.',
            notification_type='marriage_application',
            priority='normal',
            related_id=application.id
        )
        
        # Notify Secretary and Mayor/Admin
        try:
            secretaries = User.query.filter_by(role='secretary', is_active=True).all()
            admins = User.query.filter_by(role='municipal_admin', is_active=True).all()
            
            for user in secretaries + admins:
                NotificationManager.create_admin_notification(
                    user_id=user.id,
                    title=f'New Marriage Application - {application.request_id}',
                    message=f'A new marriage application was submitted by {current_user.get_full_name()}.',
                    notification_type='marriage_application',
                    priority='high',
                    related_id=application.id
                )
        except Exception:
            pass
        
        flash('Your marriage application has been submitted successfully. Request ID: ' + application.request_id, 'success')
        redirect_url = url_for('public.marriage_application')
        if request.args.get('embed') or request.form.get('embed'):
            redirect_url = url_for('public.marriage_application', embed=1, submitted=1)
        return redirect(redirect_url)
    
    kwargs = {'title': 'Application for Solemnization of Marriage', 'form': form}
    if request.args.get('embed'):
        kwargs['layout_template'] = 'layout_embed.html'
    return render_template('public/marriage_application.html', **kwargs)

@bp.route('/citizen-charter')
def citizen_charter():
    return render_template('public/citizen_charter.html', title='Citizen Charter')

@bp.route('/citizen-charter/<office>')
def citizen_charter_office(office):
    """Route for individual office citizen charter pages"""
    # Map office names to template files
    office_templates = {
        'mayor': 'mayor',
        'business_permits': 'business_permits',
        'assessor': 'assessor',
        'treasurer': 'treasurer',
        'civil_registry': 'civil_registry',
        'health': 'health',
        'engineer': 'engineer',
        'building_official': 'building_official',
        'sangguniang_bayan': 'sangguniang_bayan',
        'mswdo': 'mswdo',
        'agriculturist': 'agriculturist',
        'environment': 'environment',
        'disaster_risk': 'disaster_risk',
        'tourism': 'tourism',
        'waterworks': 'waterworks',
        'budget': 'budget',
        'accountant': 'accountant',
        'hrmo': 'hrmo',
        'mpdc': 'mpdc'
    }
    
    if office not in office_templates:
        flash('Office not found.', 'error')
        return redirect(url_for('public.citizen_charter'))
    
    template_path = f'public/citizen_charter/{office_templates[office]}.html'
    return render_template(template_path, title=f'Citizen Charter - {office_templates[office].replace("_", " ").title()}')

# Office and Service Definitions for Appointments
OFFICE_SERVICES = {
    'mayor': {
        'name': 'Office of the Municipal Mayor',
        'services': [
            "Mayor's Clearance",
            "Marriage Solemnization",
            "Certificate of Good Moral Character",
            "Certificate of Indigency",
            "Barangay Clearance Endorsement",
            "Other Mayor's Office Services"
        ]
    },
    'business_permits': {
        'name': 'Business Permits & Licensing Office',
        'services': [
            "New Business Permit",
            "Business Permit Renewal",
            "Business Permit Amendment",
            "Business Closure",
            "Other Business Permit Services"
        ]
    },
    'assessor': {
        'name': "Office of the Municipal Assessor",
        'services': [
            "Certificate of No Improvement",
            "Tax Declaration",
            "Property Assessment",
            "Transfer of Ownership",
            "Other Assessor's Office Services"
        ]
    },
    'treasurer': {
        'name': "Office of the Municipal Treasurer",
        'services': [
            "Real Property Tax Payment",
            "Business Tax Payment",
            "Community Tax Certificate",
            "Tax Clearance",
            "Other Treasurer's Office Services"
        ]
    },
    'civil_registry': {
        'name': "Office of the Municipal Civil Registrar",
        'services': [
            "Birth Certificate",
            "Marriage Certificate",
            "Death Certificate",
            "Certificate of No Marriage (CENOMAR)",
            "Other Civil Registry Services"
        ]
    },
    'health': {
        'name': "Municipal Health Office",
        'services': [
            "Health Certificate",
            "Medical Clearance",
            "Vaccination",
            "Health Consultation",
            "Other Health Office Services"
        ]
    },
    'engineer': {
        'name': "Municipal Engineering Office",
        'services': [
            "Road Construction Permit",
            "Drainage Permit",
            "Fence Permit",
            "Engineering Consultation",
            "Other Engineering Services"
        ]
    },
    'building_official': {
        'name': "Office of the Building Official",
        'services': [
            "Building Permit",
            "Occupancy Permit",
            "Electrical Permit",
            "Plumbing Permit",
            "Other Building Official Services"
        ]
    },
    'sangguniang_bayan': {
        'name': "Sangguniang Bayan",
        'services': [
            "Ordinance Request",
            "Resolution Request",
            "Public Hearing",
            "Other Sangguniang Bayan Services"
        ]
    },
    'mswdo': {
        'name': "Municipal Social Welfare and Development Office",
        'services': [
            "Social Welfare Assistance",
            "Senior Citizen ID",
            "PWD ID",
            "Solo Parent ID",
            "Other MSWDO Services"
        ]
    },
    'agriculturist': {
        'name': "Office of the Municipal Agriculturist",
        'services': [
            "Agricultural Consultation",
            "Seed Distribution",
            "Farming Assistance",
            "Other Agriculture Services"
        ]
    },
    'environment': {
        'name': "Municipal Environment and Natural Resources Office",
        'services': [
            "Environmental Clearance",
            "Waste Management",
            "Tree Planting Permit",
            "Other Environment Services"
        ]
    },
    'disaster_risk': {
        'name': "Municipal Disaster Risk Reduction and Management Office",
        'services': [
            "Disaster Preparedness",
            "Emergency Response",
            "Other DRRM Services"
        ]
    },
    'tourism': {
        'name': "Municipal Tourism Office",
        'services': [
            "Tourism Information",
            "Event Permit",
            "Other Tourism Services"
        ]
    },
    'waterworks': {
        'name': "Municipal Waterworks Office",
        'services': [
            "Water Connection",
            "Water Bill Payment",
            "Water Service Issue",
            "Other Waterworks Services"
        ]
    },
    'budget': {
        'name': "Municipal Budget Office",
        'services': [
            "Budget Information",
            "Budget Consultation",
            "Other Budget Office Services"
        ]
    },
    'accountant': {
        'name': "Municipal Accounting Office",
        'services': [
            "Accounting Services",
            "Financial Consultation",
            "Other Accounting Services"
        ]
    },
    'hrmo': {
        'name': "Human Resource Management Office",
        'services': [
            "Employment Information",
            "Job Application",
            "Other HRMO Services"
        ]
    },
    'mpdc': {
        'name': "Municipal Planning and Development Office",
        'services': [
            "Planning Consultation",
            "Zoning Information",
            "Other MPDC Services"
        ]
    }
}

@bp.route('/appointments/book', methods=['GET', 'POST'])
@login_required
def book_appointment():
    """Book an appointment with a municipal office"""
    # Ensure user is a citizen
    if not current_user.is_authenticated or current_user.__class__.__name__ != 'Citizen':
        flash('Please login as a citizen to book an appointment.', 'warning')
        return redirect(url_for('auth.login'))
    
    if request.method == 'POST':
        try:
            data = request.get_json()
            
            # Validate required fields
            required_fields = ['office', 'service', 'appointment_date', 'appointment_time', 'contact_number', 'purpose']
            for field in required_fields:
                if not data.get(field):
                    return jsonify({'success': False, 'error': f'{field} is required'}), 400
            
            # Validate contact number format (basic validation)
            contact_number = data.get('contact_number', '').strip()
            if not contact_number or len(contact_number) < 7:
                return jsonify({'success': False, 'error': 'Please provide a valid contact number'}), 400
            
            # Validate office exists
            if data['office'] not in OFFICE_SERVICES:
                return jsonify({'success': False, 'error': 'Invalid office selected'}), 400
            
            # Validate appointment date (must be at least 1 day in advance)
            # Use Philippine timezone
            try:
                import pytz
                ph_tz = pytz.timezone('Asia/Manila')
                ph_now = datetime.now(ph_tz)
            except ImportError:
                # Fallback if pytz is not available
                from datetime import timezone
                ph_tz = timezone(timedelta(hours=8))  # UTC+8 for Philippines
                ph_now = datetime.now(ph_tz)
            
            appointment_date = datetime.strptime(data['appointment_date'], '%Y-%m-%d').date()
            if appointment_date < (ph_now.date() + timedelta(days=1)):
                return jsonify({'success': False, 'error': 'Appointment must be at least 1 day in advance'}), 400
            
            # Validate appointment time
            appointment_time = datetime.strptime(data['appointment_time'], '%H:%M').time()
            
            # Check for conflicts (same office, same date/time)
            existing = Appointment.query.filter(
                and_(
                    Appointment.office == data['office'],
                    Appointment.appointment_date == appointment_date,
                    Appointment.appointment_time == appointment_time,
                    Appointment.status.in_(['pending', 'confirmed'])
                )
            ).first()
            
            if existing:
                return jsonify({'success': False, 'error': 'This time slot is already booked. Please choose another time.'}), 400
            
            # Create appointment
            # Use contact_number from form (already validated above)
            # Fallback to user's phone_number if somehow not provided, but this shouldn't happen due to validation
            if not contact_number or contact_number.strip() == '':
                contact_number = current_user.phone_number or 'N/A'
            
            appointment = Appointment(
                appointment_number=Appointment.generate_appointment_number(),
                citizen_id=current_user.id,
                citizen_name=current_user.get_full_name() or f"{current_user.first_name} {current_user.last_name}".strip(),
                contact_number=contact_number,
                email=current_user.email,
                office=data['office'],
                office_name=OFFICE_SERVICES[data['office']]['name'],
                service=data['service'],
                service_description=data.get('service_description'),
                appointment_date=appointment_date,
                appointment_time=appointment_time,
                duration_minutes=data.get('duration_minutes', 30),
                purpose=data['purpose'],
                additional_notes=data.get('additional_notes'),
                status='pending'
            )
            
            db.session.add(appointment)
            db.session.commit()
            
            # Create notifications (non-blocking - don't fail if notification fails)
            try:
                # Refresh appointment to ensure it's fully loaded
                db.session.refresh(appointment)
                
                # Notify citizen
                NotificationManager.create_appointment_notification(appointment, 'booked')
                
                # Notify office staff
                NotificationManager.notify_office_staff_new_appointment(appointment)
            except Exception as notif_error:
                import traceback
                current_app.logger.error(f"Failed to create notification for appointment {appointment.id}: {str(notif_error)}\n{traceback.format_exc()}")
            
            return jsonify({
                'success': True,
                'message': 'Appointment booked successfully!',
                'appointment_number': appointment.appointment_number,
                'appointment_id': appointment.id
            })
            
        except Exception as e:
            import traceback
            error_trace = traceback.format_exc()
            current_app.logger.error(f"Error booking appointment: {str(e)}\n{error_trace}")
            db.session.rollback()
            return jsonify({'success': False, 'error': f'An error occurred while booking your appointment: {str(e)}'}), 500
    
    # GET request - show booking form
    office = request.args.get('office')
    service = request.args.get('service')
    
    # Get available time slots (9 AM to 5 PM, 30-minute intervals)
    # Exclude lunch time (12:00 PM - 1:00 PM)
    # Format: Display in 12-hour format with AM/PM, but value in 24-hour format
    available_times = []
    for hour in range(9, 17):
        # Skip lunch time (12:00 PM - 1:00 PM)
        if hour == 12:
            continue
        for minute in [0, 30]:
            time_24h = f"{hour:02d}:{minute:02d}"
            # Convert to 12-hour format for display
            if hour == 0:
                display_time = f"12:{minute:02d} AM"
            elif hour < 12:
                display_time = f"{hour}:{minute:02d} AM"
            elif hour == 12:
                display_time = f"12:{minute:02d} PM"
            else:
                display_time = f"{hour-12}:{minute:02d} PM"
            available_times.append({
                'value': time_24h,
                'display': display_time
            })
    
    return render_template('public/book_appointment.html',
                         title='Book Appointment',
                         offices=OFFICE_SERVICES,
                         selected_office=office,
                         selected_service=service,
                         available_times=available_times,
                         **({'layout_template': 'layout_embed.html'} if request.args.get('embed') else {}))

@bp.route('/appointments/check-availability', methods=['POST'])
@login_required
def check_appointment_availability():
    """Check if a time slot is available"""
    try:
        data = request.get_json()
        office = data.get('office')
        appointment_date_str = data.get('appointment_date')
        appointment_time_str = data.get('appointment_time')
        
        if not office or not appointment_date_str or not appointment_time_str:
            return jsonify({
                'available': False,
                'message': 'Missing required parameters'
            }), 400
        
        appointment_date = datetime.strptime(appointment_date_str, '%Y-%m-%d').date()
        appointment_time = datetime.strptime(appointment_time_str, '%H:%M').time()
        
        # Default duration is 30 minutes
        duration_minutes = int(data.get('duration_minutes', 30))
        
        # Calculate appointment start and end times
        appointment_start = datetime.combine(appointment_date, appointment_time)
        appointment_end = appointment_start + timedelta(minutes=duration_minutes)
        
        # Check for overlapping appointments
        # An appointment overlaps if:
        # 1. It's on the same date and office
        # 2. Status is pending or confirmed (not cancelled or completed)
        # 3. The time ranges overlap
        
        existing_appointments = Appointment.query.filter(
            and_(
                Appointment.office == office,
                Appointment.appointment_date == appointment_date,
                Appointment.status.in_(['pending', 'confirmed'])
            )
        ).all()
        
        # Check for time overlaps
        for existing in existing_appointments:
            existing_start = datetime.combine(existing.appointment_date, existing.appointment_time)
            existing_duration = existing.duration_minutes or 30
            existing_end = existing_start + timedelta(minutes=existing_duration)
            
            # Check if time ranges overlap
            # Two time ranges overlap if: start1 < end2 AND start2 < end1
            if appointment_start < existing_end and existing_start < appointment_end:
                return jsonify({
                    'available': False,
                    'message': f'Time slot conflicts with an existing appointment from {existing.appointment_time.strftime("%I:%M %p")}'
                })
        
        return jsonify({
            'available': True,
            'message': 'Time slot is available'
        })
    except ValueError as e:
        current_app.logger.error(f"Invalid date/time format: {str(e)}")
        return jsonify({
            'available': False,
            'message': 'Invalid date or time format'
        }), 400
    except Exception as e:
        current_app.logger.error(f"Error checking availability: {str(e)}")
        return jsonify({
            'available': False,
            'message': f'Error checking availability: {str(e)}'
        }), 500

@bp.route('/login')
def login():
    """Redirect to unified login system"""
    return redirect(url_for('auth.login'))

@bp.route('/logout')
def logout():
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('auth.login'))

# Availability Checking API Endpoints

@bp.route('/api/check-facility-availability', methods=['POST'])
@login_required
def check_facility_availability():
    """API endpoint to check facility availability"""
    try:
        data = request.get_json()
        facility_type = data.get('facility_type')
        requested_date = data.get('requested_date')
        requested_time = data.get('requested_time')
        duration_hours = int(data.get('duration_hours', 4))
        exclude_request_id = data.get('exclude_request_id')
        
        if not facility_type or not requested_date or not requested_time:
            return jsonify({
                'available': False,
                'message': 'Missing required parameters'
            }), 400
        
        # Try to find facility by type (optional - for display name)
        # But availability checking works even without facility record
        from sqlalchemy import text
        from datetime import timedelta
        facility_name = facility_type.replace('_', ' ').title()  # Default name
        
        try:
            facility_result = db.session.execute(
                text("SELECT id, facility_name, facility_type FROM facility WHERE facility_type = :facility_type LIMIT 1"),
                {'facility_type': facility_type}
            ).fetchone()
            
            if facility_result:
                facility_name = facility_result[1]  # Use actual facility name if found
        except Exception:
            # If facility table doesn't exist or query fails, continue with default name
            pass
        
        # Check for conflicting requests directly (this is what matters for availability)
        conflicting = FacilityRequest.query.filter(
            FacilityRequest.facility_type == facility_type,
            FacilityRequest.status.in_(['pending', 'approved']),
            FacilityRequest.id != exclude_request_id if exclude_request_id else True
        ).all()
        
        req_datetime = datetime.strptime(f"{requested_date} {requested_time}", '%Y-%m-%d %H:%M')
        req_end = req_datetime + timedelta(hours=duration_hours)
        
        for conflict in conflicting:
            conflict_datetime = datetime.combine(conflict.requested_date, conflict.requested_time)
            conflict_end = conflict_datetime + timedelta(hours=conflict.duration_hours or 4)
            
            if (req_datetime < conflict_end and req_end > conflict_datetime):
                return jsonify({
                    'available': False,
                    'message': f"Facility is already booked on {conflict.requested_date.strftime('%B %d, %Y')} at {conflict.requested_time.strftime('%I:%M %p')}",
                    'facility_name': facility_name
                })
        
        return jsonify({
            'available': True,
            'message': 'Available',
            'facility_name': facility_name
        })
    except Exception as e:
        return jsonify({
            'available': False,
            'message': f'Error checking availability: {str(e)}'
        }), 500

@bp.route('/api/check-vehicle-availability', methods=['POST'])
@login_required
def check_vehicle_availability():
    """API endpoint to check vehicle/ambulance availability"""
    try:
        data = request.get_json()
        vehicle_type = data.get('vehicle_type')
        requested_date = data.get('requested_date')
        requested_time = data.get('requested_time')
        exclude_request_id = data.get('exclude_request_id')
        
        if not vehicle_type or not requested_date or not requested_time:
            return jsonify({
                'available': False,
                'message': 'Missing required parameters'
            }), 400
        
        if vehicle_type == 'ambulance':
            # Check for available ambulances
            available_ambulances = Ambulance.query.filter_by(
                status='available',
                is_active=True
            ).all()
            
            if not available_ambulances:
                return jsonify({
                    'available': False,
                    'message': 'No ambulances are currently available',
                    'available_count': 0
                })
            
            # Check each ambulance's availability
            for ambulance in available_ambulances:
                is_available, message = ambulance.check_availability(
                    requested_date, requested_time, exclude_request_id
                )
                if is_available:
                    return jsonify({
                        'available': True,
                        'message': message,
                        'available_count': len(available_ambulances),
                        'vehicle_id': ambulance.vehicle_id
                    })
            
            return jsonify({
                'available': False,
                'message': 'All ambulances are scheduled for the requested time',
                'available_count': len(available_ambulances)
            })
        else:
            # For service vehicles, we'll assume availability (can be enhanced later)
            return jsonify({
                'available': True,
                'message': 'Service vehicle availability will be confirmed upon approval'
            })
    except Exception as e:
        return jsonify({
            'available': False,
            'message': f'Error checking availability: {str(e)}'
        }), 500

@bp.route('/api/check-mayor-availability', methods=['POST'])
@login_required
def check_mayor_availability():
    """API endpoint to check mayor availability for marriage solemnization"""
    try:
        data = request.get_json()
        preferred_date = data.get('preferred_date')
        preferred_time = data.get('preferred_time')
        exclude_application_id = data.get('exclude_application_id')
        
        if not preferred_date:
            return jsonify({
                'available': False,
                'message': 'Preferred date is required'
            }), 400
        
        is_available, message, available_slots = MarriageApplication.check_mayor_availability(
            preferred_date, preferred_time, exclude_application_id
        )
        
        return jsonify({
            'available': is_available,
            'message': message,
            'available_slots': available_slots or []
        })
    except Exception as e:
        return jsonify({
            'available': False,
            'message': f'Error checking availability: {str(e)}'
        }), 500
