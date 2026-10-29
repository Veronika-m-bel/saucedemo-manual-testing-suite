import json
import csv
import sys
import os
import re
import zipfile

def extract_json_from_xmind(xmind_path):
    """Extracts content.json from an .xmind archive."""
    with zipfile.ZipFile(xmind_path, 'r') as z:
        if 'content.json' in z.namelist():
            with open(z.extract('content.json'), 'r', encoding='utf-8') as f:
                return json.load(f)
    raise FileNotFoundError("Could not find content.json inside the .xmind file.")

def load_input_data(input_path):
    """Loads JSON or extracts content.json from .xmind."""
    ext = os.path.splitext(input_path)[1].lower()
    if ext == '.json':
        with open(input_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    elif ext == '.xmind':
        return extract_json_from_xmind(input_path)
    else:
        raise ValueError("Unsupported file format. Please provide .xmind or .json file.")

def parse_xmind_to_qase(input_path, output_path):
    data = load_input_data(input_path)
    
    # Qase CSV Header Definition
    fieldnames = [
        "id", "title", "description", "preconditions", "postconditions", 
        "tags", "priority", "severity", "type", "behavior", "automation", 
        "status", "is_flaky", "layer", "steps_type", "steps_actions", 
        "steps_result", "steps_data", "milestone_id", "milestone", 
        "suite_id", "suite_parent_id", "suite", "suite_without_cases", 
        "parameters", "is_muted"
    ]

    rows = []
    suite_counter = 1
    case_counter = 1

    def clean_title(title, prefix_pattern):
        return re.sub(prefix_pattern, "", title, flags=re.IGNORECASE).strip()

    def traverse(node, current_suite_id=None, current_suite_name=None):
        nonlocal suite_counter, case_counter
        
        raw_title = node.get("title", "").strip()
        
        # 1. Check if node is a Suite (Level / Suite flag)
        if re.match(r"^(Level|Suite)\.", raw_title, re.IGNORECASE):
            suite_name = clean_title(raw_title, r"^(Level|Suite)\.")
            my_suite_id = str(suite_counter)
            suite_counter += 1

            # Build Suite Row
            suite_row = {field: "" for field in fieldnames}
            suite_row["suite_id"] = my_suite_id
            if current_suite_id:
                suite_row["suite_parent_id"] = current_suite_id
            suite_row["suite"] = suite_name
            suite_row["suite_without_cases"] = "1"  # Fix 1: Flag suite creation for Qase
            rows.append(suite_row)

            # Recurse through children under this new suite
            children = node.get("children", {}).get("attached", [])
            for child in children:
                traverse(child, current_suite_id=my_suite_id, current_suite_name=suite_name)

        # 2. Check if node is a Test Case
        elif re.match(r"^Case\.", raw_title, re.IGNORECASE):
            case_title = clean_title(raw_title, r"^Case\.")
            
            # Extract step actions if present
            step_actions = []
            children = node.get("children", {}).get("attached", [])
            for child in children:
                child_title = child.get("title", "").strip()
                if re.match(r"^Step\.", child_title, re.IGNORECASE):
                    step_text = clean_title(child_title, r"^Step\.")
                    step_actions.append(step_text)

            # Build Test Case Row
            case_row = {field: "" for field in fieldnames}
            case_row["id"] = str(case_counter)
            case_counter += 1
            case_row["title"] = case_title
            case_row["suite_id"] = current_suite_id if current_suite_id else ""  # Fix 2: Include suite_id on case rows
            case_row["suite"] = current_suite_name if current_suite_name else ""
            
            if step_actions:
                case_row["steps_actions"] = "\n".join(step_actions)

            rows.append(case_row)

            # Recurse further if there are non-step child nodes
            for child in children:
                child_title = child.get("title", "").strip()
                if not re.match(r"^Step\.", child_title, re.IGNORECASE):
                    traverse(child, current_suite_id=current_suite_id, current_suite_name=current_suite_name)

        # 3. Fallback for unlabeled container nodes
        else:
            children = node.get("children", {}).get("attached", [])
            for child in children:
                traverse(child, current_suite_id=current_suite_id, current_suite_name=current_suite_name)

    # Start traversal from root topic
    root_topic = data[0]["rootTopic"]
    traverse(root_topic)

    # Write output CSV
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"✅ Qase CSV generated successfully: {output_path}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python xmind_to_qase.py <path_to_xmind_or_json>")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = os.path.splitext(input_file)[0] + "_qase.csv"
    parse_xmind_to_qase(input_file, output_file)