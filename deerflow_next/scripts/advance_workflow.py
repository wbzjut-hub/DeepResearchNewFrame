import requests
import sys
import json
import time

def advance_workflow(thread_id):
    BASE_URL = "http://localhost:8000/api"
    print(f"Resuming workflow {thread_id}...")
    
    # Continue execution (resume from breakpoint)
    # Usually we need to hit /run again or a specific /resume endpoint?
    # Based on workflow_router.py (viewed earlier), /run with existing thread_id might work, or /thread/{id}/continue?
    # Let's check workflow_router.py. 
    # Ah, I saw /run, /state, /structure using view_file. I didn't see explicit resume.
    # But usually creating a run with same thread_id triggers resume if using LangGraph checkpointer?
    # Or maybe we need to send an input to resume?
    
    # Use the dedicated resume endpoint found in workflow_router.py
    url = f"{BASE_URL}/thread/{thread_id}/resume"
    payload = {} # Empty body is fine as per signature
    
    print("Starting resume loop...")
    for attempt in range(6):
        try:
            # 1. Check State
            state_resp = requests.get(f"{BASE_URL}/thread/{thread_id}/state")
            if state_resp.status_code == 200:
                state = state_resp.json()
                next_steps = state.get("next", [])
                print(f"[Attempt {attempt+1}] Current Next Steps: {next_steps}")
                
                # Success Logic: Check for dynamic nodes or if we passed dispatch
                # Simple check: if any step has "3-" prefix or if we see 'researcher' role type in future checks
                # But here we only see next_steps IDs.
                if any(str(s).startswith("3-") for s in next_steps):
                    print("SUCCESS! Graph expanded with subtasks.")
                    break
                
                if not next_steps:
                    print("Workflow finished/idle.")
                    # break?
                
                # 2. Resume
                print(f"Resuming workflow (Attempt {attempt+1})...")
                res_resp = requests.post(url, json=payload)
                res_resp.raise_for_status()
                time.sleep(3) # Wait for execution
                
            else:
                print(f"Error getting state: {state_resp.status_code}")
                time.sleep(1)
        
        except Exception as e:
            print(f"Error in loop: {e}")
            time.sleep(1)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python advance_workflow.py <thread_id>")
        # Default to the known active thread if not provided, purely for convenience in testing
        # But safer to ask user or pass it.
        sys.exit(1)
    
    advance_workflow(sys.argv[1])
