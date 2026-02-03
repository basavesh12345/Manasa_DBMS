import sys
import os

# Add the backend app directory to sys.path so we can import the module
sys.path.append(os.path.join(os.getcwd(), 'backend', 'app'))

from nl2sql_engine import classify_intent, nl_to_sql_and_run

def test_query(query, expected_intent):
    print(f"--- Testing Query: '{query}' ---")
    
    # Test strict intent classification (Regex only currently)
    intent = classify_intent(query)
    print(f"Detected Intent (classify_intent): {intent}")
    
    # Test full pipeline
    result = nl_to_sql_and_run(query, execute=False)
    final_intent = result.get('intent')
    print(f"Final Intent (nl_to_sql_and_run): {final_intent}")
    
    if final_intent != expected_intent:
        print(f"FAIL: Expected '{expected_intent}', but got '{final_intent}'")
    else:
        print("PASS")
    print("\n")

if __name__ == "__main__":
    # Case 1: Regex should catch this
    test_query("Where is my exam DBMS? USN 1RV24IS001", "student_exam_room")
    
    # Case 2: Ambiguous/Complex query - "occupied" should map to find_exam_in_room now
    test_query("is room IS101 occupied?", "find_exam_in_room")
    
    # Case 3: Faculty query without FAC ID
    test_query("I need to know my invigilation duties for tomorrow", "faculty_invigilation")

    # Case 4: General guest query
    test_query("Exams on 2025-10-25?", "list_exams_by_date")

    # Case 5: Full timetable (Guest) - should be list_all_exams
    test_query("exam timetable", "list_all_exams")

    # Case 6: Student query without USN - should return error (which we can't fully check intent for from return value if it errors, but let's check intent logic)
    print("--- Testing Query: 'Show my timetable' (Missing USN) ---")
    intent = classify_intent("Show my timetable")
    print(f"Detected Intent: {intent}")
    if intent != "student_full_schedule":
        print(f"FAIL: Expected 'student_full_schedule', got '{intent}'")
    else:
        print("PASS (Intent)")
    
    result = nl_to_sql_and_run("Show my timetable", execute=False)
    if "error" in result and "need your USN" in result["error"]:
        print(f"PASS (Error Handling): {result['error']}")
    
    # Case 7: Reported crash 1: "what exams i have on 2025-10-26" -> should prompt for USN or room error depending on classification
    print("--- Testing Query: 'what exams i have on 2025-10-26' ---")
    res1 = nl_to_sql_and_run("what exams i have on 2025-10-26", execute=True)
    print("Intent:", res1.get("intent"))
    if "error" in res1:
        print("PASS: Got friendly error:", res1["error"])
    else:
        # If it returns valid exams (e.g. list_exams_by_date), that's also valid behavior if date present.
        print("Got result:", len(res1.get("rows",[])), "rows")

    # Case 8: Reported crash 2: "when is my POME exam" -> should prompt for USN or room error
    print("--- Testing Query: 'when is my POME exam' ---")
    res2 = nl_to_sql_and_run("when is my POME exam", execute=True)
    print("Intent:", res2.get("intent"))
    # Case 9: Context Injection Test (Simulating logged-in user)
    print("--- Testing Query: 'Show my exam' with Context JS001 ---")
    # We call nl_to_sql_and_run directly as that's what we imported, ensuring it accepts context now
    try:
        res3 = nl_to_sql_and_run("Show my exam", execute=True, context={"usn": "1RV24IS001"})
        print("Intent:", res3.get("intent"))
        print("Entities:", res3.get("entities"))
        if "1RV24IS001" in str(res3.get("params", {}).get("usn", "")):
             print("PASS: USN injected safely from context.")
        else:
             print("FAIL: USN NOT injected.")
    except Exception as e:
        print("FAIL: Crash with context:", e)
