import requests
import json
import uuid
import sys
import os

# Ensure we can import blueprints if needed locally, but we prefer using API
# Add project root to path
sys.path.append(os.getcwd())

from deerflow_next.blueprints.report_graph import ReportBlueprint

def start_hybrid_report(topic="量子计算这一年的发展"):
    # 1. 生成静态骨架
    print(f"Loading Blueprint for: {topic}")
    plan = ReportBlueprint.get_initial_plan(topic)
    
    # 2. 构造 API 请求
    thread_id = f"run_{uuid.uuid4().hex[:8]}"
    url = "http://localhost:8000/api/run"
    
    payload = {
        "thread_id": thread_id,
        "plan": plan,
        "context": {
            "topic": topic
        }
    }
    
    print(f"Sending request to {url}...")
    try:
        resp = requests.post(url, json=payload)
        resp.raise_for_status()
        print("Success!")
        print(json.dumps(resp.json(), indent=2, ensure_ascii=False))
        print(f"\nView execution at: http://localhost:3000/workflow/{thread_id}")
    except Exception as e:
        print(f"Error: {e}")
        if hasattr(e, 'response') and e.response:
            print(f"Response: {e.response.text}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Start Hybrid Report")
    parser.add_argument("--topic", type=str, default="2025年人工智能生成内容(AIGC)的最新进展", help="Report Topic")
    args = parser.parse_args()
    
    start_hybrid_report(args.topic)
