import os
import requests
from dotenv import load_dotenv
from requests.auth import HTTPBasicAuth
import re


load_dotenv()

Instance = os.getenv("SERVICENOW_URL")
username = os.getenv("SN_USERNAME")
password = os.getenv("SN_PASSWORD")


print("username",bool(username))
print("password",bool(password))

if not all([Instance,username,password]):
    raise RuntimeError("Missing username & password once check the creds")

def extract_value(description, field):

    pattern = rf"^{re.escape(field)}:\s*(.*)$"

    match = re.search(
        pattern,
        description or "",
        re.IGNORECASE | re.MULTILINE
    )
    return match.group(1).strip() if match else None
def fetch_incidents():
    url = f"{Instance}/api/now/table/incident"

    params = {
        "sysparm_query": "active=true^descriptionLIKEfiring^ORDERBYDESCopened_at",

        "sysparm_fields": (
            "sys_id,number,short_description,description,"
            "state,priority,opened_at,sys_created_on"
        ),
    }

    try:    
        response = requests.get(url,
        auth=HTTPBasicAuth(username,password),
        params=params,
        headers={"Accept":"application/json"},
        timeout=30
        )

        response.raise_for_status()
        print(response.status_code)
        print(response.headers.get("Content-Type"))
        print(response.text[:500])

        data = response.json()

        incidents = data.get("result",[])

        print(f"\n Found {len(incidents)} incidents \n")
        total_incidents = len(incidents)

        for incident in incidents:

            description = incident.get("description") or ""

            # Grafana alert information
            incident["alert_name"] = extract_value(
                description, "Alert"
            )

            incident["alert_status"] = extract_value(
                description, "Status"
            )

            incident["alert_severity"] = extract_value(
                description, "Severity"
            )

            incident["source"] = (
                extract_value(description, "Source")
                or incident.get("category")
            )

            incident["fingerprint"] = extract_value(
                description, "Fingerprint"
            )

            # Kubernetes information
            incident["incident_type"] = extract_value(
                description, "Incident Type"
            )

            incident["pod_name"] = extract_value(
                description, "Pod Name"
            )

            incident["namespace"] = extract_value(
                description, "Namespace"
            )

            incident["restart_count"] = extract_value(
                description, "Restart Count"
            )

            incident["threshold"] = extract_value(
                description, "Threshold"
            )

        print("Total incidents:", total_incidents)

        return incidents

    except requests.exceptions.RequestException as error:

        print("ServiceNow API error:", error)
        raise

    except (ValueError, KeyError) as error:

        print("ServiceNow response error:", error)
        raise


# --------------------------------------------------
# 6. Local testing
# --------------------------------------------------

if __name__ == "__main__":

    incidents = fetch_incidents()

    print("\nTotal Incidents:", len(incidents))

    for incident in incidents:

        print("-----------------------------------")

        print("Number:", incident.get("number"))
        print("Description:", incident.get("short_description"))
        print("Severity:", incident.get("alert_severity"))
        print("Alert Status:", incident.get("alert_status"))
        print("Source:", incident.get("source"))

        print("ServiceNow State:", incident.get("state"))
        print("Priority:", incident.get("priority"))

        print("Incident Type:", incident.get("incident_type"))
        print("Pod:", incident.get("pod_name"))
        print("Namespace:", incident.get("namespace"))
        print("Restart Count:", incident.get("restart_count"))

        print("Sys ID:", incident.get("sys_id"))
