"""
MHO Staff Services - Business Logic Layer
Municipal Government of Nagcarlan - DW08_CAPSTONE
"""

from datetime import datetime, date, timedelta
from sqlalchemy import and_, or_, func
from app.models import (
    db, VehicleRequest, MedicalPersonnel, Ambulance, 
    MedicalActivity, PersonnelSchedule, Citizen
)
from app.utils.notifications import NotificationManager

class MHOStaffService:
    """Service class for MHO Staff operations"""
    
    @staticmethod
    def get_dashboard_statistics():
        """Get statistics for MHO staff dashboard"""
        today = date.today()
        
        # Get request statistics
        pending_scheduling = VehicleRequest.query.filter_by(status='approved').count()
        scheduled_today = VehicleRequest.query.filter(
            VehicleRequest.status == 'scheduled',
            func.date(VehicleRequest.scheduled_date) == today
        ).count()
        in_transit = VehicleRequest.query.filter_by(status='in_transit').count()
        # Active dispatches (scheduled + en route) — sidebar badge on Dispatch Management
        active_dispatches = VehicleRequest.query.filter(
            VehicleRequest.status.in_(['scheduled', 'in_transit'])
        ).count()
        
        # Get personnel statistics
        available_drivers = MedicalPersonnel.query.filter(
            MedicalPersonnel.role == 'driver',
            MedicalPersonnel.current_status == 'available',
            MedicalPersonnel.is_active == True
        ).count()
        
        available_nurses = MedicalPersonnel.query.filter(
            MedicalPersonnel.role.in_(['nurse', 'paramedic']),
            MedicalPersonnel.current_status == 'available',
            MedicalPersonnel.is_active == True
        ).count()
        
        total_drivers = MedicalPersonnel.query.filter(
            MedicalPersonnel.role == 'driver',
            MedicalPersonnel.is_active == True
        ).count()
        
        total_nurses = MedicalPersonnel.query.filter(
            MedicalPersonnel.role.in_(['nurse', 'paramedic']),
            MedicalPersonnel.is_active == True
        ).count()
        
        # Get ambulance statistics
        available_ambulances = Ambulance.query.filter(
            Ambulance.status == 'available',
            Ambulance.is_active == True
        ).count()
        
        total_ambulances = Ambulance.query.filter(
            Ambulance.is_active == True
        ).count()
        
        # Calculate availability percentages
        driver_availability = (available_drivers / total_drivers * 100) if total_drivers > 0 else 0
        nurse_availability = (available_nurses / total_nurses * 100) if total_nurses > 0 else 0
        ambulance_availability = (available_ambulances / total_ambulances * 100) if total_ambulances > 0 else 0
        
        # Calculate emergency capacity (based on available ambulances and staff)
        min_staff_availability = min(driver_availability, nurse_availability)
        emergency_capacity = (ambulance_availability + min_staff_availability) / 2
        
        available_staff = available_drivers + available_nurses
        
        return {
            'pending_scheduling': pending_scheduling,
            'active_dispatches': active_dispatches,
            'scheduled_today': scheduled_today,
            'in_transit': in_transit,
            'available_staff': available_staff,
            'available_drivers': available_drivers,
            'available_nurses': available_nurses,
            'available_ambulances': available_ambulances,
            'driver_availability': round(driver_availability, 1),
            'nurse_availability': round(nurse_availability, 1),
            'ambulance_availability': round(ambulance_availability, 1),
            'emergency_capacity': round(emergency_capacity, 1)
        }
    
    @staticmethod
    def get_approved_requests(limit=None):
        """Get approved vehicle requests awaiting scheduling"""
        query = VehicleRequest.query.filter_by(
            status='approved'
        ).order_by(VehicleRequest.requested_date.asc(), VehicleRequest.requested_time.asc())
        
        if limit:
            query = query.limit(limit)
        
        return query.all()
    
    @staticmethod
    def get_ambulance_fleet():
        """Get all active ambulances with their current status"""
        ambulances = Ambulance.query.filter_by(is_active=True).all()
        
        fleet_data = []
        for ambulance in ambulances:
            # Get assigned driver if any
            driver_name = 'Available'
            if hasattr(ambulance, 'current_driver_id') and ambulance.current_driver_id:
                driver = MedicalPersonnel.query.get(ambulance.current_driver_id)
                if driver:
                    driver_name = driver.get_full_name()
            
            # Get assigned nurse if any
            nurse_name = 'Available'
            if hasattr(ambulance, 'current_nurse_id') and ambulance.current_nurse_id:
                nurse = MedicalPersonnel.query.get(ambulance.current_nurse_id)
                if nurse:
                    nurse_name = nurse.get_full_name()
            
            fleet_data.append({
                'id': ambulance.vehicle_id,
                'status': ambulance.status,
                'driver': driver_name,
                'nurse': nurse_name,
                'plate_number': ambulance.plate_number,
                'vehicle_type': ambulance.vehicle_type,
                'current_location': ambulance.current_location,
                'total_trips': ambulance.total_trips or 0,
                'last_maintenance': ambulance.last_maintenance,
                'next_maintenance': ambulance.next_maintenance
            })
        
        return fleet_data
    
    @staticmethod
    def get_medical_staff():
        """Get all active medical personnel"""
        staff = MedicalPersonnel.query.filter_by(is_active=True).all()
        
        staff_data = []
        for person in staff:
            staff_data.append({
                'id': person.id,
                'name': person.get_full_name(),
                'role': person.role,
                'status': person.current_status,
                'assignment': person.current_assignment or 'None',
                'phone': person.phone_number,
                'employee_id': person.employee_id
            })
        
        return staff_data
    
    @staticmethod
    def get_recent_medical_activity(limit=10):
        """Get recent medical service activities"""
        activities = MedicalActivity.query.order_by(
            MedicalActivity.timestamp.desc()
        ).limit(limit).all()
        
        activity_data = []
        for activity in activities:
            activity_data.append({
                'timestamp': activity.timestamp,
                'request_id': activity.request_id,
                'patient_name': activity.patient_name or 'N/A',
                'action': activity.activity_type.replace('_', ' ').title(),
                'status': activity.activity_status
            })
        
        return activity_data
    
    @staticmethod
    def schedule_vehicle_request(request_id, ambulance_id, driver_id, nurse_id, scheduled_date, scheduled_time, notes=None):
        """Schedule a vehicle request with ambulance and personnel"""
        try:
            # Get the request
            request = VehicleRequest.query.get(request_id)
            if not request:
                return False, "Vehicle request not found"
            
            if request.status != 'approved':
                return False, "Only approved requests can be scheduled"
            
            # Get ambulance and personnel
            ambulance = Ambulance.query.get(ambulance_id)
            driver = MedicalPersonnel.query.get(driver_id)
            nurse = MedicalPersonnel.query.get(nurse_id) if nurse_id else None
            
            if not ambulance:
                return False, "Ambulance not found"
            if not driver:
                return False, "Driver not found"
            
            # Check availability
            if ambulance.status != 'available':
                return False, f"Ambulance {ambulance.vehicle_id} is not available"
            if driver.current_status != 'available':
                return False, f"Driver {driver.get_full_name()} is not available"
            if nurse and nurse.current_status != 'available':
                return False, f"Nurse {nurse.get_full_name()} is not available"
            
            # Combine date and time for scheduling
            if isinstance(scheduled_date, str):
                scheduled_date = datetime.strptime(scheduled_date, '%Y-%m-%d').date()
            if isinstance(scheduled_time, str):
                scheduled_time = datetime.strptime(scheduled_time, '%H:%M').time()
            
            scheduled_datetime = datetime.combine(scheduled_date, scheduled_time)
            
            # Update request
            request.status = 'scheduled'
            request.scheduled_date = scheduled_datetime
            request.driver_name = driver.get_full_name()
            if nurse:
                request.nurse_name = nurse.get_full_name()
            if notes:
                request.admin_notes = notes
            
            # Update ambulance
            ambulance.status = 'in_use'
            ambulance.current_driver_id = driver_id
            ambulance.current_nurse_id = nurse_id
            ambulance.current_request_id = request_id
            
            # Update personnel
            driver.current_status = 'assigned'
            driver.current_assignment = f"Request #{request_id} - {request.patient_name or request.requester_name}"
            driver.assigned_vehicle_id = ambulance_id
            
            if nurse:
                nurse.current_status = 'assigned'
                nurse.current_assignment = f"Request #{request_id} - {request.patient_name or request.requester_name}"
                nurse.assigned_vehicle_id = ambulance_id
            
            # Create medical activity log
            activity = MedicalActivity(
                request_id=request_id,
                ambulance_id=ambulance_id,
                activity_type='scheduled',
                description=f"Ambulance {ambulance.vehicle_id} scheduled with driver {driver.get_full_name()}" + 
                           (f" and nurse {nurse.get_full_name()}" if nurse else ""),
                patient_name=request.patient_name or request.requester_name,
                driver_id=driver_id,
                nurse_id=nurse_id,
                activity_status='completed',
                start_time=scheduled_datetime
            )
            db.session.add(activity)
            
            # Send notification to citizen
            citizen = request.citizen
            if citizen:
                NotificationManager.create_notification(
                    citizen_id=citizen.id,
                    title="Vehicle Request Scheduled",
                    message=f"Your vehicle request #{request_id} has been scheduled for {scheduled_datetime.strftime('%B %d, %Y at %I:%M %p')}. "
                           f"Driver: {driver.get_full_name()}. Ambulance: {ambulance.vehicle_id}.",
                    notification_type='service_update',
                    priority='high',
                    related_id=request_id
                )
            
            # Automatically notify assigned personnel (driver and nurse)
            # In production, this would send actual SMS/Email
            notification_message = f"Dispatch Assignment - Request #{request_id}\n\n" \
                                 f"Patient: {request.patient_name or request.requester_name}\n" \
                                 f"Destination: {request.destination}\n" \
                                 f"Scheduled: {scheduled_datetime.strftime('%B %d, %Y at %I:%M %p')}\n" \
                                 f"Ambulance: {ambulance.vehicle_id}"
            
            if nurse:
                notification_message += f"\nNurse: {nurse.get_full_name()}"
            
            # Create activity log for notification
            notify_activity = MedicalActivity(
                request_id=request_id,
                ambulance_id=ambulance_id,
                activity_type='personnel_notified',
                description=f"Dispatch details sent to driver {driver.get_full_name()}" + 
                           (f" and nurse {nurse.get_full_name()}" if nurse else ""),
                patient_name=request.patient_name or request.requester_name,
                driver_id=driver_id,
                nurse_id=nurse_id,
                activity_status='completed',
                created_by=None  # System auto-notification
            )
            db.session.add(notify_activity)
            
            db.session.commit()
            return True, "Vehicle request scheduled successfully. Personnel have been notified."
            
        except Exception as e:
            db.session.rollback()
            return False, f"Error scheduling request: {str(e)}"
    
    @staticmethod
    def dispatch_ambulance(request_id, current_user_id):
        """Dispatch ambulance for a scheduled request"""
        try:
            request = VehicleRequest.query.get(request_id)
            if not request:
                return False, "Request not found"
            
            if request.status != 'scheduled':
                return False, "Only scheduled requests can be dispatched"
            
            # Update request status
            request.status = 'in_transit'
            
            # Create activity log
            activity = MedicalActivity(
                request_id=request_id,
                ambulance_id=request.assigned_ambulance[0].id if request.assigned_ambulance else None,
                activity_type='dispatched',
                description=f"Ambulance dispatched for patient {request.patient_name or request.requester_name}",
                patient_name=request.patient_name or request.requester_name,
                activity_status='ongoing',
                start_time=datetime.utcnow(),
                created_by=current_user_id
            )
            db.session.add(activity)
            
            # Send notification
            if request.citizen:
                NotificationManager.create_notification(
                    citizen_id=request.citizen.id,
                    title="Ambulance Dispatched",
                    message=f"The ambulance for your request #{request_id} has been dispatched and is on the way.",
                    notification_type='service_update',
                    priority='high',
                    related_id=request_id
                )
            
            db.session.commit()
            return True, "Ambulance dispatched successfully"
            
        except Exception as e:
            db.session.rollback()
            return False, f"Error dispatching ambulance: {str(e)}"
    
    @staticmethod
    def complete_request(request_id, outcome_notes, current_user_id):
        """Mark a request as completed"""
        try:
            request = VehicleRequest.query.get(request_id)
            if not request:
                return False, "Request not found"
            
            # Update request
            request.status = 'completed'
            request.completed_date = datetime.utcnow()
            if outcome_notes:
                request.admin_notes = (request.admin_notes or "") + f"\n\nCompletion Notes: {outcome_notes}"
            
            # Get assigned ambulance and personnel
            ambulance = None
            if request.assigned_ambulance:
                ambulance = request.assigned_ambulance[0]
                ambulance.status = 'available'
                ambulance.current_driver_id = None
                ambulance.current_nurse_id = None
                ambulance.current_request_id = None
                ambulance.total_trips += 1
            
            # Free up personnel
            driver = MedicalPersonnel.query.filter_by(
                current_assignment=f"Request #{request_id} - {request.patient_name or request.requester_name}"
            ).first()
            if driver:
                driver.current_status = 'available'
                driver.current_assignment = None
                driver.assigned_vehicle_id = None
            
            nurses = MedicalPersonnel.query.filter(
                MedicalPersonnel.role.in_(['nurse', 'paramedic']),
                MedicalPersonnel.current_assignment.contains(f"Request #{request_id}")
            ).all()
            for nurse in nurses:
                nurse.current_status = 'available'
                nurse.current_assignment = None
                nurse.assigned_vehicle_id = None
            
            # Create activity log
            activity = MedicalActivity(
                request_id=request_id,
                ambulance_id=ambulance.id if ambulance else None,
                activity_type='completed',
                description=f"Request completed successfully",
                patient_name=request.patient_name or request.requester_name,
                activity_status='completed',
                outcome=outcome_notes,
                end_time=datetime.utcnow(),
                created_by=current_user_id
            )
            db.session.add(activity)
            
            # Send notification
            if request.citizen:
                NotificationManager.create_notification(
                    citizen_id=request.citizen.id,
                    title="Service Completed",
                    message=f"Your vehicle request #{request_id} has been completed successfully. Thank you for using our service.",
                    notification_type='service_update',
                    priority='normal',
                    related_id=request_id
                )
            
            db.session.commit()
            return True, "Request completed successfully"
            
        except Exception as e:
            db.session.rollback()
            return False, f"Error completing request: {str(e)}"
    
    @staticmethod
    def assign_personnel_to_ambulance(ambulance_id, driver_id=None, nurse_id=None):
        """Assign or reassign personnel to an ambulance"""
        try:
            ambulance = Ambulance.query.get(ambulance_id)
            if not ambulance:
                return False, "Ambulance not found"
            
            # Clear previous assignments if reassigning
            if driver_id and ambulance.current_driver_id:
                old_driver = MedicalPersonnel.query.get(ambulance.current_driver_id)
                if old_driver:
                    old_driver.assigned_vehicle_id = None
                    old_driver.current_assignment = None
            
            if nurse_id and ambulance.current_nurse_id:
                old_nurse = MedicalPersonnel.query.get(ambulance.current_nurse_id)
                if old_nurse:
                    old_nurse.assigned_vehicle_id = None
                    old_nurse.current_assignment = None
            
            # Assign new personnel
            if driver_id:
                driver = MedicalPersonnel.query.get(driver_id)
                if driver and driver.role == 'driver':
                    ambulance.current_driver_id = driver_id
                    driver.assigned_vehicle_id = ambulance_id
                    driver.current_assignment = f"Assigned to {ambulance.vehicle_id}"
            
            if nurse_id:
                nurse = MedicalPersonnel.query.get(nurse_id)
                if nurse and nurse.role in ['nurse', 'paramedic']:
                    ambulance.current_nurse_id = nurse_id
                    nurse.assigned_vehicle_id = ambulance_id
                    nurse.current_assignment = f"Assigned to {ambulance.vehicle_id}"
            
            db.session.commit()
            return True, "Personnel assigned successfully"
            
        except Exception as e:
            db.session.rollback()
            return False, f"Error assigning personnel: {str(e)}"
    
    @staticmethod
    def update_ambulance_status(ambulance_id, new_status, notes=None):
        """Update ambulance status"""
        try:
            ambulance = Ambulance.query.get(ambulance_id)
            if not ambulance:
                return False, "Ambulance not found"
            
            valid_statuses = ['available', 'in_use', 'maintenance', 'out_of_service']
            if new_status not in valid_statuses:
                return False, f"Invalid status. Must be one of: {', '.join(valid_statuses)}"
            
            ambulance.status = new_status
            if notes:
                ambulance.notes = (ambulance.notes or "") + f"\n{datetime.utcnow().strftime('%Y-%m-%d %H:%M')}: {notes}"
            
            db.session.commit()
            return True, "Ambulance status updated successfully"
            
        except Exception as e:
            db.session.rollback()
            return False, f"Error updating status: {str(e)}"
    
    @staticmethod
    def get_available_personnel_by_role(role):
        """Get personnel by role who are free to assign (active, employment OK, current_status == 'available').

        Excludes assigned, on_duty, off_duty, on_leave, etc. — only ``available`` appears in scheduling dropdowns.
        For nurse role, includes both nurses and paramedics.
        """
        if role == 'nurse':
            base_query = MedicalPersonnel.query.filter(
                MedicalPersonnel.role.in_(['nurse', 'paramedic']),
                MedicalPersonnel.is_active == True
            )
        else:
            base_query = MedicalPersonnel.query.filter(
                MedicalPersonnel.role == role,
                MedicalPersonnel.is_active == True
            )

        query = base_query.filter(
            MedicalPersonnel.current_status == 'available'
        ).filter(
            or_(
                MedicalPersonnel.employment_status.is_(None),
                MedicalPersonnel.employment_status.notin_(['suspended', 'inactive'])
            )
        )

        return query.order_by(
            MedicalPersonnel.last_name.asc(),
            MedicalPersonnel.first_name.asc()
        ).all()
    
    @staticmethod
    def get_available_ambulances():
        """Get all available ambulances"""
        return Ambulance.query.filter(
            Ambulance.status == 'available',
            Ambulance.is_active == True
        ).all()
    
    @staticmethod
    def get_personnel_schedule(date_from=None, date_to=None):
        """Get personnel schedule for a date range"""
        if not date_from:
            date_from = date.today()
        if not date_to:
            date_to = date_from + timedelta(days=7)
        
        schedules = PersonnelSchedule.query.filter(
            PersonnelSchedule.date >= date_from,
            PersonnelSchedule.date <= date_to
        ).order_by(PersonnelSchedule.date, PersonnelSchedule.start_time).all()
        
        return schedules
    
    @staticmethod
    def get_fleet_utilization_report(date_from, date_to):
        """Get detailed fleet utilization statistics"""
        from sqlalchemy import func, and_
        
        # Get total days in period
        total_days = (date_to - date_from).days + 1
        
        # Get fleet utilization data
        utilization_data = []
        ambulances = Ambulance.query.filter_by(is_active=True).all()
        
        for ambulance in ambulances:
            # Count activities for this ambulance in the period
            activities_count = MedicalActivity.query.filter(
                and_(
                    MedicalActivity.ambulance_id == ambulance.id,
                    MedicalActivity.timestamp >= date_from,
                    MedicalActivity.timestamp <= date_to,
                    MedicalActivity.activity_type.in_(['dispatched', 'picked_up', 'completed'])
                )
            ).count()
            
            # Calculate utilization percentage
            utilization_percentage = (activities_count / total_days) * 100 if total_days > 0 else 0
            
            # Get total service hours
            activities = MedicalActivity.query.filter(
                and_(
                    MedicalActivity.ambulance_id == ambulance.id,
                    MedicalActivity.timestamp >= date_from,
                    MedicalActivity.timestamp <= date_to,
                    MedicalActivity.duration_minutes.isnot(None)
                )
            ).all()
            
            total_service_hours = sum(a.duration_minutes for a in activities if a.duration_minutes) / 60
            
            utilization_data.append({
                'vehicle_id': ambulance.vehicle_id,
                'plate_number': ambulance.plate_number,
                'vehicle_type': ambulance.vehicle_type,
                'activities_count': activities_count,
                'utilization_percentage': round(utilization_percentage, 2),
                'total_service_hours': round(total_service_hours, 2),
                'avg_service_hours_per_day': round(total_service_hours / total_days, 2) if total_days > 0 else 0
            })
        
        return utilization_data
    
    @staticmethod
    def get_maintenance_schedule_overdue():
        """Get vehicles overdue for maintenance"""
        today = date.today()
        
        overdue_vehicles = Ambulance.query.filter(
            and_(
                Ambulance.is_active == True,
                Ambulance.next_maintenance < today,
                Ambulance.status != 'maintenance'
            )
        ).all()
        
        overdue_data = []
        for vehicle in overdue_vehicles:
            days_overdue = (today - vehicle.next_maintenance).days
            overdue_data.append({
                'vehicle_id': vehicle.vehicle_id,
                'plate_number': vehicle.plate_number,
                'vehicle_type': vehicle.vehicle_type,
                'last_maintenance': vehicle.last_maintenance,
                'next_maintenance': vehicle.next_maintenance,
                'days_overdue': days_overdue,
                'status': vehicle.status,
                'priority': 'Critical' if days_overdue > 30 else 'High' if days_overdue > 14 else 'Medium'
            })
        
        return overdue_data
    
    @staticmethod
    def get_response_time_metrics(date_from, date_to):
        """Calculate average response times"""
        from sqlalchemy import func, and_
        
        # Get requests with response time data
        requests = VehicleRequest.query.filter(
            and_(
                VehicleRequest.submitted_date >= date_from,
                VehicleRequest.submitted_date <= date_to,
                VehicleRequest.scheduled_date.isnot(None),
                VehicleRequest.status.in_(['scheduled', 'in_transit', 'completed'])
            )
        ).all()
        
        def get_priority_level(request):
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
        
        response_times = []
        for request in requests:
            if request.submitted_date and request.scheduled_date:
                delta = request.scheduled_date - request.submitted_date
                response_minutes = int(delta.total_seconds() / 60)
                response_times.append({
                    'request_id': request.id,
                    'patient_name': request.patient_name or request.requester_name,
                    'submitted_date': request.submitted_date,
                    'scheduled_date': request.scheduled_date,
                    'response_time_minutes': response_minutes,
                    'priority': get_priority_level(request)
                })
        
        if not response_times:
            return {
                'average_response_time': 0,
                'median_response_time': 0,
                'min_response_time': 0,
                'max_response_time': 0,
                'total_requests': 0,
                'response_times': []
            }
        
        times = [rt['response_time_minutes'] for rt in response_times]
        times.sort()
        
        return {
            'average_response_time': round(sum(times) / len(times), 2),
            'median_response_time': times[len(times) // 2] if times else 0,
            'min_response_time': min(times) if times else 0,
            'max_response_time': max(times) if times else 0,
            'total_requests': len(response_times),
            'response_times': response_times
        }
    
    @staticmethod
    def get_service_completion_rates(date_from, date_to):
        """Calculate completion rates and success metrics"""
        from sqlalchemy import func, and_
        
        # Get all requests in the period
        total_requests = VehicleRequest.query.filter(
            and_(
                VehicleRequest.submitted_date >= date_from,
                VehicleRequest.submitted_date <= date_to
            )
        ).count()
        
        # Get completed requests
        completed_requests = VehicleRequest.query.filter(
            and_(
                VehicleRequest.submitted_date >= date_from,
                VehicleRequest.submitted_date <= date_to,
                VehicleRequest.status == 'completed'
            )
        ).count()
        
        # Get cancelled/rejected requests
        cancelled_requests = VehicleRequest.query.filter(
            and_(
                VehicleRequest.submitted_date >= date_from,
                VehicleRequest.submitted_date <= date_to,
                VehicleRequest.status.in_(['cancelled', 'rejected'])
            )
        ).count()
        
        # Get in-progress requests
        in_progress_requests = VehicleRequest.query.filter(
            and_(
                VehicleRequest.submitted_date >= date_from,
                VehicleRequest.submitted_date <= date_to,
                VehicleRequest.status.in_(['pending', 'approved', 'scheduled', 'in_transit'])
            )
        ).count()
        
        completion_rate = (completed_requests / total_requests * 100) if total_requests > 0 else 0
        cancellation_rate = (cancelled_requests / total_requests * 100) if total_requests > 0 else 0
        
        return {
            'total_requests': total_requests,
            'completed_requests': completed_requests,
            'cancelled_requests': cancelled_requests,
            'in_progress_requests': in_progress_requests,
            'completion_rate': round(completion_rate, 2),
            'cancellation_rate': round(cancellation_rate, 2),
            'success_rate': round(100 - cancellation_rate, 2)
        }
    
    @staticmethod
    def get_peak_usage_hours(date_from, date_to):
        """Identify peak usage hours and patterns"""
        from sqlalchemy import func
        from sqlalchemy.sql import text
        
        # Get hourly request distribution using MySQL/MariaDB HOUR() function
        hourly_stats = db.session.query(
            func.hour(VehicleRequest.submitted_date).label('hour'),
            func.count(VehicleRequest.id).label('request_count')
        ).filter(
            and_(
                VehicleRequest.submitted_date >= date_from,
                VehicleRequest.submitted_date <= date_to
            )
        ).group_by(func.hour(VehicleRequest.submitted_date)).all()
        
        # Get daily patterns using MySQL/MariaDB DAYOFWEEK() function
        # DAYOFWEEK returns 1 (Sunday) to 7 (Saturday) in MySQL/MariaDB
        # Using raw SQL text() for MySQL compatibility
        daily_stats = db.session.execute(
            text("""
                SELECT DAYOFWEEK(submitted_date) AS day_of_week, 
                       COUNT(id) AS request_count
                FROM vehicle_request
                WHERE submitted_date >= :date_from AND submitted_date <= :date_to
                GROUP BY DAYOFWEEK(submitted_date)
            """),
            {'date_from': date_from, 'date_to': date_to}
        ).fetchall()
        
        # Format hourly data
        hourly_data = []
        for stat in hourly_stats:
            hour_val = int(stat.hour) if stat.hour is not None else 0
            hourly_data.append({
                'hour': hour_val,
                'request_count': stat.request_count,
                'time_period': 'Morning' if 6 <= hour_val < 12 else 
                              'Afternoon' if 12 <= hour_val < 18 else 
                              'Evening' if 18 <= hour_val < 24 else 'Night'
            })
        
        # Format daily data
        # DAYOFWEEK returns 1=Sunday, 2=Monday, ..., 7=Saturday
        day_names = {1: 'Sunday', 2: 'Monday', 3: 'Tuesday', 4: 'Wednesday', 
                     5: 'Thursday', 6: 'Friday', 7: 'Saturday'}
        daily_data = []
        for row in daily_stats:
            # row is a Row object from execute(), access by index or column name
            day_num = int(row[0]) if row[0] is not None else 0
            request_count = int(row[1]) if row[1] is not None else 0
            daily_data.append({
                'day_of_week': day_num,
                'day_name': day_names.get(day_num, 'Unknown'),
                'request_count': request_count
            })
        
        # Find peak hours
        peak_hour = max(hourly_data, key=lambda x: x['request_count']) if hourly_data else None
        peak_day = max(daily_data, key=lambda x: x['request_count']) if daily_data else None
        
        return {
            'hourly_distribution': hourly_data,
            'daily_distribution': daily_data,
            'peak_hour': peak_hour,
            'peak_day': peak_day,
            'total_requests': sum(h['request_count'] for h in hourly_data)
        }
    
    @staticmethod
    def get_utilization_chart_data(date_from, date_to):
        """Generate data for utilization charts"""
        # Get daily utilization data
        daily_data = []
        current_date = date_from
        
        while current_date <= date_to:
            # Count activities for this day
            daily_activities = MedicalActivity.query.filter(
                func.date(MedicalActivity.timestamp) == current_date,
                MedicalActivity.activity_type.in_(['dispatched', 'picked_up'])
            ).count()
            
            # Count available ambulances
            available_ambulances = Ambulance.query.filter(
                Ambulance.is_active == True,
                Ambulance.status == 'available'
            ).count()
            
            daily_data.append({
                'date': current_date.strftime('%Y-%m-%d'),
                'activities': daily_activities,
                'available_vehicles': available_ambulances,
                'utilization_rate': round((daily_activities / available_ambulances * 100) if available_ambulances > 0 else 0, 2)
            })
            
            current_date += timedelta(days=1)
        
        return daily_data
    
    @staticmethod
    def get_status_distribution_data():
        """Get data for status distribution pie charts"""
        status_counts = db.session.query(
            Ambulance.status,
            func.count(Ambulance.id).label('count')
        ).filter(
            Ambulance.is_active == True
        ).group_by(Ambulance.status).all()
        
        total_vehicles = sum(sc.count for sc in status_counts)
        
        distribution_data = []
        for status_count in status_counts:
            percentage = (status_count.count / total_vehicles * 100) if total_vehicles > 0 else 0
            distribution_data.append({
                'status': status_count.status.title(),
                'count': status_count.count,
                'percentage': round(percentage, 2)
            })
        
        return {
            'distribution': distribution_data,
            'total_vehicles': total_vehicles
        }
    
    @staticmethod
    def schedule_maintenance(ambulance_id, maintenance_date, maintenance_type, notes=None, created_by=None):
        """Schedule maintenance for vehicles"""
        try:
            ambulance = Ambulance.query.get(ambulance_id)
            if not ambulance:
                return False, "Ambulance not found"
            
            # Update maintenance schedule
            ambulance.last_maintenance = date.today()
            ambulance.next_maintenance = maintenance_date
            ambulance.status = 'maintenance'
            
            if notes:
                ambulance.notes = (ambulance.notes or "") + f"\n{datetime.utcnow().strftime('%Y-%m-%d %H:%M')}: {notes}"
            
            # Create maintenance activity log
            activity = MedicalActivity(
                ambulance_id=ambulance_id,
                activity_type='maintenance_scheduled',
                description=f"Maintenance scheduled: {maintenance_type}",
                activity_status='scheduled',
                start_time=datetime.combine(maintenance_date, datetime.min.time()),
                created_by=created_by
            )
            db.session.add(activity)
            
            db.session.commit()
            return True, "Maintenance scheduled successfully"
            
        except Exception as e:
            db.session.rollback()
            return False, f"Error scheduling maintenance: {str(e)}"
    
    @staticmethod
    def get_fleet_reliability_score():
        """Calculate overall fleet reliability score"""
        total_ambulances = Ambulance.query.filter_by(is_active=True).count()
        if total_ambulances == 0:
            return 0
        
        # Count operational vehicles (not in maintenance or out of service)
        operational_ambulances = Ambulance.query.filter(
            Ambulance.is_active == True,
            Ambulance.status.in_(['available', 'in_use'])
        ).count()
        
        # Calculate reliability score
        reliability_score = (operational_ambulances / total_ambulances) * 100
        
        # Factor in maintenance schedule compliance
        today = date.today()
        overdue_maintenance = Ambulance.query.filter(
            Ambulance.is_active == True,
            Ambulance.next_maintenance < today,
            Ambulance.status != 'maintenance'
        ).count()
        
        # Reduce score for overdue maintenance
        maintenance_penalty = (overdue_maintenance / total_ambulances) * 20
        final_score = max(0, reliability_score - maintenance_penalty)
        
        return round(final_score, 2)
        
    @staticmethod
    def create_personnel_schedule(personnel_id, schedule_date, shift_type, start_time, end_time, created_by, notes=None):
        """Create a new personnel schedule"""
        try:
            # Check if personnel exists
            personnel = MedicalPersonnel.query.get(personnel_id)
            if not personnel:
                return False, "Personnel not found"
            
            # Check for conflicting schedules
            existing = PersonnelSchedule.query.filter(
                PersonnelSchedule.personnel_id == personnel_id,
                PersonnelSchedule.date == schedule_date,
                PersonnelSchedule.status != 'cancelled'
            ).first()
            
            if existing:
                return False, f"Personnel already has a schedule on {schedule_date}"
            
            # Create schedule
            schedule = PersonnelSchedule(
                personnel_id=personnel_id,
                date=schedule_date,
                shift_type=shift_type,
                start_time=start_time,
                end_time=end_time,
                notes=notes,
                created_by=created_by
            )
            db.session.add(schedule)
            db.session.commit()
            
            return True, "Schedule created successfully"
            
        except Exception as e:
            db.session.rollback()
            return False, f"Error creating schedule: {str(e)}"
    
    @staticmethod
    def update_personnel_schedule(schedule_id, personnel_id, schedule_date, shift_type, start_time, end_time, notes=None):
        """Update an existing personnel schedule (same-day conflict excludes this row)."""
        try:
            schedule = PersonnelSchedule.query.get(schedule_id)
            if not schedule:
                return False, "Schedule not found"
            personnel = MedicalPersonnel.query.get(personnel_id)
            if not personnel:
                return False, "Personnel not found"
            existing = PersonnelSchedule.query.filter(
                PersonnelSchedule.personnel_id == personnel_id,
                PersonnelSchedule.date == schedule_date,
                PersonnelSchedule.status != 'cancelled',
                PersonnelSchedule.id != schedule_id
            ).first()
            if existing:
                return False, f"Personnel already has another schedule on {schedule_date}"
            schedule.personnel_id = personnel_id
            schedule.date = schedule_date
            schedule.shift_type = shift_type
            schedule.start_time = start_time
            schedule.end_time = end_time
            schedule.notes = notes
            db.session.commit()
            return True, "Schedule updated successfully"
        except Exception as e:
            db.session.rollback()
            return False, f"Error updating schedule: {str(e)}"
    
    @staticmethod
    def cancel_personnel_schedule(schedule_id):
        """Mark a personnel schedule as cancelled."""
        try:
            schedule = PersonnelSchedule.query.get(schedule_id)
            if not schedule:
                return False, "Schedule not found"
            schedule.status = 'cancelled'
            db.session.commit()
            return True, "Schedule removed (cancelled)"
        except Exception as e:
            db.session.rollback()
            return False, f"Error cancelling schedule: {str(e)}"
    
    @staticmethod
    def generate_fleet_performance_report(date_from, date_to):
        """Generate comprehensive performance report"""
        # Get all performance metrics
        utilization_data = MHOStaffService.get_fleet_utilization_report(date_from, date_to)
        response_metrics = MHOStaffService.get_response_time_metrics(date_from, date_to)
        completion_rates = MHOStaffService.get_service_completion_rates(date_from, date_to)
        peak_usage = MHOStaffService.get_peak_usage_hours(date_from, date_to)
        reliability_score = MHOStaffService.get_fleet_reliability_score()
        overdue_maintenance = MHOStaffService.get_maintenance_schedule_overdue()
        
        # Calculate overall performance score
        performance_score = (
            completion_rates['completion_rate'] * 0.3 +
            reliability_score['reliability_score'] * 0.25 +
            (100 - response_metrics['average_response_time'] / 60 * 10) * 0.25 +  # Convert minutes to score
            (sum(u['utilization_percentage'] for u in utilization_data) / len(utilization_data)) * 0.2 if utilization_data else 0
        )
        
        return {
            'report_period': {
                'from': date_from.strftime('%Y-%m-%d'),
                'to': date_to.strftime('%Y-%m-%d'),
                'total_days': (date_to - date_from).days + 1
            },
            'performance_score': round(performance_score, 2),
            'utilization_data': utilization_data,
            'response_metrics': response_metrics,
            'completion_rates': completion_rates,
            'peak_usage': peak_usage,
            'reliability_score': reliability_score,
            'overdue_maintenance': overdue_maintenance,
            'recommendations': MHOStaffService._generate_recommendations(utilization_data, response_metrics, completion_rates, overdue_maintenance)
        }
    
    @staticmethod
    def _generate_recommendations(utilization_data, response_metrics, completion_rates, overdue_maintenance):
        """Generate recommendations based on performance data"""
        recommendations = []
        
        # Utilization recommendations
        avg_utilization = sum(u['utilization_percentage'] for u in utilization_data) / len(utilization_data) if utilization_data else 0
        if avg_utilization < 30:
            recommendations.append({
                'type': 'utilization',
                'priority': 'medium',
                'title': 'Low Fleet Utilization',
                'description': f'Average utilization is {avg_utilization:.1f}%. Consider optimizing scheduling or reducing fleet size.',
                'action': 'Review scheduling efficiency and consider fleet optimization'
            })
        elif avg_utilization > 80:
            recommendations.append({
                'type': 'utilization',
                'priority': 'high',
                'title': 'High Fleet Utilization',
                'description': f'Average utilization is {avg_utilization:.1f}%. Consider adding more vehicles to meet demand.',
                'action': 'Evaluate need for additional ambulances'
            })
        
        # Response time recommendations
        if response_metrics['average_response_time'] > 30:  # More than 30 minutes
            recommendations.append({
                'type': 'response_time',
                'priority': 'high',
                'title': 'Slow Response Times',
                'description': f'Average response time is {response_metrics["average_response_time"]:.1f} minutes. Target should be under 15 minutes.',
                'action': 'Improve dispatch efficiency and optimize vehicle placement'
            })
        
        # Completion rate recommendations
        if completion_rates['completion_rate'] < 80:
            recommendations.append({
                'type': 'completion',
                'priority': 'high',
                'title': 'Low Completion Rate',
                'description': f'Completion rate is {completion_rates["completion_rate"]:.1f}%. Target should be above 90%.',
                'action': 'Review cancellation reasons and improve service quality'
            })
        
        # Maintenance recommendations
        if overdue_maintenance:
            critical_overdue = len([v for v in overdue_maintenance if v['priority'] == 'Critical'])
            if critical_overdue > 0:
                recommendations.append({
                    'type': 'maintenance',
                    'priority': 'critical',
                    'title': 'Critical Maintenance Overdue',
                    'description': f'{critical_overdue} vehicles are critically overdue for maintenance.',
                    'action': 'Schedule immediate maintenance for overdue vehicles'
                })
        
        return recommendations
    
    @staticmethod
    def get_geographic_coverage_report():
        """Analyze service coverage by barangay/area"""
        from sqlalchemy import func
        
        # Get request distribution by barangay from Citizen table
        # Join VehicleRequest with Citizen to get barangay information
        barangay_stats = db.session.query(
            Citizen.barangay,
            func.count(VehicleRequest.id).label('request_count'),
            func.count(func.distinct(VehicleRequest.citizen_id)).label('unique_citizens')
        ).join(
            VehicleRequest, Citizen.id == VehicleRequest.citizen_id
        ).filter(
            Citizen.barangay.isnot(None),
            Citizen.barangay != ''
        ).group_by(Citizen.barangay).all()
        
        coverage_data = []
        total_requests = sum(stat.request_count for stat in barangay_stats)
        
        for stat in barangay_stats:
            percentage = (stat.request_count / total_requests * 100) if total_requests > 0 else 0
            coverage_data.append({
                'barangay': stat.barangay,
                'request_count': stat.request_count,
                'unique_citizens': stat.unique_citizens,
                'percentage': round(percentage, 2),
                'coverage_level': 'High' if percentage > 10 else 'Medium' if percentage > 5 else 'Low'
            })
        
        # Sort by request count
        coverage_data.sort(key=lambda x: x['request_count'], reverse=True)
        
        return {
            'coverage_data': coverage_data,
            'total_barangays_served': len(coverage_data),
            'total_requests': total_requests,
            'top_barangays': coverage_data[:5],
            'low_coverage_barangays': [b for b in coverage_data if b['coverage_level'] == 'Low']
        }
    
    @staticmethod
    def export_fleet_data_to_excel(data, filename):
        """Export data to Excel format with formatting"""
        try:
            import pandas as pd
            from io import BytesIO
            
            # Create Excel writer
            output = BytesIO()
            
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                # Write different sheets based on data type
                if isinstance(data, dict) and 'utilization_data' in data:
                    # Performance report
                    pd.DataFrame(data['utilization_data']).to_excel(writer, sheet_name='Utilization', index=False)
                    pd.DataFrame([data['response_metrics']]).to_excel(writer, sheet_name='Response Times', index=False)
                    pd.DataFrame([data['completion_rates']]).to_excel(writer, sheet_name='Completion Rates', index=False)
                    pd.DataFrame(data['overdue_maintenance']).to_excel(writer, sheet_name='Overdue Maintenance', index=False)
                else:
                    # Single dataset
                    pd.DataFrame(data).to_excel(writer, sheet_name='Fleet Data', index=False)
            
            output.seek(0)
            return output.getvalue()
            
        except ImportError:
            # Fallback to CSV if pandas not available
            return MHOUtils.export_report_to_csv(data, filename)
        except Exception as e:
            return None
    
    @staticmethod
    def get_comparative_analysis(period1_from, period1_to, period2_from, period2_to):
        """Compare performance between two periods"""
        period1_data = MHOStaffService.generate_fleet_performance_report(period1_from, period1_to)
        period2_data = MHOStaffService.generate_fleet_performance_report(period2_from, period2_to)
        
        # Calculate changes
        performance_change = period2_data['performance_score'] - period1_data['performance_score']
        response_time_change = period2_data['response_metrics']['average_response_time'] - period1_data['response_metrics']['average_response_time']
        completion_rate_change = period2_data['completion_rates']['completion_rate'] - period1_data['completion_rates']['completion_rate']
        
        return {
            'period1': {
                'from': period1_from.strftime('%Y-%m-%d'),
                'to': period1_to.strftime('%Y-%m-%d'),
                'data': period1_data
            },
            'period2': {
                'from': period2_from.strftime('%Y-%m-%d'),
                'to': period2_to.strftime('%Y-%m-%d'),
                'data': period2_data
            },
            'changes': {
                'performance_score': round(performance_change, 2),
                'response_time_minutes': round(response_time_change, 2),
                'completion_rate': round(completion_rate_change, 2),
                'trend': 'improving' if performance_change > 0 else 'declining' if performance_change < 0 else 'stable'
            }
        }

