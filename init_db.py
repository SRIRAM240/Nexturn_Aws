import os
import mysql.connector
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

# Load environment variables
load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "student_registration")

def run_sql_file(cursor, filename):
    with open(filename, 'r') as f:
        sql_content = f.read()
    
    # Use multi=True to execute multiple statements in one call
    results = cursor.execute(sql_content, multi=True)
    # We must iterate through the generator to execute all queries
    for result in results:
        # If there are rows to fetch (like SELECT), consume them
        if result.with_rows:
            result.fetchall()


def main():
    try:
        # Connect to the MySQL server first
        conn = mysql.connector.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD
        )
        cursor = conn.cursor()
        
        # Create database if not exists and switch to it
        print(f"Ensuring database '{DB_NAME}' exists...")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
        cursor.execute(f"USE {DB_NAME}")
    except mysql.connector.Error as err:
        print("\n[ERROR] Failed to connect to MySQL server.")
        print("Details:", err)
        print("\nPlease check your .env file and make sure your server is reachable.")
        return

    try:
        print(f"Database '{DB_NAME}' connected successfully.")

        # Run schema SQL
        print("Creating tables from schema.sql...")
        run_sql_file(cursor, "schema.sql")
        conn.commit()
        print("Tables created successfully.")

        # Seed Admin User
        cursor.execute("SELECT COUNT(*) FROM admins WHERE username = 'admin'")
        if cursor.fetchone()[0] == 0:
            print("Seeding default admin user...")
            # We seed admin with username 'admin', email 'admin@btech.edu', and password 'adminpassword'
            admin_pwd_hash = generate_password_hash("adminpassword")
            cursor.execute(
                "INSERT INTO admins (username, email, password_hash) VALUES (%s, %s, %s)",
                ("admin", "admin@btech.edu", admin_pwd_hash)
            )
            conn.commit()
            print("Default admin user created: admin / adminpassword")
        else:
            print("Admin user already exists.")

        # Seed B.Tech Courses
        cursor.execute("SELECT COUNT(*) FROM courses")
        if cursor.fetchone()[0] == 0:
            print("Seeding default B.Tech courses...")
            btech_courses = [
                ("CSE-101", "Introduction to Programming", "Fundamentals of programming using Python and C.", 3),
                ("CSE-201", "Data Structures & Algorithms", "Advanced lists, stacks, queues, trees, search & sort algorithms, complexity analysis.", 4),
                ("CSE-302", "Database Management Systems", "Relational databases, SQL queries, ER diagrams, normalization, and indexing.", 4),
                ("ECE-101", "Digital Logic Design", "Logic gates, Boolean algebra, combinational and sequential circuit design.", 3),
                ("ECE-202", "Signals & Systems", "Continuous and discrete-time signals, Fourier, Laplace, and Z-transforms.", 4),
                ("MAT-101", "Engineering Mathematics I", "Calculus, linear algebra, vector calculus, and differential equations.", 4),
                ("PHY-101", "Engineering Physics", "Electromagnetism, quantum mechanics principles, optics, and semiconductor physics.", 3),
                ("ME-102", "Engineering Graphics & Design", "Principles of engineering drawing, CAD modeling, and projections.", 3)
            ]
            
            cursor.executemany(
                "INSERT INTO courses (course_code, course_name, description, credits) VALUES (%s, %s, %s, %s)",
                btech_courses
            )
            conn.commit()
            print(f"Seeded {len(btech_courses)} B.Tech courses successfully.")
        else:
            print("Courses table already populated.")

        print("\nDatabase initialization complete! You are ready to start the server.")

    except mysql.connector.Error as err:
        print("\n[ERROR] An error occurred during database setup:")
        print(err)
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    main()
