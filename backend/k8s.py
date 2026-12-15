
from kubernetes import client, config
from kubernetes.config.config_exception import ConfigException
from datetime import datetime, timezone


# ==========================================================
# 1. KUBERNETES CONNECTION
# ==========================================================

_clients = None


def get_kubernetes_clients():

    global _clients

    if _clients is not None:
        return _clients

    try:
        # Connect using kubeconfig (Codespaces/local environment)
        config.load_kube_config()

    except ConfigException:
        # Fallback when running inside a Kubernetes pod
        config.load_incluster_config()

    core_api = client.CoreV1Api()
    apps_api = client.AppsV1Api()
    custom_api = client.CustomObjectsApi()

    _clients = {
        "core": core_api,
        "apps": apps_api,
        "custom": custom_api
    }

    return _clients


# ==========================================================
# HELPER: FETCH METRICS
# ==========================================================

def get_pod_metrics():

    clients = get_kubernetes_clients()

    try:
        result = clients["custom"].list_cluster_custom_object(
            group="metrics.k8s.io",
            version="v1beta1",
            plural="pods"
        )

        metrics = {}

        for item in result.get("items", []):

            key = (
                item["metadata"]["namespace"],
                item["metadata"]["name"]
            )

            total_cpu = 0
            total_memory = 0

            for container in item.get("containers", []):

                resources = container.get("usage", {})

                total_cpu += cpu_to_millicores(
                    resources.get("cpu", "0")
                )

                total_memory += memory_to_bytes(
                    resources.get("memory", "0")
                )

            metrics[key] = {
                "cpu": f"{total_cpu}m",
                "memory": format_memory(total_memory)
            }

        return metrics, None

    except Exception as error:
        return {}, str(error)


def get_node_metrics():

    clients = get_kubernetes_clients()

    try:
        result = clients["custom"].list_cluster_custom_object(
            group="metrics.k8s.io",
            version="v1beta1",
            plural="nodes"
        )

        metrics = {}

        for item in result.get("items", []):

            usage = item.get("usage", {})

            metrics[item["metadata"]["name"]] = {
                "cpu": usage.get("cpu"),
                "memory": usage.get("memory")
            }

        return metrics, None

    except Exception as error:
        return {}, str(error)


# ==========================================================
# HELPERS: RESOURCE QUANTITY CONVERSION
# ==========================================================

def cpu_to_millicores(value):

    value = str(value)

    if value.endswith("n"):
        return int(float(value[:-1]) / 1_000_000)

    if value.endswith("u"):
        return int(float(value[:-1]) / 1_000)

    if value.endswith("m"):
        return int(float(value[:-1]))

    return int(float(value) * 1000)


def memory_to_bytes(value):

    value = str(value)

    units = {
        "Ki": 1024,
        "Mi": 1024 ** 2,
        "Gi": 1024 ** 3,
        "Ti": 1024 ** 4,
        "K": 1000,
        "M": 1000 ** 2,
        "G": 1000 ** 3,
        "T": 1000 ** 4
    }

    for unit, multiplier in units.items():

        if value.endswith(unit):
            return int(float(value[:-len(unit)]) * multiplier)

    return int(float(value))


def format_memory(value):

    if value >= 1024 ** 3:
        return f"{value / (1024 ** 3):.2f}Gi"

    if value >= 1024 ** 2:
        return f"{value / (1024 ** 2):.2f}Mi"

    return f"{value / 1024:.2f}Ki"


# ==========================================================
# 2. FETCH ALL PODS
# ==========================================================

def get_pods():

    try:
        clients = get_kubernetes_clients()

        result = clients["core"].list_pod_for_all_namespaces()

        metrics, metrics_error = get_pod_metrics()

        pod_data = []

        for pod in result.items:

            namespace = pod.metadata.namespace
            name = pod.metadata.name

            statuses = pod.status.container_statuses or []

            restart_count = sum(
                container.restart_count
                for container in statuses
            )

            ready_containers = sum(
                1 for container in statuses
                if container.ready
            )

            total_containers = len(pod.spec.containers or [])

            waiting_reasons = []

            for container in statuses:

                state = container.state

                if state and state.waiting and state.waiting.reason:
                    waiting_reasons.append(state.waiting.reason)

            if waiting_reasons:
                health_status = waiting_reasons[0]

            elif pod.status.phase == "Running" and (
                ready_containers == total_containers
            ):
                health_status = "Healthy"

            elif pod.status.phase == "Succeeded":
                health_status = "Completed"

            else:
                health_status = pod.status.phase or "Unknown"

            pod_metric = metrics.get(
                (namespace, name),
                {}
            )

            pod_data.append({

                "name": name,
                "namespace": namespace,
                "status": pod.status.phase,
                "health": health_status,
                "ready": f"{ready_containers}/{total_containers}",
                "ready_containers": ready_containers,
                "total_containers": total_containers,
                "restart_count": restart_count,
                "pod_ip": pod.status.pod_ip,
                "node": pod.spec.node_name,
                "cpu": pod_metric.get("cpu"),
                "memory": pod_metric.get("memory"),
                "created_at": (
                    pod.metadata.creation_timestamp.isoformat()
                    if pod.metadata.creation_timestamp else None
                )

            })

        return {
            "success": True,
            "total": len(pod_data),
            "pods": pod_data,
            "metrics_available": metrics_error is None,
            "metrics_error": metrics_error
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error),
            "pods": [],
            "total": 0
        }


# ==========================================================
# 3. FETCH NODES AND NODE METRICS
# ==========================================================

def get_nodes():

    try:
        clients = get_kubernetes_clients()

        result = clients["core"].list_node()

        metrics, metrics_error = get_node_metrics()

        node_data = []

        for node in result.items:

            conditions = node.status.conditions or []

            ready_condition = next(
                (
                    condition.status
                    for condition in conditions
                    if condition.type == "Ready"
                ),
                "Unknown"
            )

            node_metric = metrics.get(
                node.metadata.name,
                {}
            )

            node_data.append({

                "name": node.metadata.name,

                "status": (
                    "Ready"
                    if ready_condition == "True"
                    else "NotReady"
                ),

                "roles": list(
                    node.metadata.labels.get(
                        "kubernetes.io/role", ""
                    ) for _ in [0]
                ),

                "kubelet_version": node.status.node_info.kubelet_version,

                "os_image": node.status.node_info.os_image,

                "cpu_capacity": node.status.capacity.get("cpu"),

                "memory_capacity": node.status.capacity.get("memory"),

                "cpu_allocatable": node.status.allocatable.get("cpu"),

                "memory_allocatable": node.status.allocatable.get("memory"),

                "cpu_usage": node_metric.get("cpu"),

                "memory_usage": node_metric.get("memory")

            })

        return {
            "success": True,
            "total": len(node_data),
            "nodes": node_data,
            "metrics_available": metrics_error is None,
            "metrics_error": metrics_error
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error),
            "nodes": [],
            "total": 0
        }


# ==========================================================
# 4. FETCH NAMESPACES
# ==========================================================

def get_namespaces():

    try:
        clients = get_kubernetes_clients()

        result = clients["core"].list_namespace()

        namespace_data = []

        for namespace in result.items:

            namespace_data.append({

                "name": namespace.metadata.name,

                "status": namespace.status.phase,

                "created_at": (
                    namespace.metadata.creation_timestamp.isoformat()
                    if namespace.metadata.creation_timestamp else None
                )

            })

        return {
            "success": True,
            "total": len(namespace_data),
            "namespaces": namespace_data
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error),
            "namespaces": [],
            "total": 0
        }


# ==========================================================
# 5. FETCH DEPLOYMENTS
# ==========================================================

def get_deployments():

    try:
        clients = get_kubernetes_clients()

        result = clients["apps"].list_deployment_for_all_namespaces()

        deployment_data = []

        for deployment in result.items:

            desired = deployment.spec.replicas or 0
            ready = deployment.status.ready_replicas or 0
            available = deployment.status.available_replicas or 0
            updated = deployment.status.updated_replicas or 0

            deployment_data.append({

                "name": deployment.metadata.name,

                "namespace": deployment.metadata.namespace,

                "desired_replicas": desired,

                "ready_replicas": ready,

                "available_replicas": available,

                "updated_replicas": updated,

                "health": (
                    "Healthy"
                    if ready == desired and available == desired
                    else "Degraded"
                ),

                "created_at": (
                    deployment.metadata.creation_timestamp.isoformat()
                    if deployment.metadata.creation_timestamp else None
                )

            })

        return {
            "success": True,
            "total": len(deployment_data),
            "deployments": deployment_data
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error),
            "deployments": [],
            "total": 0
        }


# ==========================================================
# 6. FETCH WARNING EVENTS
# ==========================================================

def get_events():

    try:
        clients = get_kubernetes_clients()

        result = clients["core"].list_event_for_all_namespaces()

        event_data = []

        for event in result.items:

            if event.type != "Warning":
                continue

            event_time = (
                event.event_time
                or event.last_timestamp
                or event.first_timestamp
                or event.metadata.creation_timestamp
            )

            event_data.append({

                "name": event.metadata.name,

                "namespace": event.metadata.namespace,

                "type": event.type,

                "reason": event.reason,

                "message": event.message,

                "object_kind": (
                    event.involved_object.kind
                    if event.involved_object else None
                ),

                "object_name": (
                    event.involved_object.name
                    if event.involved_object else None
                ),

                "count": event.count,

                "last_seen": (
                    event_time.isoformat()
                    if event_time else None
                )

            })

        event_data.sort(
            key=lambda item: item["last_seen"] or "",
            reverse=True
        )

        return {
            "success": True,
            "total": len(event_data),
            "events": event_data
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error),
            "events": [],
            "total": 0
        }


# ==========================================================
# 7. CLUSTER OVERVIEW
# ==========================================================

def get_cluster_overview():

    try:
        pods_result = get_pods()
        nodes_result = get_nodes()
        namespaces_result = get_namespaces()
        deployments_result = get_deployments()
        events_result = get_events()

        if not pods_result["success"] or not nodes_result["success"]:
            return {
                "success": False,
                "error": "Unable to retrieve essential cluster information",
                "pods_error": pods_result.get("error"),
                "nodes_error": nodes_result.get("error")
            }

        pods = pods_result["pods"]
        nodes = nodes_result["nodes"]

        running = sum(
            1 for pod in pods
            if pod["status"] == "Running"
        )

        pending = sum(
            1 for pod in pods
            if pod["status"] == "Pending"
        )

        failed = sum(
            1 for pod in pods
            if pod["status"] == "Failed"
        )

        unhealthy = sum(
            1 for pod in pods
            if pod["health"] not in ("Healthy", "Completed")
        )

        ready_nodes = sum(
            1 for node in nodes
            if node["status"] == "Ready"
        )

        return {

            "success": True,

            "cluster": {
                "health": (
                    "Healthy"
                    if ready_nodes == len(nodes) and unhealthy == 0
                    else "Degraded"
                )
            },

            "summary": {

                "total_pods": len(pods),

                "running_pods": running,

                "pending_pods": pending,

                "failed_pods": failed,

                "unhealthy_pods": unhealthy,

                "total_nodes": len(nodes),

                "ready_nodes": ready_nodes,

                "total_namespaces": namespaces_result.get("total", 0),

                "total_deployments": deployments_result.get("total", 0),

                "warning_events": events_result.get("total", 0)

            },

            "metrics_available": (
                pods_result.get("metrics_available", False)
                and nodes_result.get("metrics_available", False)
            ),

            "generated_at": datetime.now(timezone.utc).isoformat()

        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error)
        }


# ==========================================================
# 8. LOCAL TEST
# ==========================================================

if __name__ == "__main__":

    print("\n========== KUBERNETES CLUSTER OVERVIEW ==========")
    print(get_cluster_overview())

    print("\n========== PODS ==========")
    print(get_pods())

    print("\n========== NODES ==========")
    print(get_nodes())

    print("\n========== NAMESPACES ==========")
    print(get_namespaces())

    print("\n========== DEPLOYMENTS ==========")
    print(get_deployments())

    print("\n========== WARNING EVENTS ==========")
    print(get_events())
