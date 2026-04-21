from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, PasswordField, BooleanField, SubmitField, TextAreaField, SelectField, DateField, FloatField, IntegerField, TimeField
from wtforms.validators import DataRequired, Email, Length, EqualTo, ValidationError, Optional
from app.models import User, Citizen

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Remember Me')
    submit = SubmitField('Sign In')

class ForgotPasswordForm(FlaskForm):
    email = StringField('Email or Username', validators=[DataRequired()])  # Staff use username, citizens use email
    submit = SubmitField('Request Password Reset')

class ResetCodeForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    code = StringField('Reset Code', validators=[
        DataRequired(),
        Length(min=6, max=6, message='Enter the 6-digit code from your email')
    ])
    submit = SubmitField('Verify Code')

class ResetPasswordForm(FlaskForm):
    password = PasswordField('New Password', validators=[
        DataRequired(),
        Length(min=8, message='Password must be at least 8 characters long')
    ])
    password2 = PasswordField('Confirm New Password', validators=[
        DataRequired(),
        EqualTo('password', message='Passwords must match')
    ])
    submit = SubmitField('Reset Password')

class ChangePasswordForm(FlaskForm):
    current_password = PasswordField('Current Password', validators=[DataRequired()])
    new_password = PasswordField('New Password', validators=[
        DataRequired(),
        Length(min=8, message='Password must be at least 8 characters long')
    ])
    new_password2 = PasswordField('Confirm New Password', validators=[
        DataRequired(),
        EqualTo('new_password', message='Passwords must match')
    ])
    submit = SubmitField('Change Password')

class ProfileForm(FlaskForm):
    first_name = StringField('First Name', validators=[DataRequired(), Length(max=64)])
    last_name = StringField('Last Name', validators=[DataRequired(), Length(max=64)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    photo = FileField('Profile Photo', validators=[
        FileAllowed(['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'svg', 'tiff', 'tif'], 'Only image files are allowed!')
    ])
    submit = SubmitField('Update Profile')

class FAQForm(FlaskForm):
    question = TextAreaField('Question', validators=[DataRequired()])
    answer = TextAreaField('Answer', validators=[DataRequired()])
    category = SelectField('Category', choices=[
        ('general', 'General'),
        ('services', 'Municipal Services'),
        ('permits', 'Permits & Licenses'),
        ('taxes', 'Taxes & Fees'),
        ('complaints', 'Complaints & Concerns'),
        ('other', 'Other')
    ])
    submit = SubmitField('Save FAQ')

class AnnouncementForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired(), Length(max=200)])
    content = TextAreaField('Content', validators=[DataRequired()])
    submit = SubmitField('Save Announcement')

# Citizen Forms
class CitizenRegistrationForm(FlaskForm):
    first_name = StringField('First Name', validators=[DataRequired(), Length(max=64)])
    middle_name = StringField('Middle Name', validators=[Optional(), Length(max=64)])
    last_name = StringField('Last Name', validators=[DataRequired(), Length(max=64)])
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[
        DataRequired(),
        Length(min=8, message='Password must be at least 8 characters long')
    ])
    password2 = PasswordField('Confirm Password', validators=[
        DataRequired(),
        EqualTo('password', message='Passwords must match')
    ])
    
    submit = SubmitField('Create Account')
    
    def validate_email(self, field):
        citizen = Citizen.query.filter_by(email=field.data).first()
        if citizen:
            raise ValidationError('This email address is already registered.')

class CitizenLoginForm(FlaskForm):
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Remember Me')
    submit = SubmitField('Sign In')

class UnifiedLoginForm(FlaskForm):
    email = StringField('Email or Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Remember Me')
    submit = SubmitField('Sign In')

class CitizenForgotPasswordForm(FlaskForm):
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    submit = SubmitField('Request Password Reset')

class CitizenResetPasswordForm(FlaskForm):
    password = PasswordField('New Password', validators=[
        DataRequired(),
        Length(min=8, message='Password must be at least 8 characters long')
    ])
    password2 = PasswordField('Confirm New Password', validators=[
        DataRequired(),
        EqualTo('password', message='Passwords must match')
    ])
    submit = SubmitField('Reset Password')

class EmailConfirmationForm(FlaskForm):
    confirmation_code = StringField('Confirmation Code', validators=[
        DataRequired(),
        Length(min=6, max=6, message='Confirmation code must be 6 digits')
    ], render_kw={'placeholder': 'Enter 6-digit code', 'maxlength': '6', 'pattern': '[0-9]{6}'})
    submit = SubmitField('Verify Email')

class CitizenProfileForm(FlaskForm):
    first_name = StringField('First Name', validators=[DataRequired(), Length(max=64)])
    last_name = StringField('Last Name', validators=[DataRequired(), Length(max=64)])
    middle_name = StringField('Middle Name', validators=[Length(max=64)])
    birth_date = DateField('Birth Date', validators=[DataRequired()])
    gender = SelectField('Gender', validators=[DataRequired()], choices=[
        ('Male', 'Male'),
        ('Female', 'Female'),
        ('Other', 'Other')
    ])
    civil_status = SelectField('Civil Status', validators=[DataRequired()], choices=[
        ('Single', 'Single'),
        ('Married', 'Married'),
        ('Widowed', 'Widowed'),
        ('Divorced', 'Divorced')
    ])
    nationality = StringField('Nationality')
    
    # Address fields
    house_number = StringField('House Number', validators=[Length(max=20)])
    street = StringField('Street', validators=[Length(max=100)])
    barangay = StringField('Barangay', validators=[DataRequired(), Length(max=50)])
    postal_code = StringField('Postal Code', validators=[Length(max=10)])
    
    # Contact fields
    phone_number = StringField('Phone Number', validators=[Length(max=20)])
    emergency_contact_name = StringField('Emergency Contact Name', validators=[Length(max=100)])
    emergency_contact_phone = StringField('Emergency Contact Phone', validators=[Length(max=20)])
    emergency_contact_relationship = StringField('Relationship to Emergency Contact', validators=[Length(max=50)])
    
    # Employment fields
    occupation = StringField('Occupation', validators=[Length(max=100)])
    employer = StringField('Employer', validators=[Length(max=100)])
    monthly_income = SelectField('Monthly Income Range', choices=[
        ('Below 10,000', 'Below ₱10,000'),
        ('10,000-20,000', '₱10,000 - ₱20,000'),
        ('20,000-30,000', '₱20,000 - ₱30,000'),
        ('30,000-50,000', '₱30,000 - ₱50,000'),
        ('Above 50,000', 'Above ₱50,000')
    ])
    
    # Profile photo
    photo = FileField('Profile Photo', validators=[
        FileAllowed(['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'svg', 'tiff', 'tif'], 'Only image files are allowed!')
    ])
    
    submit = SubmitField('Update Profile')

class CitizenChangePasswordForm(FlaskForm):
    current_password = PasswordField('Current Password', validators=[DataRequired()])
    new_password = PasswordField('New Password', validators=[
        DataRequired(),
        Length(min=8, message='Password must be at least 8 characters long')
    ])
    new_password2 = PasswordField('Confirm New Password', validators=[
        DataRequired(),
        EqualTo('new_password', message='Passwords must match')
    ])
    submit = SubmitField('Change Password')

# Citizen Services Forms

class ComplaintForm(FlaskForm):
    complaint_type = SelectField('Complaint Type', validators=[DataRequired()], choices=[
        ('traffic', '🚦 Traffic Issues'),
        ('flooding', '🌊 Flooding & Drainage'),
        ('noise', '🔊 Noise Pollution'),
        ('illegal_dumping', '🗑️ Illegal Dumping'),
        ('stray_animals', '🐕 Stray Animals'),
        ('vandalism', '🎨 Vandalism & Graffiti'),
        ('safety_hazard', '⚠️ Safety Hazard'),
        ('street_lighting', '💡 Street Lighting'),
        ('road_condition', '🛣️ Road Condition'),
        ('public_facility', '🏢 Public Facility'),
        ('environmental', '🌱 Environmental Issue'),
        ('other', '📋 Other')
    ])
    title = StringField('Complaint Title', validators=[DataRequired(), Length(min=10, max=200, message='Title must be between 10 and 200 characters')])
    description = TextAreaField('Detailed Description', validators=[DataRequired(), Length(min=20, max=2000, message='Description must be between 20 and 2000 characters')])
    location = StringField('Exact Location', validators=[DataRequired(), Length(max=200)], render_kw={'placeholder': 'e.g., Barangay Road, Near City Hall, Brgy. Poblacion'})
    severity = SelectField('Priority Level', choices=[
        ('low', '🟢 Low - Minor inconvenience'),
        ('medium', '🟡 Medium - Moderate issue'),
        ('high', '🟠 High - Significant problem'),
        ('critical', '🔴 Critical - Emergency situation')
    ])
    contact_preference = SelectField('Preferred Contact Method', choices=[
        ('email', '📧 Email'),
        ('phone', '📞 Phone Call'),
        ('sms', '💬 SMS/Text'),
        ('any', '📱 Any method')
    ])
    urgency_reason = TextAreaField('Why is this urgent? (Optional)', validators=[Optional(), Length(max=500)], render_kw={'placeholder': 'Explain why this complaint requires immediate attention...'})
    photo = FileField('Upload Evidence Photos', validators=[
        FileAllowed(['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp'], 'Only image files are allowed!')
    ])
    submit = SubmitField('🚨 Submit Complaint')


# User management forms removed - citizens are promoted directly

class RolePromotionForm(FlaskForm):
    new_role = SelectField('New Role', validators=[DataRequired()], choices=[
        ('moderator', 'Moderator'),
        ('admin', 'Admin')
    ])
    reason = TextAreaField('Reason for Promotion', validators=[DataRequired()])
    submit = SubmitField('Promote User')

class CitizenApprovalForm(FlaskForm):
    action = SelectField('Action', validators=[DataRequired()], choices=[
        ('approve', 'Approve'),
        ('reject', 'Reject')
    ])
    notes = TextAreaField('Notes (Optional)')
    submit = SubmitField('Submit Decision')

# Facility Request Form
class FacilityRequestForm(FlaskForm):
    requester_name = StringField('Requester Name', validators=[DataRequired(), Length(max=200)])
    contact_number = StringField('Contact Number', validators=[DataRequired(), Length(min=11, max=11, message='Contact number must be exactly 11 digits')])
    facility_type = SelectField('Facility Type', validators=[DataRequired()], choices=[
        ('covered_court', 'Covered Court'),
        ('recs_village', 'RECS Village'),
        ('evacuation_center', 'Evacuation Center'),
        ('one_stop_shop', 'One-Stop-Shop'),
        ('als_center', 'ALS Center'),
        ('audio_video_equipment', 'Audio and Video Equipment'),
        ('other', 'Other Government Facility')
    ])
    purpose = TextAreaField('Purpose of Request', validators=[DataRequired(), Length(max=500)])
    requested_date = DateField('Requested Date', validators=[DataRequired()], format='%Y-%m-%d')
    requested_time = TimeField('Requested Time', validators=[DataRequired()], format='%H:%M')
    duration_hours = IntegerField('Duration (Hours)', validators=[DataRequired()], default=4)
    request_letter = FileField('Request Letter (Optional)', validators=[
        FileAllowed(['pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png'], 'Only PDF, DOC, DOCX, and image files are allowed!')
    ])
    submit = SubmitField('Submit Request')
    
    def validate_contact_number(self, field):
        """Validate contact number format"""
        if field.data:
            # Remove any non-digit characters
            digits_only = ''.join(filter(str.isdigit, field.data))
            if len(digits_only) != 11:
                raise ValidationError('Contact number must be exactly 11 digits')
            if not digits_only.startswith('09'):
                raise ValidationError('Contact number must start with 09')
    
    def validate_requested_date(self, field):
        """Validate requested date is at least 48 hours in advance"""
        if field.data:
            from datetime import datetime, timedelta
            today = datetime.now().date()
            day_after_tomorrow = today + timedelta(days=2)
            if field.data < day_after_tomorrow:
                raise ValidationError('Requests must be made at least 48 hours in advance')
    
    def validate_requested_time(self, field):
        """Validate requested time is within business hours"""
        if field.data:
            hour = field.data.hour
            if hour < 6 or hour > 22:
                raise ValidationError('Time must be between 6:00 AM and 10:00 PM')
    
    def validate_duration_hours(self, field):
        """Validate duration is within allowed range"""
        if field.data:
            if field.data < 1 or field.data > 12:
                raise ValidationError('Duration must be between 1 and 12 hours')

# Vehicle Request Form
class VehicleRequestForm(FlaskForm):
    requester_name = StringField('Requester Name', validators=[DataRequired(), Length(max=200)])
    contact_number = StringField('Contact Number', validators=[DataRequired(), Length(min=11, max=11, message='Contact number must be exactly 11 digits')])
    vehicle_type = SelectField('Vehicle Type', validators=[DataRequired()], choices=[
        ('ambulance', 'Ambulance'),
        ('service_vehicle', 'Service Vehicle')
    ])
    
    # For ambulance
    patient_name = StringField('Patient Name', validators=[Optional(), Length(max=200)])
    illness_description = TextAreaField('Illness/Condition', validators=[Optional(), Length(max=500)])
    
    # General fields
    destination = StringField('Destination', validators=[DataRequired(), Length(max=200)])
    purpose = TextAreaField('Purpose (for non-ambulance)', validators=[Optional(), Length(max=500)])
    
    requested_date = DateField('Requested Date', validators=[DataRequired()], format='%Y-%m-%d')
    requested_time = TimeField('Requested Time', validators=[DataRequired()], format='%H:%M')
    
    request_letter = FileField('Request Letter (Optional)', validators=[
        FileAllowed(['pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png'], 'Only PDF, DOC, DOCX, and image files are allowed!')
    ])
    indigency_cert = FileField('Certificate of Indigency (for Ambulance)', validators=[
        FileAllowed(['pdf', 'jpg', 'jpeg', 'png'], 'Only PDF and image files are allowed!')
    ])
    submit = SubmitField('Submit Request')
    
    def validate_contact_number(self, field):
        """Validate contact number format"""
        if field.data:
            # Remove any non-digit characters
            digits_only = ''.join(filter(str.isdigit, field.data))
            if len(digits_only) != 11:
                raise ValidationError('Contact number must be exactly 11 digits')
            if not digits_only.startswith('09'):
                raise ValidationError('Contact number must start with 09')
    
    def validate_requested_date(self, field):
        """Validate requested date is at least 24 hours in advance"""
        if field.data:
            from datetime import datetime, timedelta
            today = datetime.now().date()
            tomorrow = today + timedelta(days=1)
            if field.data < tomorrow:
                raise ValidationError('Requests must be made at least 24 hours in advance')
    
    def validate_requested_time(self, field):
        """Validate requested time is within business hours"""
        if field.data:
            hour = field.data.hour
            if hour < 6 or hour > 22:
                raise ValidationError('Time must be between 6:00 AM and 10:00 PM')
    
    def validate_patient_name(self, field):
        """Validate patient name is required for ambulance requests"""
        if self.vehicle_type.data == 'ambulance' and not field.data:
            raise ValidationError('Patient name is required for ambulance requests')
    
    def validate_illness_description(self, field):
        """Validate illness description is required for ambulance requests"""
        if self.vehicle_type.data == 'ambulance' and not field.data:
            raise ValidationError('Illness description is required for ambulance requests')

# Admin Forms for Managing Requests
class FacilityRequestActionForm(FlaskForm):
    action = SelectField('Action', validators=[DataRequired()], choices=[
        ('approve', 'Approve'),
        ('reject', 'Reject'),
        ('complete', 'Mark as Completed')
    ])
    fees = StringField('Fees (if applicable)', validators=[Length(max=100)])
    admin_notes = TextAreaField('Admin Notes')
    rejection_reason = TextAreaField('Rejection Reason (if rejecting)')
    submit = SubmitField('Submit')

class VehicleRequestActionForm(FlaskForm):
    action = SelectField('Action', validators=[DataRequired()], choices=[
        ('approve', 'Approve'),
        ('reject', 'Reject'),
        ('schedule', 'Schedule Vehicle'),
        ('complete', 'Mark as Completed')
    ])
    driver_name = StringField('Driver Name', validators=[Length(max=100)])
    nurse_name = StringField('Nurse Name (for ambulance)', validators=[Length(max=100)])
    admin_notes = TextAreaField('Admin Notes')
    rejection_reason = TextAreaField('Rejection Reason (if rejecting)')
    submit = SubmitField('Submit')

# Mayor's Clearance Form
class MayorsClearanceForm(FlaskForm):
    requester_name = StringField('Requester Name', validators=[DataRequired(), Length(max=200)])
    contact_number = StringField('Contact Number', validators=[DataRequired(), Length(min=11, max=11, message='Contact number must be exactly 11 digits')])
    purpose = SelectField(
        'Purpose of request',
        choices=[
            ('', 'Select purpose'),
            ('Employment', 'Employment'),
            ('Business', 'Business'),
            ('School / Enrollment', 'School / Enrollment'),
            ('Travel', 'Travel'),
            ('Government transaction', 'Government transaction'),
            ('Other', 'Other'),
        ],
        validators=[DataRequired(message='Please select a purpose.')],
    )
    
    # Required Documents
    police_clearance = FileField('Police Clearance', validators=[
        DataRequired(),
        FileAllowed(['pdf', 'jpg', 'jpeg', 'png'], 'Only PDF and image files are allowed!')
    ])
    barangay_clearance = FileField('Barangay Clearance', validators=[
        DataRequired(),
        FileAllowed(['pdf', 'jpg', 'jpeg', 'png'], 'Only PDF and image files are allowed!')
    ])
    official_receipt = FileField('Official Receipt (Proof of Payment - ₱50)', validators=[
        DataRequired(),
        FileAllowed(['pdf', 'jpg', 'jpeg', 'png'], 'Only PDF and image files are allowed!')
    ])
    
    submit = SubmitField('Submit Request')
    
    def validate_contact_number(self, field):
        """Validate contact number format"""
        if field.data:
            # Remove any non-digit characters
            digits_only = ''.join(filter(str.isdigit, field.data))
            if len(digits_only) != 11:
                raise ValidationError('Contact number must be exactly 11 digits')
            if not digits_only.startswith('09'):
                raise ValidationError('Contact number must start with 09')

class MarriageApplicationForm(FlaskForm):
    """Form for submitting marriage application"""
    groom_name = StringField('Groom\'s Full Name', validators=[DataRequired(), Length(max=200)])
    groom_address = StringField('Groom\'s Address', validators=[DataRequired(), Length(max=300)])
    bride_name = StringField('Bride\'s Full Name', validators=[DataRequired(), Length(max=200)])
    bride_address = StringField('Bride\'s Address', validators=[DataRequired(), Length(max=300)])
    contact_number = StringField('Contact Number', validators=[DataRequired(), Length(min=11, max=11, message='Contact number must be exactly 11 digits')])
    preferred_wedding_date = DateField('Preferred Wedding Date', validators=[DataRequired()])
    
    # Required Documents
    marriage_license = FileField('Marriage License', validators=[
        DataRequired(),
        FileAllowed(['pdf', 'jpg', 'jpeg', 'png'], 'Only PDF and image files are allowed!')
    ])
    sponsors_list = FileField('Complete List of Sponsors', validators=[
        DataRequired(),
        FileAllowed(['pdf', 'jpg', 'jpeg', 'png'], 'Only PDF and image files are allowed!')
    ])
    official_receipt = FileField('Official Receipt (upload after scheduling)', validators=[
        Optional(),
        FileAllowed(['pdf', 'jpg', 'jpeg', 'png'], 'Only PDF and image files are allowed!')
    ])
    
    submit = SubmitField('Submit Application')


class MarriageReceiptUploadForm(FlaskForm):
    """Form for citizen to upload Official Receipt after wedding is scheduled"""
    official_receipt = FileField('Official Receipt (₱1,600 - Filing + Solemnization Fee)', validators=[
        DataRequired(message='Please select your payment receipt file.'),
        FileAllowed(['pdf', 'jpg', 'jpeg', 'png'], 'Only PDF and image files are allowed!')
    ])
    submit = SubmitField('Upload Receipt')
    
    def validate_contact_number(self, field):
        """Validate contact number format"""
        if field.data:
            digits_only = ''.join(filter(str.isdigit, field.data))
            if len(digits_only) != 11:
                raise ValidationError('Contact number must be exactly 11 digits')
            if not digits_only.startswith('09'):
                raise ValidationError('Contact number must start with 09')
    
    def validate_preferred_wedding_date(self, field):
        """Validate preferred wedding date is in the future"""
        if field.data:
            from datetime import date
            if field.data < date.today():
                raise ValidationError('Preferred wedding date must be in the future')

class MarriageSchedulingForm(FlaskForm):
    """Form for secretary to schedule wedding"""
    scheduled_wedding_date = DateField('Scheduled Wedding Date', validators=[DataRequired()])
    scheduled_wedding_time = TimeField('Scheduled Wedding Time', validators=[DataRequired()])
    wedding_venue = StringField('Wedding Venue', validators=[DataRequired(), Length(max=200)])
    scheduling_notes = TextAreaField('Wedding Briefing & Scheduling Notes', validators=[Optional()])
    submit = SubmitField('Schedule Wedding')

class MarriageSolemnizationForm(FlaskForm):
    """Form for mayor to mark marriage as solemnized"""
    actual_solemnization_date = DateField('Actual Solemnization Date', validators=[DataRequired()])
    admin_notes = TextAreaField('Admin Notes', validators=[Optional()])
    submit = SubmitField('Mark as Solemnized')
