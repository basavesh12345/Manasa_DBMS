# allocation.py

import mysql.connector
import random
import json

# -------------------------------
# MySQL Config
# -------------------------------
MYSQL_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "root123",
    "database": "ml_db_collection"
}

# -------------------------------
# Helper: DB Connect
# -------------------------------
def db_connect():
    return mysql.connector.connect(**MYSQL_CONFIG)


# ----------------------------------------------------
# CLEAR OLD ALLOCATIONS FOR NEW INTERNALS
# ----------------------------------------------------
def clear_previous_allocation():
    conn = db_connect()
    cur = conn.cursor()

    print("Clearing old allocations...")

    cur.execute("DELETE FROM student_allocation;")
    cur.execute("DELETE FROM room_allocation;")

    conn.commit()
    cur.close()
    conn.close()

    print("Old allocations cleared.\n")


# ----------------------------------------------------
# Build Exam Schedule (Exam-1, Exam-2, ...)
# ----------------------------------------------------
def build_exam_schedule(admin_input):
    exams = admin_input["exams"]
    dates = admin_input["dates"]
    slots = admin_input["slots"]

    schedule = []
    idx = 0

    for d in dates:
        for s in slots:
            if idx >= len(exams):
                break
            schedule.append({
                "exam_name": exams[idx],
                "exam_date": d,
                "slot": s
            })
            idx += 1

    return schedule


# ----------------------------------------------------
# Main Allocation Engine (with FACULTY)
# ----------------------------------------------------
def run_allocation(admin_input):

    conn = db_connect()
    cur = conn.cursor(dictionary=True)

    # Load rooms
    cur.execute("SELECT * FROM room_details ORDER BY capacity DESC;")
    rooms = cur.fetchall()

    # Load students
    cur.execute("SELECT * FROM student;")
    all_students = cur.fetchall()

    # Split year
    students_2nd = [s for s in all_students if s["year"] == "2nd"]
    students_3rd = [s for s in all_students if s["year"] == "3rd"]

    # Load faculty list
    cur.execute("SELECT fac_id FROM faculty ORDER BY fac_id;")
    faculty_ids = [f["fac_id"] for f in cur.fetchall()]

    if not faculty_ids:
        raise ValueError("No faculty found. Cannot allocate.")

    # Build schedule
    schedule = build_exam_schedule(admin_input)

    # Insert exam rows
    exam_ids = {}
    for e in schedule:
        cur.execute("""
            INSERT INTO exam (exam_name, exam_date, slot)
            VALUES (%s, %s, %s)
        """, (e["exam_name"], e["exam_date"], e["slot"]))
        conn.commit()
        exam_ids[e["exam_name"]] = cur.lastrowid

    room_output = []
    student_output = []

    # ----------------------------------------------------
    # ALLOCATE FOR EACH EXAM
    # ----------------------------------------------------
    for e in schedule:

        exam_id = exam_ids[e["exam_name"]]
        slot = e["slot"]

        # Fresh shuffle
        pool_2nd = students_2nd[:]
        pool_3rd = students_3rd[:]
        random.shuffle(pool_2nd)
        random.shuffle(pool_3rd)

        fac_index = 0

        print(f"Allocating exam: {e['exam_name']} ({exam_id})")

        for room in rooms:

            benches = room["benches"]
            capacity = room["capacity"]
            room_id = room["room_id"]

            assigned = []

            # BIG ROOM: 3rd | 2nd | 3rd
            if capacity > 40:
                for b in range(1, benches + 1):
                    if pool_3rd: assigned.append((pool_3rd.pop(), b, "left"))
                    if pool_2nd: assigned.append((pool_2nd.pop(), b, "middle"))
                    if pool_3rd: assigned.append((pool_3rd.pop(), b, "right"))

            # SMALL ROOM: 2nd | 3rd
            else:
                for b in range(1, benches + 1):
                    if pool_2nd: assigned.append((pool_2nd.pop(), b, "left"))
                    if pool_3rd: assigned.append((pool_3rd.pop(), b, "right"))

            if not assigned:
                continue

            # Faculty assigned (round-robin)
            fac_id = faculty_ids[fac_index % len(faculty_ids)]
            fac_index += 1

            # Insert room allocation
            cur.execute("""
                INSERT INTO room_allocation (room_id, exam_id, no_students, year)
                VALUES (%s, %s, %s, %s)
            """, (room_id, exam_id, len(assigned), "mixed"))
            conn.commit()
            alloc_id = cur.lastrowid

            # Insert student allocations
            for stu, bench_no, place in assigned:
                cur.execute("""
                    INSERT INTO student_allocation
                    (alloc_id, usn, room_id, exam_id, time_slot, bench_number, bench_place)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (alloc_id, stu["usn"], room_id, exam_id, slot, bench_no, place))

            conn.commit()

            room_output.append({
                "alloc_id": alloc_id,
                "room_id": room_id,
                "exam_id": exam_id,
                "no_students": len(assigned),
                "exam_name": e["exam_name"]
            })

            for stu, bench_no, place in assigned:
                student_output.append({
                    "alloc_id": alloc_id,
                    "usn": stu["usn"],
                    "room_id": room_id,
                    "exam_id": exam_id,
                    "bench_number": bench_no,
                    "bench_place": place,
                    "time_slot": slot
                })

        print(f"Completed exam: {e['exam_name']}\n")

    cur.close()
    conn.close()

    return room_output, student_output


# ----------------------------------------------------
# NEW INTERNAL RUNNER
# ----------------------------------------------------
def run_new_internal(admin_input):

    print("\n==== START NEW INTERNAL ====\n")

    # 1. Clear old allocations
    clear_previous_allocation()

    # 2. Create new allocations
    room_alloc, student_alloc = run_allocation(admin_input)

    print("\n==== INTERNAL ALLOCATION COMPLETE ====\n")

    return room_alloc, student_alloc


# ----------------------------------------------------
# Example usage (UNCOMMENT when running)
# ----------------------------------------------------

admin_input = {
    "exams": ["DBMS", "TOC", "AIML", "CLOUD", "POME"],
    "dates": ["2025-10-25", "2025-10-26", "2025-10-27"],
    "slots": ["09:30-11:30", "14:30-16:30"]
}

room_alloc, student_alloc = run_new_internal(admin_input)
print(room_alloc[:3])
print(student_alloc[:5])

