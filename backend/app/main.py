from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import student, faculty, guest, admin

app = FastAPI(
    title="Exam Seating & NL2SQL Backend",
    version="1.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(student.router)
app.include_router(faculty.router)
app.include_router(guest.router)
app.include_router(admin.router)
