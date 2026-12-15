import subprocess
import json
import sys
from pathlib import Path
from incident_updater import update_incident,update_incident_AI
# First identify the project root
BASE_DIR = Path(__file__).resolve().parent.parent



# Add project root to Python import path
sys.path.insert(0, str(BASE_DIR))

# Now import project modules
from incident_poller import fetch_incidents, Instance, username, password
from AI_RAG.data_fetcher import fetch_incident_data
from AI_RAG.incident_graph import run_incident_graph

# Ansible directory
AIOPS_Automation = BASE_DIR / "AIOPS_Automation"


# Fetch incidents
incidents = fetch_incidents()

def parse_int(value):   
    try:    
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None

for incident in incidents:

    description = incident.get("description", "")
    short_description = incident.get("short_description", "")

    # Extract alert details
    details = {}

    for line in description.splitlines():

        if ":" in line:
            key, value = line.split(":", 1)

            key = key.strip().lower().replace(" ", "_")
            value = value.strip()

            # Extract nested Incident Type
            if key == "description" and value.startswith("Incident Type:"):
                details["incident_type"] = value.split(":", 1)[1].strip()
            else:
                details[key] = value

    sys_id = incident.get("sys_id")
    incident_number = incident.get("number")

    alert_name = details.get("alert", "")
    alert_status = details.get("status", "")
    issue_type = details.get("incident_type", "")
    pod_name = details.get("pod_name", "")
    namespace = details.get("namespace", "")
    restart_count = details.get("restart_count", "")

    print("\nProcessing:", incident_number)
    print("Alert:", alert_name)
    print("Issue Type:", issue_type)
    print("Status:", alert_status)
    print("Pod:", pod_name)
    print("Namespace:", namespace)

    # Select playbook
    if (
        "restart" in description.lower()
        or "restart" in short_description.lower()
    ):
        playbook = AIOPS_Automation / "pod_restart.yaml"

    elif "oom" in description.lower() or "oom" in short_description.lower():
        playbook = AIOPS_Automation / "OOM.yaml"

    elif "cpu" in description.lower() or "cpu" in short_description.lower():
        playbook = AIOPS_Automation / "cpu.yaml"

    elif "memory" in description.lower() or "memory" in short_description.lower():
        playbook = AIOPS_Automation / "memory.yaml"

    elif "crashloop" in description.lower() or "crashloop" in short_description.lower():
        playbook = AIOPS_Automation / "crashloopback.yaml"

    else:
        print("No matching playbook")
        continue

    print("Selected playbook:", playbook)
    
    if not playbook.exists():
        print("Playbook not found!")
        continue

    incident_data = {
    "incident_type": issue_type,
    "alert_name": alert_name,
    "alert_status": alert_status,
    "pod_name": pod_name,
    "namespace": namespace,
    "restart_count": int(restart_count)
        if restart_count.isdigit() else None,
    "severity": details.get("severity"),
    "threshold": int(details["threshold"])
        if details.get("threshold", "").isdigit() else None,
    "source": details.get("source"),
    "short_description": short_description,
    "description": description,
    "priority": incident.get("priority"),
    "state": incident.get("state"),
    "opened_at": incident.get("opened_at"),
    "fingerprint": details.get("fingerprint"),
    "starts_at": details.get("starts_at")
    }

    incident_reference = {
        "sys_id": incident.get("sys_id"),
        "number":incident_number
    }

    # Execute Ansible
    command = [
        "ansible-playbook",
        str(playbook),
        "-e", f"pod_name={pod_name}",
        "-e", f"namespace={namespace}"
    ]

    try:

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=300
        )

        output = result.stdout + "\n" + result.stderr

        status = "Success" if result.returncode == 0 else "Failed"

        return_code = result.returncode

        print("Ansible execution:", status)

    except (subprocess.TimeoutExpired, OSError) as error:

        output = str(error)
        status = "Failed"

        print("Ansible execution failed:", error)

    # Update same ServiceNow incident
    updated = update_incident(
        Instance,
        username,
        password,
        sys_id,
        output,
        status
    )

    # After Ansible execution and try/except

    ansible_execution = {
        "playbook": playbook.name,
        "status": status,
        "return_code": return_code,
        "output": output
    }

    if status != "Success":
        print("Ansible failed. Skipping AI analysis.")
        continue

    # Load the fresh evidence and combine everything
    incident_package = fetch_incident_data(
        incident_data,
        ansible_execution
    )


    try:
        print("\n Starting Nexus AIOPS Servicenow using langgraph")

        graph_result=run_incident_graph(incident_package,sys_id)

        print("Servicenow incident updated (LangGraph)")
        print("AI_Analysis:",graph_result["ai_analysis"])
        print("Servicenow_Update_status:",graph_result["update_status"])

    except Exception as error:
        print(str(error))

    print("\n===== REAL INCIDENT PACKAGE =====")
    #print(json.dumps(incident_package, indent=4))

    print("ServiceNow update:", updated)
    print("\n ====== Incident Data =====")





