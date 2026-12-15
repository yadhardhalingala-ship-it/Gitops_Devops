import boto3 


AWS_REGION = "eu-north-1"
from datetime import datetime,timezone
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb",AWS_REGION)

incident_table = dynamodb.Table("aiops-incident-storage-table")


def get_timestamp():
    return datetime.now(timezone.utc).isoformat()



def create_incident(incident):

    if not incident.get("incident_id"):
        raise ValueError("Incident_id is required")

    timestamp = get_timestamp()

    incident["created_at"] = timestamp
    incident["updated_at"] = timestamp
    incident.setdefault("status","open")


    try:
        incident_table.put_item(Item=incident,ConditionExpression="attribute_not_exists(incident_id)")

        return {


            "success": True,
            "message": "incident created successfully",
            "incident": incident
        }
    except ClientError as error:
        return error



def get_incident(incident_id):
    response = incident_table.get_item(Key={"incident_id":incident_id})

    return response.get("Item")

def get_all_incidents():

    incidents = []

    response = incident_table.scan()

    incidents.extend(response.get("Items", []))

    while "LastEvaluatedKey" in response:

        response = incident_table.scan(
            ExclusiveStartKey=response["LastEvaluatedKey"]
        )

        incidents.extend(response.get("Items", []))

    return incidents


# 7. UPDATE incident status

def update_incident_status(incident_id, new_status):

    response = incident_table.update_item(
        Key={"incident_id": incident_id},

        UpdateExpression="SET #status = :status, updated_at = :updated_at",

        ExpressionAttributeNames={
            "#status": "status"
        },

        ExpressionAttributeValues={
            ":status": new_status,
            ":updated_at": get_timestamp()
        },

        ConditionExpression="attribute_exists(incident_id)",

        ReturnValues="ALL_NEW"
    )

    return response["Attributes"]