"""
MHO Staff Forms
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from flask_wtf import FlaskForm
from wtforms import (
    StringField, TextAreaField, SelectField, DateField, 
    TimeField, IntegerField, SubmitField, BooleanField
)
from wtforms.validators import DataRequired, Optional, ValidationError
from datetime import datetime, date

class ScheduleRequestForm(FlaskForm):
    """Form for scheduling a vehicle request"""
    ambulance_id = SelectField('Ambulance', coerce=int, validators=[DataRequired()])
    driver_id = SelectField('Driver', coerce=int, validators=[DataRequired()])
    nurse_id = SelectField('Nurse/Paramedic', coerce=int, validators=[Optional()])
    scheduled_date = DateField('Scheduled Date', validators=[DataRequired()], 
                              format='%Y-%m-%d', default=date.today)
    scheduled_time = TimeField('Scheduled Time', validators=[DataRequired()], 
                              format='%H:%M', default=datetime.now().time)
    notes = TextAreaField('Notes', validators=[Optional()])
    submit = SubmitField('Schedule Request')
    
    def validate_scheduled_date(self, field):
        """Validate that scheduled date is not in the past"""
        if field.data < date.today():
            raise ValidationError('Scheduled date cannot be in the past')

class AssignPersonnelForm(FlaskForm):
    """Form for assigning personnel to ambulances"""
    ambulance_id = SelectField('Ambulance', coerce=int, validators=[DataRequired()])
    driver_id = SelectField('Driver', coerce=int, validators=[Optional()])
    nurse_id = SelectField('Nurse/Paramedic', coerce=int, validators=[Optional()])
    submit = SubmitField('Assign Personnel')

class UpdateAmbulanceStatusForm(FlaskForm):
    """Form for updating ambulance status"""
    ambulance_id = SelectField('Ambulance', coerce=int, validators=[DataRequired()])
    status = SelectField('Status', 
                        choices=[
                            ('available', 'Available'),
                            ('in_use', 'In Use'),
                            ('maintenance', 'Maintenance'),
                            ('out_of_service', 'Out of Service')
                        ],
                        validators=[DataRequired()])
    notes = TextAreaField('Notes', validators=[Optional()])
    submit = SubmitField('Update Status')

class CompleteRequestForm(FlaskForm):
    """Form for marking a request as completed"""
    outcome_notes = TextAreaField('Outcome/Completion Notes', 
                                 validators=[DataRequired()],
                                 description='Provide details about the completion of this request')
    submit = SubmitField('Mark as Completed')

class PersonnelScheduleForm(FlaskForm):
    """Form for scheduling personnel shifts"""
    personnel_id = SelectField('Personnel', coerce=int, validators=[DataRequired()])
    schedule_date = DateField('Date', validators=[DataRequired()], 
                             format='%Y-%m-%d', default=date.today)
    shift_type = SelectField('Shift Type',
                            choices=[
                                ('morning', 'Morning Shift'),
                                ('afternoon', 'Afternoon Shift'),
                                ('night', 'Night Shift'),
                                ('full_day', 'Full Day')
                            ],
                            validators=[DataRequired()])
    start_time = TimeField('Start Time', validators=[DataRequired()], format='%H:%M')
    end_time = TimeField('End Time', validators=[DataRequired()], format='%H:%M')
    notes = TextAreaField('Notes', validators=[Optional()])
    submit = SubmitField('Create Schedule')
    
    def validate_schedule_date(self, field):
        """Validate that schedule date is not in the past"""
        if field.data < date.today():
            raise ValidationError('Schedule date cannot be in the past')
    
    def validate_end_time(self, field):
        """Validate that end time is after start time"""
        if self.start_time.data and field.data:
            if field.data <= self.start_time.data:
                raise ValidationError('End time must be after start time')

class AddMedicalPersonnelForm(FlaskForm):
    """Form for adding new medical personnel"""
    employee_id = StringField('Employee ID', validators=[DataRequired()])
    first_name = StringField('First Name', validators=[DataRequired()])
    last_name = StringField('Last Name', validators=[DataRequired()])
    middle_name = StringField('Middle Name', validators=[Optional()])
    email = StringField('Email', validators=[Optional()])
    phone_number = StringField('Phone Number', validators=[DataRequired()])
    emergency_contact = StringField('Emergency Contact Name', validators=[Optional()])
    emergency_contact_phone = StringField('Emergency Contact Phone', validators=[Optional()])
    
    role = SelectField('Role',
                      choices=[
                          ('driver', 'Driver'),
                          ('nurse', 'Nurse'),
                          ('doctor', 'Doctor'),
                          ('paramedic', 'Paramedic')
                      ],
                      validators=[DataRequired()])
    
    license_number = StringField('License Number', validators=[Optional()])
    license_expiry = DateField('License Expiry Date', validators=[Optional()], format='%Y-%m-%d')
    specialization = StringField('Specialization', validators=[Optional()])
    years_of_experience = IntegerField('Years of Experience', validators=[Optional()])
    
    date_hired = DateField('Date Hired', validators=[DataRequired()], 
                          format='%Y-%m-%d', default=date.today)
    contract_type = SelectField('Contract Type',
                               choices=[
                                   ('permanent', 'Permanent'),
                                   ('temporary', 'Temporary'),
                                   ('contractual', 'Contractual')
                               ],
                               validators=[DataRequired()])
    
    shift_schedule = SelectField('Shift Schedule',
                                choices=[
                                    ('morning', 'Morning'),
                                    ('afternoon', 'Afternoon'),
                                    ('night', 'Night'),
                                    ('flexible', 'Flexible')
                                ],
                                validators=[Optional()])
    
    notes = TextAreaField('Notes', validators=[Optional()])
    submit = SubmitField('Add Personnel')

class AddAmbulanceForm(FlaskForm):
    """Form for adding new ambulance to fleet"""
    vehicle_id = StringField('Vehicle ID (e.g., AMB-001)', validators=[DataRequired()])
    plate_number = StringField('Plate Number', validators=[DataRequired()])
    make = StringField('Make (e.g., Toyota)', validators=[Optional()])
    model = StringField('Model', validators=[Optional()])
    year = IntegerField('Year', validators=[Optional()])
    color = StringField('Color', validators=[Optional()])
    
    vehicle_type = SelectField('Vehicle Type',
                              choices=[
                                  ('Type 1', 'Type 1 - Basic Emergency'),
                                  ('Type 2', 'Type 2 - Advanced Life Support'),
                                  ('Type 3', 'Type 3 - Critical Care')
                              ],
                              validators=[DataRequired()])
    
    capacity = IntegerField('Patient Capacity', validators=[DataRequired()], default=2)
    equipment_level = SelectField('Equipment Level',
                                 choices=[
                                     ('Basic', 'Basic'),
                                     ('Advanced', 'Advanced'),
                                     ('Critical Care', 'Critical Care')
                                 ],
                                 validators=[DataRequired()])
    
    has_oxygen = BooleanField('Has Oxygen', default=True)
    has_defibrillator = BooleanField('Has Defibrillator', default=True)
    has_stretcher = BooleanField('Has Stretcher', default=True)
    has_wheelchair = BooleanField('Has Wheelchair', default=True)
    additional_equipment = TextAreaField('Additional Equipment', validators=[Optional()])
    
    base_station = StringField('Base Station', 
                              validators=[Optional()],
                              default='Municipal Health Office')
    notes = TextAreaField('Notes', validators=[Optional()])
    submit = SubmitField('Add Ambulance')

class MedicalReportsFilterForm(FlaskForm):
    """Form for filtering medical reports"""
    date_from = DateField('From Date', validators=[DataRequired()], 
                         format='%Y-%m-%d')
    date_to = DateField('To Date', validators=[DataRequired()], 
                       format='%Y-%m-%d', default=date.today)
    report_type = SelectField('Report Type',
                             choices=[
                                 ('all', 'All Reports'),
                                 ('requests', 'Requests by Status'),
                                 ('ambulances', 'Ambulance Utilization'),
                                 ('personnel', 'Personnel Performance')
                             ],
                             validators=[Optional()])
    submit = SubmitField('Generate Report')
    
    def validate_date_to(self, field):
        """Validate that to_date is after from_date"""
        if self.date_from.data and field.data:
            if field.data < self.date_from.data:
                raise ValidationError('End date must be after start date')

