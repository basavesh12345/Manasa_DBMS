from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.auth import student_login
from app.nl2sql_engine import run_query
from app.security import create_access_token
from app.dependencies import get_current_user

router = APIRouter(prefix="/student", tags=["Student"])

class StudentLogin(BaseModel):
    name: str
    usn: str

class StudentQuery(BaseModel):
    query: str

@router.post("/login")
def login(data: StudentLogin):
    student = student_login(data.name, data.usn)
    if not student:
        return {"error": "Invalid credentials"}

    token = create_access_token({
        "role": "student",
        "usn": student["usn"]
    })

    return {"access_token": token, "token_type": "bearer"}

@router.post("/query")
def query(
    data: StudentQuery,
    user=Depends(get_current_user)
):
    if user["role"] != "student":
        return {"error": "Unauthorized"}

    # enforced_query = f"{data.query} USN {user['usn']}" 
    # Better: pass context
    return run_query(data.query, context={"usn": user['usn']})
