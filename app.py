import os
import datetime
import io
import cv2
import numpy as np
import pandas as pd
from flask import Flask, render_template, request, redirect, url_for, session, flash, Response, jsonify
from config import Config
from database import init_db, get_db_connection
from models import Admin, Student, Attendance, SystemSetting, SystemLog
from face_handler import FaceRecognitionEngine

app = Flask(__name__)
app.config.from_object(Config)

# Global face engine instantiation
face_engine = None

# Global dictionary to track capture states for face registration
register_status = {}

def get_face_engine():
    global face_engine
    if face_engine is None:
        face_engine = FaceRecognitionEngine()
    return face_engine

@app.before_request
def setup_app():
    """Initializes the database and runs the daily auto-absent check before handling requests."""
    # Initialize DB if not already done
    if not os.path.exists(Config.DATABASE_PATH):
        init_db()
    
    # Auto-absent checking
    if session.get('logged_in'):
        check_and_auto_absent()

def login_required(f):
    """Decorator to enforce admin authentication on protected routes."""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            # For API/AJAX calls, return JSON 401 instead of a page redirect
            if (request.path.startswith('/api/') or
                    request.path.startswith('/video_feed/') or
                    'application/json' in (request.accept_mimetypes.best or '')):
                return jsonify({'error': 'Unauthorized', 'status': 'unauthenticated'}), 401
            flash("Please login to access the administration dashboard.", "error")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def check_and_auto_absent():
    """Checks if the daily clock is past daily end time and marks unmarked students absent."""
    try:
        today_str = datetime.date.today().strftime('%Y-%m-%d')
        last_check = SystemSetting.get('last_absent_check_date', '')
        
        if last_check != today_str:
            end_time_str = SystemSetting.get('end_time', Config.DEFAULT_END_TIME)
            now_time = datetime.datetime.now().time()
            end_time_parsed = datetime.datetime.strptime(end_time_str, '%H:%M').time()
            
            if now_time > end_time_parsed:
                marked_count = Attendance.mark_absent_for_all_unmarked()
                SystemSetting.set('last_absent_check_date', today_str)
                if marked_count > 0:
                    SystemLog.add(f"Auto-marked {marked_count} students as Absent for today.")
    except Exception as e:
        print(f"Error executing daily auto-absent routine: {e}")

# ==========================================
# PUBLIC / MARKETING ROUTES
# ==========================================

@app.route('/')
def landing_page():
    """Renders the product landing page."""
    return render_template('index.html')

# ==========================================
# AUTHENTICATION ROUTES
# ==========================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Renders login page and verifies administrative credentials."""
    if session.get('logged_in'):
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        admin = Admin.verify_login(username, password)
        if admin:
            session.clear()
            session['logged_in'] = True
            session['username'] = admin['username']
            session.permanent = True
            
            SystemLog.add("Admin login success", user=admin['username'])
            flash("Welcome back, administrator!", "success")
            return redirect(url_for('dashboard'))
        else:
            SystemLog.add("Failed admin login attempt", user=username)
            flash("Invalid username or password. Please verify credentials.", "error")
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    """Wipes active session and redirects to landing page."""
    user = session.get('username', 'System')
    session.clear()
    SystemLog.add("Admin logged out", user=user)
    flash("Successfully signed out.", "success")
    return redirect(url_for('landing_page'))

# ==========================================
# DASHBOARD ROUTE
# ==========================================

@app.route('/dashboard')
@login_required
def dashboard():
    """Gathers counts and loads the Chart.js JSON structures to render the main metrics screen."""
    stats = Attendance.get_today_stats()
    recent = Attendance.get_today_attendance()[:8]
    
    weekly = Attendance.get_weekly_analytics()
    monthly = Attendance.get_monthly_analytics()
    dept = Attendance.get_department_analytics()
    
    return render_template(
        'dashboard.html',
        stats=stats,
        recent_attendance=recent,
        weekly_analytics=weekly,
        monthly_analytics=monthly,
        department_analytics=dept
    )

# ==========================================
# STUDENT REGISTRATION CRUD
# ==========================================

@app.route('/students')
@login_required
def students_list():
    """Lists students paginated, supporting edit modes and search filters."""
    action = request.args.get('action', 'list')
    student_id = request.args.get('student_id')
    
    student = None
    if action == 'edit' and student_id:
        student = Student.get_by_id(student_id)
        
    # Standard query pagination parameters
    query = request.args.get('query', '')
    department = request.args.get('department', '')
    page = int(request.args.get('page', 1))
    limit = 10
    offset = (page - 1) * limit
    
    students = Student.search_and_filter(query, department, None, limit, offset)
    total_count = Student.count_total(query, department, None)
    total_pages = (total_count + limit - 1) // limit
    
    return render_template(
        'students.html',
        action=action,
        student=student,
        students=students,
        page=page,
        total_pages=total_pages,
        total_count=total_count
    )

@app.route('/student/create', methods=['POST'])
@login_required
def student_create():
    """Inserts a student profile record and triggers face training."""
    student_id = request.form.get('student_id')
    roll_number = request.form.get('roll_number')
    name = request.form.get('name')
    department = request.form.get('department')
    semester = request.form.get('semester')
    email = request.form.get('email')
    phone = request.form.get('phone')
    
    # Save dummy profile path. Photos are saved in faces dir during scanning.
    photo_path = f"/static/faces/{student_id}_1.jpg"
    
    success = Student.create(student_id, roll_number, name, department, semester, email, phone, photo_path)
    if success:
        SystemLog.add(f"Created student profile: {name} ({student_id})", user=session.get('username'))
        flash(f"Student '{name}' saved! Now scan their face to complete registration.", "success")
        # Redirect to edit/scan page so face scanning can happen immediately
        return redirect(url_for('students_list', action='edit', student_id=student_id))
    else:
        flash("Failed to register student. Student ID or Roll Number already exists.", "error")
        return redirect(url_for('students_list', action='new'))

@app.route('/student/update/<student_id>', methods=['POST'])
@login_required
def student_update(student_id):
    """Updates textual fields on a student database row."""
    roll_number = request.form.get('roll_number')
    name = request.form.get('name')
    department = request.form.get('department')
    semester = request.form.get('semester')
    email = request.form.get('email')
    phone = request.form.get('phone')
    
    success = Student.update(student_id, roll_number, name, department, semester, email, phone)
    if success:
        SystemLog.add(f"Updated student profile: {name} ({student_id})", user=session.get('username'))
        flash("Student credentials updated successfully.", "success")
    else:
        flash("Failed to update student records.", "error")
        
    return redirect(url_for('students_list'))

@app.route('/student_delete/<student_id>')
@login_required
def student_delete(student_id):
    """Deletes a student record, wipes associated face photos, and rebuilds trainer."""
    student = Student.get_by_id(student_id)
    if student:
        name = student['name']
        # Delete student face JPG samples
        for i in range(1, 21):
            img_path = os.path.join(Config.FACES_DIR, f"{student_id}_{i}.jpg")
            if os.path.exists(img_path):
                try:
                    os.remove(img_path)
                except Exception as e:
                    print(f"Error removing {img_path}: {e}")
                    
        # Wipes record
        Student.delete(student_id)
        SystemLog.add(f"Deleted student: {name} ({student_id})", user=session.get('username'))
        
        # Retrain face recognition
        get_face_engine().train()
        flash("Student record successfully deleted and facial profiles pruned.", "success")
    else:
        flash("Student ID not found.", "error")
        
    return redirect(url_for('students_list'))

# ==========================================
# ATTENDANCE RUNTIME CONTROLS
# ==========================================

@app.route('/attendance')
@login_required
def attendance_session():
    """Renders the live recognition control screen."""
    return render_template('attendance.html')

# ==========================================
# HISTORICAL REPORTS & DATA EXPORTS
# ==========================================

@app.route('/reports')
@login_required
def reports_view():
    """Handles filtering, sorting, and displays records."""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    department = request.args.get('department')
    query = request.args.get('query')
    
    page = int(request.args.get('page', 1))
    limit = 15
    offset = (page - 1) * limit
    
    records = Attendance.get_filtered_history(start_date, end_date, department, query, limit, offset)
    total_count = Attendance.count_filtered_history(start_date, end_date, department, query)
    total_pages = (total_count + limit - 1) // limit
    
    current_time_str = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    return render_template(
        'reports.html',
        records=records,
        page=page,
        total_pages=total_pages,
        total_records=total_count,
        current_time=current_time_str
    )

@app.route('/export/<file_format>')
@login_required
def export_attendance(file_format):
    """Generates structured spreadsheets (Excel/CSV) of selected attendance logs."""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    department = request.args.get('department')
    query = request.args.get('query')
    
    # Query matching records
    records = Attendance.get_filtered_history(
        start_date=start_date if start_date else None,
        end_date=end_date if end_date else None,
        department=department if department else None,
        query=query if query else None
    )
    
    # Structure data with Pandas
    df_data = []
    for r in records:
        df_data.append({
            'Student ID': r['student_id'],
            'Roll Number': r['roll_number'],
            'Name': r['name'],
            'Department': r['department'],
            'Date': r['date'],
            'Time': r['time'],
            'Status': r['status']
        })
        
    df = pd.DataFrame(df_data) if df_data else pd.DataFrame(columns=['Student ID', 'Roll Number', 'Name', 'Department', 'Date', 'Time', 'Status'])
    
    date_stamp = datetime.date.today().strftime('%Y_%m_%d')
    filename = f"Attendance_{date_stamp}"
    
    if file_format == 'excel':
        # Write to byte buffer
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Attendance Logs')
        output.seek(0)
        
        return Response(
            output.getvalue(),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}.xlsx"}
        )
    elif file_format == 'csv':
        output = io.StringIO()
        df.to_csv(output, index=False)
        
        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}.csv"}
        )
    else:
        flash("Invalid file format selected for export.", "error")
        return redirect(url_for('reports_view'))

# ==========================================
# SETTINGS & UTILITIES
# ==========================================

@app.route('/settings')
@login_required
def settings_view():
    """Renders timing settings and auditing security logs."""
    settings = SystemSetting.get_all()
    audit_logs = SystemLog.get_recent(25)
    return render_template('settings.html', settings=settings, audit_logs=audit_logs)

@app.route('/settings/save_timings', methods=['POST'])
@login_required
def settings_save_timings():
    """Saves daily tracking timing brackets."""
    start_time = request.form.get('start_time')
    late_time = request.form.get('late_time')
    end_time = request.form.get('end_time')
    
    SystemSetting.set('start_time', start_time)
    SystemSetting.set('late_time', late_time)
    SystemSetting.set('end_time', end_time)
    
    SystemLog.add("Updated system timing configurations", user=session.get('username'))
    flash("System times saved successfully.", "success")
    return redirect(url_for('settings_view'))

@app.route('/settings/save_hardware', methods=['POST'])
@login_required
def settings_save_hardware():
    """Updates AI parameters and cameras index details."""
    camera_index = request.form.get('camera_index')
    recognition_threshold = request.form.get('recognition_threshold')
    
    SystemSetting.set('camera_index', camera_index)
    SystemSetting.set('recognition_threshold', recognition_threshold)
    
    SystemLog.add("Updated AI thresholds and camera index configurations", user=session.get('username'))
    flash("AI parameters successfully updated.", "success")
    return redirect(url_for('settings_view'))

# ==========================================
# AJAX API ENDPOINTS
# ==========================================

@app.route('/api/settings/theme', methods=['POST'])
@login_required
def api_save_theme():
    """Stores preference for light/dark style sheet display."""
    data = request.json or {}
    dark_mode_val = data.get('dark_mode', 1)
    SystemSetting.set('dark_mode', str(dark_mode_val))
    return jsonify({'success': True})

@app.route('/api/today_attendance')
@login_required
def api_today_attendance():
    """Returns JSON array containing present check-ins today."""
    records = Attendance.get_today_attendance()
    return jsonify(records)

@app.route('/api/attendance/update', methods=['POST'])
@login_required
def api_attendance_update():
    """API endpoint to manually override student check-in status."""
    data = request.json or {}
    record_id = data.get('id')
    status = data.get('status')
    
    if not record_id or not status:
        return jsonify({'success': False, 'message': 'Missing parameters'}), 400
        
    success = Attendance.update_attendance_status(record_id, status)
    if success:
        SystemLog.add(f"Manual logs override for ID {record_id} set to {status}", user=session.get('username'))
        return jsonify({'success': True})
    return jsonify({'success': False, 'message': 'Failed to overwrite records'})

@app.route('/api/register_status/<student_id>')
@login_required
def api_register_status(student_id):
    """Retrieves frames count captured during active scanning session."""
    status_info = register_status.get(student_id, {'count': 0, 'status': 'idle'})
    return jsonify(status_info)

@app.route('/api/maintenance/process_absents', methods=['POST'])
@login_required
def api_process_absents():
    """Triggers end-of-day query that marks unmarked students absent."""
    marked_count = Attendance.mark_absent_for_all_unmarked()
    SystemSetting.set('last_absent_check_date', datetime.date.today().strftime('%Y-%m-%d'))
    SystemLog.add(f"Manual absents execution complete. Marked {marked_count} entries.", user=session.get('username'))
    return jsonify({'success': True, 'records_marked': marked_count})

@app.route('/api/maintenance/diagnostic')
@login_required
def api_diagnostic():
    """Tests SQLite connection, camera ports, and face recognition engine status."""
    camera_idx = int(SystemSetting.get('camera_index', Config.DEFAULT_CAMERA_INDEX))
    
    # Try to open camera
    cap = cv2.VideoCapture(camera_idx)
    camera_status = "Unavailable"
    if cap.isOpened():
        camera_status = "Available / Active"
        cap.release()
        
    engine = get_face_engine()
    engine_name = "dlib (face_recognition)" if engine.has_dlib else "OpenCV (LBPH Recognizer fallback)"
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM students")
    count = cursor.fetchone()[0]
    conn.close()
    
    return jsonify({
        'success': True,
        'camera_status': camera_status,
        'face_engine': engine_name,
        'enrolled_count': count
    })

# ==========================================
# WEBCAM FRAME GENERATORS / STREAM CHANNELS
# ==========================================

def gen_register_frames(student_id):
    """Generator capturing 20 facial bounding frames to build training samples."""
    global register_status
    register_status[student_id] = {'count': 0, 'status': 'capturing'}
    
    camera_idx = int(SystemSetting.get('camera_index', Config.DEFAULT_CAMERA_INDEX))
    
    # Try DirectShow backend first (most reliable on Windows), then default
    cap = cv2.VideoCapture(camera_idx, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(camera_idx)
    if not cap.isOpened() and camera_idx == 0:
        # Last resort: try camera index 1
        cap = cv2.VideoCapture(1, cv2.CAP_DSHOW)
    
    if not cap.isOpened():
        register_status[student_id]['status'] = 'failed'
        # Yield a single error frame so the browser doesn't stall silently
        error_img = np.zeros((240, 320, 3), dtype=np.uint8)
        cv2.putText(error_img, "Camera not found!", (30, 100),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
        cv2.putText(error_img, "Check Settings > Camera Index", (10, 140),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1)
        _, jpeg = cv2.imencode('.jpg', error_img)
        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n\r\n')
        return
        
    # Set reasonable frame resolution
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    
    count = 0
    engine = get_face_engine()
    
    while count < 20:
        ret, frame = cap.read()
        if not ret:
            break
            
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = engine.detect_faces(gray)
        
        if len(faces) > 0:
            x, y, w, h = faces[0]
            # Draw cyan box during capture
            cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 255), 2)
            
            count += 1
            register_status[student_id]['count'] = count
            
            # Crop face area and save as sample photo
            face_roi = frame[y:y+h, x:x+w]
            img_path = os.path.join(Config.FACES_DIR, f"{student_id}_{count}.jpg")
            cv2.imwrite(img_path, face_roi)
            
            cv2.putText(frame, f"Capturing {count}/20 - Stay Still", (x, y-12), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        else:
            cv2.putText(frame, "Center your face in the frame", (30, 40), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
            
        ret, jpeg = cv2.imencode('.jpg', frame)
        if not ret:
            continue
            
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n\r\n')
               
    cap.release()
    register_status[student_id]['status'] = 'completed'
    
    # Re-train model since we have new samples
    engine.train()

def gen_recognize_frames():
    """Generator identifying facial vectors in live camera frames and recording logs."""
    camera_idx = int(SystemSetting.get('camera_index', Config.DEFAULT_CAMERA_INDEX))
    
    # Use DirectShow on Windows for reliability
    cap = cv2.VideoCapture(camera_idx, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(camera_idx)
    if not cap.isOpened() and camera_idx == 0:
        cap = cv2.VideoCapture(1, cv2.CAP_DSHOW)
    
    if not cap.isOpened():
        error_img = np.zeros((240, 320, 3), dtype=np.uint8)
        cv2.putText(error_img, "Camera not found!", (30, 100),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
        _, jpeg = cv2.imencode('.jpg', error_img)
        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n\r\n')
        return
        
    engine = get_face_engine()
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
            
        threshold = float(SystemSetting.get('recognition_threshold', Config.DEFAULT_RECOGNITION_THRESHOLD))
        start_time_str = SystemSetting.get('start_time', Config.DEFAULT_START_TIME)
        end_time_str = SystemSetting.get('end_time', Config.DEFAULT_END_TIME)
        
        predictions = engine.recognize(frame, threshold)
        
        for pred in predictions:
            x, y, w, h = pred['rect']
            name = pred['name']
            student_id = pred['student_id']
            dept = pred['department']
            conf = pred['confidence']
            recognized = pred['recognized']
            
            if recognized:
                # Green rectangle for verified faces
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                cv2.putText(frame, f"{name} ({conf}%)", (x, y-10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)
                cv2.putText(frame, f"{student_id} | {dept}", (x, y+h+20), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                
                # Check timing constraints before logging check-in
                now = datetime.datetime.now().time()
                start_t = datetime.datetime.strptime(start_time_str, "%H:%M").time()
                end_t = datetime.datetime.strptime(end_time_str, "%H:%M").time()
                
                if start_t <= now <= end_t:
                    success, msg = Attendance.log_attendance(student_id)
                    if success:
                        SystemLog.add(f"Attendance verified: {name} ({student_id}) as {msg}")
            else:
                # Red rectangle for unknown face vectors
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 0, 255), 2)
                cv2.putText(frame, "Unknown Person", (x, y-10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 255), 2)
                            
        ret, jpeg = cv2.imencode('.jpg', frame)
        if not ret:
            continue
            
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n\r\n')
               
    cap.release()

@app.route('/video_feed/register/<student_id>')
@login_required
def video_feed_register(student_id):
    """Streams multipart webcam stream for registration phase."""
    return Response(
        gen_register_frames(student_id),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )

@app.route('/video_feed/recognize')
@login_required
def video_feed_recognize():
    """Streams multipart webcam stream for continuous recognition verification."""
    return Response(
        gen_recognize_frames(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )

if __name__ == '__main__':
    # Build models engine on startup
    with app.app_context():
        init_db()
        get_face_engine()
        
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
