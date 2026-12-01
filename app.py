import os
from werkzeug.utils import secure_filename
from flask import send_from_directory
from flask import (
    Flask, render_template, request,
    redirect, url_for, session
)
from database import get_db_connection
from werkzeug.security import (
    generate_password_hash, check_password_hash
)
import psycopg2

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")
UPLOAD_FOLDER = "uploads"
def get_db_connection():
    try:
        database_url = os.getenv("DATABASE_URL")
        print("DATABASE_URL exists:", bool(database_url))
        print("DATABASE_URL starts with postgres:", 
      database_url.startswith("postgresql://") 
        if database_url
        else False)

        if not database_url:
            print("DATABASE_URL is not set!")
            return None

        conn = psycopg2.connect(
            database_url,
            sslmode="require"
        )
        return conn

    except Exception as e:
        print("Database connection error:", e)
        return None
ALLOWED_EXTENSIONS = {"pdf"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
def allowed_file(filename):
    return (
        "." in filename and
        filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# HOME PAGE
@app.route("/")
def home():
    return render_template("index.html")


# STUDENT REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip()
        course = request.form.get("course", "").strip()
        department = request.form.get("department", "").strip()
        passing_year = request.form.get("passing_year") or None
        percentage = request.form.get("percentage") or None
        skills = request.form.get("skills", "").strip()

        if not full_name or not email or len(password) < 8:
            return render_template(
                "register.html",
                message="Enter valid details. Password must be at least 8 characters."
            )

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()

        if conn is None:
            return render_template(
                "register.html",
                message="Database connection failed!"
            )

        try:
            cur = conn.cursor()

            cur.execute("""
                INSERT INTO students
                (full_name, email, password, phone, course,
                 department, passing_year, percentage, skills)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                full_name, email, hashed_password, phone,
                course, department, passing_year,
                percentage, skills
            ))

            conn.commit()
            cur.close()
            conn.close()

            return redirect(url_for("login"))

        except psycopg2.IntegrityError:
            conn.rollback()
            cur.close()
            conn.close()

            return render_template(
                "register.html",
                message="This email is already registered!"
            )

        except Exception as e:
            conn.rollback()
            cur.close()
            conn.close()

            print("Registration Error:", e)

            return render_template(
                "register.html",
                message="Registration failed. Please try again."
            )

    return render_template("register.html")



@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()

        if conn is None:
            return render_template(
                "login.html",
                message="Database connection failed!"
            )

        try:
            cur = conn.cursor()

            # First check Admin
            cur.execute("""
                SELECT admin_id, admin_name, password
                FROM admins
                WHERE email = %s
            """, (email,))

            admin = cur.fetchone()

            if admin and check_password_hash(admin[2], password):

                session.clear()
                session["admin_id"] = admin[0]
                session["admin_name"] = admin[1]

                cur.close()
                conn.close()

                return redirect(url_for("admin_dashboard"))

            # Then check Student
            cur.execute("""
                SELECT student_id, full_name, password
                FROM students
                WHERE email = %s
            """, (email,))

            student = cur.fetchone()

            cur.close()
            conn.close()

            if student and check_password_hash(student[2], password):

                session.clear()
                session["student_id"] = student[0]
                session["student_name"] = student[1]

                return redirect(url_for("dashboard"))

            return render_template(
                "login.html",
                message="Invalid email or password!"
            )

        except Exception as e:
            print("Login Error:", e)
            conn.close()

            return render_template(
                "login.html",
                message="Something went wrong!"
            )

    return render_template("login.html")

# STUDENT DASHBOARD
@app.route("/dashboard")
def dashboard():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    if conn is None:
        return "Database connection failed!"

    try:
        cur = conn.cursor()

        # Available Jobs
        cur.execute("SELECT COUNT(*) FROM jobs")
        available_jobs = cur.fetchone()[0]

        # Applied Jobs
        cur.execute("""
            SELECT COUNT(*)
            FROM applications
            WHERE student_id = %s
        """, (session["student_id"],))

        applied_jobs = cur.fetchone()[0]

        # Student Percentage
        cur.execute("""
            SELECT percentage
            FROM students
            WHERE student_id = %s
        """, (session["student_id"],))

        result = cur.fetchone()
        percentage = result[0] if result and result[0] is not None else 0

        # Eligible Jobs
        cur.execute("""
            SELECT COUNT(*)
            FROM jobs
            WHERE min_percentage <= %s
        """, (percentage,))

        eligible_jobs = cur.fetchone()[0]

        cur.close()
        conn.close()

        return render_template(
            "dashbord.html",
            student_name=session["student_name"],
            available_jobs=available_jobs,
            applied_jobs=applied_jobs,
            eligible_jobs=eligible_jobs
        )

    except Exception as e:
        print("Dashboard Error:", e)
        conn.close()
        return "Unable to load dashboard!"


# AVAILABLE JOBS
@app.route("/jobs")
def available_jobs():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    if conn is None:
        return "Database connection failed!"

    try:
        cur = conn.cursor()

        cur.execute("""
            SELECT job_id, job_title, job_description,
                   required_skills, min_percentage,
                   package_lpa, job_location, last_date
            FROM jobs
            ORDER BY created_at DESC
        """)

        jobs = cur.fetchall()

        cur.close()
        conn.close()

        return render_template("jobs.html", jobs=jobs)

    except Exception as e:
        print("Jobs Error:", e)
        conn.close()
        return "Unable to load jobs!"


# APPLY FOR JOB
@app.route("/apply/<int:job_id>", methods=["POST"])
def apply_job(job_id):

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    if conn is None:
        return "Database connection failed!"

    cur = None

    try:
        cur = conn.cursor()

        # Check Student and Job Eligibility
        cur.execute("""
            SELECT s.percentage, j.min_percentage
            FROM students s, jobs j
            WHERE s.student_id = %s
            AND j.job_id = %s
        """, (session["student_id"], job_id))

        result = cur.fetchone()

        if not result:
            cur.close()
            conn.close()
            return "Student or Job not found!"

        if result[0] is None or result[0] < result[1]:
            cur.close()
            conn.close()
            return "Sorry! You are not eligible for this job."

        # Save Application
        cur.execute("""
            INSERT INTO applications (student_id, job_id)
            VALUES (%s, %s)
            ON CONFLICT (student_id, job_id) DO NOTHING
        """, (session["student_id"], job_id))

        conn.commit()

        cur.close()
        conn.close()

        return redirect(url_for("available_jobs"))

    except Exception as e:
        conn.rollback()

        if cur:
            cur.close()

        conn.close()

        print("Apply Error:", e)

        return "Unable to apply for this job!"

# MY APPLICATIONS
@app.route("/my-applications")
def my_applications():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    if conn is None:
        return "Database connection failed!"

    try:
        cur = conn.cursor()

        cur.execute("""
            SELECT a.job_id, j.job_title,
                   j.package_lpa, j.job_location,
                   a.status
            FROM applications a
            JOIN jobs j ON a.job_id = j.job_id
            WHERE a.student_id = %s
            ORDER BY a.job_id DESC
        """, (session["student_id"],))

        applications = cur.fetchall()

        cur.close()
        conn.close()

        return render_template(
            "my_applications.html",
            applications=applications
        )

    except Exception as e:
        print("Applications Error:", e)
        conn.close()
        return "Unable to load applications!"


# ELIGIBILITY
@app.route("/eligibility")
def eligibility():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    if conn is None:
        return "Database connection failed!"

    try:
        cur = conn.cursor()

        cur.execute("""
            SELECT percentage
            FROM students
            WHERE student_id = %s
        """, (session["student_id"],))

        result = cur.fetchone()
        percentage = result[0] if result and result[0] is not None else 0

        cur.execute("""
            SELECT job_id, job_title, min_percentage,
                   package_lpa, job_location
            FROM jobs
            WHERE min_percentage <= %s
            ORDER BY created_at DESC
        """, (percentage,))

        eligible_jobs = cur.fetchall()

        cur.close()
        conn.close()

        return render_template(
            "eligibility.html",
            eligible_jobs=eligible_jobs,
            percentage=percentage
        )

    except Exception as e:
        print("Eligibility Error:", e)
        conn.close()
        return "Unable to load eligibility!"



# INTERVIEWS
@app.route("/interviews")
def interviews():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    if conn is None:
        return "Database connection failed!"

    try:
        cur = conn.cursor()

        cur.execute("""
            SELECT
                i.interview_id,
                j.job_title,
                i.interview_date,
                i.interview_mode,
                i.interview_link,
                i.interviewer_name,
                i.result,
                i.remarks
            FROM interviews i
            JOIN applications a
                ON i.application_id = a.application_id
            JOIN jobs j
                ON a.job_id = j.job_id
            WHERE a.student_id = %s
            ORDER BY i.interview_date ASC
        """, (session["student_id"],))

        interview_list = cur.fetchall()

        cur.close()
        conn.close()

        return render_template(
            "interviews.html",
            interviews=interview_list
        )

    except Exception as e:
        print("Interview Error:", repr(e))
        conn.close()
        return "Unable to load interviews!"

# MY PROFILE
@app.route("/profile")
def my_profile():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    if conn is None:
        return "Database connection failed!"

    try:
        cur = conn.cursor()

        cur.execute("""
            SELECT full_name, email, phone, course,
                   department, passing_year, percentage, skills,
                   resume_path
            FROM students
            WHERE student_id = %s
        """, (session["student_id"],))

        profile = cur.fetchone()

        cur.close()
        conn.close()

        if not profile:
            return "Student profile not found!"

        return render_template(
            "profile.html",
            profile=profile
        )

    except Exception as e:
        print("Profile Error:", repr(e))
        conn.close()
        return "Unable to load profile!"


# EDIT PROFILE
@app.route("/edit-profile", methods=["GET", "POST"])
def edit_profile():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    if conn is None:
        return "Database connection failed!"

    try:
        cur = conn.cursor()

        if request.method == "POST":

            full_name = request.form.get("full_name", "").strip()
            phone = request.form.get("phone", "").strip()
            course = request.form.get("course", "").strip()
            department = request.form.get("department", "").strip()
            passing_year = request.form.get("passing_year") or None
            percentage = request.form.get("percentage") or None
            skills = request.form.get("skills", "").strip()

            if not full_name:
                raise ValueError("Full name is required!")

            passing_year = int(passing_year) if passing_year else None
            percentage = float(percentage) if percentage else None

            cur.execute("""
                UPDATE students
                SET full_name = %s,
                    phone = %s,
                    course = %s,
                    department = %s,
                    passing_year = %s,
                    percentage = %s,
                    skills = %s
                WHERE student_id = %s
            """, (
                full_name, phone, course, department,
                passing_year, percentage, skills,
                session["student_id"]
            ))

            conn.commit()
            session["student_name"] = full_name

            cur.close()
            conn.close()

            return redirect(url_for("my_profile"))

        cur.execute("""
            SELECT full_name, phone, course, department,
                   passing_year, percentage, skills
            FROM students
            WHERE student_id = %s
        """, (session["student_id"],))

        profile = cur.fetchone()

        cur.close()
        conn.close()

        return render_template(
            "edit_profile.html",
            profile=profile
        )

    except Exception as e:
        print("Edit Profile Error:", repr(e))
        conn.rollback()
        cur.close()
        conn.close()
        return "Unable to update profile!"


# LOGOUT
@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("home"))
# ADMIN LOGIN
@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        email = request.form.get("email")
        password = request.form.get("password")

        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute("""
            SELECT admin_id, admin_name, password, role
            FROM admins
            WHERE email = %s
        """, (email,))

        admin = cur.fetchone()

        cur.close()
        conn.close()

        if admin and check_password_hash(admin[2], password) and admin[3] == "admin":

            session["admin_id"] = admin[0]
            session["admin_name"] = admin[1]

            return redirect(url_for("admin_dashboard"))

        return "Invalid Admin Email or Password!"

    return render_template("admin_login.html")

# ADMIN DASHBOARD
@app.route("/admin-dashboard")
def admin_dashboard():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()
    cur = conn.cursor()

    try:
        # TOTAL STUDENTS
        cur.execute("SELECT COUNT(*) FROM students")
        total_students = cur.fetchone()[0]

        # TOTAL JOBS
        cur.execute("SELECT COUNT(*) FROM jobs")
        total_jobs = cur.fetchone()[0]

        # TOTAL APPLICATIONS
        cur.execute("SELECT COUNT(*) FROM applications")
        total_applications = cur.fetchone()[0]

        # ACCEPTED APPLICATIONS
        cur.execute("""
            SELECT COUNT(*) FROM applications
            WHERE status = 'Accepted'
        """)
        accepted_applications = cur.fetchone()[0]

        # SHORTLISTED APPLICATIONS
        cur.execute("""
            SELECT COUNT(*) FROM applications
            WHERE status = 'Shortlisted'
        """)
        shortlisted_students = cur.fetchone()[0]

        # REJECTED APPLICATIONS
        cur.execute("""
            SELECT COUNT(*) FROM applications
            WHERE status = 'Rejected'
        """)
        rejected_applications = cur.fetchone()[0]

        # PLACED STUDENTS
        cur.execute("""
            SELECT COUNT(DISTINCT student_id)
            FROM applications
            WHERE status = 'Accepted'
        """)
        placed_students = cur.fetchone()[0]

        # PLACEMENT PERCENTAGE
        if total_students > 0:
            placement_percentage = round(
                (placed_students / total_students) * 100, 2
            )
        else:
            placement_percentage = 0

        # RECENT APPLICATIONS
        cur.execute("""
            SELECT
                a.application_id,
                s.full_name,
                j.job_title,
                a.application_date,
                a.status
            FROM applications a
            JOIN students s ON a.student_id = s.student_id
            JOIN jobs j ON a.job_id = j.job_id
            ORDER BY a.application_date DESC
            LIMIT 5
        """)

        recent_applications = cur.fetchall()

        return render_template(
            "admin_dashboard.html",
            admin_name=session["admin_name"],
            total_students=total_students,
            total_jobs=total_jobs,
            total_applications=total_applications,
            accepted_applications=accepted_applications,
            placement_percentage=placement_percentage,
            shortlisted_students=shortlisted_students,
            rejected_applications=rejected_applications,
            recent_applications=recent_applications
        )

    except Exception as e:
        print("Admin Dashboard Error:", repr(e))
        return "Unable to load Admin Dashboard!"

    finally:
        cur.close()
        conn.close()
# ADMIN STUDENTS
@app.route("/admin-students")
def admin_students():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    search = request.args.get("search", "").strip()

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT student_id, full_name, email, phone,
               department, percentage, passing_year
        FROM students
        WHERE full_name ILIKE %s OR email ILIKE %s
        ORDER BY student_id DESC
    """, (f"%{search}%", f"%{search}%"))

    students = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "admin_students.html",
        students=students,
        search=search
    )

    
# ADMIN APPLICATIONS
@app.route("/admin-applications")
def admin_applications():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            applications.application_id,
            students.full_name,
            students.email,
            jobs.job_title,
            applications.application_date,
            applications.status
        FROM applications
        JOIN students
            ON applications.student_id = students.student_id
        JOIN jobs
            ON applications.job_id = jobs.job_id
        ORDER BY applications.application_id DESC
    """)

    applications = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "admin_applications.html",
        applications=applications
    )


# SHORTLISTED STUDENTS
@app.route("/shortlisted-students")
def shortlisted_students():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            applications.application_id,
            students.full_name,
            students.email,
            jobs.job_title,
            applications.application_date,
            applications.status
        FROM applications
        JOIN students
            ON applications.student_id = students.student_id
        JOIN jobs
            ON applications.job_id = jobs.job_id
        WHERE applications.status = 'Shortlisted'
        ORDER BY applications.application_id DESC
    """)

    students_list = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "shortlisted_students.html",
        students=students_list
    )

# UPDATE APPLICATION STATUS
@app.route("/update-application/<int:application_id>", methods=["POST"])
def update_application(application_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    status = request.form.get("status")

    if status not in ["Pending", "Accepted", "Rejected", "Shortlisted"]:
        return "Invalid application status!"

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        UPDATE applications
        SET status = %s
        WHERE application_id = %s
    """, (status, application_id))

    conn.commit()

    cur.close()
    conn.close()

    return redirect(url_for("admin_applications"))

    
# ADMIN INTERVIEWS
@app.route("/admin-interviews")
def admin_interviews():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            interviews.interview_id,
            students.full_name,
            jobs.job_title,
            interviews.interview_date,
            interviews.interview_mode,
            interviews.interviewer_name,
            interviews.result
        FROM interviews
        JOIN applications
            ON interviews.application_id = applications.application_id
        JOIN students
            ON applications.student_id = students.student_id
        JOIN jobs
            ON applications.job_id = jobs.job_id
        ORDER BY interviews.interview_date DESC
    """)

    interviews = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "admin_interviews.html",
        interviews=interviews
    )

    
# ADMIN MANAGE JOBS
@app.route("/admin-jobs")
def admin_jobs():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            jobs.job_id,
            companies.company_name,
            jobs.job_title,
            jobs.min_percentage,
            jobs.package_lpa,
            jobs.job_location,
            jobs.last_date
        FROM jobs
        JOIN companies
            ON jobs.company_id = companies.company_id
        ORDER BY jobs.job_id DESC
    """)

    jobs = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "admin_jobs.html",
        jobs=jobs
    )
    
# SCHEDULE INTERVIEW
@app.route("/schedule-interview", methods=["GET", "POST"])
def schedule_interview():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()
    cur = conn.cursor()

    if request.method == "POST":

        application_id = request.form.get("application_id")
        interview_date = request.form.get("interview_date")
        interview_mode = request.form.get("interview_mode")
        interviewer_name = request.form.get("interviewer_name")

        cur.execute("""
            INSERT INTO interviews
            (application_id, interview_date, interview_mode,
             interviewer_name, result)
            SELECT application_id, %s, %s, %s, 'Pending'
            FROM applications
            WHERE application_id = %s
            AND status = 'Accepted'
        """, (
            interview_date,
            interview_mode,
            interviewer_name,
            application_id
        ))

        conn.commit()
        cur.close()
        conn.close()

        return redirect(url_for("admin_interviews"))

    cur.execute("""
        SELECT a.application_id, s.full_name, j.job_title
        FROM applications a
        JOIN students s ON a.student_id = s.student_id
        JOIN jobs j ON a.job_id = j.job_id
        WHERE a.status = 'Accepted'
        ORDER BY a.application_id DESC
    """)

    accepted_applications = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "schedule_interview.html",
        accepted_applications=accepted_applications
    )

# UPLOAD RESUME
@app.route("/upload-resume", methods=["GET", "POST"])
def upload_resume():

    if "student_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":

        file = request.files.get("resume")

        if not file or file.filename == "":
            return "Please select a file!"

        if not allowed_file(file.filename):
            return "Only PDF files are allowed!"

        filename = secure_filename(file.filename)
        filename = f"{session['student_id']}_{filename}"

        os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

        file_path = os.path.join(
            app.config["UPLOAD_FOLDER"], filename
        )

        file.save(file_path)

        conn = get_db_connection()

        if conn is None:
            return "Database connection failed!"

        try:
            cur = conn.cursor()

            cur.execute("""
                UPDATE students
                SET resume_path = %s
                WHERE student_id = %s
            """, (file_path, session["student_id"]))

            conn.commit()

            cur.close()
            conn.close()

            return redirect(url_for("my_profile"))

        except Exception as e:
            print("Resume Upload Error:", repr(e))

            conn.rollback()
            conn.close()

            return "Unable to save resume!"

    return render_template("upload_resume.html")


# DOWNLOAD RESUME
@app.route("/download-resume")
def download_resume():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT resume_path
        FROM students
        WHERE student_id = %s
    """, (session["student_id"],))

    result = cur.fetchone()

    cur.close()
    conn.close()

    if not result or not result[0]:
        return "Resume not found!"

    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        os.path.basename(result[0]),
        as_attachment=True
    )


if __name__ == "__main__":
    app.run(debug=True)
