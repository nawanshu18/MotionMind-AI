import json
from pathlib import Path

workflow_path = Path(
    "workflows/wan22_5b_text_to_video_api.json"
)

with workflow_path.open(encoding="utf-8") as file:
    workflow = json.load(file)

print("MOTIONMIND AI - WORKFLOW INSPECTOR")
print("=" * 45)

for node_id, node in workflow.items():
    print(f"\nNode ID: {node_id}")
    print(f"Type: {node.get('class_type')}")

    for key, value in node.get("inputs", {}).items():
        print(f"  {key}: {value}")

print("\nTotal nodes:", len(workflow))
print("Inspection completed.")