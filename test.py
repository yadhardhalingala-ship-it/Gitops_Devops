from backend.collectors.dynamodb import (create_incident,get_incident,get_timestamp,get_all_incidents,update_incident_status,incident_table)




print("Table name:",incident_table.name)
print("Table status:",incident_table.table_status)




# CREATE
incident = {
    "incident_id": "TEST-1004",
    "description": "High CPU utilization",
    "severity": "Critical",
    "source": "Prometheus"
}

print("CREATE:")
print(create_incident(incident))


# READ ONE
print("\nREAD ONE:")
print(get_incident("TEST-1001"))


# UPDATE
print("\nUPDATE:")
print(update_incident_status("TEST-1001", "Resolved"))


# READ ALL
print("\nREAD ALL:")
print(get_all_incidents())
