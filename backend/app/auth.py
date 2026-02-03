from app.db import get_db

def student_login(name: str, usn: str):
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute(
        "SELECT * FROM student WHERE usn=%s AND s_name=%s",
        (usn, name)
    )
    data = cur.fetchone()
    cur.close()
    db.close()
    return data


def faculty_login(name: str, fac_id: str):
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute(
        "SELECT * FROM faculty WHERE fac_id=%s AND name=%s",
        (fac_id, name)
    )
    data = cur.fetchone()
    cur.close()
    db.close()
    return data
