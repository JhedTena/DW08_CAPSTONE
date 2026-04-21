"""
MHO Staff Utility Functions
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from datetime import datetime, date, timedelta
from typing import List, Dict, Tuple
from app.models import VehicleRequest, MedicalPersonnel, Ambulance, MedicalActivity

class MHOUtils:
    """Utility functions for MHO staff operations"""
    
    @staticmethod
    def calculate_response_time(request: VehicleRequest) -> int:
        """Calculate response time in minutes for a request"""
        if request.submitted_date and request.scheduled_date:
            delta = request.scheduled_date - request.submitted_date
            return int(delta.total_seconds() / 60)
        return 0
    
    @staticmethod
    def calculate_service_duration(activity: MedicalActivity) -> int:
        """Calculate service duration in minutes"""
        if activity.start_time and activity.end_time:
            delta = activity.end_time - activity.start_time
            return int(delta.total_seconds() / 60)
        return 0
    
    @staticmethod
    def get_priority_level(request: VehicleRequest) -> str:
        """Determine priority level based on illness description"""
        if not request.illness_description:
            return 'normal'
        
        illness_lower = request.illness_description.lower()
        
        # Critical keywords
        critical_keywords = [
            'emergency', 'critical', 'urgent', 'severe', 'cardiac', 
            'stroke', 'trauma', 'bleeding', 'unconscious', 'accident'
        ]
        
        # High priority keywords
        high_keywords = [
            'pain', 'injury', 'fracture', 'difficulty breathing', 
            'chest pain', 'high fever'
        ]
        
        for keyword in critical_keywords:
            if keyword in illness_lower:
                return 'critical'
        
        for keyword in high_keywords:
            if keyword in illness_lower:
                return 'high'
        
        return 'normal'
    
    @staticmethod
    def format_personnel_name(personnel: MedicalPersonnel) -> str:
        """Format personnel name with title based on role"""
        name = personnel.get_full_name()
        role = personnel.role.lower()
        
        if role == 'doctor':
            return f"Dr. {name}"
        elif role == 'nurse':
            return f"Nurse {name}"
        elif role == 'paramedic':
            return f"Paramedic {name}"
        else:
            return name
    
    @staticmethod
    def get_ambulance_status_badge(status: str) -> str:
        """Get Bootstrap badge class for ambulance status"""
        status_map = {
            'available': 'bg-success',
            'in_use': 'bg-warning',
            'maintenance': 'bg-info',
            'out_of_service': 'bg-danger'
        }
        return status_map.get(status, 'bg-secondary')
    
    @staticmethod
    def get_personnel_status_badge(status: str) -> str:
        """Get Bootstrap badge class for personnel status"""
        status_map = {
            'available': 'bg-success',
            'assigned': 'bg-primary',
            'on_duty': 'bg-info',
            'off_duty': 'bg-secondary',
            'on_leave': 'bg-warning'
        }
        return status_map.get(status, 'bg-secondary')
    
    @staticmethod
    def get_request_status_badge(status: str) -> str:
        """Get Bootstrap badge class for request status"""
        status_map = {
            'pending': 'bg-warning',
            'approved': 'bg-info',
            'scheduled': 'bg-primary',
            'in_transit': 'bg-info',
            'completed': 'bg-success',
            'rejected': 'bg-danger',
            'cancelled': 'bg-secondary'
        }
        return status_map.get(status, 'bg-secondary')
    
    @staticmethod
    def calculate_ambulance_utilization(ambulance: Ambulance, date_from: date, date_to: date) -> float:
        """Calculate ambulance utilization percentage for a date range"""
        total_days = (date_to - date_from).days + 1
        
        # Count days the ambulance was in use
        activities = MedicalActivity.query.filter(
            MedicalActivity.ambulance_id == ambulance.id,
            MedicalActivity.timestamp >= date_from,
            MedicalActivity.timestamp <= date_to,
            MedicalActivity.activity_type.in_(['dispatched', 'picked_up'])
        ).count()
        
        if total_days > 0:
            return (activities / total_days) * 100
        return 0.0
    
    @staticmethod
    def calculate_personnel_workload(personnel: MedicalPersonnel, date_from: date, date_to: date) -> Dict:
        """Calculate personnel workload statistics"""
        from sqlalchemy import func, or_
        
        # Count activities
        activities_count = MedicalActivity.query.filter(
            or_(
                MedicalActivity.driver_id == personnel.id,
                MedicalActivity.nurse_id == personnel.id
            ),
            MedicalActivity.timestamp >= date_from,
            MedicalActivity.timestamp <= date_to
        ).count()
        
        # Calculate total hours worked (sum of activity durations)
        activities = MedicalActivity.query.filter(
            or_(
                MedicalActivity.driver_id == personnel.id,
                MedicalActivity.nurse_id == personnel.id
            ),
            MedicalActivity.timestamp >= date_from,
            MedicalActivity.timestamp <= date_to,
            MedicalActivity.duration_minutes.isnot(None)
        ).all()
        
        total_minutes = sum(a.duration_minutes for a in activities if a.duration_minutes)
        total_hours = total_minutes / 60 if total_minutes else 0
        
        return {
            'activities_count': activities_count,
            'total_hours': round(total_hours, 2),
            'avg_hours_per_day': round(total_hours / ((date_to - date_from).days + 1), 2)
        }
    
    @staticmethod
    def get_shift_time_range(shift_type: str) -> Tuple[str, str]:
        """Get default time range for a shift type"""
        shift_times = {
            'morning': ('06:00', '14:00'),
            'afternoon': ('14:00', '22:00'),
            'night': ('22:00', '06:00'),
            'full_day': ('08:00', '17:00')
        }
        return shift_times.get(shift_type, ('08:00', '17:00'))
    
    @staticmethod
    def format_duration(minutes: int) -> str:
        """Format duration in minutes to human-readable format"""
        if minutes < 60:
            return f"{minutes} minutes"
        
        hours = minutes // 60
        remaining_minutes = minutes % 60
        
        if remaining_minutes == 0:
            return f"{hours} hour{'s' if hours > 1 else ''}"
        
        return f"{hours} hour{'s' if hours > 1 else ''} {remaining_minutes} minute{'s' if remaining_minutes > 1 else ''}"
    
    @staticmethod
    def get_upcoming_schedules(personnel_id: int = None, days_ahead: int = 7) -> List:
        """Get upcoming schedules for personnel"""
        from app.models import PersonnelSchedule
        
        today = date.today()
        end_date = today + timedelta(days=days_ahead)
        
        query = PersonnelSchedule.query.filter(
            PersonnelSchedule.date >= today,
            PersonnelSchedule.date <= end_date,
            PersonnelSchedule.status != 'cancelled'
        )
        
        if personnel_id:
            query = query.filter(PersonnelSchedule.personnel_id == personnel_id)
        
        return query.order_by(PersonnelSchedule.date, PersonnelSchedule.start_time).all()
    
    @staticmethod
    def check_personnel_availability(personnel_id: int, check_date: date, start_time, end_time) -> bool:
        """Check if personnel is available for a specific date and time"""
        from app.models import PersonnelSchedule
        from sqlalchemy import and_, or_
        
        # Check for conflicting schedules
        conflicts = PersonnelSchedule.query.filter(
            PersonnelSchedule.personnel_id == personnel_id,
            PersonnelSchedule.date == check_date,
            PersonnelSchedule.status != 'cancelled',
            or_(
                # New schedule starts during existing schedule
                and_(
                    PersonnelSchedule.start_time <= start_time,
                    PersonnelSchedule.end_time > start_time
                ),
                # New schedule ends during existing schedule
                and_(
                    PersonnelSchedule.start_time < end_time,
                    PersonnelSchedule.end_time >= end_time
                ),
                # New schedule encompasses existing schedule
                and_(
                    PersonnelSchedule.start_time >= start_time,
                    PersonnelSchedule.end_time <= end_time
                )
            )
        ).first()
        
        return conflicts is None
    
    @staticmethod
    def generate_activity_summary(activities: List[MedicalActivity]) -> Dict:
        """Generate summary statistics from a list of activities"""
        if not activities:
            return {
                'total_activities': 0,
                'completed': 0,
                'ongoing': 0,
                'cancelled': 0,
                'total_duration_minutes': 0,
                'avg_duration_minutes': 0
            }
        
        completed = sum(1 for a in activities if a.activity_status == 'completed')
        ongoing = sum(1 for a in activities if a.activity_status == 'ongoing')
        cancelled = sum(1 for a in activities if a.activity_status == 'cancelled')
        
        durations = [a.duration_minutes for a in activities if a.duration_minutes]
        total_duration = sum(durations) if durations else 0
        avg_duration = total_duration / len(durations) if durations else 0
        
        return {
            'total_activities': len(activities),
            'completed': completed,
            'ongoing': ongoing,
            'cancelled': cancelled,
            'total_duration_minutes': total_duration,
            'avg_duration_minutes': round(avg_duration, 2)
        }
    
    @staticmethod
    def validate_schedule_date(request_date: date, request_time) -> Tuple[bool, str]:
        """Validate that a schedule date/time is valid"""
        now = datetime.now()
        schedule_datetime = datetime.combine(request_date, request_time)
        
        # Check if in the past
        if schedule_datetime < now:
            return False, "Schedule date/time cannot be in the past"
        
        # Check if too far in the future (e.g., more than 30 days)
        max_future = now + timedelta(days=30)
        if schedule_datetime > max_future:
            return False, "Schedule date cannot be more than 30 days in the future"
        
        return True, "Valid"
    
    @staticmethod
    def get_emergency_capacity_level(capacity_percentage: float) -> Dict:
        """Get emergency capacity level with color coding"""
        if capacity_percentage >= 80:
            return {
                'level': 'High',
                'class': 'success',
                'icon': 'fa-check-circle'
            }
        elif capacity_percentage >= 50:
            return {
                'level': 'Moderate',
                'class': 'warning',
                'icon': 'fa-exclamation-triangle'
            }
        else:
            return {
                'level': 'Low',
                'class': 'danger',
                'icon': 'fa-exclamation-circle'
            }
    
    @staticmethod
    def format_medical_condition(condition: str) -> str:
        """Format medical condition for display"""
        if not condition:
            return "Not specified"
        
        # Truncate long conditions
        if len(condition) > 100:
            return condition[:97] + "..."
        
        return condition
    
    @staticmethod
    def get_vehicle_type_icon(vehicle_type: str) -> str:
        """Get Font Awesome icon for vehicle type"""
        vehicle_type_lower = vehicle_type.lower() if vehicle_type else ''
        
        if 'ambulance' in vehicle_type_lower:
            return 'fa-ambulance'
        elif 'van' in vehicle_type_lower:
            return 'fa-van-shuttle'
        elif 'bus' in vehicle_type_lower:
            return 'fa-bus'
        else:
            return 'fa-car'
    
    @staticmethod
    def calculate_eta(distance_km: float, average_speed_kmh: float = 40) -> int:
        """Calculate estimated time of arrival in minutes"""
        if distance_km <= 0:
            return 0
        
        hours = distance_km / average_speed_kmh
        minutes = hours * 60
        
        return int(minutes)
    
    @staticmethod
    def get_barangay_list() -> List[str]:
        """Get list of barangays in Nagcarlan"""
        return [
            'Abo', 'Alipit', 'Alumbrado', 'Balayong', 'Balimbing',
            'Balinacon', 'Bambang', 'Banago', 'Bangcuro', 'Banilad',
            'Bayaquitos', 'Buboy', 'Buenavista', 'Buhanginan', 'Bukal',
            'Bunga', 'Cabuyew', 'Calumpang', 'Kanluran Kabubuhayan', 'Silangan Kabubuhayan',
            'Labangan', 'Lagulo', 'Lawaguin', 'Maiit', 'Malaya',
            'Malinao', 'Manaol', 'Maravilla', 'Nagcalbang', 'Oples',
            'Palayan', 'Palina', 'Poblacion I (Barangay 1)', 'Poblacion II (Barangay 2)',
            'Poblacion III (Barangay 3)', 'Sabang', 'San Francisco', 'Santa Lucia',
            'Sibulan', 'Silangan Ilaya', 'Silangan Napo', 'Sinipian',
            'Sulsuguin', 'Talahib', 'Talangan', 'Taytay', 'Tipacan',
            'Wakat', 'Yukos'
        ]
    
    @staticmethod
    def export_report_to_csv(data: List[Dict], filename: str) -> str:
        """Export report data to CSV format (returns CSV string)"""
        import csv
        from io import StringIO
        
        if not data:
            return ""
        
        output = StringIO()
        
        # Get headers from first row
        headers = list(data[0].keys())
        
        writer = csv.DictWriter(output, fieldnames=headers)
        writer.writeheader()
        writer.writerows(data)
        
        return output.getvalue()

