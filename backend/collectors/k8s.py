
from kubernetes import client
from kubernetes.config import load_kube_config


def get_kubernetes_data():

    try:
        # ----------------------------------
        # 1. Connect to Kubernetes
        # ----------------------------------

        load_kube_config()

        v1 = client.CoreV1Api()
        metrics_api = client.CustomObjectsApi()

        print("Connected to Kubernetes successfully")

        # ----------------------------------
        # 2. Fetch Nodes
        # ----------------------------------

        node_response = v1.list_node()

        # ----------------------------------
        # 3. Fetch All Pods
        # ----------------------------------

        pod_response = v1.list_pod_for_all_namespaces()

        # ----------------------------------
        # 4. Fetch Node Metrics
        # ----------------------------------

        node_metrics = {}

        try:
            metrics = metrics_api.list_cluster_custom_object(
                group="metrics.k8s.io",
                version="v1beta1",
                plural="nodes"
            )

            for item in metrics.get("items", []):

                node_name = item["metadata"]["name"]

                cpu = item["usage"]["cpu"]
                memory = item["usage"]["memory"]

                node_metrics[node_name] = {
                    "cpu": cpu,
                    "memory": memory
                }

        except Exception as e:
            print("Node metrics unavailable:", str(e))

        # ----------------------------------
        # 5. Process Node Information
        # ----------------------------------

        nodes = []

        ready_nodes = 0

        for node in node_response.items:

            name = node.metadata.name

            status = "NotReady"

            for condition in node.status.conditions or []:

                if condition.type == "Ready":
                    status = (
                        "Ready"
                        if condition.status == "True"
                        else "NotReady"
                    )

                    break

            if status == "Ready":
                ready_nodes += 1

            cpu_percent = 0
            memory_percent = 0

            metrics = node_metrics.get(name)

            if metrics:

                # Convert Kubernetes CPU quantities to millicores
                cpu_raw = metrics["cpu"]

                if cpu_raw.endswith("n"):
                    cpu_millicores = float(cpu_raw[:-1]) / 1_000_000

                elif cpu_raw.endswith("u"):
                    cpu_millicores = float(cpu_raw[:-1]) / 1_000

                elif cpu_raw.endswith("m"):
                    cpu_millicores = float(cpu_raw[:-1])

                else:
                    cpu_millicores = float(cpu_raw) * 1000

                # Convert memory quantity to bytes
                memory_raw = metrics["memory"]

                if memory_raw.endswith("Ki"):
                    memory_bytes = float(memory_raw[:-2]) * 1024

                elif memory_raw.endswith("Mi"):
                    memory_bytes = float(memory_raw[:-2]) * 1024 ** 2

                elif memory_raw.endswith("Gi"):
                    memory_bytes = float(memory_raw[:-2]) * 1024 ** 3

                elif memory_raw.endswith("Ti"):
                    memory_bytes = float(memory_raw[:-2]) * 1024 ** 4

                else:
                    memory_bytes = float(memory_raw)

                capacity_cpu = node.status.capacity.get("cpu", "0")
                capacity_memory = node.status.capacity.get("memory", "0")

                cpu_capacity = float(capacity_cpu) * 1000

                if capacity_memory.endswith("Ki"):
                    memory_capacity = float(capacity_memory[:-2]) * 1024
                elif capacity_memory.endswith("Mi"):
                    memory_capacity = float(capacity_memory[:-2]) * 1024 ** 2
                elif capacity_memory.endswith("Gi"):
                    memory_capacity = float(capacity_memory[:-2]) * 1024 ** 3
                else:
                    memory_capacity = float(capacity_memory)

                if cpu_capacity:
                    cpu_percent = round(
                        cpu_millicores / cpu_capacity * 100, 2
                    )

                if memory_capacity:
                    memory_percent = round(
                        memory_bytes / memory_capacity * 100, 2
                    )

            node_pod_count = sum(
                1 for pod in pod_response.items
                if pod.spec.node_name == name
            )

            nodes.append({
                "n": name,
                "st": status,
                "cpu": cpu_percent,
                "mem": memory_percent,
                "pods": node_pod_count
            })

        # ----------------------------------
        # 6. Process All Pod Information
        # ----------------------------------

        pods = []

        running_pods = 0
        failed_pods = 0

        for pod in pod_response.items:

            name = pod.metadata.name
            namespace = pod.metadata.namespace
            node = pod.spec.node_name
            status = pod.status.phase or "Unknown"

            restart_count = 0
            has_crash = False

            container_statuses = pod.status.container_statuses or []

            for container in container_statuses:

                restart_count += container.restart_count

                state = container.state

                if state.waiting and state.waiting.reason == "CrashLoopBackOff":
                    has_crash = True

            # Count running pods and failed/crashing workloads
            if status == "Running":
                running_pods += 1

            if status == "Failed" or has_crash:
                failed_pods += 1

            # Preserve the actual phase, but expose crash state clearly
            display_status = (
                "CrashLoopBackOff" if has_crash else status
            )

            pods.append({
                "n": name,
                "ns": namespace,
                "st": display_status,
                "rs": restart_count,
                "node": node
            })

        # ----------------------------------
        # 7. Build Final Response
        # ----------------------------------

        return {
            "success": True,

            "summary": {
                "total_nodes": len(nodes),
                "ready_nodes": ready_nodes,
                "running_pods": running_pods,
                "failed_pods": failed_pods
            },

            "nodes": nodes,
            "pods": pods
        }

    except Exception as e:

        print("Kubernetes collection failed:", str(e))

        return {
            "success": False,
            "error": str(e),
            "summary": {
                "total_nodes": 0,
                "ready_nodes": 0,
                "running_pods": 0,
                "failed_pods": 0
            },
            "nodes": [],
            "pods": []
        }


# ----------------------------------
# 8. Test Collector Independently
# ----------------------------------

if __name__ == "__main__":

    import json

    result = get_kubernetes_data()

    print(json.dumps(result, indent=4))
