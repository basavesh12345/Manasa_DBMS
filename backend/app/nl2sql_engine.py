# NL2SQL pipeline - Full corrected notebook (OVERWRITE v2)
# Uses local Ollama (OpenAI-compatible) llama3.2 for intent+entity fallback
# Enforces strict JSON output from LLM and robust sanitization. Safe SQL templates.

import os
import re
import json
import mysql.connector
from datetime import datetime, timedelta
from typing import Dict, Any, Tuple, Optional
from openai import OpenAI

# -------------------------
# Config - update as needed (env vars used if present)
# -------------------------
MYSQL_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "naraayana",   
    "database": "ml_db_collection"
}

# Path to uploaded PDF (sample)
UPLOADED_PDF_PATH = "/mnt/data/3rd sem Lab Batch List.pdf"

import requests


# OpenAI-compatible local Ollama settings via env
OPENAI_API_KEY = "ollama"  # should be 'ollama'
OPENAI_BASE_URL = "http://localhost:11434/v1"  # e.g. http://localhost:11434/v1

client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)



# -------------------------
# SQL templates (whitelisted)
# -------------------------
SQL_TEMPLATES = {
        "student_exam_room": (
        "SELECT sa.room_id, sa.bench_number, sa.bench_place, sa.time_slot, "
        "e.exam_date, e.exam_name\n"
        "FROM student_allocation sa\n"
        "JOIN exam e ON sa.exam_id = e.exam_id\n"
        "WHERE sa.usn = %(usn)s "
        "{exam_name_filter} "
        "{date_slot_filter}"
    ),
    "student_exam_bench": (
        "SELECT sa.room_id, sa.bench_number, sa.bench_place, sa.time_slot, "
        "e.exam_date, e.exam_name\n"
        "FROM student_allocation sa\n"
        "JOIN exam e ON sa.exam_id = e.exam_id\n"
        "WHERE sa.usn = %(usn)s "
        "{exam_name_filter} "
        "{date_slot_filter}"
    ),
    "student_full_schedule": (
        "SELECT e.exam_name, e.exam_date, e.slot, sa.room_id, sa.bench_number, sa.bench_place\n"
        "FROM student_allocation sa\n"
        "JOIN exam e ON sa.exam_id = e.exam_id\n"
        "WHERE sa.usn = %(usn)s\nORDER BY e.exam_date, e.slot"
    ),
    "faculty_invigilation": (
        "SELECT ra.room_id, rd.capacity, e.exam_name, e.exam_date, e.slot, ra.no_students\n"
        "FROM room_allocation ra\n"
        "JOIN exam e ON ra.exam_id = e.exam_id\n"
        "JOIN room_details rd ON rd.room_id = ra.room_id\n"
        "WHERE ra.fac_id = %(fac_id)s {date_slot_filter}"
    ),
    "faculty_student_list": (
        "SELECT sa.usn, s.s_name, sa.bench_number, sa.bench_place\n"
        "FROM student_allocation sa\n"
        "JOIN student s ON sa.usn = s.usn\n"
        "WHERE sa.fac_id = %(fac_id)s AND sa.exam_id = %(exam_id)s\n"
        "ORDER BY sa.bench_number, sa.bench_place"
    ),
   
    "unallocated_students": (
        "SELECT (SELECT COUNT(*) FROM student) - (SELECT COUNT(*) FROM student_allocation WHERE exam_id = %(exam_id)s) AS not_allocated_students"
    ),
    "room_remaining_capacity": (
        "SELECT rd.room_id, rd.capacity, ra.no_students, (rd.capacity - ra.no_students) AS remaining_capacity\n"
        "FROM room_details rd\n"
        "JOIN room_allocation ra ON rd.room_id = ra.room_id\n"
        "WHERE ra.exam_id = %(exam_id)s AND rd.room_id = %(room_id)s"
    ),
    "who_is_in_room": (
        "SELECT s.usn, s.s_name, sa.bench_number, sa.bench_place\n"
        "FROM student_allocation sa\n"
        "JOIN student s ON sa.usn = s.usn\n"
        "WHERE sa.room_id = %(room_id)s AND sa.exam_id = %(exam_id)s\nORDER BY sa.bench_number"
    ),
    "find_exam_in_room": (
        "SELECT e.exam_name, e.exam_date, e.slot\n"
        "FROM room_allocation ra\n"
        "JOIN exam e ON ra.exam_id = e.exam_id\n"
        "WHERE ra.room_id = %(room_id)s"
    ),
    "list_exams_by_date": (
        "SELECT exam_name, exam_date, slot FROM exam WHERE exam_date = %(exam_date)s"
    ),
    "list_all_exams": (
        "SELECT exam_name, exam_date, slot FROM exam ORDER BY exam_date, slot"
    )
}

INTENT_LABELS = list(SQL_TEMPLATES.keys())

# -------------------------
# Strict Llama system prompt (forces JSON-only)
# -------------------------
LLAMA_SYSTEM_PROMPT = r'''
You are a strict intent+entity extractor for an exam-room system.
Return ONLY valid JSON with this structure exactly:
{
  "intent": "one_of_allowed_labels",
  "entities": { ... }
}
Allowed intents: %s
Allowed entity keys: usn, fac_id, room_id, exam_name, exam_id, exam_date (YYYY-MM-DD), slot, slot_simple
RULES:
- Do NOT invent values. Only include keys explicitly present in the user message.
- If a value is not present, omit the key.
- Return JSON ONLY, no explanation.
''' % (", ".join(INTENT_LABELS))

# -------------------------
# DB helpers
# -------------------------

def db_connect():
    return mysql.connector.connect(**MYSQL_CONFIG)

def run_sql_fetchall(query: str, params: dict = None):
    conn = db_connect()
    cur = conn.cursor(dictionary=True)
    cur.execute(query, params or {})
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows

def run_sql_execute(query: str, params: dict = None):
    conn = db_connect()
    cur = conn.cursor()
    cur.execute(query, params or {})
    conn.commit()
    cur.close()
    conn.close()

# -------------------------
# OpenAI-compatible Ollama call (uses openai.OpenAI client)
# Returns parsed JSON or None
# -------------------------

def call_local_llama(prompt: str) -> Optional[Dict[str, Any]]:
    try:
        resp = client.chat.completions.create(
            model="llama3.2",
            messages=[
                {"role": "system", "content": LLAMA_SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            temperature=0
        )
        txt = resp.choices[0].message.content.strip()
        try:
            data = json.loads(txt)
            # basic validation: must have intent and entities
            if not isinstance(data, dict) or "intent" not in data or "entities" not in data:
                print("Llama returned JSON but missing keys:\n", txt)
                return None
            return data
        except Exception:
            print("Llama returned non-JSON:\n", txt)
            return None
    except Exception as e:
        print("Local Llama call failed:", e)
        return None

# -------------------------
# Utilities & patterns
# -------------------------
FACULTY_PATTERN = re.compile(r"\bFAC\d{3}\b", re.IGNORECASE)
USN_PATTERN = re.compile(r"\b1RV[0-9A-Za-z]{3,}\b", re.IGNORECASE)
ROOM_PATTERN = re.compile(r"\b(?:IS|AS)\s?-?\d{2,3}[A-Z]?\b|\bIS\s?LAB-?\d{1,2}\b", re.IGNORECASE)
EXAM_KEYWORDS = ["DBMS","TOC","AIML","CLOUD","POME","OS","CN","SE"]

INVALID_ENTITY_VALUES = {"", " ", "none", "null", "[empty]", "n/a", "na"}

def messages_to_prompt(messages: list) -> str:
    out = []
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        out.append(f"{role.upper()}: {content}")
    return "\n".join(out)

# -------------------------
# Intent classifier (regex-first) with faculty priority
# -------------------------

def llm_classify_intent_local(text: str) -> Optional[str]:
    sys = (
        "You are an intent classifier for an exam-room allocation system.\n"
        "Return EXACTLY one label from this list (no explanation):\n" + ", ".join(INTENT_LABELS)
    )
    
    try:
        resp = client.chat.completions.create(
            model="llama3.2",
            messages=[
                {"role": "system", "content": sys},
                {"role": "user", "content": text}
            ],
            temperature=0
        )
        out = resp.choices[0].message.content.strip()
    except Exception as e:
        print("Local Llama intent classification failed:", e)
        return None

    if not out:
        return None
    label = out.strip().splitlines()[0].strip()
    # cleanup common noise
    label = re.sub(r"[^a-zA-Z0-9_\-]", "", label)
    return label if label in INTENT_LABELS else None

def classify_intent(nl: str) -> str:
    t = nl.lower()

    # faculty always highest priority
    if FACULTY_PATTERN.search(nl):
        return "faculty_invigilation"

    # free / empty rooms
    if re.search(r"\b(empty|free|unused)\b", t) and "room" in t:
        return "unused_rooms"
    if re.search(r"which rooms are (free|empty|available)", t):
        return "unused_rooms"

    # student asking where *their* exam is
    if re.search(r"\bwhere\b.*\b(my|i)\b.*\bexam\b", t):
        return "student_exam_room"

    # avoid triggering on 'which rooms'
    if re.search(r"\bwhich room\b(?!s)", t) and re.search(r"\b(me|i)\b", t):
        return "student_exam_room"

    # student bench query
    if re.search(r"\b(which|what).*(bench|seat|seat number)\b", t):
        return "student_exam_bench"

    # full schedule
    if re.search(r"\b(full schedule|timetable|my schedule)\b", t):
        if re.search(r"\b(my|me|i)\b", t):
             return "student_full_schedule"
        return "list_all_exams"

    # unallocated students
    if re.search(r"\bnot allocated|unallocated students|students not allocated\b", t):
        return "unallocated_students"

    # room capacity left
    if re.search(r"\bremaining capacity|capacity left|how many seats left\b", t):
        return "room_remaining_capacity"

    # who is in room
    if re.search(r"\bwho is in room|which students are in room\b", t):
        return "who_is_in_room"

    # is room occupied -> find exams in room
    if re.search(r"\b(is|are).*(room|lab|class).*(occupied|used|busy|free)\b", t) or re.search(r"\bwhat.*in.*(room|lab|class)\b", t):
        if "free" in t:
             return "unused_rooms"
        return "find_exam_in_room"

    # exams on date (generic)
    if re.search(r"\bexams?\s+on\b", t) or re.search(r"\blist\s+exams?\b", t):
        return "list_exams_by_date"

    # fallback -> local Llama
    ok_label = llm_classify_intent_local(nl)
    if ok_label:
        return ok_label

    # default fallback
    return "student_exam_room"

# -------------------------
# Entity extraction (regex-first)
# -------------------------

def extract_entities(nl: str) -> Dict[str, Any]:
    ent: Dict[str, Any] = {}
    nl_lower = nl.lower()
    m = USN_PATTERN.search(nl)
    if m:
        ent["usn"] = m.group(0).upper()
    m = FACULTY_PATTERN.search(nl)
    if m:
        ent["fac_id"] = m.group(0).upper()
    m = ROOM_PATTERN.search(nl)
    if m:
        ent["room_id"] = m.group(0).upper().replace(" ", "").replace("-", "")
    for ex in EXAM_KEYWORDS:
        if re.search(r"\b" + re.escape(ex.lower()) + r"\b", nl_lower):
            ent["exam_name"] = ex
            break
    m = re.search(r"exam[_\s]?id\s*[:\-]?\s*(\d+)", nl_lower)
    if m:
        ent["exam_id"] = int(m.group(1))
    m = re.search(r"(\d{4}-\d{2}-\d{2})", nl)
    if m:
        ent["exam_date"] = m.group(1)
    else:
        m2 = re.search(r"(\d{1,2}[-/]\d{1,2}(?:[-/]\d{2,4})?)", nl)
        if m2:
            ent["exam_date_raw"] = m2.group(1)
    m = re.search(r"(\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2})", nl)
    if m:
        ent["slot"] = m.group(1)
    else:
        m2 = re.search(r"\b(\d{1,2}:\d{2})\b", nl)
        if m2:
            ent["slot_simple"] = m2.group(1)
    return ent


def normalize_date(entity: dict) -> Optional[str]:
    if "exam_date" in entity:
        return entity["exam_date"]
    if "exam_date_raw" in entity:
        raw = entity["exam_date_raw"]
        parts = re.split("[-/]", raw)
        try:
            d = int(parts[0]); m = int(parts[1])
            year = int(parts[2]) if len(parts) == 3 else datetime.now().year
            dt = datetime(year, m, d)
            return dt.strftime("%Y-%m-%d")
        except Exception:
            return None
    return None

# -------------------------
# Sanitize Llama JSON (prevents hallucinated keys/values)
# -------------------------

def sanitize_llama_output(js: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not js or "intent" not in js or "entities" not in js:
        return None
    intent = js["intent"]
    entities = js["entities"] if isinstance(js["entities"], dict) else {}
    # remove invalid entity values
    clean = {}
    for k, v in entities.items():
        sval = str(v).strip()
        if sval.lower() in INVALID_ENTITY_VALUES:
            continue
        clean[k] = v
    js["entities"] = clean
    # Keep intents even if entities missing for certain intents
    if intent == "unused_rooms":
        return js
    if intent == "faculty_invigilation":
        return js
    # For student intents require usn present
    if intent in ("student_exam_bench", "student_exam_room"):
        if "usn" in clean:
            return js
        else:
            return None
    # default: return js
    return js

# -------------------------
# Prepare SQL safely
# -------------------------

def prepare_query(intent: str, entities: dict) -> Tuple[str, dict]:
    # slot normalization - IMPROVED
    if "slot" in entities:
        s = entities["slot"].strip()
        # normalize variants: "9:30", "09:30", "9:30-11:30"
        if "9:30" in s or "09:30" in s:
            entities["slot"] = "09:30-11:30"
        if "2:30" in s or "14:30" in s:
            entities["slot"] = "14:30-16:30"
            
    # ... (rest of prepare_query is same logic, just keeping the slot fix close) ...
    # -----------------------------------------
    # SPECIAL CASE: unused_rooms (standalone)
    # -----------------------------------------
    if intent == "unused_rooms":
        params = {}

        normalized = normalize_date(entities)
        if normalized:
            params["exam_date"] = normalized
        else:
            params["exam_date"] = entities.get("exam_date")

        slot = entities.get("slot") or entities.get("slot_simple")

        # Case 1 → only date given → show rooms empty whole day
        if slot is None:
            sql = """
            SELECT rd.room_id, rd.capacity
            FROM room_details rd
            WHERE rd.room_id NOT IN (
                SELECT room_id FROM room_allocation ra
                JOIN exam e ON ra.exam_id = e.exam_id
                WHERE e.exam_date = %(exam_date)s
            );
            """
            return sql, params

        # Case 2 → date + slot
        params["slot"] = slot
        sql = """
        SELECT rd.room_id, rd.capacity
        FROM room_details rd
        WHERE rd.room_id NOT IN (
            SELECT room_id FROM room_allocation ra
            JOIN exam e ON ra.exam_id = e.exam_id
            WHERE e.exam_date = %(exam_date)s AND e.slot = %(slot)s
        );
        """
        return sql, params

    # -----------------------------------------
    # DEFAULT PATH (uses SQL templates)
    # -----------------------------------------
    template = SQL_TEMPLATES.get(intent)
    if not template:
        raise ValueError("No template found for intent: " + intent)

    params: Dict[str, Any] = {}
    exam_name_filter = ""
    date_slot_filter = ""

    # standard params
    if "usn" in entities:
        params["usn"] = entities["usn"]
    if "fac_id" in entities:
        params["fac_id"] = entities["fac_id"]
    if "room_id" in entities:
        params["room_id"] = entities["room_id"]
    if "exam_name" in entities:
        params["exam_name"] = entities["exam_name"]
        exam_name_filter = " AND e.exam_name = %(exam_name)s "

    if "exam_id" in entities:
        params["exam_id"] = int(entities["exam_id"])
    # date normalization
    normalized = normalize_date(entities)
    if normalized:
        params["exam_date"] = normalized

    # slot normalization
    if "slot" in entities:
        params["slot"] = entities["slot"]
    elif "slot_simple" in entities:
        # map simple slot if strictly matched above
         s = entities["slot_simple"]
         if "9:30" in s or "09:30" in s:
            params["slot"] = "09:30-11:30" # Force map
         elif "2:30" in s or "14:30" in s:
            params["slot"] = "14:30-16:30"
         else:
            params["slot"] = s

    # build date-slot filter
    if "exam_date" in params and "slot" in params:
        date_slot_filter = " AND e.exam_date = %(exam_date)s AND e.slot = %(slot)s "
    elif "exam_date" in params:
        date_slot_filter = " AND e.exam_date = %(exam_date)s "

    sql = template.format(
        exam_name_filter=exam_name_filter,
        date_slot_filter=date_slot_filter,
    )

    return sql, params


# -------------------------
# Main NL->SQL pipeline
# -------------------------

def nl_to_sql_and_run(nl_text: str, execute: bool = True, context: Dict[str, Any] = None) -> Dict[str, Any]:
    text = nl_text.strip()
    
    # --------------------------------------------------
    # 1. regex-based intent + entity extraction
    # --------------------------------------------------
    intent = classify_intent(text)
    entities = extract_entities(text)

    # MERGE CONTEXT (Inject User Info)
    if context:
        for k, v in context.items():
            # Only inject if not already present (or force if user intent overrides?)
            # Usually strict injection is better for security, but extracting from text is fine too.
            # We trust the context (from JWT) more than the text.
            entities[k] = v

    # --------------------------------------------------
    # 2. decide if LLM fallback is needed
    # --------------------------------------------------
    need_entity_fallback = False

    if intent.startswith("student"):
        if "usn" not in entities:
            need_entity_fallback = True

    if intent.startswith("faculty"):
        if "fac_id" not in entities and not (
            "exam_date" in entities or "slot" in entities or "exam_date_raw" in entities
        ):
            need_entity_fallback = True

    if intent in ("unallocated_students", "unused_rooms", "who_is_in_room", "room_remaining_capacity", "find_exam_in_room"):
        if intent == "unallocated_students" and "exam_id" not in entities:
            need_entity_fallback = True

        if intent == "unused_rooms" and not (
            "exam_date" in entities or "exam_date_raw" in entities or "slot" in entities or "slot_simple" in entities
        ):
            need_entity_fallback = True

        if intent in ("who_is_in_room", "room_remaining_capacity", "find_exam_in_room") and "room_id" not in entities:
            need_entity_fallback = True
        
        if intent == "list_exams_by_date" and not ("exam_date" in entities or "exam_date_raw" in entities):
            need_entity_fallback = True

    # --------------------------------------------------
    # 3. LLM fallback (optional)
    # --------------------------------------------------
    llm_json = None
    if need_entity_fallback:
        prompt = f"Extract JSON intent+entities (strict) from the user message exactly, no explanations:\n{text}"
        raw = call_local_llama(prompt)

        if raw:
            sanitized = sanitize_llama_output(raw)
            if sanitized:
                llm_json = sanitized
                for k, v in sanitized.get("entities", {}).items():
                    if k not in entities and v:
                        entities[k] = v

    # --------------------------------------------------
    # 4. clean invalid values
    # --------------------------------------------------
    for k in list(entities.keys()):
        if str(entities[k]).strip().lower() in INVALID_ENTITY_VALUES:
            del entities[k]

    # --------------------------------------------------
    # 5. heuristics fallback
    # --------------------------------------------------
    low = text.lower()

    if intent == "faculty_invigilation" and "slot" not in entities:
        if "afternoon" in low or "14:30" in low or "2:30" in low:
            entities["slot"] = "14:30-16:30"
        else:
            entities["slot"] = "09:30-11:30"

    # --------------------------------------------------
    # 6. UNUSED ROOMS special fix (slot inference)
    # --------------------------------------------------

    if intent == "faculty_invigilation":
        if "slot" not in entities and "slot_simple" not in entities:
            low = text.lower()
            if "afternoon" in low or "14:30" in low:
                entities["slot"] = "14:30-16:30"
            else:
                entities["slot"] = "09:30-11:30"

    if intent == "unused_rooms":
        # if user gave only date, slot will be None → prepare_query handles it
        pass

    # set exam_date if user said “today/tomorrow”
    low = text.lower()
    if "today" in low:
        entities["exam_date"] = datetime.now().strftime("%Y-%m-%d")
    elif "tomorrow" in low:
        entities["exam_date"] = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")




    # --------------------------------------------------
    # 7. normalize date & FINAL VALIDATION
    # --------------------------------------------------
    if intent.startswith("student") and "usn" not in entities:
        return {"error": "I need your USN to check your personal schedule (e.g., 1RV24IS001).", "intent": intent, "entities": entities}
        
    if "exam_date_raw" in entities and "exam_date" not in entities:
        nd = normalize_date(entities)
        if nd:
            entities["exam_date"] = nd

    # NEW: Hard validation for room intents
    if intent in ("who_is_in_room", "room_remaining_capacity", "find_exam_in_room") and "room_id" not in entities:
        return {"error": "I need the room number (e.g., IS101) to answer that.", "intent": intent, "entities": entities}
        
    # NEW: Hard validation for date generic list
    if intent == "list_exams_by_date" and "exam_date" not in entities:
         return {"error": "I need a date to list exams (e.g., today, tomorrow, or 2025-10-26).", "intent": intent, "entities": entities} 

    # --------------------------------------------------
    # 8. FINAL: Build SQL
    # --------------------------------------------------
    try:
        sql, params = prepare_query(intent, entities)
    except Exception as e:
        return {"error": f"Prepare query failed: {e}", "intent": intent, "entities": entities}

    # --------------------------------------------------
    # 9. EXECUTION
    # --------------------------------------------------
    if execute:
        try:
            rows = run_sql_fetchall(sql, params)
            return {"intent": intent, "entities": entities, "sql": sql, "params": params, "rows": rows}
        except Exception as e:
            return {"error": f"SQL execution error: {e}", "intent": intent, "entities": entities, "sql": sql, "params": params}
    else:
        return {"intent": intent, "entities": entities, "sql": sql, "params": params}


# -------------------------
# DB health check helper
# -------------------------

def check_db_health():
    required = ["admin", "exam", "faculty", "room_allocation", "room_details", "student", "student_allocation"]
    try:
        conn = db_connect()
        cur = conn.cursor()
        cur.execute("SHOW TABLES")
        tables = {r[0] for r in cur.fetchall()}
        cur.close()
        conn.close()
        missing = [t for t in required if t not in tables]
        return missing
    except Exception as e:
        return f"DB connection error: {e}"

# -------------------------
# Test harness
# -------------------------
if __name__ == "__main__":
    ok, sample = False, None
    try:
        resp = client.chat.completions.create(model="llama3.2", messages=[{"role":"user","content":"ping"}], temperature=0)
        sample = resp.choices[0].message.content
        ok = "pong" in sample.lower() or sample.strip().lower().startswith("*ping*") or "ping" in sample.lower()
    except Exception as e:
        ok = False
        sample = str(e)
    print("Local Llama connected:", ok, "sample:", sample)

    # DB health quick check
    print("DB configured:", MYSQL_CONFIG["database"]) 
    health = check_db_health()
    print("DB health missing tables or error:", health)

    examples = [
        "Where is my exam DBMS? USN 1RV24IS001",
        "Which bench am I sitting on for CLOUD? 1RV24IS135",
        "FAC002 where do i invigilate on 2025-10-26 at 14:30",
        "Which rooms are free on 2025-10-26 at 14:30?",
        "How many students are not allocated for exam_id 5?",
        "Iam 1RV23IS007, which exam i have on 2025-10-26 at 09:30-11:30 and where",
        "Where should I go tomorrow afternoon? I am FAC007",
        "which rooms are empty on 2025-10-26 at 14:30"
    ]

    for ex in examples:
        print('\n---')
        print('NL:', ex)
        out = nl_to_sql_and_run(ex, execute=True)
        print('Intent:', out.get('intent'))
        print('Entities:', out.get('entities'))
        print('SQL (preview):', (out.get('sql') or '').strip()[:400])
        print('Params:', out.get('params'))
        if out.get('rows') is not None:
            print('Rows (sample):', out.get('rows')[:10])
        else:
            print('Error:', out.get('error'))

# ---------- BACKEND WRAPPER ----------

def run_query(nl_query: str, context: Dict[str, Any] = None):
    """
    Backend-safe entry point
    """
    result = nl_to_sql_and_run(nl_query, execute=True, context=context)

    if "error" in result:
        return {
            "status": "error",
            "message": result["error"],
            "intent": result.get("intent"),
            "entities": result.get("entities")
        }

    return {
        "status": "success",
        "intent": result["intent"],
        "entities": result["entities"],
        "rows": result.get("rows", [])
    }

