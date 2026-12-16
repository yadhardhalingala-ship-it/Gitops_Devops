from flask import Flask,render_template,jsonify
import sys
import os
from backend.collectors.k8s import get_kubernetes_data
from Servicenow.incident_poller import fetch_incidents
from backend.collectors.prometheus import get_observability_data
from backend.collectors.aws_services import get_aws_overview
from backend.collectors.aws_services import get_ec2_health_metrics
from backend.collectors.aws_services import list_s3_playbooks
app= Flask(__name__)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/api/health",methods=["GET"])
def health():
    return jsonify({
        "success":True,
        "application": "Nexus_AIOPS",
        "status": "running",
        "message":"Backend api is working"

    }),200
@app.route("/api/kubernetes")
def kube_data():
    result = get_kubernetes_data()

    status = 200 if result.get("success") else 503

    return jsonify(result),status
@app.route("/api/incidents")
def get_incidents():
    try:
        incidents = fetch_incidents()
        open_incidents = [ i for i in incidents if str(i.get("state")) =="1"]

        return jsonify({
            "success": True,
            "total_incidents": len(incidents),
            "open_incidents": len(open_incidents),
            "incidents": incidents
        })

    except Exception as error:
        return jsonify({
            "success": False,
            "error": str(error)
        }), 500


@app.route("/api/observability")
def observability_data():

    try:
        data = get_observability_data()

        return jsonify({
            "success": True,
            "data":data
        }), 200

    except Exception as error:

        return jsonify({
            "success": False,
            "error": str(error)
        }), 503

@app.route("/api/aws")
def fetch_aws_details():
    result = get_aws_overview()
    status_code = 200 if result["success"] else 503
    return jsonify(result),status_code

@app.route("/api/aws/health",methods=["GET"])
def fetch_ec2_health():
    result = get_ec2_health_metrics()
    status_code = 200 if result["success"] else 503
    return jsonify(result),status_code

@app.route("/api/aws/playbooks", methods=["GET"])
def aws_playbooks():
    result = list_s3_playbooks()
    return jsonify(result), 200 if result["success"] else 503


if __name__=="__main__":
    app.run(debug=True,host="0.0.0.0",port=5000)
