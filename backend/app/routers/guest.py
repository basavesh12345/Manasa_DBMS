from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.security import create_access_token
from app.nl2sql_engine import run_query
from app.dependencies import get_current_user

router = APIRouter(prefix="/guest", tags=["Guest"])

class GuestQuery(BaseModel):
    query: str

@router.post("/login")
def guest_login():
    token = create_access_token({"role": "guest"}, expires_delta=15)
    return {"access_token": token, "token_type": "bearer"}

@router.post("/query")
def query(
    data: GuestQuery,
    user=Depends(get_current_user)
):
    return run_query(data.query)
