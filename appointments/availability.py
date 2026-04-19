"""
Availability Engine for computing open time slots for doctors.

This module provides the `get_available_slots` function which is the single
source of truth for open slot computation in the Hospital Appointment System.
"""

from datetime import date, time, timedelta, datetime
from typing import Dict, List
from .models import Doctor, DoctorAvailability, Appointment


def get_available_slots(doctor: Doctor, days_ahead: int = 30) -> Dict[date, List[time]]:
    """
    Compute available time slots for a doctor over the next specified days.
    
    Args:
        doctor: The Doctor object to compute availability for
        days_ahead: Number of days to look ahead (default: 30)
    
    Returns:
        A dictionary mapping dates to lists of available time slots (time objects).
        Only dates with at least one available slot are included.
        Slots are sorted in ascending chronological order.
    
    Algorithm:
        1. Fetch all DoctorAvailability records for the doctor
        2. For each of the next `days_ahead` calendar days:
           a. Find availability records matching the day's weekday
           b. Expand each record into individual time slots using slot_duration_minutes
           c. Fetch all non-cancelled Appointment records for that doctor on that date
           d. Subtract booked times from the expanded slot list
        3. Return only dates that have at least one open slot
    """
    if days_ahead <= 0:
        return {}
    
    # Get today's date
    today = date.today()
    
    # Fetch all availability records for this doctor
    availability_records = DoctorAvailability.objects.filter(doctor=doctor)
    
    # Fetch all non-cancelled appointments for this doctor within the date range
    end_date = today + timedelta(days=days_ahead)
    appointments = Appointment.objects.filter(
        doctor=doctor,
        appointment_date__gte=today,
        appointment_date__lte=end_date
    ).exclude(status='cancelled')
    
    # Create a dictionary to group appointments by date for faster lookup
    appointments_by_date: Dict[date, List[time]] = {}
    for appointment in appointments:
        appointment_date = appointment.appointment_date
        appointment_time = appointment.appointment_time
        if appointment_date not in appointments_by_date:
            appointments_by_date[appointment_date] = []
        appointments_by_date[appointment_date].append(appointment_time)
    
    # Initialize result dictionary
    available_slots: Dict[date, List[time]] = {}
    
    # Process each day in the range
    for day_offset in range(days_ahead):
        current_date = today + timedelta(days=day_offset)
        current_weekday = current_date.weekday()  # Monday=0, Sunday=6
        
        # Find availability records for this weekday
        day_availabilities = [
            av for av in availability_records 
            if av.day_of_week == current_weekday
        ]
        
        # If no availability for this day, skip
        if not day_availabilities:
            continue
        
        # Generate all possible slots for this day from availability records
        all_slots: List[time] = []
        
        for availability in day_availabilities:
            # Expand availability into individual slots
            slots = _expand_availability_to_slots(availability)
            all_slots.extend(slots)
        
        # Remove duplicates and sort
        all_slots = sorted(set(all_slots))
        
        # Get booked appointments for this date
        booked_times = appointments_by_date.get(current_date, [])
        
        # Filter out booked slots
        available_for_date = [slot for slot in all_slots if slot not in booked_times]
        
        # Only include dates with at least one available slot
        if available_for_date:
            available_slots[current_date] = available_for_date
    
    return available_slots


def _expand_availability_to_slots(availability: DoctorAvailability) -> List[time]:
    """
    Expand a DoctorAvailability record into individual time slots.
    
    Args:
        availability: A DoctorAvailability record
    
    Returns:
        List of time objects representing individual slots
    """
    slots = []
    
    # Convert times to datetime for easier arithmetic
    start_dt = datetime.combine(date.today(), availability.start_time)
    end_dt = datetime.combine(date.today(), availability.end_time)
    slot_duration = timedelta(minutes=availability.slot_duration_minutes)
    
    current_dt = start_dt
    while current_dt + slot_duration <= end_dt:
        slots.append(current_dt.time())
        current_dt += slot_duration
    
    return slots


def get_available_slots_for_date(doctor: Doctor, target_date: date) -> List[time]:
    """
    Convenience function to get available slots for a specific date.
    
    Args:
        doctor: The Doctor object
        target_date: The specific date to check
    
    Returns:
        List of available time slots for the given date, sorted chronologically.
        Returns empty list if no availability or no slots available.
    """
    # Calculate days ahead needed to include target_date
    today = date.today()
    if target_date < today:
        return []
    
    days_ahead = (target_date - today).days + 1
    all_slots = get_available_slots(doctor, days_ahead)
    
    return all_slots.get(target_date, [])