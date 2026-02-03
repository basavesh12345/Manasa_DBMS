from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Optional
from app.db import get_db
from app.email_utils import send_email_notification

router = APIRouter(prefix="/admin", tags=["Admin"])

class RoomChangeRequest(BaseModel):
    exam_date: str
    exam_slot: str
    prev_room_number: str
    new_room_number: str

class TimetableUpdateRequest(BaseModel):
    exam_name: str
    new_date: str
    new_slot: str
    # Optional: verify against old date/slot to ensure safety
    old_date: Optional[str] = None
    old_slot: Optional[str] = None

class FacultyChangeRequest(BaseModel):
    room_id: str
    exam_date: str
    exam_slot: str
    new_fac_id: str

class AdminLogin(BaseModel):
    name: str
    admin_key: str

@router.post("/login")
def login(data: AdminLogin):
    from app.security import create_access_token
    # Simple hardcoded check
    if data.admin_key != "admin123": 
        return {"error": "Invalid admin key"}
        
    token = create_access_token({
        "role": "admin",
        "name": data.name
    })
    
    return {"access_token": token, "token_type": "bearer"}

@router.post("/room-seating-change")
def change_room_seating(data: RoomChangeRequest):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # 1. Find affected exams
        query_exams = """
            SELECT exam_id, exam_name 
            FROM exam 
            WHERE exam_date = %s AND slot = %s
        """
        cursor.execute(query_exams, (data.exam_date, data.exam_slot))
        exams = cursor.fetchall()
        
        if not exams:
            return {
                "message": "No exams found for this date and slot.",
                "affected_students": 0,
                "prev_room": data.prev_room_number,
                "new_room": data.new_room_number
            }
            
        exam_ids = [e['exam_id'] for e in exams]
        exam_names = [e['exam_name'] for e in exams]
        
        # 2. Find affected students and USN range
        placeholders = ', '.join(['%s'] * len(exam_ids))
        query_students = f"""
            SELECT usn 
            FROM student_allocation 
            WHERE room_id = %s AND exam_id IN ({placeholders})
            ORDER BY usn
        """
        cursor.execute(query_students, [data.prev_room_number] + exam_ids)
        rows = cursor.fetchall()
        
        count = len(rows)
        
        if count == 0:
             return {
                "message": "No students found in the previous room for these exams.",
                "affected_students": 0,
                "usn_range": "N/A",
                "prev_room": data.prev_room_number,
                "new_room": data.new_room_number,
                "exam_slot": data.exam_slot,
                "exam_name": exam_names
            }

        # Calculate USN range
        usns = [r['usn'] for r in rows]
        min_usn = usns[0]
        max_usn = usns[-1]
        
        if count == 1:
            usn_range = min_usn
        else:
            usn_range = f"{min_usn} - {max_usn}"
            
        # 3. Update room (student_allocation)
        query_update = f"""
            UPDATE student_allocation 
            SET room_id = %s 
            WHERE room_id = %s AND exam_id IN ({placeholders})
        """
        cursor.execute(query_update, [data.new_room_number, data.prev_room_number] + exam_ids)
        
        # 4. Update room_allocation
        query_update_ra = f"""
            UPDATE room_allocation
            SET room_id = %s
            WHERE room_id = %s AND exam_id IN ({placeholders})
        """
        cursor.execute(query_update_ra, [data.new_room_number, data.prev_room_number] + exam_ids)
        
        conn.commit()
        
        # Prepare Response
        response_data = {
            "prev_room": data.prev_room_number,
            "new_room": data.new_room_number,
            "affected_students": count,
            "usn_range": usn_range,
            "exam_slot": data.exam_slot,
            "exam_name": exam_names
        }
        
        # Send Email
        try:
            send_email_notification(
                to_email="sushmaaditya717@gmail.com", 
                subject="Exam Room Change Alert", 
                data=response_data
            )
        except Exception as e:
            print(f"Email failed: {e}")

        return response_data
        
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@router.post("/update-timetable")
def update_timetable(data: TimetableUpdateRequest):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        # Find exam
        query = "SELECT exam_id FROM exam WHERE exam_name = %s"
        params = [data.exam_name]
        
        if data.old_date and data.old_slot:
            query += " AND exam_date = %s AND slot = %s"
            params.extend([data.old_date, data.old_slot])
            
        cursor.execute(query, params)
        exam = cursor.fetchone()
        
        if not exam:
            raise HTTPException(status_code=404, detail="Exam not found")
            
        exam_id = exam['exam_id']
        
        # Update exam
        cursor.execute("UPDATE exam SET exam_date = %s, slot = %s WHERE exam_id = %s", 
                       (data.new_date, data.new_slot, exam_id))
                       
        # Update student_allocation time_slot
        cursor.execute("UPDATE student_allocation SET time_slot = %s WHERE exam_id = %s",
                       (data.new_slot, exam_id))
                       
        conn.commit()
        return {"message": f"Timetable updated for {data.exam_name}"}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@router.post("/change-faculty")
def change_faculty(data: FacultyChangeRequest):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        # Get exam IDs for this slot
        cursor.execute("SELECT exam_id FROM exam WHERE exam_date = %s AND slot = %s", 
                       (data.exam_date, data.exam_slot))
        exams = cursor.fetchall()
        if not exams:
             raise HTTPException(status_code=404, detail="No exams found for this date/slot")
             
        exam_ids = [e['exam_id'] for e in exams]
        placeholders = ', '.join(['%s'] * len(exam_ids))
        
        # Update room_allocation
        query = f"""
            UPDATE room_allocation 
            SET fac_id = %s 
            WHERE room_id = %s AND exam_id IN ({placeholders})
        """
        cursor.execute(query, [data.new_fac_id, data.room_id] + exam_ids)
        conn.commit()
        
        if cursor.rowcount == 0:
            return {"message": "No active allocation found for this room/slot to update. Make sure an exam is allocated there."}
            
        return {"message": f"Faculty changed to {data.new_fac_id} for room {data.room_id}"}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@router.get("/stats")
def get_dashboard_stats(date: Optional[str] = None, slot: Optional[str] = None):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        stats = {}
        
        # 1. Total Students Writing
        join_exam = " JOIN exam e ON sa.exam_id = e.exam_id "
        where_clauses = ["1=1"] 
        params = []
        
        if date and date.strip():
            where_clauses.append("e.exam_date = %s")
            params.append(date)
        if slot and slot.strip():
            where_clauses.append("e.slot = %s")
            params.append(slot)
            
        where_sql = " WHERE " + " AND ".join(where_clauses)
        
        q1 = f"SELECT COUNT(DISTINCT usn) as count FROM student_allocation sa {join_exam} {where_sql}"
        cursor.execute(q1, params)
        res = cursor.fetchone()
        stats['total_students_writing'] = res['count'] if res else 0
        
        # 2. Students per room
        q2 = f"""
            SELECT sa.room_id, COUNT(DISTINCT sa.usn) as count 
            FROM student_allocation sa 
            {join_exam} 
            {where_sql}
            GROUP BY sa.room_id
            ORDER BY count DESC
        """
        cursor.execute(q2, params)
        stats['students_per_room'] = cursor.fetchall()
        
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()
