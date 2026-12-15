# AIOps Nexus — Pod Restart Knowledge Base

## 1. Overview

A Kubernetes Pod restart occurs when a container inside a Pod terminates and Kubernetes restarts it according to its restart policy.

A high restart count is an operational symptom, not necessarily the root cause.

AIOps Nexus uses Kubernetes metadata, container logs, events, monitoring alerts and Ansible execution results to investigate Pod Restart incidents.

## 2. Kubernetes Components

- **Pod:** Smallest deployable Kubernetes unit.
- **Container:** Runs the application inside a Pod.
- **Kubelet:** Manages containers on the worker node.
- **Container Runtime:** Runs containers, for example containerd.
- **Deployment:** Maintains the desired number of application replicas.
- **ReplicaSet:** Ensures the required number of Pod replicas.
- **Restart Policy:** Defines whether containers are restarted after termination.

## 3. Common Symptoms

- Increasing container restart count.
- CrashLoopBackOff status.
- Error status.
- OOMKilled termination reason.
- Liveness probe failures.
- Application process exits unexpectedly.
- Container repeatedly starts and terminates.

**Important:** CrashLoopBackOff is a Kubernetes waiting condition indicating repeated container failures and increasing restart delays. It is not itself the root cause.

## 4. Common Root Causes

### 4.1 Application Crash

The application process exits unexpectedly due to an exception, configuration issue or application defect.

Evidence:
- Previous container logs.
- Container termination reason.
- Exit code.
- Application error messages.

### 4.2 OOMKilled

The container exceeds its memory limit and is terminated by the system.

Evidence:
- Container last termination reason: OOMKilled.
- Exit code commonly 137.
- Memory usage and configured memory limit.

Exit code 137 alone does not prove OOMKilled.

### 4.3 Liveness Probe Failure

Kubernetes restarts a container when its liveness probe repeatedly fails.

Evidence:
- Liveness probe configuration.
- Unhealthy probe events.
- Application health endpoint failures.

### 4.4 Startup Probe Failure

The application does not become healthy within the startup probe's configured limits.

Evidence:
- Startup probe failure events.
- Probe configuration.
- Application startup logs.

### 4.5 External Dependency Failure

The application fails because a dependency such as a database, API or message broker is unavailable.

Evidence:
- Connection timeout messages.
- DNS resolution errors.
- Authentication failures.
- Dependency connectivity errors.

## 5. Common Container Exit Codes

| Exit Code | Meaning |
|---|---|
| 0 | Successful termination |
| 1 | General application error |
| 2 | Incorrect application usage |
| 126 | Command cannot be executed |
| 127 | Command not found |
| 137 | Process terminated with SIGKILL |
| 139 | Segmentation fault |
| 143 | Process terminated with SIGTERM |

Exit codes are supporting evidence. They must be correlated with container state, logs and Kubernetes events.

## 6. Kubernetes Troubleshooting Commands

### Check Pods

```bash
kubectl get pods -A
kubectl get pods -n <namespace> -o wide
```

### Inspect Pod Details

```bash
kubectl describe pod <pod_name> -n <namespace>
```

### Check Current Container Logs

```bash
kubectl logs <pod_name> -n <namespace>
```

### Check Previous Container Logs

```bash
kubectl logs <pod_name> -n <namespace> --previous
```

### Check Kubernetes Events

```bash
kubectl get events -n <namespace> --sort-by='.lastTimestamp'
```

### Check Resource Usage

```bash
kubectl top pod <pod_name> -n <namespace>
```

### Inspect Pod YAML

```bash
kubectl get pod <pod_name> -n <namespace> -o yaml
```

### Check Restart Counts

```bash
kubectl get pods -n <namespace> \
-o custom-columns='NAME:.metadata.name,STATUS:.status.phase,RESTARTS:.status.containerStatuses[*].restartCount'
```

## 7. Root Cause Investigation Procedure

1. Identify the affected Pod and namespace.
2. Retrieve container restart count.
3. Inspect the current and last container state.
4. Retrieve previous container logs.
5. Inspect Kubernetes events.
6. Check exit code and termination reason.
7. Review resource limits and probe configuration.
8. Identify external dependency failures where relevant.
9. Correlate all available evidence.
10. Classify the root cause as confirmed, probable or unknown.

Do not identify a root cause using restart count alone.

## 8. Remediation Procedures

### Application Crash

- Inspect the application exception.
- Validate application configuration.
- Check missing environment variables and dependencies.
- Escalate application defects to the application owner.
- Restart only after the underlying issue is addressed.

### OOMKilled

- Review memory requests and limits.
- Inspect application memory usage.
- Investigate possible memory leaks.
- Adjust resource limits only after capacity review and approval.

### Probe Failure

- Validate probe endpoint and port.
- Check probe timing and thresholds.
- Confirm application startup and health-check behavior.
- Change probe configuration only after validation.

### External Dependency Failure

- Validate dependency availability.
- Check DNS and network connectivity.
- Check credentials and connection configuration.
- Escalate dependency outages to the responsible team.

## 9. Ansible Playbook Mapping

AIOps Nexus uses existing Ansible automation playbooks.

| Incident Type | Candidate Playbook |
|---|---|
| Pod Restart | pod_restart.yaml |
| OOMKilled | memory.yaml |
| High CPU | cpu.yaml |
| CrashLoopBackOff | crashloopback.yaml |

The playbook must be selected using validated incident metadata and evidence.

A restart should not be treated as the default fix for every Pod Restart incident.

Automation must use approved actions, validated inputs and appropriate permissions.

## 10. Post-Remediation Verification

After remediation, collect:

- Pod status.
- Container restart count.
- Last termination reason.
- Container readiness.
- Application logs.
- Kubernetes events.
- Resource usage where available.

Success criteria:

1. Pod reaches the expected Running state.
2. Containers become Ready.
3. Restart count does not continue increasing during the verification window.
4. Application health checks succeed.
5. No new related failure events appear.

If verification fails, mark remediation unsuccessful and escalate the incident.

## 11. Prevention

- Configure suitable resource requests and limits.
- Implement appropriate startup, readiness and liveness probes.
- Monitor restart counts.
- Monitor application logs and Kubernetes events.
- Use graceful shutdown handling.
- Monitor external dependencies.
- Review application memory and CPU usage.
- Maintain tested remediation playbooks.

## 12. AI Analysis Guidelines

The AI component of AIOps Nexus must:

1. Understand the incident metadata.
2. Retrieve relevant technical knowledge from this document.
3. Correlate restart count, termination reason, exit code, logs and events.
4. Identify confirmed and possible root causes separately.
5. Explain the evidence supporting its analysis.
6. Identify missing diagnostic information.
7. Recommend only relevant approved remediation.
8. Evaluate Ansible execution results.
9. Verify the post-remediation Kubernetes state.
10. Generate a structured incident analysis for ServiceNow.

### AI Safety Rules

- Never assume restart count identifies the root cause.
- Never treat exit code 137 as definitive proof of OOMKilled.
- Never invent missing logs, events or metrics.
- Never execute arbitrary commands generated by an LLM.
- Require approval for risky remediation.
- Escalate when evidence is insufficient.

## 13. Expected AI Analysis Output

The AI analysis should contain:

- Incident ID
- Alert name
- Affected Pod
- Namespace
- Restart count
- Observed symptoms
- Evidence collected
- Confirmed root cause
- Possible root causes
- Missing diagnostic information
- Recommended remediation
- Selected approved playbook
- Ansible execution status
- Post-remediation verification
- Final incident assessment

## 14. Example Incident

Incident ID: INC0010005

Alert: Pod_restart_count_Alert

Issue Type: PodRestart

Pod: nginx-6984584f67-4t9pg

Namespace: default

Restart Count: 35

Severity: Warning

Initial assessment:

A high restart count indicates repeated container restarts. The root cause cannot be confirmed until container termination details, previous logs and Kubernetes events are examined.

The AI system must retrieve the relevant troubleshooting guidance and analyze the actual incident evidence before recommending remediation.
