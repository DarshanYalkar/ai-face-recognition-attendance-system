import datetime
from database import get_db_connection
from werkzeug.security import check_password_hash

class Admin:
    @staticmethod
    def verify_login(username, password):
        """Verifies admin credentials. Returns Admin row if successful, else None."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM admins WHERE username = ?", (username,))
        admin = cursor.fetchone()
        conn.close()
        if admin and check_password_hash(admin['password'], password):
            return admin
        return None

class Student:
    @staticmethod
    def create(student_id, roll_number, name, department, semester, email, phone, photo_path):
        """Creates a new student record."""
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """INSERT INTO students (student_id, roll_number, name, department, semester, email, phone, photo_path) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (student_id, roll_number, name, department, semester, email, phone, photo_path)
            )
            conn.commit()
            return True
        except Exception as e:
            print(f"Error creating student: {e}")
            return False
        finally:
            conn.close()

    @staticmethod
    def get_all(limit=None, offset=None):
        """Returns all students, with optional limit and offset for pagination."""
        conn = get_db_connection()
        cursor = conn.cursor()
        if limit is not None and offset is not None:
            cursor.execute("SELECT * FROM students ORDER BY name ASC LIMIT ? OFFSET ?", (limit, offset))
        else:
            cursor.execute("SELECT * FROM students ORDER BY name ASC")
        students = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return students

    @staticmethod
    def get_by_id(student_id):
        """Finds a student by their unique student_id."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM students WHERE student_id = ?", (student_id,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None

    @staticmethod
    def update(student_id, roll_number, name, department, semester, email, phone, photo_path=None):
        """Updates an existing student's details."""
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            if photo_path:
                cursor.execute(
                    """UPDATE students 
                       SET roll_number = ?, name = ?, department = ?, semester = ?, email = ?, phone = ?, photo_path = ? 
                       WHERE student_id = ?""",
                    (roll_number, name, department, semester, email, phone, photo_path, student_id)
                )
            else:
                cursor.execute(
                    """UPDATE students 
                       SET roll_number = ?, name = ?, department = ?, semester = ?, email = ?, phone = ? 
                       WHERE student_id = ?""",
                    (roll_number, name, department, semester, email, phone, student_id)
                )
            conn.commit()
            return True
        except Exception as e:
            print(f"Error updating student: {e}")
            return False
        finally:
            conn.close()

    @staticmethod
    def delete(student_id):
        """Deletes a student record and cascaded references."""
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("DELETE FROM students WHERE student_id = ?", (student_id,))
            conn.commit()
            return True
        except Exception as e:
            print(f"Error deleting student: {e}")
            return False
        finally:
            conn.close()

    @staticmethod
    def search_and_filter(query=None, department=None, semester=None, limit=None, offset=None):
        """Searches students by name, ID, or roll number, and filters by department and semester."""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        sql = "SELECT * FROM students WHERE 1=1"
        params = []
        
        if query:
            sql += " AND (name LIKE ? OR student_id LIKE ? OR roll_number LIKE ? OR email LIKE ?)"
            q_param = f"%{query}%"
            params.extend([q_param, q_param, q_param, q_param])
            
        if department:
            sql += " AND department = ?"
            params.append(department)
            
        if semester:
            sql += " AND semester = ?"
            params.append(semester)
            
        sql += " ORDER BY name ASC"
        
        if limit is not None and offset is not None:
            sql += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])
            
        cursor.execute(sql, params)
        students = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return students

    @staticmethod
    def count_total(query=None, department=None, semester=None):
        """Returns the total number of students matching the search and filter query."""
        conn = get_db_connection()
        cursor = conn.cursor()
        sql = "SELECT COUNT(*) FROM students WHERE 1=1"
        params = []
        
        if query:
            sql += " AND (name LIKE ? OR student_id LIKE ? OR roll_number LIKE ? OR email LIKE ?)"
            q_param = f"%{query}%"
            params.extend([q_param, q_param, q_param, q_param])
            
        if department:
            sql += " AND department = ?"
            params.append(department)
            
        if semester:
            sql += " AND semester = ?"
            params.append(semester)
            
        cursor.execute(sql, params)
        count = cursor.fetchone()[0]
        conn.close()
        return count


class Attendance:
    @staticmethod
    def log_attendance(student_id, status=None):
        """Logs attendance for a student for the current date. Prevents duplicates."""
        conn = get_db_connection()
        cursor = conn.cursor()
        now = datetime.datetime.now()
        date_str = now.strftime('%Y-%m-%d')
        time_str = now.strftime('%H:%M:%S')
        
        # Check if duplicate exists for today
        cursor.execute("SELECT * FROM attendance WHERE student_id = ? AND date = ?", (student_id, date_str))
        if cursor.fetchone():
            conn.close()
            return False, "Already marked today"
            
        # Determine status if not specified
        if not status:
            # Fetch timings from settings
            cursor.execute("SELECT value FROM settings WHERE key = 'late_time'")
            late_time_val = cursor.fetchone()
            late_time_str = late_time_val['value'] if late_time_val else "09:30"
            
            current_time_parsed = datetime.datetime.strptime(time_str, '%H:%M:%S').time()
            late_time_parsed = datetime.datetime.strptime(late_time_str, '%H:%M').time()
            
            status = "Late" if current_time_parsed > late_time_parsed else "Present"
            
        try:
            cursor.execute(
                "INSERT INTO attendance (student_id, date, time, status) VALUES (?, ?, ?, ?)",
                (student_id, date_str, time_str, status)
            )
            conn.commit()
            return True, f"Marked {status}"
        except Exception as e:
            return False, str(e)
        finally:
            conn.close()

    @staticmethod
    def get_today_attendance():
        """Returns all logged attendance records for today, joined with student info."""
        conn = get_db_connection()
        cursor = conn.cursor()
        today = datetime.date.today().strftime('%Y-%m-%d')
        cursor.execute(
            """SELECT a.id, s.student_id, s.roll_number, s.name, s.department, a.date, a.time, a.status 
               FROM attendance a 
               JOIN students s ON a.student_id = s.student_id 
               WHERE a.date = ? 
               ORDER BY a.time DESC""",
            (today,)
        )
        records = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return records

    @staticmethod
    def get_today_stats():
        """Aggregates counts for present, late, absent, and attendance rate for today."""
        conn = get_db_connection()
        cursor = conn.cursor()
        today = datetime.date.today().strftime('%Y-%m-%d')
        
        # Total registered students
        cursor.execute("SELECT COUNT(*) FROM students")
        total_students = cursor.fetchone()[0]
        
        # Logged attendance
        cursor.execute("SELECT status, COUNT(*) FROM attendance WHERE date = ? GROUP BY status", (today,))
        stats = {row[0]: row[1] for row in cursor.fetchall()}
        
        present = stats.get('Present', 0)
        late = stats.get('Late', 0)
        absent = stats.get('Absent', 0)
        
        total_present = present + late
        
        # If any students are not in the attendance table for today, and it is past the deadline,
        # they are functionally absent, but we'll return the absolute numbers.
        # Today's actual absent is (total - total_present).
        calculated_absent = max(0, total_students - total_present)
        
        attendance_percentage = round((total_present / total_students * 100), 1) if total_students > 0 else 0.0
        
        conn.close()
        return {
            'total_students': total_students,
            'present': total_present,
            'absent': calculated_absent,
            'attendance_percentage': attendance_percentage,
            'raw_present': present,
            'raw_late': late,
            'raw_absent': absent
        }

    @staticmethod
    def get_filtered_history(start_date=None, end_date=None, department=None, query=None, limit=None, offset=None):
        """Returns filtered attendance logs with search, sorting, and pagination."""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        sql = """SELECT a.id, s.student_id, s.roll_number, s.name, s.department, a.date, a.time, a.status 
                 FROM attendance a 
                 JOIN students s ON a.student_id = s.student_id 
                 WHERE 1=1"""
        params = []
        
        if start_date:
            sql += " AND a.date >= ?"
            params.append(start_date)
        if end_date:
            sql += " AND a.date <= ?"
            params.append(end_date)
        if department:
            sql += " AND s.department = ?"
            params.append(department)
        if query:
            sql += " AND (s.name LIKE ? OR s.student_id LIKE ? OR s.roll_number LIKE ?)"
            q_param = f"%{query}%"
            params.extend([q_param, q_param, q_param])
            
        sql += " ORDER BY a.date DESC, a.time DESC"
        
        if limit is not None and offset is not None:
            sql += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])
            
        cursor.execute(sql, params)
        records = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return records

    @staticmethod
    def count_filtered_history(start_date=None, end_date=None, department=None, query=None):
        """Returns the total number of filtered attendance logs."""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        sql = """SELECT COUNT(*) 
                 FROM attendance a 
                 JOIN students s ON a.student_id = s.student_id 
                 WHERE 1=1"""
        params = []
        
        if start_date:
            sql += " AND a.date >= ?"
            params.append(start_date)
        if end_date:
            sql += " AND a.date <= ?"
            params.append(end_date)
        if department:
            sql += " AND s.department = ?"
            params.append(department)
        if query:
            sql += " AND (s.name LIKE ? OR s.student_id LIKE ? OR s.roll_number LIKE ?)"
            q_param = f"%{query}%"
            params.extend([q_param, q_param, q_param])
            
        cursor.execute(sql, params)
        count = cursor.fetchone()[0]
        conn.close()
        return count

    @staticmethod
    def mark_absent_for_all_unmarked():
        """Finds all students who have not logged attendance today and inserts an 'Absent' record for them.
           This is scheduled to be run at the end of the day or manually triggered."""
        conn = get_db_connection()
        cursor = conn.cursor()
        today = datetime.date.today().strftime('%Y-%m-%d')
        
        # Get all student IDs
        cursor.execute("SELECT student_id FROM students")
        all_students = [row['student_id'] for row in cursor.fetchall()]
        
        # Get student IDs who marked attendance today
        cursor.execute("SELECT student_id FROM attendance WHERE date = ?", (today,))
        marked_students = set([row['student_id'] for row in cursor.fetchall()])
        
        unmarked = [s_id for s_id in all_students if s_id not in marked_students]
        
        logs_inserted = 0
        for s_id in unmarked:
            try:
                cursor.execute(
                    "INSERT INTO attendance (student_id, date, time, status) VALUES (?, ?, ?, ?)",
                    (s_id, today, "00:00:00", "Absent")
                )
                logs_inserted += 1
            except Exception as e:
                print(f"Error marking absent for {s_id}: {e}")
                
        conn.commit()
        conn.close()
        return logs_inserted

    @staticmethod
    def update_attendance_status(attendance_id, status):
        """Manually updates the attendance status for a student."""
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("UPDATE attendance SET status = ? WHERE id = ?", (status, attendance_id))
            conn.commit()
            return True
        except Exception as e:
            print(f"Error updating attendance record: {e}")
            return False
        finally:
            conn.close()

    @staticmethod
    def get_weekly_analytics():
        """Aggregates present percentage counts for the past 7 days."""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Past 7 days
        dates = []
        for i in range(6, -1, -1):
            dates.append((datetime.date.today() - datetime.timedelta(days=i)).strftime('%Y-%m-%d'))
            
        labels = []
        present_counts = []
        absent_counts = []
        
        # Fetch total students count
        cursor.execute("SELECT COUNT(*) FROM students")
        total_students = cursor.fetchone()[0]
        
        for date_str in dates:
            day_name = datetime.datetime.strptime(date_str, '%Y-%m-%d').strftime('%a')
            labels.append(day_name)
            
            # Fetch present + late count
            cursor.execute("SELECT COUNT(*) FROM attendance WHERE date = ? AND status IN ('Present', 'Late')", (date_str,))
            present_c = cursor.fetchone()[0]
            
            # Fetch marked absent
            cursor.execute("SELECT COUNT(*) FROM attendance WHERE date = ? AND status = 'Absent'", (date_str,))
            absent_c = cursor.fetchone()[0]
            
            # If total_students is non-zero, then remaining are unmarked and count as absent if it's today,
            # or we calculate based on the actual entries.
            # To make graphs clean, we will do:
            present_counts.append(present_c)
            # If unmarked for a past date, they are implicitly absent
            implicit_absent = max(0, total_students - present_c)
            absent_counts.append(max(absent_c, implicit_absent))
            
        conn.close()
        return {
            'labels': labels,
            'present': present_counts,
            'absent': absent_counts
        }

    @staticmethod
    def get_monthly_analytics():
        """Aggregates attendance statistics by month for the current calendar year."""
        conn = get_db_connection()
        cursor = conn.cursor()
        current_year = datetime.date.today().year
        
        months_short = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        present_rates = []
        
        for month_idx in range(1, 13):
            month_str = f"{current_year}-{month_idx:02d}%"
            
            # Count total class-days (distinct dates having attendance records in this month)
            cursor.execute("SELECT COUNT(DISTINCT date) FROM attendance WHERE date LIKE ?", (month_str,))
            active_days = cursor.fetchone()[0] or 1
            
            # Count total students
            cursor.execute("SELECT COUNT(*) FROM students")
            total_students = cursor.fetchone()[0]
            
            # Total possible attendance marks
            total_possible = total_students * active_days
            
            # Fetch total presents
            cursor.execute(
                "SELECT COUNT(*) FROM attendance WHERE date LIKE ? AND status IN ('Present', 'Late')",
                (month_str,)
            )
            total_presents = cursor.fetchone()[0]
            
            rate = round((total_presents / total_possible * 100), 1) if total_possible > 0 else 0.0
            present_rates.append(rate)
            
        conn.close()
        return {
            'labels': months_short,
            'rates': present_rates
        }

    @staticmethod
    def get_department_analytics():
        """Returns student distribution and average attendance rate by department."""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get all departments
        cursor.execute("SELECT DISTINCT department FROM students")
        departments = [row['department'] for row in cursor.fetchall()]
        
        labels = []
        student_counts = []
        attendance_rates = []
        
        today = datetime.date.today().strftime('%Y-%m-%d')
        
        for dept in departments:
            labels.append(dept)
            
            # Count students in department
            cursor.execute("SELECT COUNT(*) FROM students WHERE department = ?", (dept,))
            student_c = cursor.fetchone()[0]
            student_counts.append(student_c)
            
            # Calculate average attendance rate for this department
            cursor.execute(
                """SELECT COUNT(*) FROM attendance a 
                   JOIN students s ON a.student_id = s.student_id 
                   WHERE s.department = ? AND a.status IN ('Present', 'Late')""",
                (dept,)
            )
            dept_presents = cursor.fetchone()[0]
            
            # Total records logged for this department
            cursor.execute(
                """SELECT COUNT(*) FROM attendance a 
                   JOIN students s ON a.student_id = s.student_id 
                   WHERE s.department = ?""",
                (dept,)
            )
            dept_total_logs = cursor.fetchone()[0] or 1
            
            rate = round((dept_presents / dept_total_logs * 100), 1) if dept_total_logs > 0 else 0.0
            attendance_rates.append(rate)
            
        conn.close()
        return {
            'labels': labels,
            'student_counts': student_counts,
            'attendance_rates': attendance_rates
        }


class SystemSetting:
    @staticmethod
    def get(key, default=None):
        """Retrieves a configuration setting value."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cursor.fetchone()
        conn.close()
        return row['value'] if row else default

    @staticmethod
    def set(key, value):
        """Sets or updates a configuration setting value."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def get_all():
        """Returns all configuration settings."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM settings")
        settings_dict = {row['key']: row['value'] for row in cursor.fetchall()}
        conn.close()
        return settings_dict


class SystemLog:
    @staticmethod
    def add(activity, user="System"):
        """Logs system activity."""
        conn = get_db_connection()
        cursor = conn.cursor()
        timestamp = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        try:
            cursor.execute(
                "INSERT INTO logs (timestamp, activity, user) VALUES (?, ?, ?)",
                (timestamp, activity, user)
            )
            conn.commit()
            return True
        except Exception as e:
            print(f"Error logging activity: {e}")
            return False
        finally:
            conn.close()

    @staticmethod
    def get_recent(limit=50):
        """Returns the most recent system logs."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM logs ORDER BY timestamp DESC LIMIT ?", (limit,))
        logs = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return logs
