
import boto3
import os
import hashlib
from pathlib import Path

from datetime import datetime, timedelta, timezone

from botocore.exceptions import ClientError, BotoCoreError


# ==========================================
# AWS CONFIGURATION
# ==========================================

AWS_REGION = "eu-north-1"

S3_BUCKET = "aiops-nexus-storage"

DYNAMODB_TABLE = "aiops-incident-storage-table"

APPROVED_PLAYBOOKS = ["pod_restart.yaml","cpu.yaml","memory.yaml","OOM.yaml","crashloopback.yaml"]

# ==========================================
# 1. AWS RESOURCE OVERVIEW
# ==========================================

def get_aws_overview():

    session = boto3.Session(region_name=AWS_REGION)

    result = {
        "success": True,
        "region": AWS_REGION,
        "last_checked": datetime.now(timezone.utc).isoformat(),
        "services": {}
    }

    # ==================================
    # EC2 INSTANCE INVENTORY
    # ==================================

    try:

        ec2 = session.client("ec2")

        paginator = ec2.get_paginator("describe_instances")

        instances = []

        for page in paginator.paginate():
            for reservation in page["Reservations"]:
                instances.extend(reservation["Instances"])

        result["services"]["ec2"] = {
            "connected": True,
            "status": "Connected",
            "total": len(instances),
            "running": sum(
                i["State"]["Name"] == "running"
                for i in instances
            ),
            "stopped": sum(
                i["State"]["Name"] == "stopped"
                for i in instances
            )
        }

    except (ClientError, BotoCoreError) as error:

        result["services"]["ec2"] = {
            "connected": False,
            "status": "Not Connected",
            "total": None,
            "error": str(error)
        }


    # ==================================
    # S3 BUCKET CONNECTION
    # ==================================

    try:

        s3 = session.client("s3")

        s3.head_bucket(Bucket=S3_BUCKET)

        result["services"]["s3"] = {
            "connected": True,
            "status": "Connected",
            "total": 1,
            "buckets": [S3_BUCKET]
        }

    except (ClientError, BotoCoreError) as error:

        result["services"]["s3"] = {
            "connected": False,
            "status": "Not Connected",
            "total": None,
            "error": str(error)
        }


    # ==================================
    # DYNAMODB TABLE CONNECTION
    # ==================================

    try:

        dynamodb = session.client("dynamodb")

        response = dynamodb.describe_table(
            TableName=DYNAMODB_TABLE
        )

        result["services"]["dynamodb"] = {
            "connected": True,
            "status": "Connected",
            "total": 1,
            "tables": [
                response["Table"]["TableName"]
            ]
        }

    except (ClientError, BotoCoreError) as error:

        result["services"]["dynamodb"] = {
            "connected": False,
            "status": "Not Connected",
            "total": None,
            "error": str(error)
        }


    # ==================================
    # OVERALL AWS CONNECTION STATUS
    # ==================================

    connected = sum(
        service["connected"]
        for service in result["services"].values()
    )

    if connected == 3:
        result["status"] = "Connected"

    elif connected > 0:
        result["status"] = "Partially Connected"

    else:
        result["status"] = "Not Connected"

    return result


# ==========================================
# 2. EC2 CLOUDWATCH HEALTH METRICS
# ==========================================

def get_ec2_health_metrics():

    session = boto3.Session(region_name=AWS_REGION)

    try:

        ec2 = session.client("ec2")
        cloudwatch = session.client("cloudwatch")

        # ==================================
        # FIND EC2 INSTANCE
        # ==================================

        paginator = ec2.get_paginator("describe_instances")

        instances = []

        for page in paginator.paginate():
            for reservation in page["Reservations"]:
                instances.extend(reservation["Instances"])

        if not instances:

            return {
                "success": False,
                "error": "No EC2 instances found"
            }

        # Prefer running instance

        instance = next(
            (
                item for item in instances
                if item["State"]["Name"] == "running"
            ),
            instances[0]
        )

        instance_id = instance["InstanceId"]

        # ==================================
        # CLOUDWATCH TIME RANGE
        # ==================================

        end_time = datetime.now(timezone.utc)

        start_time = end_time - timedelta(hours=1)

        # ==================================
        # FETCH CLOUDWATCH METRICS
        # ==================================

        def get_metric(metric_name, statistic):

            response = cloudwatch.get_metric_statistics(

                Namespace="AWS/EC2",

                MetricName=metric_name,

                Dimensions=[
                    {
                        "Name": "InstanceId",
                        "Value": instance_id
                    }
                ],

                StartTime=start_time,

                EndTime=end_time,

                Period=300,

                Statistics=[statistic]
            )

            points = sorted(
                response["Datapoints"],
                key=lambda point: point["Timestamp"]
            )

            if not points:
                return None

            return points[-1][statistic]


        # CPU utilization

        cpu = get_metric(
            "CPUUtilization",
            "Average"
        )

        # Incoming network traffic

        network_in = get_metric(
            "NetworkIn",
            "Sum"
        )

        # Outgoing network traffic

        network_out = get_metric(
            "NetworkOut",
            "Sum"
        )


        # ==================================
        # EC2 STATUS CHECKS
        # ==================================

        health_response = ec2.describe_instance_status(

            InstanceIds=[instance_id],

            IncludeAllInstances=True
        )

        status_data = health_response["InstanceStatuses"]

        if status_data:

            status = status_data[0]

            instance_status = status["InstanceStatus"]["Status"]

            system_status = status["SystemStatus"]["Status"]

        else:

            instance_status = "initializing"

            system_status = "initializing"


        # ==================================
        # FINAL HEALTH RESPONSE
        # ==================================

        return {

            "success": True,

            "instance_id": instance_id,

            "instance_state": instance["State"]["Name"],

            "cpu_utilization": cpu,

            "network_in_mb": (
                round(network_in / (1024 * 1024), 2)
                if network_in is not None else None
            ),

            "network_out_mb": (
                round(network_out / (1024 * 1024), 2)
                if network_out is not None else None
            ),

            "health": {

                "instance_status": instance_status,

                "system_status": system_status,

                "healthy": (
                    instance_status == "ok"
                    and system_status == "ok"
                )
            },

            "unit": "MB",

            "last_checked": end_time.isoformat()
        }


    except (ClientError, BotoCoreError) as error:

        return {
            "success": False,
            "error": str(error)
        }
    

def list_s3_playbooks():
    try:
        s3 = boto3.client("s3", region_name=AWS_REGION)

        response = s3.list_objects_v2(
            Bucket=S3_BUCKET,
            Prefix="playbooks/"
        )

        stored_files = {}
        playbooks = []

        for item in response.get("Contents", []):

            filename = item["Key"].split("/")[-1]

            stored_files[filename] = item

        for name in APPROVED_PLAYBOOKS:

            item = stored_files.get(name)

            playbooks.append({
                "name": name,
                "description": name.replace(".yaml", "").replace("_", " "),
                "stored": item is not None,
                "size": item["Size"] if item else 0,
                "last_modified": (
                    item["LastModified"].isoformat()
                    if item else None
                )
            })

        return {
            "success": True,
            "total": len(playbooks),
            "stored": sum(p["stored"] for p in playbooks),
            "playbooks": playbooks
        }

    except (ClientError, BotoCoreError) as error:
        return {
            "success": False,
            "error": str(error)
        }
