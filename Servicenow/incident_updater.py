
import requests
from requests.auth import HTTPBasicAuth


def update_incident(Instance, username, password, sys_id, output, status):

    url = f"{Instance}/api/now/table/incident/{sys_id}"

    work_notes = (
        f"AIOps Nexus - Ansible Execution Report\n"
        f"Execution Status: {status}\n\n"
        f"Ansible Output:\n{output}"
    )

    payload = {
        "work_notes": work_notes
    }

    auth = HTTPBasicAuth(username, password)
    headers = {"Accept": "application/json"}

    try:
        # Update existing incident
        response = requests.patch(
            url,
            auth=auth,
            headers=headers,
            json=payload,
            timeout=30
        )

        print("\n--- ServiceNow PATCH Debug ---")
        print("HTTP Status:", response.status_code)

        response.raise_for_status()

        # Verify Work notes journal entry
        journal_url = f"{Instance}/api/now/table/sys_journal_field"

        params = {
            "sysparm_query": (
                f"element_id={sys_id}^element=work_notes"
                "^ORDERBYDESCsys_created_on"
            ),
            "sysparm_fields": "element,value,sys_created_on,sys_created_by",
            "sysparm_limit": "5"
        }

        verify = requests.get(
            journal_url,
            auth=auth,
            headers=headers,
            params=params,
            timeout=30
        )

        verify.raise_for_status()

        journal_data = verify.json().get("result", [])

        print("\n--- Work Notes Verification ---")
        print("Journal entries found:", len(journal_data))

        if journal_data:
            print("Latest Work Notes:")
            print(journal_data[0].get("value", ""))

            print("Created at:", journal_data[0].get("sys_created_on"))

            return True

        print("No Work notes journal entry found.")
        return False

    except requests.exceptions.RequestException as error:

        print("ServiceNow update failed:", error)

        if error.response is not None:
            print("Error response:", error.response.text)

        return False
def update_incident_AI(Instance,username,password,sys_id,ai_analysis):

    url = f"{Instance}/api/now/table/incident/{sys_id}"

    work_notes= (
        "AIOPS Nexus - Gemini AI Incident analysis\n\n" 
        f"{ai_analysis}\n" )

    payload = {
        "work_notes":work_notes
    }
    auth=HTTPBasicAuth(username,password)
    headers={
        "Accept":"application/json",
        "Content-Type": "application/json"
    }
    try:
        response = requests.patch(
            url,
            auth=auth,
            headers=headers,
            json=payload,
            timeout=30
        )

        print("\n--- Gemini ServiceNow Update ---")
        print("HTTP Status:", response.status_code)

        response.raise_for_status()

        print("Gemini analysis added to incident:", sys_id)

        return True

    except requests.exceptions.RequestException as error:

        print("Gemini incident update failed:", error)

        if error.response is not None:
            print("Error response:", error.response.text)

        return False
