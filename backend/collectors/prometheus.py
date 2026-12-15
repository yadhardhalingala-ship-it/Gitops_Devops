
import os
import time
import requests

# =====================================================
# 1. CONFIGURATION
# =====================================================

PROMETHEUS_URL = os.getenv(
    "PROMETHEUS_URL",
    "http://127.0.0.1:9090"
).rstrip("/")

ALERTMANAGER_URL = os.getenv(
    "ALERTMANAGER_URL",
    "http://127.0.0.1:9093"
).rstrip("/")

LOKI_URL = os.getenv(
    "LOKI_URL",
    "http://127.0.0.1:3100"
).rstrip("/")

TIMEOUT = 15


# =====================================================
# 2. COMMON API REQUEST
# =====================================================

def get_api_response(url, params=None):

    try:
        response = requests.get(
            url,
            params=params,
            headers={"Accept": "application/json"},
            timeout=TIMEOUT
        )

        response.raise_for_status()

        if not response.text.strip():
            raise RuntimeError("API returned an empty response")

        return response.json()

    except requests.RequestException as error:
        raise RuntimeError(
            f"Connection failed: {error}"
        ) from error

    except ValueError as error:
        raise RuntimeError(
            f"Invalid JSON response from {url}: "
            f"{response.text[:300]}"
        ) from error


# =====================================================
# 3. PROMETHEUS INSTANT QUERY
# =====================================================

def query_prometheus(query):

    url = f"{PROMETHEUS_URL}/api/v1/query"

    result = get_api_response(
        url,
        params={"query": query}
    )

    if result.get("status") != "success":
        raise RuntimeError("Prometheus query unsuccessful")

    return result["data"]["result"]


# =====================================================
# 4. PROMETHEUS RANGE QUERY
# =====================================================

def query_prometheus_range(
    query,
    duration=1800,
    step="60s"
):

    end_time = time.time()
    start_time = end_time - duration

    url = f"{PROMETHEUS_URL}/api/v1/query_range"

    params = {
        "query": query,
        "start": start_time,
        "end": end_time,
        "step": step
    }

    result = get_api_response(url, params)

    if result.get("status") != "success":
        raise RuntimeError("Prometheus range query unsuccessful")

    return result["data"]["result"]


# =====================================================
# 5. CPU HISTORY
# =====================================================

def get_cpu_history():

    query = """
    100 * (
        1 - avg by (instance) (
            rate(node_cpu_seconds_total{mode="idle"}[5m])
        )
    )
    """

    return query_prometheus_range(query)


# =====================================================
# 6. MEMORY HISTORY
# =====================================================

def get_memory_history():

    query = """
    100 * (
        1 - (
            node_memory_MemAvailable_bytes
            /
            node_memory_MemTotal_bytes
        )
    )
    """

    return query_prometheus_range(query)


# =====================================================
# 7. POD HEALTH DISTRIBUTION
# =====================================================

def get_pod_health():

    query = """
    sum by (phase) (
        kube_pod_status_phase == 1
    )
    """

    results = query_prometheus(query)

    return {
        item["metric"].get("phase", "Unknown"):
        float(item["value"][1])
        for item in results
    }


# =====================================================
# 8. NODE HEALTH DISTRIBUTION
# =====================================================

def get_node_health():

    ready_query = """
    sum(
        kube_node_status_condition{
            condition="Ready",
            status="true"
        } == 1
    )
    """

    not_ready_query = """
    sum(
        kube_node_status_condition{
            condition="Ready",
            status="false"
        } == 1
    )
    """

    ready = query_prometheus(ready_query)
    not_ready = query_prometheus(not_ready_query)

    return {
        "Ready": float(ready[0]["value"][1]) if ready else 0,
        "NotReady": float(not_ready[0]["value"][1]) if not_ready else 0
    }


# =====================================================
# 9. CONTAINER RESTART TREND
# =====================================================

def get_container_restart_history():

    query = """
    sum by (namespace, pod) (
        increase(
            kube_pod_container_status_restarts_total[5m]
        )
    )
    """

    return query_prometheus_range(query)


# =====================================================
# 10. ALERTMANAGER ALERTS
# =====================================================

def get_alert_overview():

    url = f"{ALERTMANAGER_URL}/api/v2/alerts"

    alerts = get_api_response(url)

    result = []

    for alert in alerts:

        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})

        result.append({
            "alert": labels.get("alertname", "Unknown"),
            "state": alert.get("status", {}).get("state", "unknown"),
            "severity": labels.get("severity", "unknown"),
            "resource": (
                labels.get("pod")
                or labels.get("instance")
                or labels.get("node")
                or labels.get("namespace")
                or "Unknown"
            ),
            "description": annotations.get(
                "description",
                annotations.get("summary", "")
            ),
            "starts_at": alert.get("startsAt")
        })

    return result


# =====================================================
# 11. LOKI LOGS
# =====================================================

def get_recent_logs(
    duration=3600,
    limit=100
):

    url = f"{LOKI_URL}/loki/api/v1/query_range"

    end_time = time.time_ns()
    start_time = end_time - duration * 1_000_000_000

    query = os.getenv(
        "LOKI_QUERY",
        '{namespace=~".+"}'
    )

    params = {
        "query": query,
        "start": start_time,
        "end": end_time,
        "limit": limit,
        "direction": "BACKWARD"
    }

    result = get_api_response(url, params)

    if result.get("status") != "success":
        raise RuntimeError("Loki query unsuccessful")

    logs = []

    for stream in result.get("data", {}).get("result", []):

        labels = stream.get("stream", {})

        for timestamp, message in stream.get("values", []):

            logs.append({
                "timestamp": timestamp,
                "level": (
                    labels.get("level")
                    or labels.get("severity")
                    or "INFO"
                ),
                "namespace": labels.get("namespace", "Unknown"),
                "pod": labels.get("pod", "Unknown"),
                "message": message
            })

    return logs


# =====================================================
# 12. INTEGRATION HEALTH
# =====================================================

def check_integration(name, url):

    try:
        response = requests.get(
            url,
            timeout=TIMEOUT
        )

        response.raise_for_status()

        return {
            "name": name,
            "connected": True,
            "status": "Connected"
        }

    except requests.RequestException as error:

        return {
            "name": name,
            "connected": False,
            "status": "Disconnected",
            "error": str(error)
        }


def get_integration_status():

    return [
        check_integration(
            "Prometheus",
            f"{PROMETHEUS_URL}/-/healthy"
        ),
        check_integration(
            "Alertmanager",
            f"{ALERTMANAGER_URL}/-/healthy"
        ),
        check_integration(
            "Loki",
            f"{LOKI_URL}/ready"
        )
    ]


# =====================================================
# 13. COMPLETE OBSERVABILITY DATA
# =====================================================

def collect_section(function):

    try:
        return {
            "success": True,
            "data": function()
        }

    except Exception as error:
        return {
            "success": False,
            "error": str(error),
            "data": []
        }


def get_observability_data():

    return {
        "cpu": collect_section(get_cpu_history),
        "memory": collect_section(get_memory_history),
        "pods": collect_section(get_pod_health),
        "nodes": collect_section(get_node_health),
        "restarts": collect_section(get_container_restart_history),
        "alerts": collect_section(get_alert_overview),
        "logs": collect_section(get_recent_logs),
        "integrations": get_integration_status()
    }


# =====================================================
# 14. TEST
# =====================================================

if __name__ == "__main__":

    import json

    data = get_observability_data()

    print(json.dumps(data, indent=4))
