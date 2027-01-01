import json
from pathlib import Path

path = Path("outputs/test_workflow.json")

with path.open(encoding="utf-8") as file:
    workflow = json.load(file)

print("MOTIONMIND AI - WORKFLOW VALIDATION")
print("=" * 40)

errors = []

for node_id, node in workflow.items():
    if "class_type" not in node:
        errors.append(f"Node {node_id}: missing class_type")

    for key, value in node.get("inputs", {}).items():
        if isinstance(value, list) and len(value) == 2:
            source_id = str(value[0])
            if source_id not in workflow:
                errors.append(f"Node {node_id}: invalid connection {key}")

if errors:
    print("[FAILED]")
    for error in errors:
        print("-", error)
else:
    print("[SUCCESS] All node connections verified.")

print("Total nodes:", len(workflow))
