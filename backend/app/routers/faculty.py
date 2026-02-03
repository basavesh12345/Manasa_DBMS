from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.auth import faculty_login
from app.nl2sql_engine import run_query
from app.security import create_access_token
from app.dependencies import get_current_user

router = APIRouter(prefix="/faculty", tags=["Faculty"])

class FacultyLogin(BaseModel):
    name: str
    fac_id: str

class FacultyQuery(BaseModel):
    query: str

@router.post("/login")
def login(data: FacultyLogin):
    faculty = faculty_login(data.name, data.fac_id)
    if not faculty:
        return {"error": "Invalid credentials"}

    token = create_access_token({
        "role": "faculty",
        "fac_id": faculty["fac_id"]
    })

    return {"access_token": token, "token_type": "bearer"}

@router.post("/query")
def query(
    data: FacultyQuery,
    user=Depends(get_current_user)
):
    if user["role"] != "faculty":
        return {"error": "Unauthorized"}

    # enforced_query = f"{data.query} FAC {user['fac_id']}"
    # Better: pass context
    return run_query(data.query, context={"fac_id": user['fac_id']})
