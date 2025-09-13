from datetime import datetime
from typing import Dict, List, Any

def validate_time_format(time_str: str) -> bool:
    """Validate time string format (HH:MM)"""
    try:
        datetime.strptime(time_str, "%H:%M")
        return True
    except ValueError:
        return False

def validate_institute_timings(timings: Dict[str, str]) -> List[str]:
    """Validate institute timings"""
    errors = []
    if not timings.get('start'):
        errors.append("Start time is required")
    if not timings.get('end'):
        errors.append("End time is required")
    
    if timings.get('start') and timings.get('end'):
        if not validate_time_format(timings['start']):
            errors.append("Invalid start time format. Use HH:MM")
        if not validate_time_format(timings['end']):
            errors.append("Invalid end time format. Use HH:MM")
        else:
            start = datetime.strptime(timings['start'], "%H:%M")
            end = datetime.strptime(timings['end'], "%H:%M")
            if end <= start:
                errors.append("End time must be after start time")
    
    return errors

def validate_breaks(breaks: List[Dict[str, str]]) -> List[str]:
    """Validate break times"""
    errors = []
    for i, break_time in enumerate(breaks):
        if not break_time.get('start'):
            errors.append(f"Break {i+1} start time is required")
        if not break_time.get('end'):
            errors.append(f"Break {i+1} end time is required")
        
        if break_time.get('start') and break_time.get('end'):
            if not validate_time_format(break_time['start']):
                errors.append(f"Break {i+1} has invalid start time format. Use HH:MM")
            if not validate_time_format(break_time['end']):
                errors.append(f"Break {i+1} has invalid end time format. Use HH:MM")
            else:
                start = datetime.strptime(break_time['start'], "%H:%M")
                end = datetime.strptime(break_time['end'], "%H:%M")
                if end <= start:
                    errors.append(f"Break {i+1} end time must be after start time")
    
    return errors

def validate_subjects(subjects: List[Dict[str, Any]]) -> List[str]:
    """Validate subject data"""
    errors = []
    if not subjects:
        errors.append("At least one subject is required")
    
    for i, subject in enumerate(subjects):
        if not subject.get('name'):
            errors.append(f"Subject {i+1} name is required")
        if not subject.get('professor'):
            errors.append(f"Subject {i+1} professor is required")
        if not subject.get('hours_per_week'):
            errors.append(f"Subject {i+1} hours per week is required")
        elif not isinstance(subject['hours_per_week'], (int, str)) or \
             (isinstance(subject['hours_per_week'], str) and not subject['hours_per_week'].isdigit()) or \
             int(subject['hours_per_week']) < 1:
            errors.append(f"Subject {i+1} hours per week must be a positive number")
    
    return errors

def validate_classrooms(classrooms: List[Dict[str, Any]]) -> List[str]:
    """Validate classroom data"""
    errors = []
    if not classrooms:
        errors.append("At least one classroom is required")
    
    for i, classroom in enumerate(classrooms):
        if not classroom.get('name'):
            errors.append(f"Classroom {i+1} name is required")
        if not classroom.get('capacity'):
            errors.append(f"Classroom {i+1} capacity is required")
        elif not isinstance(classroom['capacity'], (int, str)) or \
             (isinstance(classroom['capacity'], str) and not classroom['capacity'].isdigit()) or \
             int(classroom['capacity']) < 1:
            errors.append(f"Classroom {i+1} capacity must be a positive number")
    
    return errors

def validate_divisions(divisions: List[Dict[str, Any]]) -> List[str]:
    """Validate division data"""
    errors = []
    if not divisions:
        errors.append("At least one division is required")
    
    for i, division in enumerate(divisions):
        if not division.get('strength'):
            errors.append(f"Division {i+1} strength is required")
        elif not isinstance(division['strength'], (int, str)) or \
             (isinstance(division['strength'], str) and not division['strength'].isdigit()) or \
             int(division['strength']) < 1:
            errors.append(f"Division {i+1} strength must be a positive number")
    
    return errors

def validate_timetable_input(data: Dict[str, Any]) -> List[str]:
    """Validate all timetable input data"""
    errors = []
    
    # Check required fields
    required_fields = ['institute_timings', 'breaks', 'subjects', 'classrooms', 'divisions']
    for field in required_fields:
        if field not in data:
            errors.append(f"Missing required field: {field}")
            return errors
    
    # Validate each section
    errors.extend(validate_institute_timings(data['institute_timings']))
    errors.extend(validate_breaks(data['breaks']))
    errors.extend(validate_subjects(data['subjects']))
    errors.extend(validate_classrooms(data['classrooms']))
    errors.extend(validate_divisions(data['divisions']))
    
    return errors