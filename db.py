import os
import mysql.connector
from contextlib import contextmanager
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "student_registration")

@contextmanager
def get_db_cursor(commit=False):
    """
    Context manager that yields a dictionary-based MySQL cursor.
    Auto-commits if commit=True is passed and no exceptions occur.
    Ensures both cursor and connection are closed properly.
    """
    conn = mysql.connector.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME
    )
    # dictionary=True returns rows as dicts (e.g., row['email'] instead of row[2])
    cursor = conn.cursor(dictionary=True)
    try:
        yield cursor
        if commit:
            conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cursor.close()
        conn.close()
