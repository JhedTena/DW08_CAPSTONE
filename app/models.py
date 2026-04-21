from datetime import datetime, timedelta
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import secrets
import string

# Import db from app package to avoid circular imports
from app import db

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    first_name = db.Column(db.String(64))
    last_name = db.Column(db.String(64))
    role = db.Column(db.String(20), default='admin')  # admin, system_admin, municipal_admin, secretary, mho_staff, office_staff
    office = db.Column(db.String(100), nullable=True)  # Office key (mayor, business_permits, etc.) for office_staff role
    is_active = db.Column(db.Boolean, default=True)
    # active = can log in; inactive / suspended = cannot (suspended is policy-distinct in admin UI)
    account_status = db.Column(db.String(20), default='active', nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Password reset fields
    reset_token = db.Column(db.String(100), unique=True)
    reset_token_expires = db.Column(db.DateTime)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def generate_reset_token(self):
        """Generate a secure reset token (for link-based reset)"""
        token = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
        self.reset_token = token
        self.reset_token_expires = datetime.utcnow() + timedelta(hours=1)
        return token

    def generate_reset_code(self):
        """Generate a 6-digit reset code for code-based password reset"""
        code = ''.join(secrets.choice(string.digits) for _ in range(6))
        self.reset_token = code
        self.reset_token_expires = datetime.utcnow() + timedelta(minutes=15)
        return code

    def clear_reset_token(self):
        """Clear the reset token after use"""
        self.reset_token = None
        self.reset_token_expires = None
    
    def is_reset_token_valid(self):
        """Check if reset token is still valid"""
        if not self.reset_token or not self.reset_token_expires:
            return False
        return datetime.utcnow() < self.reset_token_expires
    
    def get_full_name(self):
        """Get the full name of the user"""
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        elif self.first_name:
            return self.first_name
        elif self.last_name:
            return self.last_name
        else:
            return self.username
    
    @staticmethod
    def find_by_username(username):
        """Find user by username"""
        return User.query.filter_by(username=username).first()

    @staticmethod
    def find_by_username_insensitive(username):
        """Find user by username (case-insensitive)"""
        if not username or not username.strip():
            return None
        return User.query.filter(db.func.lower(User.username) == username.strip().lower()).first()

    @staticmethod
    def find_by_email_insensitive(email):
        """Find user by email (case-insensitive)"""
        if not email or not email.strip():
            return None
        return User.query.filter(db.func.lower(User.email) == email.strip().lower()).first()
    
    @staticmethod
    def find_by_email(email):
        """Find user by email"""
        return User.query.filter_by(email=email).first()
    
    @staticmethod
    def find_by_reset_token(token):
        """Find user by reset token"""
        return User.query.filter_by(reset_token=token).first()

    @staticmethod
    def find_by_email_and_reset_code(email, code):
        """Find user by email and reset code; returns user only if code is valid (case-insensitive email)"""
        if not email or not code:
            return None
        user = User.query.filter(
            db.func.lower(User.email) == email.strip().lower(),
            User.reset_token == code.strip()
        ).first()
        if user and user.is_reset_token_valid():
            return user
        return None

    def save(self):
        """Save user to database"""
        db.session.add(self)
        db.session.commit()
        return self
    
    def __repr__(self):
        return f'<User {self.username}>'

class Citizen(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    first_name = db.Column(db.String(64))
    last_name = db.Column(db.String(64))
    middle_name = db.Column(db.String(64))
    birth_date = db.Column(db.Date)
    gender = db.Column(db.String(10))  # Male, Female, Other
    civil_status = db.Column(db.String(20))  # Single, Married, Widowed, Divorced
    nationality = db.Column(db.String(50), default='Filipino')
    
    # Address Information
    house_number = db.Column(db.String(20))
    street = db.Column(db.String(100))
    barangay = db.Column(db.String(50))
    municipality = db.Column(db.String(50), default='Nagcarlan')
    province = db.Column(db.String(50), default='Laguna')
    postal_code = db.Column(db.String(10))
    
    # Contact Information
    phone_number = db.Column(db.String(20))
    emergency_contact_name = db.Column(db.String(100))
    emergency_contact_phone = db.Column(db.String(20))
    emergency_contact_relationship = db.Column(db.String(50))
    
    # Employment Information
    occupation = db.Column(db.String(100))
    employer = db.Column(db.String(100))
    monthly_income = db.Column(db.String(50))
    
    # Account Status
    is_active = db.Column(db.Boolean, default=True)
    is_verified = db.Column(db.Boolean, default=False)
    verification_date = db.Column(db.DateTime)
    verified_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    # pending | verified | rejected (kept in sync with is_verified in app code)
    verification_status = db.Column(db.String(20), default='pending', nullable=False)
    # active | inactive | suspended (kept in sync with is_active in app code)
    account_status = db.Column(db.String(20), default='active', nullable=False)
    is_archived = db.Column(db.Boolean, default=False)  # For soft delete functionality
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Email verification fields
    email_verified = db.Column(db.Boolean, default=False)
    email_verification_token = db.Column(db.String(100), unique=True)
    email_verification_expires = db.Column(db.DateTime)
    
    # Email confirmation code fields (for Zoho Mail)
    confirmation_code = db.Column(db.String(10))
    confirmation_code_expires = db.Column(db.DateTime)
    
    # Photo information
    photo_filename = db.Column(db.String(200))  # Store uploaded photo file
    
    # Valid ID information
    valid_id_type = db.Column(db.String(50), nullable=False)  # driver_license, passport, postal_id, etc.
    valid_id_number = db.Column(db.String(50), unique=True, nullable=False)  # Primary identifier
    valid_id_filename = db.Column(db.String(200))  # Store uploaded ID file
    
    # Password reset fields
    reset_token = db.Column(db.String(100), unique=True)
    reset_token_expires = db.Column(db.DateTime)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def generate_reset_token(self):
        """Generate a secure reset token"""
        token = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
        self.reset_token = token
        self.reset_token_expires = datetime.utcnow() + timedelta(hours=1)
        return token

    def generate_reset_code(self):
        """Generate a 6-digit reset code for code-based password reset"""
        code = ''.join(secrets.choice(string.digits) for _ in range(6))
        self.reset_token = code
        self.reset_token_expires = datetime.utcnow() + timedelta(minutes=15)
        return code

    def clear_reset_token(self):
        """Clear the reset token after use"""
        self.reset_token = None
        self.reset_token_expires = None
    
    def is_reset_token_valid(self):
        """Check if reset token is still valid"""
        if not self.reset_token or not self.reset_token_expires:
            return False
        return datetime.utcnow() < self.reset_token_expires
    
    def generate_email_verification_token(self):
        """Generate a secure email verification token"""
        token = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
        self.email_verification_token = token
        self.email_verification_expires = datetime.utcnow() + timedelta(hours=24)
        return token
    
    def clear_email_verification_token(self):
        """Clear the email verification token after use"""
        self.email_verification_token = None
        self.email_verification_expires = None
    
    def is_email_verification_token_valid(self):
        """Check if email verification token is still valid"""
        if not self.email_verification_token or not self.email_verification_expires:
            return False
        return datetime.utcnow() < self.email_verification_expires
    
    def generate_confirmation_code(self):
        """Generate a 6-digit confirmation code"""
        code = ''.join(secrets.choice(string.digits) for _ in range(6))
        self.confirmation_code = code
        self.confirmation_code_expires = datetime.utcnow() + timedelta(minutes=15)
        return code
    
    def clear_confirmation_code(self):
        """Clear the confirmation code after use"""
        self.confirmation_code = None
        self.confirmation_code_expires = None
    
    def is_confirmation_code_valid(self, code):
        """Check if the provided confirmation code is valid"""
        if not self.confirmation_code or not self.confirmation_code_expires:
            return False
        if datetime.utcnow() >= self.confirmation_code_expires:
            return False
        return self.confirmation_code == code
    
    def get_full_name(self):
        """Get the full name of the citizen"""
        if self.middle_name:
            return f"{self.first_name} {self.middle_name} {self.last_name}"
        return f"{self.first_name} {self.last_name}"
    
    def get_full_address(self):
        """Get the complete address of the citizen"""
        address_parts = []
        if self.house_number:
            address_parts.append(self.house_number)
        if self.street:
            address_parts.append(self.street)
        if self.barangay:
            address_parts.append(f"Brgy. {self.barangay}")
        address_parts.extend([self.municipality, self.province])
        if self.postal_code:
            address_parts.append(self.postal_code)
        return ", ".join(address_parts)
    
    @staticmethod
    def find_by_email(email):
        """Find citizen by email"""
        return Citizen.query.filter_by(email=email).first()

    @staticmethod
    def find_by_email_insensitive(email):
        """Find citizen by email (case-insensitive)"""
        if not email or not email.strip():
            return None
        return Citizen.query.filter(db.func.lower(Citizen.email) == email.strip().lower()).first()

    @staticmethod
    def find_by_email_and_reset_code(email, code):
        """Find citizen by email and reset code; returns citizen only if code is valid"""
        citizen = Citizen.query.filter(
            db.func.lower(Citizen.email) == email.strip().lower(),
            Citizen.reset_token == code.strip()
        ).first()
        if citizen and citizen.is_reset_token_valid():
            return citizen
        return None
    
    def save(self):
        """Save citizen to database"""
        db.session.add(self)
        db.session.commit()
        return self
    
    def __repr__(self):
        return f'<Citizen {self.valid_id_number}: {self.get_full_name()}>'

class FAQ(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))

class Announcement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))

class ChatSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(100), unique=True)
    user_ip = db.Column(db.String(45))
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_activity = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(100), db.ForeignKey('chat_session.session_id'))
    message = db.Column(db.Text, nullable=False)
    response = db.Column(db.Text, nullable=False)
    is_user_message = db.Column(db.Boolean, default=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    confidence_score = db.Column(db.Float)

# Citizen Services Models

class Complaint(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    citizen_id = db.Column(db.Integer, db.ForeignKey('citizen.id'), nullable=False)
    complaint_type = db.Column(db.String(100), nullable=False)  # traffic, flooding, noise, illegal_dumping, etc.
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(200), nullable=False)
    severity = db.Column(db.String(20), default='medium')  # low, medium, high, critical
    status = db.Column(db.String(20), default='submitted')  # submitted, under_investigation, resolved, closed
    submitted_date = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_date = db.Column(db.DateTime)
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'))
    resolution_notes = db.Column(db.Text)
    photo_filename = db.Column(db.String(200))  # Store uploaded photo file for evidence
    
    # New professional fields
    contact_preference = db.Column(db.String(20), default='email')  # email, phone, sms, any
    urgency_reason = db.Column(db.Text)  # Why is this urgent?
    estimated_resolution = db.Column(db.DateTime)  # Estimated resolution date
    priority_score = db.Column(db.Integer, default=0)  # Calculated priority score
    is_anonymous = db.Column(db.Boolean, default=False)  # Anonymous complaint option
    follow_up_required = db.Column(db.Boolean, default=False)  # Requires follow-up
    public_visibility = db.Column(db.Boolean, default=True)  # Show in public complaints
    
    # Relationship
    citizen = db.relationship('Citizen', backref='complaints')
    assigned_user = db.relationship('User', backref='assigned_complaints')
    
    def __repr__(self):
        return f'<Complaint {self.complaint_type} - {self.status}>'


class MunicipalService(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    service_name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(100), nullable=False)  # taxes, permits, licensing, etc.
    description = db.Column(db.Text, nullable=False)
    office_responsible = db.Column(db.String(100), nullable=False)
    contact_number = db.Column(db.String(20))
    email = db.Column(db.String(120))
    office_hours = db.Column(db.String(200))
    requirements = db.Column(db.Text)
    fees = db.Column(db.Text)
    processing_time = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<MunicipalService {self.service_name}>'

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # For admin users
    citizen_id = db.Column(db.Integer, db.ForeignKey('citizen.id'), nullable=True)  # For citizen users
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(50), nullable=False)  # system, complaint, permit, appointment, document_request
    priority = db.Column(db.String(20), default='normal')  # low, normal, high, urgent
    related_id = db.Column(db.Integer, nullable=True)  # ID of related request/complaint/etc.
    is_read = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    read_at = db.Column(db.DateTime)
    
    # Relationships
    user = db.relationship('User', backref='notifications')
    citizen = db.relationship('Citizen', backref='notifications')
    
    def __repr__(self):
        return f'<Notification {self.notification_type} - {self.title}>'
    
    def mark_as_read(self):
        """Mark notification as read"""
        self.is_read = True
        self.read_at = datetime.utcnow()
    
    def get_user_type(self):
        """Get the type of user this notification is for"""
        if self.user_id:
            return 'admin'
        elif self.citizen_id:
            return 'citizen'
    
    def get_redirect_url(self):
        """Get the redirect URL for this notification based on its type and related_id"""
        if not self.related_id:
            return None
            
        if self.notification_type == 'complaint':
            return f'/citizen/my-complaints'
        elif self.notification_type == 'facility_request':
            return f'/citizen/facility-request/{self.related_id}'
        elif self.notification_type == 'vehicle_request':
            return f'/citizen/vehicle-request/{self.related_id}'
        elif self.notification_type == 'service_update':
            # Service updates are related to vehicle requests
            # Check if the related_id is a valid vehicle request
            from app.models import VehicleRequest
            vehicle_request = VehicleRequest.query.get(self.related_id)
            if vehicle_request:
                return f'/citizen/vehicle-request/{self.related_id}'
            # If not a vehicle request, check if it's a facility request
            from app.models import FacilityRequest
            facility_request = FacilityRequest.query.get(self.related_id)
            if facility_request:
                return f'/citizen/facility-request/{self.related_id}'
            return None
        elif self.notification_type == 'appointment':
            return f'/citizen/appointments/{self.related_id}'
        elif self.notification_type == 'document_request':
            return f'/citizen/my-documents'
        elif self.notification_type == 'mayors_clearance':
            return f'/citizen/mayors-clearance/{self.related_id}'
        elif self.notification_type == 'marriage_application':
            return f'/citizen/marriage-application/{self.related_id}'
        else:
            return None

class FacilityRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    citizen_id = db.Column(db.Integer, db.ForeignKey('citizen.id'), nullable=False)
    requester_name = db.Column(db.String(200), nullable=False)  # Auto-filled from profile
    contact_number = db.Column(db.String(20), nullable=False)
    
    # Facility Selection
    facility_type = db.Column(db.String(100), nullable=False)  # covered_court, recs_village, evacuation_center, etc.
    purpose = db.Column(db.Text, nullable=False)
    
    # Date/Time Information
    requested_date = db.Column(db.Date, nullable=False)  # Date when facility is needed
    requested_time = db.Column(db.Time, nullable=False)  # Time when facility is needed
    duration_hours = db.Column(db.Integer, default=4)  # Expected duration of use
    
    # Request Letter
    request_letter_filename = db.Column(db.String(200))  # Upload request letter
    
    # Status and Tracking
    status = db.Column(db.String(20), default='pending')  # pending, approved, completed, rejected
    submitted_date = db.Column(db.DateTime, default=datetime.utcnow)
    approved_date = db.Column(db.DateTime)
    completed_date = db.Column(db.DateTime)
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'))  # Municipal Administrator
    
    # Fees and Notes
    fees = db.Column(db.String(100))  # Based on ordinance
    admin_notes = db.Column(db.Text)
    rejection_reason = db.Column(db.Text)
    
    # Relationship
    citizen = db.relationship('Citizen', backref='facility_requests')
    assigned_user = db.relationship('User', backref='assigned_facility_requests')
    
    def __repr__(self):
        return f'<FacilityRequest {self.facility_type} - {self.status}>'

class VehicleRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    citizen_id = db.Column(db.Integer, db.ForeignKey('citizen.id'), nullable=False)
    requester_name = db.Column(db.String(200), nullable=False)
    contact_number = db.Column(db.String(20), nullable=False)
    
    # Vehicle Information
    vehicle_type = db.Column(db.String(50), nullable=False)  # ambulance, service_vehicle
    
    # Patient/Purpose Information (for ambulance)
    patient_name = db.Column(db.String(200))  # Required if ambulance
    illness_description = db.Column(db.Text)  # Required if ambulance
    destination = db.Column(db.String(200), nullable=False)  # Hospital or destination
    
    # Other Purpose (for non-ambulance)
    purpose = db.Column(db.Text)  # Purpose for other vehicles
    
    # Date/Time Information
    requested_date = db.Column(db.Date, nullable=False)
    requested_time = db.Column(db.Time, nullable=False)
    
    # Required Documents
    request_letter_filename = db.Column(db.String(200))  # Request letter
    indigency_cert_filename = db.Column(db.String(200))  # Certificate of Indigency (for ambulance)
    
    # Status and Tracking
    status = db.Column(db.String(20), default='pending')  # pending, under_review, ma_approved, approved, scheduled, in_transit, completed, rejected, …
    submitted_date = db.Column(db.DateTime, default=datetime.utcnow)
    approved_date = db.Column(db.DateTime)
    scheduled_date = db.Column(db.DateTime)  # When scheduled at MHO
    completed_date = db.Column(db.DateTime)
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'))  # Municipal Administrator or MHO Staff
    
    # Driver and Personnel Assignment
    driver_name = db.Column(db.String(100))
    nurse_name = db.Column(db.String(100))  # For ambulance requests
    
    # Notes
    admin_notes = db.Column(db.Text)
    rejection_reason = db.Column(db.Text)
    
    # Relationship
    citizen = db.relationship('Citizen', backref='vehicle_requests')
    assigned_user = db.relationship('User', backref='assigned_vehicle_requests')
    
    def __repr__(self):
        return f'<VehicleRequest {self.vehicle_type} - {self.status}>'

class MayorsClearance(db.Model):
    """Model for Mayor's Clearance requests"""
    __tablename__ = 'mayors_clearance'
    
    id = db.Column(db.Integer, primary_key=True)
    citizen_id = db.Column(db.Integer, db.ForeignKey('citizen.id'), nullable=False)
    request_id = db.Column(db.String(50), unique=True, nullable=False)  # Unique request ID
    
    # Citizen Information (auto-filled from profile)
    requester_name = db.Column(db.String(200), nullable=False)
    contact_number = db.Column(db.String(20), nullable=False)
    purpose = db.Column(db.String(200))  # e.g. Employment, Business (nullable for legacy rows)
    
    # Required Documents
    police_clearance_filename = db.Column(db.String(200))  # Police Clearance
    barangay_clearance_filename = db.Column(db.String(200))  # Barangay Clearance
    official_receipt_filename = db.Column(db.String(200))  # Official Receipt (Proof of Payment - ₱50)
    
    # Status and Tracking
    status = db.Column(db.String(20), default='submitted')  # submitted, verified, approved, completed, rejected
    submitted_date = db.Column(db.DateTime, default=datetime.utcnow)
    verified_date = db.Column(db.DateTime)  # When secretary verified
    approved_date = db.Column(db.DateTime)  # When mayor approved
    completed_date = db.Column(db.DateTime)  # When released
    
    # Assignment and Notes
    verified_by = db.Column(db.Integer, db.ForeignKey('user.id'))  # Secretary who verified
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))  # Mayor/Admin who approved
    released_by = db.Column(db.Integer, db.ForeignKey('user.id'))  # Secretary who released
    
    # Notes and Rejection
    verification_notes = db.Column(db.Text)  # Secretary notes
    rejection_reason = db.Column(db.Text)  # If rejected
    admin_notes = db.Column(db.Text)  # General admin notes
    
    # Relationships
    citizen = db.relationship('Citizen', backref='mayors_clearances')
    verifier = db.relationship('User', foreign_keys=[verified_by], backref='verified_clearances')
    approver = db.relationship('User', foreign_keys=[approved_by], backref='approved_clearances')
    releaser = db.relationship('User', foreign_keys=[released_by], backref='released_clearances')
    
    def generate_request_id(self):
        """Generate unique request ID: MC-YYYYMMDD-XXXX"""
        from datetime import datetime
        date_str = datetime.utcnow().strftime('%Y%m%d')
        # Get count of requests today
        today_requests = MayorsClearance.query.filter(
            MayorsClearance.request_id.like(f'MC-{date_str}-%')
        ).count()
        sequence = str(today_requests + 1).zfill(4)
        return f'MC-{date_str}-{sequence}'
    
    def __repr__(self):
        return f'<MayorsClearance {self.request_id} - {self.status}>'

class MarriageApplication(db.Model):
    """Model for Marriage Application/Solemnization requests"""
    __tablename__ = 'marriage_application'
    
    id = db.Column(db.Integer, primary_key=True)
    citizen_id = db.Column(db.Integer, db.ForeignKey('citizen.id'), nullable=False)
    request_id = db.Column(db.String(50), unique=True, nullable=False)  # Unique request ID: MA-YYYYMMDD-XXXX
    
    # Couple Information
    groom_name = db.Column(db.String(200), nullable=False)
    groom_address = db.Column(db.String(300), nullable=False)
    bride_name = db.Column(db.String(200), nullable=False)
    bride_address = db.Column(db.String(300), nullable=False)
    contact_number = db.Column(db.String(20), nullable=False)
    
    # Wedding Details
    preferred_wedding_date = db.Column(db.Date, nullable=False)  # Requested by couple
    scheduled_wedding_date = db.Column(db.Date)  # Assigned by secretary
    scheduled_wedding_time = db.Column(db.Time)  # Assigned by secretary
    wedding_venue = db.Column(db.String(200))  # Assigned by secretary
    actual_solemnization_date = db.Column(db.Date)  # Actual date when solemnized
    
    # Required Documents
    marriage_license_filename = db.Column(db.String(200))  # Marriage License
    sponsors_list_filename = db.Column(db.String(200))  # Complete List of Sponsors
    official_receipt_filename = db.Column(db.String(200))  # Official Receipt (₱1,600)
    marriage_certificate_copy_filename = db.Column(db.String(200))  # Secretary-uploaded copy before release
    
    # Status and Tracking (Citizen Charter Workflow)
    status = db.Column(db.String(30), default='submitted')  # submitted, under_review, scheduled, paid, solemnized, released, rejected
    submitted_date = db.Column(db.DateTime, default=datetime.utcnow)
    under_review_date = db.Column(db.DateTime)  # When secretary starts review
    scheduled_date = db.Column(db.DateTime)  # When secretary schedules wedding
    paid_date = db.Column(db.DateTime)  # When payment is confirmed
    solemnized_date = db.Column(db.DateTime)  # When mayor solemnized
    released_date = db.Column(db.DateTime)  # When certificate released
    completed_date = db.Column(db.DateTime)  # When CSM completed
    
    # Assignment and Notes
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))  # Secretary who reviewed
    scheduled_by = db.Column(db.Integer, db.ForeignKey('user.id'))  # Secretary who scheduled
    payment_verified_by = db.Column(db.Integer, db.ForeignKey('user.id'))  # Treasurer who verified payment
    solemnized_by = db.Column(db.Integer, db.ForeignKey('user.id'))  # Mayor who solemnized
    released_by = db.Column(db.Integer, db.ForeignKey('user.id'))  # Secretary who released certificate
    
    # Notes and Rejection
    review_notes = db.Column(db.Text)  # Secretary review notes
    scheduling_notes = db.Column(db.Text)  # Wedding briefing and scheduling notes
    payment_notes = db.Column(db.Text)  # Payment verification notes
    marriage_contract_signed = db.Column(db.Boolean, default=False)  # Marriage contract signing status
    rejection_reason = db.Column(db.Text)  # If rejected
    admin_notes = db.Column(db.Text)  # General admin notes
    
    # Relationships
    citizen = db.relationship('Citizen', backref='marriage_applications')
    reviewer = db.relationship('User', foreign_keys=[reviewed_by], backref='reviewed_marriages')
    scheduler = db.relationship('User', foreign_keys=[scheduled_by], backref='scheduled_marriages')
    payment_verifier = db.relationship('User', foreign_keys=[payment_verified_by], backref='payment_verified_marriages')
    solemnizer = db.relationship('User', foreign_keys=[solemnized_by], backref='solemnized_marriages')
    releaser = db.relationship('User', foreign_keys=[released_by], backref='released_marriages')
    
    def generate_request_id(self):
        """Generate unique request ID: MA-YYYYMMDD-XXXX"""
        from datetime import datetime
        date_str = datetime.utcnow().strftime('%Y%m%d')
        # Get count of requests today
        today_requests = MarriageApplication.query.filter(
            MarriageApplication.request_id.like(f'MA-{date_str}-%')
        ).count()
        sequence = str(today_requests + 1).zfill(4)
        return f'MA-{date_str}-{sequence}'
    
    @staticmethod
    def check_mayor_availability(preferred_date, preferred_time=None, exclude_application_id=None):
        """
        Check if mayor is available on the preferred wedding date
        Returns: (is_available: bool, conflict_message: str, available_slots: list)
        """
        from datetime import datetime, timedelta, time
        
        if isinstance(preferred_date, str):
            preferred_date = datetime.strptime(preferred_date, '%Y-%m-%d').date()
        
        # Check for conflicting marriage applications
        conflicting_applications = MarriageApplication.query.filter(
            MarriageApplication.status.in_(['scheduled', 'paid', 'solemnized']),
            MarriageApplication.id != exclude_application_id if exclude_application_id else True
        ).all()
        
        conflicts = []
        for app in conflicting_applications:
            if app.scheduled_wedding_date == preferred_date:
                if app.scheduled_wedding_time:
                    conflicts.append(app.scheduled_wedding_time)
                    if preferred_time and app.scheduled_wedding_time == preferred_time:
                        return False, f"Mayor is already scheduled for a wedding on {preferred_date.strftime('%B %d, %Y')} at {preferred_time.strftime('%I:%M %p')}", []
                else:
                    return False, f"Mayor is already scheduled for a wedding on {preferred_date.strftime('%B %d, %Y')}", []
        
        # Check for other mayor's office commitments (if any)
        # For now, we'll assume mayor can handle multiple weddings per day if times don't conflict
        
        if preferred_time:
            # Check if the specific time conflicts
            for conflict_time in conflicts:
                # If times are within 2 hours of each other, consider it a conflict
                time_diff = abs((datetime.combine(preferred_date, preferred_time) - 
                                datetime.combine(preferred_date, conflict_time)).total_seconds() / 3600)
                if time_diff < 2:
                    return False, f"Mayor has another wedding scheduled at {conflict_time.strftime('%I:%M %p')} on this date", []
        
        # Suggest available time slots (9 AM to 5 PM, every 2 hours)
        available_slots = []
        for hour in range(9, 17, 2):  # 9 AM, 11 AM, 1 PM, 3 PM, 5 PM
            slot_time = time(hour, 0)
            # Check if this slot conflicts with existing appointments
            slot_conflicts = [t for t in conflicts if abs((datetime.combine(preferred_date, slot_time) - 
                                                          datetime.combine(preferred_date, t)).total_seconds() / 3600) < 2]
            if not slot_conflicts:
                available_slots.append(slot_time.strftime('%I:%M %p'))
        
        if conflicts:
            return True, f"Mayor is available, but has other weddings scheduled on this date. Suggested times: {', '.join(available_slots) if available_slots else 'Contact office for availability'}", available_slots
        
        return True, "Available", available_slots
    
    def __repr__(self):
        return f'<MarriageApplication {self.request_id} - {self.status}>'

class MedicalPersonnel(db.Model):
    """Model for medical personnel (drivers, nurses, doctors)"""
    __tablename__ = 'medical_personnel'
    
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.String(50), unique=True, nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    middle_name = db.Column(db.String(100))
    
    # Contact Information
    email = db.Column(db.String(120), unique=True)
    phone_number = db.Column(db.String(20), nullable=False)
    emergency_contact = db.Column(db.String(100))
    emergency_contact_phone = db.Column(db.String(20))
    
    # Professional Information
    role = db.Column(db.String(50), nullable=False)  # driver, nurse, doctor, paramedic
    license_number = db.Column(db.String(100))  # Professional license
    license_expiry = db.Column(db.Date)
    specialization = db.Column(db.String(100))  # For medical staff
    years_of_experience = db.Column(db.Integer)
    
    # Employment Information
    employment_status = db.Column(db.String(20), default='active')  # active, on_leave, suspended, inactive
    date_hired = db.Column(db.Date, nullable=False)
    contract_type = db.Column(db.String(20))  # permanent, temporary, contractual
    
    # Availability and Status
    current_status = db.Column(db.String(20), default='available')  # available, assigned, on_duty, off_duty, on_leave
    shift_schedule = db.Column(db.String(50))  # morning, afternoon, night, flexible
    
    # Current Assignment
    current_assignment = db.Column(db.String(200))  # Description of current task/assignment
    assigned_vehicle_id = db.Column(db.Integer, db.ForeignKey('ambulance.id'))
    
    # Performance and Notes
    performance_rating = db.Column(db.Float)  # 1-5 rating
    notes = db.Column(db.Text)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    def get_full_name(self):
        """Get full name of personnel"""
        if self.middle_name:
            return f"{self.first_name} {self.middle_name} {self.last_name}"
        return f"{self.first_name} {self.last_name}"
    
    def __repr__(self):
        return f'<MedicalPersonnel {self.employee_id}: {self.get_full_name()} - {self.role}>'

class Ambulance(db.Model):
    """Model for ambulance fleet management"""
    __tablename__ = 'ambulance'
    
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.String(50), unique=True, nullable=False)  # AMB-001, etc.
    plate_number = db.Column(db.String(20), unique=True, nullable=False)
    
    # Vehicle Information
    make = db.Column(db.String(50))  # Toyota, Ford, etc.
    model = db.Column(db.String(50))
    year = db.Column(db.Integer)
    color = db.Column(db.String(30))
    
    # Vehicle Type and Capacity
    vehicle_type = db.Column(db.String(50))  # Type 1, Type 2, Type 3 (Emergency)
    capacity = db.Column(db.Integer, default=2)  # Patient capacity
    equipment_level = db.Column(db.String(50))  # Basic, Advanced, Critical Care
    
    # Status and Availability
    status = db.Column(db.String(20), default='available')  # available, in_use, maintenance, out_of_service
    last_maintenance = db.Column(db.Date)
    next_maintenance = db.Column(db.Date)
    mileage = db.Column(db.Integer, default=0)
    
    # Current Assignment
    current_driver_id = db.Column(db.Integer, db.ForeignKey('medical_personnel.id'))
    current_nurse_id = db.Column(db.Integer, db.ForeignKey('medical_personnel.id'))
    current_request_id = db.Column(db.Integer, db.ForeignKey('vehicle_request.id'))
    
    # Location and Tracking
    current_location = db.Column(db.String(200))
    base_station = db.Column(db.String(100), default='Municipal Health Office')
    
    # Equipment and Features
    has_oxygen = db.Column(db.Boolean, default=True)
    has_defibrillator = db.Column(db.Boolean, default=True)
    has_stretcher = db.Column(db.Boolean, default=True)
    has_wheelchair = db.Column(db.Boolean, default=True)
    additional_equipment = db.Column(db.Text)  # JSON or comma-separated list
    
    # Notes and History
    notes = db.Column(db.Text)
    total_trips = db.Column(db.Integer, default=0)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationships
    driver = db.relationship('MedicalPersonnel', foreign_keys=[current_driver_id], backref='driving_ambulance')
    nurse = db.relationship('MedicalPersonnel', foreign_keys=[current_nurse_id], backref='assigned_ambulance')
    current_request = db.relationship('VehicleRequest', foreign_keys=[current_request_id], backref='assigned_ambulance')
    
    def check_availability(self, requested_date, requested_time, exclude_request_id=None):
        """
        Check if ambulance is available on the requested date and time
        Returns: (is_available: bool, conflict_message: str)
        """
        from datetime import datetime, timedelta
        
        if self.status not in ['available']:
            return False, f"Ambulance is currently {self.status.replace('_', ' ').title()}"
        
        if not self.is_active:
            return False, "Ambulance is not active"
        
        # Convert requested_date and requested_time to datetime
        if isinstance(requested_date, str):
            requested_date = datetime.strptime(requested_date, '%Y-%m-%d').date()
        if isinstance(requested_time, str):
            requested_time = datetime.strptime(requested_time, '%H:%M').time()
        
        requested_datetime = datetime.combine(requested_date, requested_time)
        # Assume vehicle requests last 2-4 hours on average
        end_datetime = requested_datetime + timedelta(hours=3)
        
        # Check for conflicting requests
        conflicting_requests = VehicleRequest.query.filter(
            VehicleRequest.vehicle_type == 'ambulance',
            VehicleRequest.status.in_(['pending', 'ma_approved', 'approved', 'in_transit']),
            VehicleRequest.id != exclude_request_id if exclude_request_id else True
        ).all()
        
        for req in conflicting_requests:
            req_datetime = datetime.combine(req.requested_date, req.requested_time)
            req_end_datetime = req_datetime + timedelta(hours=3)  # Average duration
            
            # Check if time ranges overlap
            if (requested_datetime < req_end_datetime and end_datetime > req_datetime):
                return False, f"Ambulance is already scheduled on {req.requested_date.strftime('%B %d, %Y')} at {req.requested_time.strftime('%I:%M %p')}"
        
        return True, "Available"
    
    def __repr__(self):
        return f'<Ambulance {self.vehicle_id} - {self.status}>'

class MedicalActivity(db.Model):
    """Model for tracking medical service activities and history"""
    __tablename__ = 'medical_activity'
    
    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey('vehicle_request.id'), nullable=False)
    ambulance_id = db.Column(db.Integer, db.ForeignKey('ambulance.id'))
    
    # Activity Information
    activity_type = db.Column(db.String(50), nullable=False)  # scheduled, dispatched, picked_up, delivered, completed, cancelled
    description = db.Column(db.Text)
    patient_name = db.Column(db.String(200))
    
    # Personnel Involved
    driver_id = db.Column(db.Integer, db.ForeignKey('medical_personnel.id'))
    nurse_id = db.Column(db.Integer, db.ForeignKey('medical_personnel.id'))
    
    # Status and Results
    activity_status = db.Column(db.String(20), default='ongoing')  # ongoing, completed, cancelled, failed
    outcome = db.Column(db.Text)  # Result or notes about the activity
    
    # Location and Time
    start_location = db.Column(db.String(200))
    end_location = db.Column(db.String(200))
    start_time = db.Column(db.DateTime)
    end_time = db.Column(db.DateTime)
    duration_minutes = db.Column(db.Integer)
    
    # Timestamps
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    # Relationships
    request = db.relationship('VehicleRequest', backref='activities')
    ambulance = db.relationship('Ambulance', backref='activities')
    driver = db.relationship('MedicalPersonnel', foreign_keys=[driver_id], backref='driver_activities')
    nurse = db.relationship('MedicalPersonnel', foreign_keys=[nurse_id], backref='nurse_activities')
    created_by_user = db.relationship('User', backref='medical_activities')
    
    def __repr__(self):
        return f'<MedicalActivity {self.activity_type} - Request #{self.request_id}>'

class PersonnelSchedule(db.Model):
    """Model for scheduling medical personnel shifts"""
    __tablename__ = 'personnel_schedule'
    
    id = db.Column(db.Integer, primary_key=True)
    personnel_id = db.Column(db.Integer, db.ForeignKey('medical_personnel.id'), nullable=False)
    
    # Schedule Information
    date = db.Column(db.Date, nullable=False)
    shift_type = db.Column(db.String(20), nullable=False)  # morning, afternoon, night, full_day
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    
    # Status
    status = db.Column(db.String(20), default='scheduled')  # scheduled, completed, cancelled, no_show
    notes = db.Column(db.Text)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    # Relationships
    personnel = db.relationship('MedicalPersonnel', backref='schedules')
    created_by_user = db.relationship('User', backref='created_schedules')
    
    def __repr__(self):
        return f'<PersonnelSchedule {self.personnel_id} - {self.date} {self.shift_type}>'

class Log(db.Model):
    """Model for system logging and audit trails"""
    __tablename__ = 'system_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    level = db.Column(db.String(20), nullable=False)  # INFO, WARNING, ERROR, CRITICAL
    message = db.Column(db.Text, nullable=False)
    module = db.Column(db.String(100))  # Which module/component generated the log
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    citizen_id = db.Column(db.Integer, db.ForeignKey('citizen.id'), nullable=True)
    ip_address = db.Column(db.String(45))  # IPv4 or IPv6
    user_agent = db.Column(db.String(500))  # Browser/client information
    
    # Additional context
    request_method = db.Column(db.String(10))  # GET, POST, PUT, DELETE
    request_path = db.Column(db.String(500))  # URL path
    response_status = db.Column(db.Integer)  # HTTP status code
    
    # Timestamps
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    user = db.relationship('User', backref='logs')
    citizen = db.relationship('Citizen', backref='logs')
    
    def __repr__(self):
        return f'<Log {self.level} - {self.message[:50]}...>'
    
    @staticmethod
    def log_info(message, module=None, user_id=None, citizen_id=None, **kwargs):
        """Log an info message"""
        log = Log(
            level='INFO',
            message=message,
            module=module,
            user_id=user_id,
            citizen_id=citizen_id,
            **kwargs
        )
        db.session.add(log)
        db.session.commit()
        return log
    
    @staticmethod
    def log_warning(message, module=None, user_id=None, citizen_id=None, **kwargs):
        """Log a warning message"""
        log = Log(
            level='WARNING',
            message=message,
            module=module,
            user_id=user_id,
            citizen_id=citizen_id,
            **kwargs
        )
        db.session.add(log)
        db.session.commit()
        return log
    
    @staticmethod
    def log_error(message, module=None, user_id=None, citizen_id=None, **kwargs):
        """Log an error message"""
        log = Log(
            level='ERROR',
            message=message,
            module=module,
            user_id=user_id,
            citizen_id=citizen_id,
            **kwargs
        )
        db.session.add(log)
        db.session.commit()
        return log
    
    @staticmethod
    def log_critical(message, module=None, user_id=None, citizen_id=None, **kwargs):
        """Log a critical message"""
        log = Log(
            level='CRITICAL',
            message=message,
            module=module,
            user_id=user_id,
            citizen_id=citizen_id,
            **kwargs
        )
        db.session.add(log)
        db.session.commit()
        return log

class Facility(db.Model):
    """Model for municipal facilities (Covered Court, RECS Village, etc.)"""
    __tablename__ = 'facility'
    
    id = db.Column(db.Integer, primary_key=True)
    facility_name = db.Column(db.String(200), nullable=False)
    facility_type = db.Column(db.String(100), nullable=False)  # covered_court, recs_village, evacuation_center, etc.
    capacity = db.Column(db.Integer, default=0)
    location = db.Column(db.String(200))
    description = db.Column(db.Text)
    amenities = db.Column(db.Text)  # JSON or comma-separated list
    fees = db.Column(db.String(100))
    contact_person = db.Column(db.String(100))
    contact_number = db.Column(db.String(20))
    is_active = db.Column(db.Boolean, default=True)
    is_available = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    def check_availability(self, requested_date, requested_time, duration_hours, exclude_request_id=None):
        """
        Check if facility is available on the requested date and time
        Returns: (is_available: bool, conflict_message: str)
        """
        from datetime import datetime, timedelta
        
        try:
            # Check if facility is active (handle missing columns gracefully)
            # Skip is_available check as it might not exist in the table
            if hasattr(self, 'is_active'):
                try:
                    if not self.is_active:
                        return False, "Facility is currently not active"
                except Exception:
                    # Column might not exist, continue
                    pass
        except Exception:
            # If we can't check status, continue with conflict checking
            pass
        
        # Convert requested_date and requested_time to datetime
        if isinstance(requested_date, str):
            requested_date = datetime.strptime(requested_date, '%Y-%m-%d').date()
        if isinstance(requested_time, str):
            requested_time = datetime.strptime(requested_time, '%H:%M').time()
        
        requested_datetime = datetime.combine(requested_date, requested_time)
        end_datetime = requested_datetime + timedelta(hours=duration_hours)
        
        # Check for conflicting requests
        try:
            conflicting_requests = FacilityRequest.query.filter(
                FacilityRequest.facility_type == self.facility_type,
                FacilityRequest.status.in_(['pending', 'approved']),
                FacilityRequest.id != exclude_request_id if exclude_request_id else True
            ).all()
            
            for req in conflicting_requests:
                req_datetime = datetime.combine(req.requested_date, req.requested_time)
                req_end_datetime = req_datetime + timedelta(hours=req.duration_hours or 4)
                
                # Check if time ranges overlap
                if (requested_datetime < req_end_datetime and end_datetime > req_datetime):
                    return False, f"Facility is already booked on {req.requested_date.strftime('%B %d, %Y')} at {req.requested_time.strftime('%I:%M %p')}"
        except Exception as e:
            # If there's an error checking conflicts, assume available but note it
            return True, "Available (conflict check unavailable)"
        
        return True, "Available"
    
    def __repr__(self):
        return f'<Facility {self.facility_name}>'

class CSMFeedback(db.Model):
    """Citizen Service Management Feedback"""
    __tablename__ = 'csm_feedback'
    
    id = db.Column(db.Integer, primary_key=True)
    request_type = db.Column(db.String(50), nullable=False)  # facility_request, vehicle_request, mayors_clearance
    request_id = db.Column(db.Integer, nullable=False)
    citizen_id = db.Column(db.Integer, db.ForeignKey('citizen.id'), nullable=False)
    
    # Rating fields
    service_rating = db.Column(db.Integer)  # 1-5
    staff_rating = db.Column(db.Integer)  # 1-5
    timeliness_rating = db.Column(db.Integer)  # 1-5
    overall_rating = db.Column(db.Float)  # Calculated average
    
    # Feedback text
    comments = db.Column(db.Text)
    
    # Timestamp
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    citizen = db.relationship('Citizen', backref='csm_feedbacks')
    
    def calculate_overall_rating(self):
        """Calculate overall rating from individual ratings"""
        ratings = []
        if self.service_rating:
            ratings.append(self.service_rating)
        if self.staff_rating:
            ratings.append(self.staff_rating)
        if self.timeliness_rating:
            ratings.append(self.timeliness_rating)
        
        if ratings:
            return sum(ratings) / len(ratings)
        return 0
    
    def __repr__(self):
        return f'<CSMFeedback {self.request_type} - {self.request_id}>'

class SystemConfig(db.Model):
    """System Configuration Settings"""
    __tablename__ = 'system_config'
    
    id = db.Column(db.Integer, primary_key=True)
    config_key = db.Column(db.String(100), unique=True, nullable=False)
    config_value = db.Column(db.Text)
    config_type = db.Column(db.String(20), default='string')  # string, integer, boolean, json
    category = db.Column(db.String(50))  # notification, backup, system, email, sms
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    updated_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    @staticmethod
    def get_config(key, default=None):
        """Get configuration value"""
        config = SystemConfig.query.filter_by(config_key=key).first()
        if not config:
            return default
        
        # Convert value based on type
        if config.config_type == 'integer':
            try:
                return int(config.config_value)
            except:
                return default
        elif config.config_type == 'boolean':
            return config.config_value.lower() in ('true', '1', 'yes', 'on')
        elif config.config_type == 'json':
            try:
                import json
                return json.loads(config.config_value)
            except:
                return default
        else:
            return config.config_value
    
    @staticmethod
    def set_config(key, value, config_type='string', category=None, description=None, updated_by=None):
        """Set configuration value"""
        config = SystemConfig.query.filter_by(config_key=key).first()
        
        if config:
            config.config_value = str(value)
            config.config_type = config_type
            if category:
                config.category = category
            if description:
                config.description = description
            if updated_by:
                config.updated_by = updated_by
            config.updated_at = datetime.utcnow()
        else:
            config = SystemConfig(
                config_key=key,
                config_value=str(value),
                config_type=config_type,
                category=category,
                description=description,
                updated_by=updated_by
            )
            db.session.add(config)
        
        db.session.commit()
        return config
    
    def __repr__(self):
        return f'<SystemConfig {self.config_key} = {self.config_value}>'

class AuditLog(db.Model):
    """Audit Trail for system actions"""
    __tablename__ = 'audit_log'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    action = db.Column(db.String(50), nullable=False)  # create, update, delete, login, logout, etc.
    module = db.Column(db.String(100), nullable=False)  # user_management, facility_management, etc.
    entity_type = db.Column(db.String(100))  # User, Facility, Vehicle, etc.
    entity_id = db.Column(db.Integer)
    
    # Change tracking
    old_value = db.Column(db.Text)  # JSON string of old values
    new_value = db.Column(db.Text)  # JSON string of new values
    change_summary = db.Column(db.Text)
    
    # Request information
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(500))
    request_method = db.Column(db.String(10))
    request_path = db.Column(db.String(500))
    
    # Timestamp
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationship
    user = db.relationship('User', backref='audit_logs')
    
    @staticmethod
    def log_action(action, module, user_id=None, entity_type=None, entity_id=None,
                   old_value=None, new_value=None, change_summary=None,
                   ip_address=None, request_method=None, request_path=None, **kwargs):
        """Log an audit action"""
        log = AuditLog(
            action=action,
            module=module,
            user_id=user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            old_value=old_value,
            new_value=new_value,
            change_summary=change_summary,
            ip_address=ip_address,
            request_method=request_method,
            request_path=request_path,
            **kwargs
        )
        db.session.add(log)
        db.session.commit()
        return log
    
    def __repr__(self):
        return f'<AuditLog {self.action} - {self.module} - {self.timestamp}>'

class Appointment(db.Model):
    """Online Appointment System for Municipal Offices"""
    __tablename__ = 'appointment'
    
    id = db.Column(db.Integer, primary_key=True)
    appointment_number = db.Column(db.String(50), unique=True, nullable=False)  # APT-YYYYMMDD-XXXX
    
    # Citizen Information
    citizen_id = db.Column(db.Integer, db.ForeignKey('citizen.id'), nullable=False)
    citizen_name = db.Column(db.String(200), nullable=False)  # Auto-filled from profile
    contact_number = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(120))
    
    # Office and Service Information
    office = db.Column(db.String(100), nullable=False)  # mayor, business_permits, assessor, treasurer, etc.
    office_name = db.Column(db.String(200), nullable=False)  # Display name
    service = db.Column(db.String(200), nullable=False)  # Service name from citizen charter
    service_description = db.Column(db.Text)  # Optional service description
    
    # Appointment Date and Time
    appointment_date = db.Column(db.Date, nullable=False)
    appointment_time = db.Column(db.Time, nullable=False)
    duration_minutes = db.Column(db.Integer, default=30)  # Default 30 minutes
    
    # Purpose and Notes
    purpose = db.Column(db.Text)  # Purpose of appointment
    additional_notes = db.Column(db.Text)  # Additional information
    
    # Status and Tracking
    status = db.Column(db.String(20), default='pending')  # pending, confirmed, completed, cancelled, no_show
    submitted_date = db.Column(db.DateTime, default=datetime.utcnow)
    confirmed_date = db.Column(db.DateTime)
    confirmed_by = db.Column(db.Integer, db.ForeignKey('user.id'))  # User who confirmed
    completed_date = db.Column(db.DateTime)
    completed_by = db.Column(db.Integer, db.ForeignKey('user.id'))  # User who marked as completed
    cancelled_date = db.Column(db.DateTime)
    cancelled_by = db.Column(db.Integer, db.ForeignKey('user.id'))  # User who cancelled
    cancellation_reason = db.Column(db.Text)
    no_show_date = db.Column(db.DateTime)  # Date when marked as no-show
    
    # Admin Assignment
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'))  # Office staff assigned
    admin_notes = db.Column(db.Text)  # Internal notes
    
    # Reminders
    reminder_sent = db.Column(db.Boolean, default=False)
    reminder_sent_date = db.Column(db.DateTime)
    
    # Relationships
    citizen = db.relationship('Citizen', backref='appointments')
    assigned_user = db.relationship('User', foreign_keys=[assigned_to], backref='assigned_appointments')
    confirmed_user = db.relationship('User', foreign_keys=[confirmed_by], backref='confirmed_appointments')
    completed_user = db.relationship('User', foreign_keys=[completed_by], backref='completed_appointments')
    cancelled_user = db.relationship('User', foreign_keys=[cancelled_by], backref='cancelled_appointments')
    
    @staticmethod
    def generate_appointment_number():
        """Generate unique appointment number: APT-YYYYMMDD-XXXX"""
        today = datetime.utcnow().date()
        date_str = today.strftime('%Y%m%d')
        
        # Get the last appointment number for today
        last_appointment = Appointment.query.filter(
            Appointment.appointment_number.like(f'APT-{date_str}-%')
        ).order_by(Appointment.id.desc()).first()
        
        if last_appointment:
            # Extract the sequence number
            try:
                sequence = int(last_appointment.appointment_number.split('-')[-1])
                sequence += 1
            except:
                sequence = 1
        else:
            sequence = 1
        
        return f'APT-{date_str}-{sequence:04d}'
    
    def get_status_badge_class(self):
        """Get Bootstrap badge class for status"""
        status_classes = {
            'pending': 'bg-warning-subtle text-warning',
            'confirmed': 'bg-info-subtle text-info',
            'completed': 'bg-success-subtle text-success',
            'cancelled': 'bg-danger-subtle text-danger',
            'no_show': 'bg-secondary-subtle text-secondary'
        }
        return status_classes.get(self.status, 'bg-secondary-subtle text-secondary')
    
    def can_be_cancelled(self):
        """Check if appointment can be cancelled (at least 24 hours before)"""
        if self.status in ['cancelled', 'completed', 'no_show']:
            return False
        
        appointment_datetime = datetime.combine(self.appointment_date, self.appointment_time)
        hours_until = (appointment_datetime - datetime.utcnow()).total_seconds() / 3600
        return hours_until >= 24
    
    def can_be_rescheduled(self):
        """Check if appointment can be rescheduled"""
        return self.status in ['pending', 'confirmed'] and self.can_be_cancelled()
    
    def __repr__(self):
        return f'<Appointment {self.appointment_number} - {self.office} - {self.status}>'
