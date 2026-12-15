import json

from pathlib import Path



BASE_DIR = Path(__file__).resolve().parent.parent
ANSIBLE_JSON = (BASE_DIR /"AIOPS_Automation"/"pod_restart.json")

def fetch_incident_data(incident_data,ansible_execution):

    if not isinstance(incident_data,dict):
        raise TypeError("Incident_data must be a dictionary")

    if not isinstance(ansible_execution,dict):
        raise TypeError("ansible_execution must be a dictionary")

    if not ANSIBLE_JSON.exists():
        raise FileNotFoundError(
            f"Evidence file not found: {ANSIBLE_JSON}"
        )

    with open(ANSIBLE_JSON, "r", encoding="utf-8") as file:
        diagnostics = json.load(file)

    # Verify evidence belongs to this incident's pod
    if diagnostics.get("pod_name") != incident_data.get("pod_name"):
        raise ValueError(
            "Pod mismatch between incident and Ansible evidence"
        )

    if diagnostics.get("namespace") != incident_data.get("namespace"):
        raise ValueError(
            "Namespace mismatch between incident and Ansible evidence"
        )

    incident_package = {
        "incident_data": incident_data,
        "ansible_execution": ansible_execution,
        "kubernetes_evidence": diagnostics
    }

    return incident_package