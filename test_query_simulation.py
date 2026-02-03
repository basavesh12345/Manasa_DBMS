import sys
import os
import json

# Add backend to path
sys.path.append(os.path.join(os.getcwd(), 'backend', 'app'))

try:
    from nl2sql_engine import nl_to_sql_and_run
except ImportError as e:
    print(f"Import Error: {e}")
    sys.exit(1)

# Mock Logged-in User Context
mock_context = {"usn": "1RV24IS001"} 

queries = [
    "Where is my exam details",
    "list of exam dates"
]

for q in queries:
    print(f"\n--- Simulation: '{q}' ---")
    try:
        # We pass context for both, though 'list of exam dates' might not need it
        result = nl_to_sql_and_run(q, context=mock_context)
        
        print(f"Intent Identified: {result.get('intent')}")
        print(f"Entities: {result.get('entities')}")
        
        if "error" in result:
            print(f"Error: {result['error']}")
        else:
            rows = result.get("rows", [])
            print(f"SQL Generated: {result.get('sql')}")
            print(f"Records Found: {len(rows)}")
            if rows:
                print(f"Sample First Row: {rows[0]}")
                
    except Exception as e:
        print(f"Execution Failed: {e}")
