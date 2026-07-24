import os
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import mysql.connector

# Import database context manager
from db import get_db_cursor

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "btechportaldefaultkey12345")

# --- AUTH DECORATORS ---

def student_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('user_id') or session.get('role') != 'student':
            flash("Please sign in as a student to access this page.", "danger")
            return redirect(url_for('student_auth'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('user_id') or session.get('role') != 'admin':
            flash("Please sign in as an administrator to access this page.", "danger")
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

# --- GENERAL ROUTES ---

@app.route('/')
def index():
    # If already logged in, redirect to respective dashboard
    if session.get('user_id'):
        if session.get('role') == 'student':
            return redirect(url_for('student_dashboard'))
        elif session.get('role') == 'admin':
            return redirect(url_for('admin_dashboard'))
    return render_template('index.html')

@app.route('/logout')
def logout():
    session.clear()
    flash("You have been signed out successfully.", "success")
    return redirect(url_for('index'))

# --- STUDENT ROLE ROUTES ---

@app.route('/student/auth')
def student_auth():
    if session.get('user_id') and session.get('role') == 'student':
        return redirect(url_for('student_dashboard'))
    return render_template('student_auth.html')

@app.route('/student/register', methods=['POST'])
def student_register():
    full_name = request.form.get('full_name', '').strip()
    roll_number = request.form.get('roll_number', '').strip().upper()
    email = request.form.get('email', '').strip().lower()
    phone = request.form.get('phone', '').strip()
    date_of_birth = request.form.get('date_of_birth', '')
    password = request.form.get('password', '')

    if not (full_name and roll_number and email and phone and date_of_birth and password):
        flash("All registration fields are required.", "danger")
        return redirect(url_for('student_auth', tab='register'))

    if len(password) < 6:
        flash("Password must be at least 6 characters long.", "danger")
        return redirect(url_for('student_auth', tab='register'))

    password_hash = generate_password_hash(password)

    try:
        with get_db_cursor(commit=True) as cursor:
            # Insert student details into the database
            cursor.execute(
                """
                INSERT INTO students (roll_number, full_name, email, phone, date_of_birth, password_hash)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (roll_number, full_name, email, phone, date_of_birth, password_hash)
            )
            # Retrieve the newly inserted student ID
            student_id = cursor.lastrowid
            
        # Log the user in directly after registering for smoother user experience
        session['user_id'] = student_id
        session['role'] = 'student'
        session['name'] = full_name
        
        flash("Registration successful! Welcome to the B.Tech student portal.", "success")
        return redirect(url_for('student_dashboard'))

    except mysql.connector.Error as err:
        if err.errno == 1062: # Duplicate entry key error code
            if "roll_number" in str(err):
                flash("A student with this Roll Number is already registered.", "danger")
            elif "email" in str(err):
                flash("A student with this Email Address is already registered.", "danger")
            else:
                flash("Duplicate entry detected. Please check your inputs.", "danger")
        else:
            flash(f"An error occurred: {err.msg}", "danger")
        return redirect(url_for('student_auth', tab='register'))

@app.route('/student/login', methods=['POST'])
def student_login_post():
    email = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '')

    if not (email and password):
        flash("Please enter both email and password.", "danger")
        return redirect(url_for('student_auth'))

    with get_db_cursor() as cursor:
        cursor.execute("SELECT * FROM students WHERE email = %s", (email,))
        student = cursor.fetchone()

    if student and check_password_hash(student['password_hash'], password):
        session['user_id'] = student['id']
        session['role'] = 'student'
        session['name'] = student['full_name']
        flash(f"Welcome back, {student['full_name']}!", "success")
        return redirect(url_for('student_dashboard'))
    else:
        flash("Invalid email or password. Please try again.", "danger")
        return redirect(url_for('student_auth'))

@app.route('/student/dashboard')
@student_required
def student_dashboard():
    student_id = session.get('user_id')
    
    with get_db_cursor() as cursor:
        # 1. Fetch student info
        cursor.execute("SELECT * FROM students WHERE id = %s", (student_id,))
        student = cursor.fetchone()

        if not student:
            session.clear()
            flash("Student profile not found.", "danger")
            return redirect(url_for('student_auth'))

        # 2. Fetch student's course registrations
        cursor.execute(
            """
            SELECT r.id as registration_id, r.registration_date, r.status,
                   c.course_code, c.course_name, c.credits
            FROM registrations r
            JOIN courses c ON r.course_id = c.id
            WHERE r.student_id = %s
            ORDER BY r.registration_date DESC
            """,
            (student_id,)
        )
        registrations = cursor.fetchall()

        # 3. Fetch courses the student HAS NOT registered for yet
        cursor.execute(
            """
            SELECT * FROM courses
            WHERE id NOT IN (
                SELECT course_id FROM registrations WHERE student_id = %s
            )
            ORDER BY course_code ASC
            """,
            (student_id,)
        )
        available_courses = cursor.fetchall()

    return render_template(
        'student_dashboard.html',
        student=student,
        registrations=registrations,
        available_courses=available_courses
    )

@app.route('/student/register-course', methods=['POST'])
@student_required
def student_register_course():
    student_id = session.get('user_id')
    course_id = request.form.get('course_id')

    if not course_id:
        flash("Please select a course to register.", "danger")
        return redirect(url_for('student_dashboard'))

    try:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute(
                "INSERT INTO registrations (student_id, course_id, status) VALUES (%s, %s, 'Enrolled')",
                (student_id, course_id)
            )
        flash("Successfully registered for the course!", "success")
    except mysql.connector.Error as err:
        if err.errno == 1062:
            flash("You are already registered for this course.", "danger")
        else:
            flash(f"Registration failed: {err.msg}", "danger")
            
    return redirect(url_for('student_dashboard'))

# --- ADMIN ROLE ROUTES ---

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('user_id') and session.get('role') == 'admin':
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not (username and password):
            flash("Please enter both username and password.", "danger")
            return redirect(url_for('admin_login'))

        with get_db_cursor() as cursor:
            cursor.execute("SELECT * FROM admins WHERE username = %s", (username,))
            admin = cursor.fetchone()

        if admin and check_password_hash(admin['password_hash'], password):
            session['user_id'] = admin['id']
            session['role'] = 'admin'
            session['name'] = admin['username']
            flash("Logged in successfully to admin panel.", "success")
            return redirect(url_for('admin_dashboard'))
        else:
            flash("Invalid administrator credentials.", "danger")
            return redirect(url_for('admin_login'))

    return render_template('admin_login.html')

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    # Read query filter parameters
    search_query = request.args.get('search', '').strip()
    course_filter = request.args.get('course_filter', '').strip()

    with get_db_cursor() as cursor:
        # 1. Fetch all courses (for filtering options and course catalog list)
        # We also count how many students are enrolled in each course
        cursor.execute(
            """
            SELECT c.*, COUNT(r.student_id) AS student_count
            FROM courses c
            LEFT JOIN registrations r ON c.id = r.course_id
            GROUP BY c.id
            ORDER BY c.course_code ASC
            """
        )
        all_courses = cursor.fetchall()

        # 2. Build dynamic SQL to fetch students and their course count
        params = []
        
        if course_filter:
            # If filtering by a specific course, we join registries to limit results
            query = """
                SELECT s.*, 
                       (SELECT COUNT(*) FROM registrations r2 WHERE r2.student_id = s.id) AS course_count
                FROM students s
                JOIN registrations r ON s.id = r.student_id
                WHERE r.course_id = %s
            """
            params.append(course_filter)
            
            if search_query:
                query += " AND (s.full_name LIKE %s OR s.roll_number LIKE %s OR s.email LIKE %s)"
                like_expr = f"%{search_query}%"
                params.extend([like_expr, like_expr, like_expr])
        else:
            # Otherwise we display all students
            query = """
                SELECT s.*, 
                       (SELECT COUNT(*) FROM registrations r2 WHERE r2.student_id = s.id) AS course_count
                FROM students s
            """
            if search_query:
                query += " WHERE (s.full_name LIKE %s OR s.roll_number LIKE %s OR s.email LIKE %s)"
                like_expr = f"%{search_query}%"
                params.extend([like_expr, like_expr, like_expr])
                
        query += " ORDER BY s.created_at DESC"
        
        cursor.execute(query, tuple(params))
        students = cursor.fetchall()

    return render_template(
        'admin_dashboard.html',
        students=students,
        all_courses=all_courses,
        search_query=search_query,
        course_filter=course_filter
    )

# Dynamic AJAX endpoint to view student's courses in detail modal
@app.route('/admin/student-courses/<int:student_id>')
@admin_required
def admin_student_courses(student_id):
    with get_db_cursor() as cursor:
        cursor.execute(
            """
            SELECT r.registration_date, c.course_code, c.course_name, c.credits
            FROM registrations r
            JOIN courses c ON r.course_id = c.id
            WHERE r.student_id = %s
            ORDER BY c.course_code ASC
            """,
            (student_id,)
        )
        registrations = cursor.fetchall()

    # Formulating response, transforming date to string format
    course_list = []
    for reg in registrations:
        course_list.append({
            'course_code': reg['course_code'],
            'course_name': reg['course_name'],
            'credits': reg['credits'],
            'registration_date': reg['registration_date'].strftime('%Y-%m-%d %H:%M') if reg['registration_date'] else 'N/A'
        })
        
    return jsonify({'courses': course_list})

@app.route('/admin/add-course', methods=['POST'])
@admin_required
def admin_add_course():
    course_code = request.form.get('course_code', '').strip().upper()
    course_name = request.form.get('course_name', '').strip()
    credits_str = request.form.get('credits', '').strip()
    description = request.form.get('description', '').strip()

    if not (course_code and course_name and credits_str):
        flash("Course code, name, and credits are required.", "danger")
        return redirect(url_for('admin_dashboard', tab='courses'))

    try:
        credits = int(credits_str)
    except ValueError:
        flash("Credits must be a numeric integer value.", "danger")
        return redirect(url_for('admin_dashboard', tab='courses'))

    try:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute(
                "INSERT INTO courses (course_code, course_name, description, credits) VALUES (%s, %s, %s, %s)",
                (course_code, course_name, description, credits)
            )
        flash(f"Course {course_code} added successfully to catalog.", "success")
    except mysql.connector.Error as err:
        if err.errno == 1062:
            flash(f"A course with code '{course_code}' already exists.", "danger")
        else:
            flash(f"Failed to add course: {err.msg}", "danger")
            
    return redirect(url_for('admin_dashboard', tab='courses'))

@app.route('/admin/delete-course/<int:course_id>', methods=['POST'])
@admin_required
def admin_delete_course(course_id):
    try:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("DELETE FROM courses WHERE id = %s", (course_id,))
        flash("Course deleted successfully from system.", "success")
    except mysql.connector.Error as err:
        flash(f"Failed to delete course: {err.msg}", "danger")
        
    return redirect(url_for('admin_dashboard', tab='courses'))

@app.route('/admin/delete-student/<int:student_id>', methods=['POST'])
@admin_required
def admin_delete_student(student_id):
    try:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("DELETE FROM students WHERE id = %s", (student_id,))
        flash("Student registration record deleted successfully.", "success")
    except mysql.connector.Error as err:
        flash(f"Failed to delete student record: {err.msg}", "danger")
        
    return redirect(url_for('admin_dashboard', tab='students'))

if __name__ == '__main__':
    # Running locally on default port 5000
    app.run(debug=True, host='127.0.0.1', port=5000)
