from flask import Flask,render_template,jsonify,request, session
import sys
import os
import subprocess
from backend.collectors.k8s import get_kubernetes_data
from Servicenow.incident_poller import fetch_incidents
from backend.collectors.prometheus import get_observability_data
from backend.collectors.aws_services import get_aws_overview
from backend.collectors.aws_services import get_ec2_health_metrics
from backend.collectors.aws_services import list_s3_playbooks
from AI_RAG.gemini_rag import chat_with_nexus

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

def collect_dashboard_data(question):

    q = question.lower()
    dashboard_data = {}

    def collect(service, collector):
        try:
            dashboard_data[service] = collector()
        except Exception as error:
            app.logger.exception(
                "Failed to collect %s data", service
            )
            dashboard_data[service] = {
                "success": False,
                "error": str(error)
            }

    # Overall infrastructure
    if any(word in q for word in [
        "overall", "everything", "infrastructure",
        "all services", "complete health"
    ]):
        collect("kubernetes", get_kubernetes_data)
        collect("incidents", fetch_incidents)
        collect("observability", get_observability_data)
        collect("aws", get_aws_overview)
        collect("ec2_health", get_ec2_health_metrics)
        collect("s3_playbooks", list_s3_playbooks)

    # Kubernetes
    elif any(word in q for word in [
        "pod", "kubernetes", "cluster", "node",
        "deployment", "namespace"
    ]):
        collect("kubernetes", get_kubernetes_data)

    # ServiceNow
    elif any(word in q for word in [
        "incident", "ticket", "servicenow"
    ]):
        collect("incidents", fetch_incidents)

    # AWS
    elif any(word in q for word in [
        "aws", "ec2", "cloudwatch", "s3", "dynamodb"
    ]):
        collect("aws", get_aws_overview)
        collect("ec2_health", get_ec2_health_metrics)
        collect("s3_playbooks", list_s3_playbooks)

    # Observability
    elif any(word in q for word in [
        "prometheus", "grafana", "loki",
        "metric", "cpu", "memory", "alert", "log"
    ]):
        collect("observability", get_observability_data)

    else:
        dashboard_data["message"] = (
            "No live dashboard service was requested."
        )

    return dashboard_data



@app.route("/api/chatbot", methods=["POST"])
def chatbot():

    data = request.get_json(silent=True) or {}

    question = data.get("message", "").strip()
    history = data.get("history", [])

    if not question:
        return jsonify({
            "success": False,
            "error": "Message is required"
        }), 400

    try:

        dashboard_data = collect_dashboard_data(question)

        answer = chat_with_nexus(
            question,
            history=history,
            dashboard_data=dashboard_data
        )

        return jsonify({
            "success": True,
            "answer": answer,
            "infrastructure_report": dashboard_data
        }), 200

    except Exception:

        app.logger.exception("YCloud AI chatbot error")

        return jsonify({
            "success": False,
            "error": "Unable to generate response"
        }), 500



def observability_services():
    commands = [
        ["kubectl","port-forward","svc/grafana","-n","monitoring","3000:80"],
        ["kubectl","port-forward","svc/prometheus-server","9090:80"],
        ["kubectl","port-forward","svc/prometheus-alertmanager","9093:9093"]

    ]

    for command in commands:
        subprocess.Popen(command)
    print("All kubernetes ports are forwarded")


if __name__=="__main__":
    observability_services()
    app.run(debug=True,host="0.0.0.0",port=5000)
