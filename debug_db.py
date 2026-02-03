import mysql.connector
import sys

def check_data():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="naraayana",
        database="ml_db_collection"
    )
    cursor = conn.cursor(dictionary=True)
    
    with open("debug_output.txt", "w") as f:
        f.write("--- EXAMS ---\n")
        cursor.execute("SELECT exam_id, exam_name, exam_date, slot FROM exam")
        exams = cursor.fetchall()
        for e in exams:
            f.write(f"ID: {e['exam_id']}, Name: {e['exam_name']}, Date: '{e['exam_date']}' (Type: {type(e['exam_date'])}), Slot: '{e['slot']}'\n")

        f.write("\n--- ALLOCATIONS ---\n")
        cursor.execute("""
            SELECT COUNT(*) as count 
            FROM student_allocation sa
            JOIN exam e ON sa.exam_id = e.exam_id
        """)
        res = cursor.fetchone()
        f.write(f"Total entries in allocation attached to exams: {res['count']}\n")

        f.write("\n--- TEST QUERY FOR 2025-10-25 ---\n")
        qry = """
            SELECT COUNT(DISTINCT usn) as count 
            FROM student_allocation sa 
            JOIN exam e ON sa.exam_id = e.exam_id 
            WHERE e.exam_date = '2025-10-25'
        """
        cursor.execute(qry)
        res2 = cursor.fetchone()
        f.write(f"Stats count for '2025-10-25': {res2}\n")
    
    cursor.close()
    conn.close()

if __name__ == "__main__":
    check_data()
