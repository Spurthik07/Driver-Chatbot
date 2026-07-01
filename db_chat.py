import mysql.connector
import os
import logging
from dotenv import load_dotenv
import os

load_dotenv()

print(" DEBUG ENV CHECK")
print("MYSQL_USER:", os.getenv("MYSQL_USER"))
print("MYSQL_PASSWORD:", os.getenv("MYSQL_PASSWORD"))
print("MYSQL_DATABASE:", os.getenv("MYSQL_DATABASE"))

def get_db_connection():
    try:
        return mysql.connector.connect(
            host=os.getenv("MYSQL_HOST", "localhost"),
            user=os.getenv("MYSQL_USER", "root"),
            password=os.getenv("MYSQL_PASSWORD", " "),
            database=os.getenv("MYSQL_DATABASE", "test-db"),
            port=int(os.getenv("MYSQL_PORT", 3306))
        )
    except Exception as e:
        logging.error(f"Database connection error: {e}")
        raise

def insert_chat(user, bot):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO chat_history (user_message, bot_reply) 
        VALUES (%s, %s)
    """, (user, bot))
    conn.commit()
    cursor.close()
    conn.close()

def get_all_chats():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM chat_history ORDER BY id DESC")
    chats = cursor.fetchall()
    cursor.close()
    conn.close()
    return chats

def test_db_connection():
    try:
        conn = get_db_connection()
        print("Database connection successful!")
        conn.close()
    except Exception as e:
        print(f"Database connection failed: {e}")

# Uncomment below to test directly
test_db_connection()



