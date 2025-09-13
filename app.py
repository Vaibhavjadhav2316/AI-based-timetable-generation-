from flask import Flask, render_template, request, jsonify, send_file, abort
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from models import db, TimeTable, Subject, Classroom, Division, Faculty, PublishedTimetable
from datetime import datetime, timedelta
import logging
import json
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()
from io import BytesIO
import pandas as pd
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
import secrets
from functools import wraps
from ai_optimizer import ai_optimizer
from openai_integration import openai_assistant
from validators import validate_timetable_input

REPORTLAB_AVAILABLE = True
try:
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
except Exception:
    REPORTLAB_AVAILABLE = False
    logging.getLogger(__name__).warning("ReportLab is not installed. PDF export will not be available.")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(
    __name__,
    template_folder=os.path.abspath(os.path.join(os.path.dirname(__file__), 'templates'))
)
CORS(app)

# Database configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///timetable.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)


class APIError(Exception):
    """Base class for API errors"""
    def __init__(self, message, status_code=400):
        super().__init__()
        self.message = message
        self.status_code = status_code

def handle_errors(f):
    """Decorator to convert uncaught exceptions into JSON error responses"""
    @wraps(f)
    def wrapper(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except APIError as e:
            logger.error(f"API Error in {f.__name__}: {e.message}")
            return jsonify({
                "success": False,
                "error": e.message
            }), e.status_code
        except Exception as e:
            logger.error(f"Unexpected error in {f.__name__}: {str(e)}", exc_info=True)
            return jsonify({
                "success": False,
                "error": "An unexpected error occurred. Please try again later."
            }), 500
    return wrapper


def generate_time_slots(institute_timings, breaks):
    """Generate available time slots excluding breaks"""
    slots = []
    current_time = datetime.strptime(institute_timings['start'], "%H:%M")
    end_time = datetime.strptime(institute_timings['end'], "%H:%M")

    break_periods = [
        (datetime.strptime(b['start'], "%H:%M"),
         datetime.strptime(b['end'], "%H:%M"))
        for b in breaks
    ]

    while current_time < end_time:
        # Stop generating slots if next slot would go beyond end time
        potential_slot_end = current_time + timedelta(minutes=45)
        if potential_slot_end > end_time:
            break

        slot_end = current_time + timedelta(minutes=45)  # 45-minute slots

        # Check if slot overlaps with any break
        is_break = False
        for break_start, break_end in break_periods:
            if not (slot_end <= break_start or current_time >= break_end):
                is_break = True
                # Move current_time to the end of the break
                current_time = break_end
                break

        if not is_break:
            # Ensure we don't create a slot that goes beyond end_time
            if slot_end > end_time:
                break
            slots.append({
                "start": current_time.strftime("%H:%M"),
                "end": slot_end.strftime("%H:%M")
            })
            # Move to next slot (45 minutes)
            current_time = slot_end

    return slots


def check_room_capacity(room_capacity, division_strength):
    """Check if room can accommodate the division"""
    try:
        return int(room_capacity) >= int(division_strength)
    except Exception:
        return False


def generate_timetable(time_slots, subjects, classrooms, divisions):
    """Generate timetable with conflict avoidance"""
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    timetable = {day: {} for day in days}

    # Track professor and room availability
    professor_schedule = {}
    room_schedule = {}
    
    # Track subject distribution to ensure balanced scheduling
    subject_usage = {subject['name']: 0 for subject in subjects}
    
    # Track room rotation for each division after breaks
    division_room_rotation = {}
    
    # Helper function to check if subject is a lab subject
    def is_lab_subject(subject_name):
        lab_keywords = ['lab', 'laboratory', 'practical', 'experiment']
        return any(keyword in subject_name.lower() for keyword in lab_keywords)
    
    # Helper function to create lab time slots (based on duration)
    def create_lab_slots(lab_duration):
        # lab_duration is now a number (minutes), not start/end times
        # For now, return empty to fix the error
        return []
    
    # Get lab slots if laboratory duration is provided
    lab_slots = create_lab_slots(laboratory_duration) if laboratory_duration else []
    
    # Initialize timetable structure (include lab slots and breaks)
    for day in days:
        if day == 'Saturday' and saturday_slots:
            for slot in saturday_slots:
                slot_key = f"{slot['start']}-{slot['end']}"
                timetable[day][slot_key] = {}
        else:
            for slot in time_slots:
                slot_key = f"{slot['start']}-{slot['end']}"
                timetable[day][slot_key] = {}
            
            # Add lab slots to timetable structure
            for lab_slot in lab_slots:
                lab_slot_key = f"{lab_slot['start']}-{lab_slot['end']}"
                timetable[day][lab_slot_key] = {}
            
            # Add break slots to timetable structure
            if breaks:
                short_break_count = 0
                for i, break_slot in enumerate(breaks):
                    break_slot_key = f"{break_slot['start']}-{break_slot['end']}"
                    # Determine break type based on duration
                    start_minutes = int(break_slot['start'].split(':')[0]) * 60 + int(break_slot['start'].split(':')[1])
                    end_minutes = int(break_slot['end'].split(':')[0]) * 60 + int(break_slot['end'].split(':')[1])
                    duration = end_minutes - start_minutes
                    
                    if duration >= 45:
                        break_name = "Short Recess"
                    else:
                        short_break_count += 1
                        if short_break_count == 1:
                            break_name = "Lunch Break"
                        else:
                            break_name = "Short Break"
                    
                    # Add break slot for all divisions
                    timetable[day][break_slot_key] = {}
                    for div_idx in range(len(divisions)):
                        division_name = f"Division {div_idx+1}"
                        timetable[day][break_slot_key][division_name] = {
                            "subject": break_name,
                            "professor": "",
                            "room": "",
                            "type": "Break"
                        }

    # Helper function to check if current slot is after any break
    def is_after_break(slot_start, breaks):
        # Check if slot starts right after any break ends
        if not breaks:
            return False
        
        for break_info in breaks:
            if break_info.get('end') == slot_start:
                return True
        return False
    
    # Helper function to check if current slot is after lunch break specifically
    def is_after_lunch_break(slot_start, breaks):
        # Check if slot starts right after lunch break (typically the longest break)
        if not breaks:
            return False
        
        # Find the longest break (assumed to be lunch break)
        lunch_break = max(breaks, key=lambda b: 
            (int(b['end'].split(':')[0]) * 60 + int(b['end'].split(':')[1])) - 
            (int(b['start'].split(':')[0]) * 60 + int(b['start'].split(':')[1]))
        )
        
        return lunch_break.get('end') == slot_start

    # Generate schedule for each division
    for div_idx, division in enumerate(divisions):
        division_name = f"Division {div_idx+1}"
        division_room_rotation[division_name] = 0  # Initialize room rotation counter
        
        # Calculate total slots needed per subject based on hours per week
        total_slots = len(days) * len(time_slots)
        subject_slots_needed = {}
        
        for subject in subjects:
            hours_per_week = int(subject.get('hours_per_week', 3))
            # Distribute hours across the week (assuming 45-minute slots)
            slots_needed = min(hours_per_week, total_slots // len(subjects))
            subject_slots_needed[subject['name']] = slots_needed
        
        # Track assigned slots per subject for this division
        subject_assigned = {subject['name']: 0 for subject in subjects}
        
        # Track current room for consecutive lectures
        current_room_for_division = {}
        
        # Schedule classes for this division
        for day in days:
            current_slots = saturday_slots if day == 'Saturday' and saturday_slots else time_slots
            all_slots = current_slots + lab_slots  # Include lab slots for scheduling
            
            for slot in all_slots:
                slot_key = f"{slot['start']}-{slot['end']}"
                
                # Check if this slot is after any break - force rotation after lunch, allow after short breaks
                is_after_any_break = breaks and is_after_break(slot['start'], breaks)
                is_after_lunch = breaks and is_after_lunch_break(slot['start'], breaks)
                
                if is_after_lunch:
                    # Force room rotation after lunch break
                    division_room_rotation[division_name] = (division_room_rotation[division_name] + 1) % len(classrooms)
                    current_room_for_division[day] = None  # Reset room for new session
                elif is_after_any_break:
                    # After short recess, allow room change if current room is not available
                    current_room_for_division[day] = None  # Allow room reassignment
                
                # Check if this is a lab slot
                is_lab_slot = slot in lab_slots
                
                # Find available subjects (professor free and not over-scheduled)
                available_subjects = []
                for subject in subjects:
                    prof_key = f"{day}-{slot_key}-{subject['professor']}"
                    subject_name = subject['name']
                    is_subject_lab = is_lab_subject(subject_name)
                    
                    # For lab slots, only schedule lab subjects
                    # For regular slots, only schedule non-lab subjects
                    if is_lab_slot and not is_subject_lab:
                        continue
                    if not is_lab_slot and is_subject_lab:
                        continue
                    
                    if (not professor_schedule.get(prof_key, False) and 
                        subject_assigned[subject_name] < subject_slots_needed.get(subject_name, 3)):
                        available_subjects.append(subject)
                
                if not available_subjects:
                    # If no subjects available, try to find any free professor
                    available_subjects = [
                        s for s in subjects
                        if not professor_schedule.get(f"{day}-{slot_key}-{s['professor']}", False)
                    ]
                
                if not available_subjects:
                    continue

                # Find available rooms with preference for current room
                available_rooms = []
                for room in classrooms:
                    room_key = f"{day}-{slot_key}-{room['name']}"
                    if (not room_schedule.get(room_key, False) and
                        check_room_capacity(room.get('capacity', 0), division.get('strength', 0))):
                        available_rooms.append(room)

                if not available_rooms:
                    continue

                # Select subject with lowest usage first (better distribution)
                subject = min(available_subjects, 
                            key=lambda s: subject_usage[s['name']] + subject_assigned[s['name']])
                
                # Select room - prefer to keep same room for consecutive lectures
                room = None
                
                # Try to use the same room as previous slot if available
                if current_room_for_division.get(day) and current_room_for_division[day] in [r['name'] for r in available_rooms]:
                    room = next(r for r in available_rooms if r['name'] == current_room_for_division[day])
                else:
                    # Select new room based on rotation for this division
                    if len(available_rooms) > 1:
                        # Use rotation index to select different rooms for this division
                        room_index = division_room_rotation[division_name] % len(available_rooms)
                        room = available_rooms[room_index]
                    else:
                        # If only one room available, use capacity-based selection
                        room = min(available_rooms, 
                                  key=lambda r: abs(int(r.get('capacity', 0)) - int(division.get('strength', 0))))
                    
                    # Update current room for this day
                    current_room_for_division[day] = room['name']

                # Update schedules
                professor_schedule[f"{day}-{slot_key}-{subject['professor']}"] = True
                room_schedule[f"{day}-{slot_key}-{room['name']}"] = True
                
                # Update usage counters
                subject_usage[subject['name']] += 1
                subject_assigned[subject['name']] += 1

                # Add to timetable
                session_type = "Laboratory" if is_lab_slot else "Lecture"
                timetable[day][slot_key][division_name] = {
                    "subject": subject.get('name', 'Unknown'),
                    "professor": subject.get('professor', 'Unknown'),
                    "room": room.get('name', 'Unknown'),
                    "type": session_type
                }

    return timetable


@app.route('/')
def index():
    """Serve the main HTML page"""
    return render_template('index.html')


@app.route('/api/generate-timetable', methods=['POST'])
def generate_timetable_api():
    """API endpoint to generate timetable"""
    logger.info("Received timetable generation request")
    
    if not request.is_json:
        logger.error("Request is not JSON format")
        raise APIError("Request must be JSON")

    data = request.get_json()
    logger.info(f"Received data: {data}")
    
    # Validate input data
    validation_errors = validate_timetable_input(data)
    if validation_errors:
        logger.error(f"Validation errors: {validation_errors}")
        raise APIError("Validation errors: " + "; ".join(validation_errors))

    # Parse times for slot generation
    start_time = datetime.strptime(data['institute_timings']['start'], "%H:%M")
    end_time = datetime.strptime(data['institute_timings']['end'], "%H:%M")

    # Get lecture configuration
    lecture_duration = data.get('lecture_duration', 45)
    break_between_lectures = data.get('break_between_lectures', 10)

    # Generate time slots
    logger.info("Generating time slots...")
    time_slots = generate_time_slots(
        data['institute_timings'],
        data['breaks'],
        lecture_duration,
        break_between_lectures
    )
    logger.info(f"Generated {len(time_slots)} time slots")

    # Generate Saturday time slots if enabled
    saturday_slots = None
    saturday_enabled = data.get('saturday_timings', {}).get('enabled', False)
    if saturday_enabled:
        saturday_slots = generate_time_slots(
            data['saturday_timings'],
            [],  # No breaks for Saturday typically
            lecture_duration,
            break_between_lectures
        )
        logger.info(f"Generated {len(saturday_slots)} Saturday time slots")

    if not time_slots:
        abort(400, description="No valid time slots generated")

    # Generate timetable
    logger.info("Generating timetable...")
    timetable = generate_timetable(
        time_slots=time_slots,
        subjects=data['subjects'],
        classrooms=data['classrooms'],
        divisions=data['divisions'],
        saturday_slots=saturday_slots if saturday_enabled else None,
        breaks=data['breaks'],
        laboratory_duration=data.get('laboratory_duration')
    )
    
    # Apply AI optimization
    logger.info("Applying AI optimization...")
    ai_result = ai_optimizer.optimize_schedule_with_ai(
        base_timetable={'timetable': timetable, 'time_slots': time_slots},
        constraints={
            'subjects': data['subjects'],
            'classrooms': data['classrooms'],
            'divisions': data['divisions']
        },
        preferences=data
    )
    
    # Get AI recommendations
    ai_recommendations = ai_optimizer.get_ai_recommendations(
        {'timetable': timetable, 'time_slots': time_slots}
    )

    # Calculate real statistics
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    if saturday_slots:
        days.append('Saturday')
    total_slots = len(time_slots) * (len(days) - (1 if saturday_slots else 0))
    if saturday_slots:
        total_slots += len(saturday_slots)
    total_possible_classes = total_slots * len(data['divisions'])
    
    # Count actual scheduled classes
    scheduled_classes = 0
    for day in timetable:
        for slot in timetable[day]:
            scheduled_classes += len(timetable[day][slot])
    
    # Calculate faculty utilization
    faculty_slots_used = {}
    for day in timetable:
        for slot in timetable[day]:
            for division in timetable[day][slot]:
                prof = timetable[day][slot][division]['professor']
                faculty_slots_used[prof] = faculty_slots_used.get(prof, 0) + 1
    
    total_faculty_slots = len(data['subjects']) * total_slots
    used_faculty_slots = sum(faculty_slots_used.values())
    faculty_utilization = min(100, int((used_faculty_slots / total_faculty_slots) * 100)) if total_faculty_slots > 0 else 0
    
    # Calculate room utilization
    room_slots_used = {}
    for day in timetable:
        for slot in timetable[day]:
            for division in timetable[day][slot]:
                room = timetable[day][slot][division]['room']
                room_slots_used[room] = room_slots_used.get(room, 0) + 1
    
    total_room_slots = len(data['classrooms']) * total_slots
    used_room_slots = sum(room_slots_used.values())
    room_utilization = min(100, int((used_room_slots / total_room_slots) * 100)) if total_room_slots > 0 else 0
    
    # Calculate scheduling efficiency
    scheduling_efficiency = min(100, int((scheduled_classes / total_possible_classes) * 100)) if total_possible_classes > 0 else 0
    
    # Create combined time slots including breaks for frontend display
    combined_time_slots = []
    
    # Add regular time slots and breaks, then sort by start time
    for slot in time_slots:
        combined_time_slots.append(slot)
    
    # Add break slots
    if data['breaks']:
        for break_slot in data['breaks']:
            combined_time_slots.append({
                'start': break_slot['start'],
                'end': break_slot['end']
            })
    
    # Sort all slots by start time
    combined_time_slots.sort(key=lambda x: x['start'])
    
    statistics = {
        "total_classes_scheduled": scheduled_classes,
        "total_possible_classes": total_possible_classes,
        "scheduling_efficiency": round((scheduled_classes / total_possible_classes) * 100, 2) if total_possible_classes > 0 else 0,
        "faculty_utilization": round(faculty_utilization, 2),
        "room_utilization": round(room_utilization, 2),
        "conflicts_resolved": 100,  # No conflicts in our algorithm
        "total_subjects": len(data['subjects']),
        "total_classrooms": len(data['classrooms']),
        "total_divisions": len(data['divisions'])
    }

    return jsonify({
        "success": True,
        "timetable": timetable,
        "time_slots": combined_time_slots,
        "statistics": statistics,
        "ai_insights": {
            "optimization_score": ai_result['optimization_score'],
            "ai_optimizations": ai_result['ai_optimizations'],
            "conflict_analysis": ai_result['ai_insights']['conflict_analysis'],
            "utilization_analysis": ai_result['ai_insights']['utilization_analysis'],
            "pattern_analysis": ai_result['ai_insights']['pattern_analysis'],
            "recommendations": ai_recommendations['recommendations']
        }
    })


@app.route('/api/export/pdf', methods=['POST'])
@handle_errors
def export_pdf():
    """Export timetable as PDF"""
    if not request.is_json:
        abort(400, description="Request must be JSON")

    if not REPORTLAB_AVAILABLE:
        return jsonify({"success": False, "error": "ReportLab is not installed. PDF export is unavailable."}), 500

    data = request.get_json()
    timetable = data.get('timetable', {})
    subjects = data.get('subjects', [])

    # Create PDF in memory
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    elements = []

    # Title
    styles = getSampleStyleSheet()
    title = Paragraph("NEP 2020 Timetable", styles['Title'])
    elements.append(title)
    elements.append(Spacer(1, 12))

    # Create table data
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    time_slots = list(timetable[days[0]].keys()) if days[0] in timetable else []

    # Table headers
    table_data = [['Time/Day'] + days]

    # Add time slots and data
    for slot in time_slots:
        row = [slot]
        for day in days:
            if day in timetable and slot in timetable[day] and timetable[day][slot]:
                # Get first division's data for display
                division_data = list(timetable[day][slot].values())[0]
                cell_text = f"{division_data.get('subject','')}\n({division_data.get('room','')})"
                row.append(cell_text)
            else:
                row.append('')
        table_data.append(row)

    # Create table
    table = Table(table_data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 14),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))

    elements.append(table)
    doc.build(elements)

    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name='nep_timetable.pdf',
        mimetype='application/pdf'
    )


@app.route('/api/export/excel', methods=['POST'])
@handle_errors
def export_excel():
    """Export timetable as Excel"""
    if not request.is_json:
        abort(400, description="Request must be JSON")

    data = request.get_json()
    timetable = data.get('timetable', {})

    # Create DataFrame
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    time_slots = list(timetable[days[0]].keys()) if days[0] in timetable else []

    # Prepare data for Excel
    excel_data = []
    for slot in time_slots:
        row = {'Time/Day': slot}
        for day in days:
            if day in timetable and slot in timetable[day] and timetable[day][slot]:
                division_data = list(timetable[day][slot].values())[0]
                row[day] = f"{division_data.get('subject','')} ({division_data.get('room','')})"
            else:
                row[day] = ''
        excel_data.append(row)

    df = pd.DataFrame(excel_data)

    # Save to BytesIO
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Timetable', index=False)

    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name='nep_timetable.xlsx',
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({"status": "healthy"}), 200


def ensure_directories():
    """Ensure required directories exist"""
    dirs = ['templates', 'static']
    for dir_name in dirs:
        dir_path = os.path.join(os.path.dirname(__file__), dir_name)
        if not os.path.exists(dir_path):
            os.makedirs(dir_path)


@app.route('/login')
def login_page():
    """Serve the login page"""
    return render_template('login.html')


@app.route('/api/faculty/signup', methods=['POST'])
def faculty_signup():
    """Faculty signup endpoint"""
    try:
        data = request.get_json()
        
        # Check if username or email already exists
        existing_faculty = Faculty.query.filter(
            (Faculty.username == data['username']) | 
            (Faculty.email == data['email'])
        ).first()
        
        if existing_faculty:
            return jsonify({
                'success': False,
                'message': 'Username or email already exists'
            }), 400
        
        # Create new faculty
        faculty = Faculty(
            name=data['name'],
            username=data['username'],
            email=data['email']
        )
        faculty.set_password(data['password'])
        
        db.session.add(faculty)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Account created successfully'
        })
        
    except Exception as e:
        logger.error(f"Faculty signup error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred during signup'
        }), 500


@app.route('/api/faculty/login', methods=['POST'])
def faculty_login():
    """Faculty login endpoint"""
    try:
        data = request.get_json()
        
        faculty = Faculty.query.filter_by(username=data['username']).first()
        
        if faculty and faculty.check_password(data['password']):
            # Generate a simple token (in production, use JWT)
            token = secrets.token_urlsafe(32)
            
            return jsonify({
                'success': True,
                'token': token,
                'name': faculty.name,
                'faculty_id': faculty.id
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Invalid username or password'
            }), 401
            
    except Exception as e:
        logger.error(f"Faculty login error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred during login'
        }), 500


@app.route('/api/faculty/publish-timetable', methods=['POST'])
def publish_timetable():
    """Publish timetable for student viewing"""
    try:
        data = request.get_json()
        
        # In production, verify the faculty token
        faculty_id = data.get('faculty_id', 1)  # Default for demo
        division = data['division']
        timetable_data = data['timetable_data']
        
        # Deactivate existing timetables for this division
        PublishedTimetable.query.filter_by(
            division=division, 
            is_active=True
        ).update({'is_active': False})
        
        # Create new published timetable
        published_timetable = PublishedTimetable(
            faculty_id=faculty_id,
            division=division,
            timetable_data=timetable_data
        )
        
        db.session.add(published_timetable)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Timetable published successfully'
        })
        
    except Exception as e:
        logger.error(f"Publish timetable error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred while publishing timetable'
        }), 500


@app.route('/api/student/timetable/<division>')
def get_student_timetable(division):
    """Get published timetable for students"""
    try:
        published_timetable = PublishedTimetable.query.filter_by(
            division=division,
            is_active=True
        ).order_by(PublishedTimetable.published_at.desc()).first()
        
        if published_timetable:
            return jsonify({
                'success': True,
                'timetable': published_timetable.timetable_data,
                'published_at': published_timetable.published_at.isoformat()
            })
        else:
            return jsonify({
                'success': False,
                'message': 'No timetable found for this division'
            }), 404
            
    except Exception as e:
        logger.error(f"Get student timetable error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred while fetching timetable'
        }), 500


@app.route('/api/ai/feedback', methods=['POST'])
def submit_ai_feedback():
    """Submit feedback to improve AI recommendations"""
    try:
        data = request.get_json()
        
        timetable_data = data.get('timetable_data', {})
        feedback = data.get('feedback', '')
        satisfaction_score = data.get('satisfaction_score', 5)
        
        # Learn from feedback
        learning_result = ai_optimizer.learn_from_feedback(
            timetable_data, feedback, satisfaction_score
        )
        
        return jsonify({
            'success': True,
            'message': 'Feedback submitted successfully',
            'learning_status': learning_result['learning_status'],
            'feedback_count': learning_result['feedback_count']
        })
        
    except Exception as e:
        logger.error(f"AI feedback error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred while processing feedback'
        }), 500


@app.route('/api/ai/recommendations/<faculty_id>')
def get_personalized_recommendations(faculty_id):
    """Get personalized AI recommendations for faculty"""
    try:
        # Get faculty's recent timetables
        recent_timetables = PublishedTimetable.query.filter_by(
            faculty_id=faculty_id,
            is_active=True
        ).order_by(PublishedTimetable.published_at.desc()).limit(5).all()
        
        historical_data = [tt.timetable_data for tt in recent_timetables]
        
        # Get AI recommendations
        recommendations = ai_optimizer.get_ai_recommendations(
            current_timetable=historical_data[0] if historical_data else None,
            historical_data=historical_data
        )
        
        return jsonify({
            'success': True,
            'recommendations': recommendations['recommendations'],
            'analysis_timestamp': recommendations['ai_analysis_timestamp'],
            'total_suggestions': recommendations['total_suggestions']
        })
        
    except Exception as e:
        logger.error(f"AI recommendations error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred while generating recommendations'
        }), 500


@app.route('/api/openai/analyze-timetable', methods=['POST'])
@handle_errors
def analyze_timetable_with_openai():
    """Analyze timetable using OpenAI GPT"""
    try:
        data = request.get_json()
        timetable_data = data.get('timetable_data', {})
        constraints = data.get('constraints', {})
        
        # Use OpenAI to analyze the timetable
        analysis = openai_assistant.analyze_timetable_conflicts(timetable_data, constraints)
        
        return jsonify({
            'success': True,
            'openai_analysis': analysis,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"OpenAI timetable analysis error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred during OpenAI analysis'
        }), 500


@app.route('/api/openai/smart-recommendations', methods=['POST'])
@handle_errors
def get_smart_recommendations():
    """Get intelligent recommendations using OpenAI"""
    try:
        data = request.get_json()
        timetable_data = data.get('timetable_data', {})
        user_feedback = data.get('user_feedback', '')
        
        # Generate smart recommendations
        recommendations = openai_assistant.generate_smart_recommendations(
            timetable_data, user_feedback
        )
        
        return jsonify({
            'success': True,
            'smart_recommendations': recommendations,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Smart recommendations error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred while generating smart recommendations'
        }), 500


@app.route('/api/openai/natural-query', methods=['POST'])
@handle_errors
def handle_natural_language_query():
    """Handle natural language queries about timetable"""
    try:
        data = request.get_json()
        query = data.get('query', '')
        timetable_data = data.get('timetable_data', {})
        
        if not query:
            return jsonify({
                'success': False,
                'message': 'Query is required'
            }), 400
        
        # Process natural language query
        response = openai_assistant.natural_language_query(query, timetable_data)
        
        return jsonify({
            'success': True,
            'query_response': response,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Natural language query error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred while processing the query'
        }), 500


@app.route('/api/openai/optimize-schedule', methods=['POST'])
@handle_errors
def optimize_schedule_with_openai():
    """Optimize schedule using OpenAI"""
    try:
        data = request.get_json()
        current_schedule = data.get('current_schedule', {})
        optimization_goals = data.get('optimization_goals', [])
        
        if not optimization_goals:
            optimization_goals = [
                'minimize conflicts',
                'optimize resource utilization',
                'improve student experience'
            ]
        
        # Get OpenAI optimization suggestions
        optimization = openai_assistant.optimize_schedule_with_gpt(
            current_schedule, optimization_goals
        )
        
        return jsonify({
            'success': True,
            'optimization_plan': optimization,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"OpenAI optimization error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred during schedule optimization'
        }), 500


@app.route('/api/openai/status')
def openai_status():
    """Check OpenAI integration status"""
    return jsonify({
        'success': True,
        'openai_available': openai_assistant.is_available(),
        'features': [
            'Timetable conflict analysis',
            'Smart recommendations',
            'Natural language queries',
            'Schedule optimization',
            'Intelligent insights'
        ],
        'note': 'Set OPENAI_API_KEY environment variable to enable full functionality'
    })


if __name__ == '__main__':
    try:
        ensure_directories()
        # Create database tables
        with app.app_context():
            db.create_all()
            logger.info("Database tables created successfully")
        port = int(os.environ.get('PORT', 5000))
        app.run(debug=True, host='0.0.0.0', port=port)
    except Exception as e:
        logger.error(f"Failed to start server: {str(e)}")
        raise
