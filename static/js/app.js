/* =========================================================
   AIOPS NEXUS — FRONTEND APPLICATION
   Live integration: Kubernetes via Flask API
========================================================= */

(() => {
    "use strict";

    // =====================================================
    // 1. APPLICATION DATA
    // =====================================================

    const M = window.MOCK || {};

    let nodes = [];
    let pods = [];
    let k8s_summary = {};

    let kubernetesLoaded = false;
    let kubernetesLoading = false;
    let kubernetesError = null;

    let incidents = [];

    let incidentTotal = 0;
    let openIncidentTotal = 0;
    let awsPlaybooks = [];
    let awsPlaybooksLoading = false;
    let awsPlaybooksError = null;
    let incidentsLoading = false;
    let incidentsError = null;
    // Observability metrics state
    let observabilityMetrics = {
        cpu: [],
        memory: [],
        pods: {},
        nodes: {},
        restarts: [],
        alerts: [],
        logs: [],
        integrations: []
    };

    let observabilityMetricsLoaded = false;
    let observabilityMetricsLoading = false;
    let observabilityMetricsError = null;
    let observabilitySectionErrors = {};

    let obsCpuChartInstance = null;
    let obsMemoryChartInstance = null;
    let obsPodChartInstance = null;
    let obsNodeChartInstance = null;
    let obsRestartChartInstance = null;
    let observabilityRefreshTimer = null;
    const activity = M.activity || [];
    const playbooks = M.pbs || [];
    const alerts = M.alerts || [];

    const events = M.events || activity.map(item => [
        "Activity", item[1], "Info", item[0]
    ]);

    // =====================================================
    // 2. DOM REFERENCES
    // =====================================================

    const $ = id => document.getElementById(id);

    const nav = $("nav");
    const view = $("view");
    const crumb = $("crumb");
    const drawer = $("drawer");
    const drawerBody = $("dbody");
    const toastBox = $("toast");

    let currentPage = "overview";
    let charts = [];

    // =====================================================
    // 3. COMMON HELPERS
    // =====================================================

    const number = value =>
        Number(value || 0).toLocaleString();

    const escapeHTML = value =>
        String(value ?? "").replace(/[&<>"']/g, char => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        })[char]);

    function showToast(message) {
        if (!toastBox) return;

        toastBox.textContent = message;
        toastBox.classList.add("show");

        setTimeout(() => {
            toastBox.classList.remove("show");
        }, 2500);
    }

    function statusClass(status) {
        const value = String(status || "").toLowerCase();

        if (
            value.includes("critical") ||
            value.includes("failed") ||
            value.includes("crash") ||
            value.includes("notready")
        ) return "bad";

        if (
            value.includes("warning") ||
            value.includes("pending") ||
            value.includes("progress") ||
            value.includes("high")
        ) return "warn";

        if (
            value.includes("running") ||
            value.includes("ready") ||
            value.includes("resolved") ||
            value.includes("success")
        ) return "ok";

        return "info";
    }

    function pill(status) {
        const safe = escapeHTML(status || "Unknown");

        return `
            <span class="pill ${statusClass(status)}">
                ${safe}
            </span>
        `;
    }

    function card(title, content, subtitle = "") {
        return `
            <div class="card">
                <div class="card-head">
                    <div>
                        <h3>${title}</h3>
                        ${subtitle ? `<small>${subtitle}</small>` : ""}
                    </div>
                </div>
                ${content}
            </div>
        `;
    }

    function table(headers, rows) {
        return `
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            ${headers.map(h => `<th>${h}</th>`).join("")}
                        </tr>
                    </thead>
                    <tbody>
                        ${rows.length
                            ? rows.join("")
                            : `<tr><td colspan="${headers.length}">No records available</td></tr>`
                        }
                    </tbody>
                </table>
            </div>
        `;
    }
    function destroyCharts() {

    charts.forEach(chart => {
        try {
            chart.destroy();
        } catch (_) {}
    });

    charts = [];

    obsCpuChartInstance = null;
    obsMemoryChartInstance = null;
    obsPodChartInstance = null;
    obsNodeChartInstance = null;
    obsRestartChartInstance = null;
}
 function createChart(id, config) {

    const canvas = $(id);

    if (!canvas || typeof Chart === "undefined") return null;

    const chart = new Chart(canvas, config);

    charts.push(chart);

    return chart;
}

    // =====================================================
    // 4. KUBERNETES API INTEGRATION
    // =====================================================

    async function loadKubernetesData() {

        if (kubernetesLoading) return;

        kubernetesLoading = true;
        kubernetesError = null;

        try {

            const response = await fetch("/api/kubernetes", {
                method: "GET",
                headers: {
                    "Accept": "application/json"
                },
                cache: "no-store"
            });

            const data = await response.json();
if (!response.ok || !data.success) {
    throw new Error(
        data.error || `Observability API failed: ${response.status}`
    );
}

            // Update live Kubernetes state

            nodes = Array.isArray(data.nodes)
                ? data.nodes
                : [];

            pods = Array.isArray(data.pods)
                ? data.pods
                : [];

            k8s_summary = data.summary || {};

            kubernetesLoaded = true;

            console.log("Kubernetes Summary:", k8s_summary);
            console.log("Live Nodes:", nodes);
            console.log("Live Pods:", pods);

            renderPage();

            return data;

        } catch (error) {

            kubernetesError = error.message;
            kubernetesLoaded = false;

            console.error("Kubernetes API Error:", error);

            showToast("Unable to load Kubernetes data");

            renderPage();

            return null;

        } finally {

            kubernetesLoading = false;

        }
    }




async function loadIncidents() {

    if (incidentsLoading) return;

    incidentsLoading = true;
    incidentsError = null;

    try {

        const response = await fetch("/api/incidents", {
            method: "GET",
            headers: {
                "Accept": "application/json"
            },
            cache: "no-store"
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(
                data.error || `Incident API failed: ${response.status}`
            );
        }

        // Store live ServiceNow incident records
        incidents = Array.isArray(data.incidents)
            ? data.incidents
            : [];

        // Store counts returned by Flask
        incidentTotal = data.total_incidents ?? incidents.length;
        openIncidentTotal = data.open_incidents ?? 0;

        console.log("Live ServiceNow incidents:", incidents);
        console.log("Total incidents:", incidentTotal);
        console.log("Open incidents:", openIncidentTotal);

    } catch (error) {

        incidentsError = error.message;

        console.error("Incident loading failed:", error);

    } finally {

        incidentsLoading = false;

        // Refresh whichever page is currently visible
        renderPage();
    }
}

// =====================================================
// OBSERVABILITY — PROMETHEUS, ALERTMANAGER AND LOKI
// =====================================================

const OBSERVABILITY_REFRESH_INTERVAL = 60000;

async function loadObservabilityMetrics(force = false) {
    if (observabilityMetricsLoading) return;
    if (observabilityMetricsLoaded && !force) return;

    observabilityMetricsLoading = true;
    observabilityMetricsError = null;
    updateObservabilityStatus("Loading observability data...");

    const refreshButton = $("obs-refresh");
    if (refreshButton) {
        refreshButton.disabled = true;
        refreshButton.textContent = "Refreshing...";
    }

    try {
        const response = await fetch("/api/observability", {
            method: "GET",
            headers: { "Accept": "application/json" },
            cache: "no-store"
        });

        let payload;
        try {
            payload = await response.json();
        } catch (_) {
            throw new Error(`Observability API returned a non-JSON response (HTTP ${response.status}).`);
        }

        if (!response.ok || !payload?.success) {
            throw new Error(payload?.error || `Observability API failed (HTTP ${response.status}).`);
        }

        const result = payload.data || {};
        const sectionNames = ["cpu", "memory", "pods", "nodes", "restarts", "alerts", "logs"];
        observabilitySectionErrors = {};

        sectionNames.forEach(name => {
            const section = result[name];
            if (section?.success === false) {
                observabilitySectionErrors[name] = section.error || "Collector failed";
            }
        });

        // Keep the backend's section data shapes intact.
        observabilityMetrics.cpu = Array.isArray(result.cpu?.data) ? result.cpu.data : [];
        observabilityMetrics.memory = Array.isArray(result.memory?.data) ? result.memory.data : [];
        observabilityMetrics.pods = result.pods?.data && typeof result.pods.data === "object" ? result.pods.data : {};
        observabilityMetrics.nodes = result.nodes?.data && typeof result.nodes.data === "object" ? result.nodes.data : {};
        observabilityMetrics.restarts = Array.isArray(result.restarts?.data) ? result.restarts.data : [];
        observabilityMetrics.alerts = Array.isArray(result.alerts?.data) ? result.alerts.data : [];
        observabilityMetrics.logs = Array.isArray(result.logs?.data) ? result.logs.data : [];
        observabilityMetrics.integrations = Array.isArray(result.integrations) ? result.integrations : [];

        observabilityMetricsLoaded = true;
        console.log("Observability data loaded:", observabilityMetrics);

        if (currentPage === "observability") {
            renderObservabilityContent();
        }
    } catch (error) {
        observabilityMetricsError = error.message || "Unable to load observability data.";
        console.error("Observability metrics error:", error);
        updateObservabilityStatus();
    } finally {
        observabilityMetricsLoading = false;
        const button = $("obs-refresh");
        if (button) {
            button.disabled = false;
            button.textContent = "Refresh Metrics";
        }
        if (currentPage === "observability") updateObservabilityStatus();
    }
}

function convertPrometheusSeries(seriesList) {
    if (!Array.isArray(seriesList) || !seriesList.length) {
        return { labels: [], datasets: [] };
    }

    // Align all series against the union of timestamps. Prometheus series may
    // have missing samples or different timestamp grids.
    const timestamps = [...new Set(seriesList.flatMap(series =>
        (Array.isArray(series.values) ? series.values : [])
            .map(point => Number(point?.[0]))
            .filter(Number.isFinite)
    ))].sort((a, b) => a - b);

    if (!timestamps.length) return { labels: [], datasets: [] };

    const labels = timestamps.map(timestamp =>
        new Date(timestamp * 1000).toLocaleTimeString()
    );

    const datasets = seriesList.map((series, index) => {
        const metric = series.metric || {};
        const valueByTimestamp = new Map(
            (Array.isArray(series.values) ? series.values : []).map(point => [
                Number(point?.[0]),
                Number(point?.[1])
            ])
        );

        const identity = metric.pod
            ? `${metric.namespace || "default"}/${metric.pod}`
            : metric.instance || metric.node || `Series ${index + 1}`;

        return {
            label: identity,
            data: timestamps.map(timestamp => {
                const value = valueByTimestamp.get(timestamp);
                return Number.isFinite(value) ? value : null;
            }),
            borderWidth: 2,
            tension: 0.25,
            pointRadius: 1,
            spanGaps: false,
            fill: false
        };
    });

    return { labels, datasets };
}

function updateOrCreateObservabilityChart(instance, canvasId, config) {
    if (instance && !instance.destroyed) {
        instance.data = config.data;
        instance.options = config.options;
        instance.update();
        return instance;
    }
    return createChart(canvasId, config);
}

function observabilityLineConfig(data, label, max = undefined) {
    return {
        type: "line",
        data,
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            plugins: { legend: { display: data.datasets.length > 1 } },
            scales: {
                x: { ticks: { maxTicksLimit: 10 } },
                y: {
                    beginAtZero: true,
                    ...(max !== undefined ? { max } : {}),
                    title: { display: true, text: label }
                }
            }
        }
    };
}

function setObservabilityChartState(canvasId, emptyId, hasData, message) {
    const canvas = $(canvasId);
    const empty = $(emptyId);

    if (canvas) canvas.style.display = hasData ? "block" : "none";
    if (empty) {
        empty.textContent = hasData ? "" : message;
        empty.style.display = hasData ? "none" : "block";
    }
}

function renderObservabilityCharts() {
    const cpu = convertPrometheusSeries(observabilityMetrics.cpu);


        const memory = convertPrometheusSeries(observabilityMetrics.memory);
    const restarts = convertPrometheusSeries(observabilityMetrics.restarts);

    const cpuAvailable = cpu.labels.length > 0 && !observabilitySectionErrors.cpu;
    setObservabilityChartState(
        "obsCpuChart", "obsCpuEmpty", cpuAvailable,
        observabilitySectionErrors.cpu || "CPU history is not available."
    );
    if (cpuAvailable) {
        obsCpuChartInstance = updateOrCreateObservabilityChart(
            obsCpuChartInstance,
            "obsCpuChart",
            observabilityLineConfig(cpu, "CPU utilization (%)", 100)
        );
    }

    const memoryAvailable = memory.labels.length > 0 && !observabilitySectionErrors.memory;
    setObservabilityChartState(
        "obsMemoryChart", "obsMemoryEmpty", memoryAvailable,
        observabilitySectionErrors.memory || "Memory history is not available."
    );
    if (memoryAvailable) {
        obsMemoryChartInstance = updateOrCreateObservabilityChart(
            obsMemoryChartInstance,
            "obsMemoryChart",
            observabilityLineConfig(memory, "Memory utilization (%)", 100)
        );
    }

    const podEntries = Object.entries(observabilityMetrics.pods || {})
        .filter(([, value]) => Number.isFinite(Number(value)));
    const podsAvailable = podEntries.length > 0 && !observabilitySectionErrors.pods;
    setObservabilityChartState(
        "obsPodChart", "obsPodEmpty", podsAvailable,
        observabilitySectionErrors.pods || "Pod phase metrics are not available."
    );
    if (podsAvailable) {
        obsPodChartInstance = updateOrCreateObservabilityChart(
            obsPodChartInstance,
            "obsPodChart",
            observabilityDoughnutConfig(podEntries, "Pods")
        );
    }

    const nodeEntries = Object.entries(observabilityMetrics.nodes || {})
        .filter(([, value]) => Number.isFinite(Number(value)));
    const nodesAvailable = nodeEntries.length > 0 && !observabilitySectionErrors.nodes;
    setObservabilityChartState(
        "obsNodeChart", "obsNodeEmpty", nodesAvailable,
        observabilitySectionErrors.nodes || "Node readiness metrics are not available."
    );
    if (nodesAvailable) {
        obsNodeChartInstance = updateOrCreateObservabilityChart(
            obsNodeChartInstance,
            "obsNodeChart",
            observabilityDoughnutConfig(nodeEntries, "Nodes")
        );
    }

    const restartsAvailable = restarts.labels.length > 0 && !observabilitySectionErrors.restarts;
    setObservabilityChartState(
        "obsRestartChart", "obsRestartEmpty", restartsAvailable,
        observabilitySectionErrors.restarts || "Restart history is not available."
    );
    if (restartsAvailable) {
        obsRestartChartInstance = updateOrCreateObservabilityChart(
            obsRestartChartInstance,
            "obsRestartChart",
            observabilityLineConfig(restarts, "Container restarts (increase over 5m)")
        );
    }

    renderObservabilityAlerts();
    renderObservabilityLogs();
    renderObservabilityIntegrations();
    updateObservabilityStatus();
}

function observabilityDoughnutConfig(entries, label) {
    return {
        type: "doughnut",
        data: {
            labels: entries.map(([name]) => name),
            datasets: [{
                label,
                data: entries.map(([, value]) => Number(value)),
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: "bottom" } }
        }
    };
}

function showObservabilityEmpty(id, message) {
    const element = $(id);
    if (element) {
        element.textContent = message;
        element.style.display = "block";
    }
}

function formatObservabilityTimestamp(value) {
    if (value === null || value === undefined || value === "") return "—";
    const numeric = Number(value);
    const date = Number.isFinite(numeric)
        ? new Date(numeric > 1e15 ? numeric / 1e6 : numeric > 1e12 ? numeric : numeric * 1000)
        : new Date(value);
    return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
}

function renderObservabilityAlerts() {
    const container = $("obs-alerts");
    if (!container) return;

    const rows = observabilityMetrics.alerts.map(alert => `
        <tr>
            <td>${escapeHTML(alert.alert || "Unknown")}</td>
            <td>${pill(alert.state || "unknown")}</td>
            <td>${pill(alert.severity || "unknown")}</td>
            <td>${escapeHTML(alert.resource || "Unknown")}</td>
            <td>${escapeHTML(alert.description || "—")}</td>
            <td>${escapeHTML(formatObservabilityTimestamp(alert.starts_at))}</td>
        </tr>
    `);

    container.innerHTML = observabilitySectionErrors.alerts
        ? `<p class="muted">Alertmanager unavailable: ${escapeHTML(observabilitySectionErrors.alerts)}</p>`
        : table(["Alert", "State", "Severity", "Resource", "Description", "Started"], rows);
}

function renderObservabilityLogs() {
    const container = $("obs-logs");
    if (!container) return;

    if (observabilitySectionErrors.logs) {
        container.innerHTML = `<p class="muted">Loki unavailable: ${escapeHTML(observabilitySectionErrors.logs)}</p>`;
        return;
    }

    const rows = observabilityMetrics.logs.map(log => `
        <tr>
            <td>${escapeHTML(formatObservabilityTimestamp(log.timestamp))}</td>
            <td>${pill(log.level || "INFO")}</td>
            <td>${escapeHTML(log.namespace || "Unknown")}</td>
            <td>${escapeHTML(log.pod || "Unknown")}</td>
            <td style="white-space:pre-wrap;word-break:break-word">${escapeHTML(log.message || "")}</td>
        </tr>
    `);

    container.innerHTML = table(["Timestamp", "Level", "Namespace", "Pod", "Message"], rows);
}

function renderObservabilityIntegrations() {
    const container = $("obs-integrations");
    if (!container) return;

    const rows = observabilityMetrics.integrations.map(item => `
        <tr>
            <td>${escapeHTML(item.name || "Unknown")}</td>
            <td>${pill(item.status || (item.connected ? "Connected" : "Disconnected"))}</td>
            <td>${item.connected ? "Available" : escapeHTML(item.error || "Not reachable")}</td>
        </tr>
    `);

    container.innerHTML = table(["Integration", "Status", "Details"], rows);
}

function renderObservabilityContent() {
    renderObservabilityCharts();
}

function updateObservabilityStatus(message) {
    const element = $("obs-metrics-status");
    if (!element) return;

    if (message) {
        element.textContent = message;
        return;
    }

    if (observabilityMetricsLoading) {
        element.textContent = "Loading Prometheus, Alertmanager and Loki data...";
        return;
    }

    if (observabilityMetricsError) {
        element.textContent = `Observability API error: ${observabilityMetricsError}`;
        return;
    }

    const failed = Object.keys(observabilitySectionErrors);
    if (failed.length) {
        element.textContent = `Observability loaded with partial failures: ${failed.join(", ")}. Check individual sections below.`;
        return;
    }

    const connected = observabilityMetrics.integrations.filter(item => item.connected).length;
    const total = observabilityMetrics.integrations.length;
    element.textContent = `Observability data loaded · ${connected}/${total} integrations connected`;
}

function startObservabilityAutoRefresh() {
    if (observabilityRefreshTimer) return;
    observabilityRefreshTimer = setInterval(() => {
        if (currentPage === "observability" && !observabilityMetricsLoading) {
            loadObservabilityMetrics(true);
        }
    }, OBSERVABILITY_REFRESH_INTERVAL);
}

function stopObservabilityAutoRefresh() {
    if (observabilityRefreshTimer) {
        clearInterval(observabilityRefreshTimer);
        observabilityRefreshTimer = null;
    }
}


    // =====================================================
    // 5. NAVIGATION
    // =====================================================

    const navigation = [
        {
            heading: "OPERATIONS",
            items: [
                ["overview", "layout-dashboard", "Overview"],
                ["kubernetes", "boxes", "Kubernetes"],
                ["incidents", "alert-triangle", "Incidents"],
                ["lifecycle", "workflow", "Incident Lifecycle"]
            ]
        },
        {
            heading: "INTELLIGENCE",
            items: [
                ["automation", "workflow", "Automation Center"],
                ["aws", "cloud", "AWS Infrastructure"],
                ["observability", "activity", "Observability"],
                ["activity", "clock", "Activity Timeline"]
            ]
        },
        {
            heading: "SYSTEM",
            items: [
                ["settings", "settings", "Settings"]
            ]
        }
    ];

    function renderNavigation() {

        if (!nav) return;

        nav.innerHTML = navigation.map(group => `
            <div class="nav-group">

                <div class="nav-heading">
                    ${group.heading}
                </div>

                ${group.items.map(item => `
                    <button
                        class="nav-item ${currentPage === item[0] ? "active" : ""}"
                        data-page="${item[0]}"
                        style="
                            width:100%;
                            display:flex;
                            align-items:center;
                            gap:12px;
                            padding:12px 14px;
                            border:0;
                            border-radius:10px;
                            background:${currentPage === item[0] ? "#e9f0ff" : "transparent"};
                            color:${currentPage === item[0] ? "#315fe8" : "#53627a"};
                            font:inherit;
                            text-align:left;
                            cursor:pointer;
                            margin:3px 0;
                        "
                    >
                        <i data-lucide="${item[1]}"></i>
                        <span>${item[2]}</span>
                    </button>
                `).join("")}

            </div>
        `).join("");

        nav.querySelectorAll("[data-page]").forEach(button => {
            button.addEventListener("click", () => {
                navigate(button.dataset.page);
            });
        });

        refreshIcons();
    }

    function navigate(page) {

        if (!pages[page]) page = "overview";

        currentPage = page;

        if (location.hash !== `#${page}`) {
            location.hash = page;
        } else {
            renderPage();
        }
    }

    // =====================================================
    // 6. OVERVIEW DASHBOARD
    // =====================================================

    function overviewPage() {

        const runningPods = Number(
            k8s_summary.running_pods ??
            pods.filter(p => p.st === "Running").length
        );

        const failedPods = Number(
            k8s_summary.failed_pods ??
            pods.filter(p =>
                ["CrashLoopBackOff", "Error", "Failed"].includes(p.st)
            ).length
        );

        const readyNodes = Number(
            k8s_summary.ready_nodes ??
            nodes.filter(n => n.st === "Ready").length
        );

        const totalNodes = Number(
            k8s_summary.total_nodes ?? nodes.length
        );

       const openIncidents = openIncidentTotal;
        const totalIncidents = incidentTotal;

        return `
            <div class="page-title">
                <div>
                    <h2>Overview Dashboard</h2>
                    <p>Monitor your infrastructure and operations from one place.</p>
                </div>
            </div>

            <div class="kpi-grid" style="
                display:grid;
                grid-template-columns:repeat(auto-fit,minmax(180px,1fr));
                gap:16px;
                margin-bottom:22px;
            ">

                ${kpi("Total Nodes", totalNodes, "Server nodes", "server")}

                ${kpi("Running Pods", runningPods, "Healthy workloads", "box")}

                ${kpi("Failed Pods", failedPods, "Require attention", "alert-triangle")}
                ${kpi("Open Incidents", openIncidents, "ServiceNow open incidents", "alert-circle")}

                ${kpi("Ready Nodes", readyNodes, "Cluster availability", "check-circle")}
                ${kpi("Total Incidents", totalIncidents, "ServiceNow incident records", "clipboard-list")}

               ${kpi("Automation Playbooks", awsPlaybooks.length, "Stored in S3", "workflow")}

                ${kpi("Active Alerts", alerts.filter(a =>
                    String(a[1]).toLowerCase() === "firing"
                ).length, "Monitoring alerts", "bell")}

            </div>

            <div style="
                display:grid;
                grid-template-columns:repeat(auto-fit,minmax(300px,1fr));
                gap:18px;
                margin-bottom:20px;
            ">

            </div>

            <div style="
                display:grid;
                grid-template-columns:repeat(auto-fit,minmax(300px,1fr));
                gap:18px;
            ">

                ${card(
                    "Kubernetes Nodes",
                    nodesTable(),
                    "Cluster node health"
                )}

                ${card(
                    "Recent Incidents",
                    incidentTable(incidents.slice(0, 4)),
                    "Latest incident records"
                )}

            </div>
        `;
    }


function kpi(title, value, description, icon) {

    const displayValue =
        value === null || value === undefined || value === ""
            ? "N/A"
            : typeof value === "number" && !Number.isFinite(value)
                ? "N/A"
                : typeof value === "string" && !Number.isNaN(Number(value))
                    ? number(Number(value))
                    : typeof value === "number"
                        ? number(value)
                        : value;

    return `
        <div class="card" style="padding:18px">

            <div style="
                display:flex;
                justify-content:space-between;
                align-items:center
            ">
                <span style="color:#64748b;font-size:13px">
                    ${title}
                </span>

                <i data-lucide="${icon}" style="color:#4778e8"></i>
            </div>

            <h2 style="font-size:28px;margin:12px 0 4px">
                ${displayValue}
            </h2>

            <small style="color:#8491a5">
                ${description}
            </small>

        </div>
    `;
}


    function overviewCharts() {

        const metricPods = pods.filter(p =>
            p.cpu != null && p.mem != null
        ).slice(0, 6);

        if (!metricPods.length) return;

        createChart("cpuChart", {
            type: "bar",
            data: {
                labels: metricPods.map(p =>
                    String(p.n || "Pod").split("-")[0]
                ),
                datasets: [{
                    label: "CPU Usage (millicores)",
                    data: metricPods.map(p => Number(p.cpu) || 0),
                    backgroundColor: "#6488ef",
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: { beginAtZero: true }
                }
            }
        });

        createChart("memoryChart", {
            type: "bar",
                        type: "bar",
            data: {
                labels: metricPods.map(p =>
                    String(p.n || "Pod").split("-")[0]
                ),
                datasets: [{
                    label: "Memory Usage (MiB)",
                    data: metricPods.map(p => Number(p.mem) || 0),
                    backgroundColor: "#35b7a0",
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: { beginAtZero: true }
                }
            }
        });
    }

    // =====================================================
    // 7. KUBERNETES TABLES AND PAGE
    // =====================================================

    function nodesTable() {

        return table(
            ["Node", "Status", "CPU", "Memory", "Pods"],

            nodes.map(n => `
                <tr>
                    <td>${escapeHTML(n.n || "Unknown")}</td>
                    <td>${pill(n.st || "Unknown")}</td>
                    <td>${number(n.cpu)}%</td>
                    <td>${number(n.mem)}%</td>
                    <td>${number(n.pods)}</td>
                </tr>
            `)
        );
    }

    function podsTable(list = pods) {

        return table(
            ["Pod", "Namespace", "Node", "Status", "Restarts"],

            list.map(p => `
                <tr>
                    <td>
                        <button
                            class="text-link"
                            data-pod="${escapeHTML(p.n)}"
                        >
                            ${escapeHTML(p.n || "Unknown")}
                        </button>
                    </td>

                    <td>${escapeHTML(p.ns || "—")}</td>

                    <td>${escapeHTML(p.node || "—")}</td>

                    <td>${pill(p.st || "Unknown")}</td>

                    <td>${number(p.rs)}</td>
                </tr>
            `)
        );
    }

    function kubernetesPage() {

        const totalNodes = Number(
            k8s_summary.total_nodes ?? nodes.length
        );

        const readyNodes = Number(
            k8s_summary.ready_nodes ??
            nodes.filter(n => n.st === "Ready").length
        );

        const runningPods = Number(
            k8s_summary.running_pods ??
            pods.filter(p => p.st === "Running").length
        );

        const failedPods = Number(
            k8s_summary.failed_pods ??
            pods.filter(p =>
                ["CrashLoopBackOff", "Error", "Failed"].includes(p.st)
            ).length
        );

        const connectionMessage = kubernetesLoading
            ? "Loading live Kubernetes data..."
            : kubernetesError
                ? `Kubernetes API unavailable: ${escapeHTML(kubernetesError)}`
                : kubernetesLoaded
                    ? "Connected to Kubernetes · Live cluster data"
                    : "Waiting for Kubernetes data";

        return `
            <div class="page-title">
                <div>
                    <h2>Kubernetes Monitoring</h2>
                    <p>Cluster nodes, workloads and pod health.</p>
                    <small>${connectionMessage}</small>
                </div>
            </div>

            <div class="kpi-grid" style="
                display:grid;
                grid-template-columns:repeat(auto-fit,minmax(180px,1fr));
                gap:16px;
                margin-bottom:22px;
            ">

                ${kpi("Total Nodes", totalNodes, "Server nodes", "server")}

                ${kpi("Running Pods", runningPods, "Healthy workloads", "box")}

                ${kpi("Failed Pods", failedPods, "Require attention", "alert-triangle")}

                ${kpi("Open Incidents", "—", "ServiceNow integration pending", "alert-circle")}

                ${kpi("Ready Nodes", readyNodes, "Cluster availability", "check-circle")}

            </div>

            ${card(
                "Cluster Nodes",
                nodesTable(),
                "Live node readiness and resource utilization"
            )}

            <br>

            ${card(
                "Pod Inventory",
                podsTable(),
                `All namespaces · ${number(pods.length)} pods returned by Kubernetes`
            )}
        `;
    }

    // =====================================================
    // 8. INCIDENT MANAGEMENT
    // =====================================================


function incidentTable(list = incidents) {

    return table(
        ["Incident", "Description", "Severity", "Status", "Source"],

        list.map(i => {

            const incidentId = i.sys_id || i.number || "Unknown";
            const incidentNumber = i.number || incidentId;

            return `
                <tr>
                    <td>
                        <button
                            class="text-link"
                            data-incident="${escapeHTML(incidentId)}"
                        >
                            ${escapeHTML(incidentNumber)}
                        </button>
                    </td>

                    <td>${escapeHTML(i.short_description || "—")}</td>

                    <td>${pill(i.alert_severity || i.priority || "Unknown")}</td>

                    <td>${pill(i.alert_status || i.state || "Unknown")}</td>

                    <td>${escapeHTML(i.source || i.category || "Unknown")}</td>
                </tr>
            `;
        })
    );
}



function incidentsPage() {

    return `
        <div class="page-title">
            <div>
                <h2>Incident Management</h2>
                <p>Live ServiceNow incident records and remediation status.</p>
            </div>
        </div>

        <div class="kpi-grid" style="
            display:grid;
            grid-template-columns:repeat(auto-fit,minmax(180px,1fr));
            gap:16px;
            margin-bottom:22px;
        ">

            ${kpi(
                "Total Incidents",
                incidentTotal,
                "ServiceNow records",
                "clipboard-list"
            )}

            ${kpi(
                "Open Incidents",
                openIncidentTotal,
                "Incidents requiring attention",
                "alert-circle"
            )}

        </div>

        ${incidentsLoading
            ? `<p class="muted">Loading ServiceNow incidents...</p>`
            : ""
        }

        ${incidentsError
            ? `<p class="muted">ServiceNow connection error: ${escapeHTML(incidentsError)}</p>`
            : ""
        }

        ${card(
            "Incident Records",
            incidentTable()
        )}
    `;
}


    // =====================================================
    // 9. INCIDENT LIFECYCLE
    // =====================================================

    function lifecyclePage() {

        const stages = [
            "Grafana Alert",
            "Alertmanager",
            "ServiceNow",
            "Python Processor",
            "Ansible",
            "Evidence Collection",
            "ChromaDB RAG",
            "LangGraph",
            "Gemini AI",
            "ServiceNow Update"
        ];

        return `
            <div class="page-title">
                <div>
                    <h2>Incident Lifecycle</h2>
                    <p>Illustrative incident processing workflow.</p>
                </div>
            </div>

            ${card("AIOps Incident Processing Pipeline", `
                <div style="display:grid;gap:12px">

                    ${stages.map((stage, index) => `
                        <div style="
                            display:flex;
                            align-items:center;
                            gap:14px;
                            padding:14px;
                            background:#f5f8ff;
                            border:1px solid #e3eaf7;
                            border-radius:12px;
                        ">

                            <div style="
                                width:32px;
                                height:32px;
                                border-radius:50%;
                                background:#e2eaff;
                                color:#315fe8;
                                display:grid;
                                place-items:center;
                                font-weight:700;
                            ">
                                ${index + 1}
                            </div>

                            <b>${stage}</b>

                            <span style="
                                margin-left:auto;
                                color:#8290a5;
                                font-size:12px
                            ">
                                Awaiting live integration
                            </span>

                        </div>

                        ${index < stages.length - 1
                            ? `<div style="text-align:center;color:#8da0bd">↓</div>`
                            : ""}

                    `).join("")}

                </div>
            `)}
        `;
    }

    // =====================================================
    // 10. AUTOMATION CENTER
    // =====================================================

    
function automationPage() {

    let rows = [];

  if (awsPlaybooksLoading) {
    rows = [
        `
        <tr>
            <td colspan="5">Loading playbooks from Amazon S3...</td>
        </tr>
        `
    ];
}
    else if (awsPlaybooksError) {
        rows = [`
            <tr>
                <td colspan="5">
                    Error: ${escapeHTML(awsPlaybooksError)}
                </td>
            </tr>
        `
        ];
    }

    else if (awsPlaybooks.length === 0) {
        rows = [`
            <tr>
                <td colspan="5">No playbooks found in S3.</td>
            </tr>
        `
        ];
    }

    else {
        rows = awsPlaybooks.map(p => {
    const size = Number(p.size || 0);

    const status = !p.stored
        ? "Not in S3"
        : size === 0
            ? "Empty file"
            : "Stored in S3";

    return `
        <tr>
            <td>${escapeHTML(p.name)}</td>
            <td>${escapeHTML(p.description)}</td>
            <td>${status}</td>
            <td>${number(size)} bytes</td>
            <td>${p.last_modified
                ? escapeHTML(p.last_modified)
                : "—"}</td>
        </tr>
    `;
});
         

            
    }

    return `
        <div class="page-title">

            <div>
                <h2>Automation Center</h2>

                <p>
                    Ansible playbooks retrieved from Amazon S3.
                </p>
            </div>

            <button id="automation-refresh" type="button">
                Refresh
            </button>

        </div>

        ${card("Available Playbooks", table(
            [
                "Playbook",
                "Description",
                "S3 Status",
                "Size",
                "Last Modified"
            ],
            rows
        ))}
    `;
}


// =====================================================
// 11. AWS INFRASTRUCTURE
// =====================================================

function awsPage() {

    return `
        <!-- AWS INFRASTRUCTURE HEADER -->

        <div class="page-title">
            <div>
                <h2>AWS Infrastructure</h2>
                <p>Cloud resource monitoring overview.</p>
            </div>

            <div id="aws-connection-status">
                ${pill("Checking...")}
            </div>
        </div>


        <!-- AWS RESOURCE INVENTORY -->

        <div class="kpi-grid" style="
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 16px;
        ">

            <div id="aws-ec2-card">
                ${kpi("EC2 Instances", "—", "Loading...", "server")}
            </div>

            <div id="aws-s3-card">
                ${kpi("S3 Buckets", "—", "Loading...", "database")}
            </div>

            <div id="aws-dynamodb-card">
                ${kpi("DynamoDB Tables", "—", "Loading...", "database")}
            </div>
        </div>


        <br>



<!-- INFRASTRUCTURE HEALTH -->

<div class="page-title">
    <div>
        <h2>Infrastructure Health</h2>
        <p>EC2 performance metrics from CloudWatch.</p>
    </div>
</div>

<div class="kpi-grid" style="
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 16px;
">

    <div id="aws-cpu-card">
        ${kpi("CPU Utilization", "—", "Loading...", "cpu")}
    </div>

    <div id="aws-network-in-card">
        ${kpi("Network In", "—", "Loading...", "download")}
    </div>

    <div id="aws-network-out-card">
        ${kpi("Network Out", "—", "Loading...", "upload")}
    </div>

    <div id="aws-health-card">
        ${kpi("EC2 Status Checks", "—", "Loading...", "heart-pulse")}
    </div>

</div>


        <br>


        <!-- CLOUDWATCH INFORMATION -->

        <div class="card">
            <h3>CloudWatch Monitoring</h3>

            <p>
                AWS infrastructure metrics will be retrieved using
                Boto3 and displayed automatically.
            </p>

            <p>
                <strong>Region:</strong>
                Europe (Stockholm) - eu-north-1
            </p>

            <p>
                <strong>Refresh interval:</strong>
                60 seconds
            </p>
        </div>
    `;
}


// =====================================================
// 12. LOAD AWS DATA FROM FLASK BACKEND
// =====================================================

async function loadAwsOverview() {

    try {

        const response = await fetch("/api/aws");

        if (!response.ok) {
            throw new Error(`HTTP Error: ${response.status}`);
        }

        const data = await response.json();

        if (!data.success) {
            throw new Error("AWS API returned an unsuccessful response");
        }

        const services = data.services;

        // =================================
        // OVERALL CONNECTION STATUS
        // =================================

        const statusElement = document.getElementById(
            "aws-connection-status"
        );

        if (statusElement) {
            statusElement.innerHTML = pill(data.status);
        }


        // =================================
        // EC2 INSTANCE DATA
        // =================================

        const ec2 = services.ec2;
                const ec2Card = document.getElementById("aws-ec2-card");

        if (ec2Card) {

            ec2Card.innerHTML = ec2.connected
                ? kpi(
                    "EC2 Instances",
                    ec2.total,
                    `Running: ${ec2.running} | Stopped: ${ec2.stopped}`,
                    "server"
                )
                : kpi(
                    "EC2 Instances",
                    "Error",
                    "Connection failed",
                    "server"
                );
        }


        // =================================
        // S3 BUCKET DATA
        // =================================

        const s3 = services.s3;

        const s3Card = document.getElementById("aws-s3-card");

        if (s3Card) {

            s3Card.innerHTML = s3.connected
                ? kpi(
                    "S3 Buckets",
                    s3.total,
                    "Bucket inventory",
                    "database"
                )
                : kpi(
                    "S3 Buckets",
                    "Error",
                    "Connection failed",
                    "database"
                );
        }


        // =================================
        // DYNAMODB TABLE DATA
        // =================================

        const dynamodb = services.dynamodb;

        const dynamodbCard = document.getElementById(
            "aws-dynamodb-card"
        );

        if (dynamodbCard) {

            dynamodbCard.innerHTML = dynamodb.connected
                ? kpi(
                    "DynamoDB Tables",
                    dynamodb.total,
                    "Table inventory",
                    "database"
                )
                : kpi(
                    "DynamoDB Tables",
                    "Error",
                    "Connection failed",
                    "database"
                );
        }


        console.log("AWS overview loaded successfully", data);

    }

    catch (error) {

        console.error("AWS overview error:", error);

        const statusElement = document.getElementById(
            "aws-connection-status"
        );

        if (statusElement) {
            statusElement.innerHTML = pill("Not Connected");
        }

    }
}



// =====================================================
// LOAD EC2 CLOUDWATCH HEALTH METRICS
// =====================================================

async function loadAwsHealthMetrics() {

    try {

        const response = await fetch("/api/aws/health");

        if (!response.ok) {
            throw new Error(`HTTP Error: ${response.status}`);
        }

        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error || "Unable to fetch EC2 metrics");
        }

        console.log("EC2 CloudWatch metrics:", data);


        // =================================
        // CPU UTILIZATION
        // =================================

        const cpuCard = document.getElementById("aws-cpu-card");

        if (cpuCard) {

            const cpuValue = data.cpu_utilization;

            cpuCard.innerHTML = kpi(
                "CPU Utilization",
                cpuValue !== null
                    ? `${Number(cpuValue).toFixed(2)}%`
                    : "N/A",
                "Average CPU usage",
                "cpu"
            );
        }


        // =================================
        // NETWORK IN
        // =================================

        const networkInCard = document.getElementById(
            "aws-network-in-card"
        );

        if (networkInCard) {

            networkInCard.innerHTML = kpi(
                "Network In",
                data.network_in_mb !== null
                    ? `${data.network_in_mb} MB`
                    : "N/A",
                "Incoming traffic (5 min)",
                "download"
            );
        }


        // =================================
        // NETWORK OUT
        // =================================

        const networkOutCard = document.getElementById(
            "aws-network-out-card"
        );

        if (networkOutCard) {

            networkOutCard.innerHTML = kpi(
                "Network Out",
                data.network_out_mb !== null
                    ? `${data.network_out_mb} MB`
                    : "N/A",
                "Outgoing traffic (5 min)",
                "upload"
            );
        }


        // =================================
        // EC2 HEALTH STATUS
        // =================================

        const healthCard = document.getElementById(
            "aws-health-card"
        );

        if (healthCard) {

            const health = data.health;

            const healthLabel = health.healthy
                ? "Healthy"
                : "Unhealthy";

            const healthDescription =
                `Instance: ${health.instance_status} | System: ${health.system_status}`;

            healthCard.innerHTML = kpi(
                "EC2 Status Checks",
                healthLabel,
                healthDescription,
                "heart-pulse"
            );
        }

    }

    catch (error) {

        console.error("EC2 CloudWatch metrics error:", error);

        const cardIds = [
            "aws-cpu-card",
            "aws-network-in-card",
            "aws-network-out-card",
            "aws-health-card"
        ];

        cardIds.forEach(id => {

            const card = document.getElementById(id);

            if (card) {
                card.innerHTML = kpi(
                    "CloudWatch",
                    "Unavailable",
                    "Unable to fetch metrics",
                    "alert-circle"
                );
            }

        });

    }
}


    // =====================================================
    // 12. OBSERVABILITY
    // =====================================================

function observabilityPage() {
    return `
        <div class="page-title">
            <div>
                <h2>Observability</h2>
                <p>Prometheus metrics, Kubernetes health, Alertmanager alerts and Loki logs.</p>
            </div>
            <button id="obs-refresh" type="button">Refresh Metrics</button>
        </div>

        <p id="obs-metrics-status" aria-live="polite">Loading observability data...</p>
        <br>

        <div class="grid-2">
            ${card("CPU Utilization", `
                <div style="height:260px;position:relative">
                    <canvas id="obsCpuChart"></canvas>
                    <p id="obsCpuEmpty" class="muted" style="display:none"></p>
                </div>
            `)}
            ${card("Memory Utilization", `
                <div style="height:260px;position:relative">
                    <canvas id="obsMemoryChart"></canvas>
                    <p id="obsMemoryEmpty" class="muted" style="display:none"></p>
                </div>
            `)}
        </div>

        <br>

        <div class="grid-2">
            ${card("Pod Health Distribution", `
                <div style="height:260px;position:relative">
                    <canvas id="obsPodChart"></canvas>
                    <p id="obsPodEmpty" class="muted" style="display:none"></p>
                </div>
            `)}
            ${card("Node Health Distribution", `
                <div style="height:260px;position:relative">
                    <canvas id="obsNodeChart"></canvas>
                    <p id="obsNodeEmpty" class="muted" style="display:none"></p>
                </div>
            `)}
        </div>

        <br>

        ${card("Container Restart Trend", `
            <div style="height:280px;position:relative">
                <canvas id="obsRestartChart"></canvas>
                <p id="obsRestartEmpty" class="muted" style="display:none"></p>
            </div>
        `)}

        <br>

        ${card("Alertmanager Alerts", `<div id="obs-alerts"><p>Loading alerts...</p></div>`)}

        <br>

        ${card("Recent Loki Logs", `<div id="obs-logs"><p>Loading logs...</p></div>`)}

        <br>

        ${card("Monitoring Integrations", `<div id="obs-integrations"><p>Checking connections...</p></div>`)}
    `;
}


    // =====================================================
    // 13. ACTIVITY TIMELINE
    // =====================================================

    function activityPage() {

        return `
            <div class="page-title">
                <div>
                    <h2>Activity Timeline</h2>
                    <p>Recent platform activity.</p>
                </div>
            </div>

            ${card("Recent Events", table(
                ["Time", "Activity"],

                activity.map(item => `
                    <tr>
                        <td>${escapeHTML(item[0])}</td>
                        <td>${escapeHTML(item[1])}</td>
                    </tr>
                `)
            ))}
        `;
    }

    // =====================================================
    // 14. SETTINGS
    // =====================================================

    function settingsPage() {

        return `
            <div class="page-title">
                <div>
                    <h2>Settings</h2>
                    <p>AIOps Nexus platform configuration.</p>
                </div>
            </div>

            ${card("Application Information", `
                <p><b>Application:</b> AIOps Nexus</p>
                <p><b>Frontend:</b> HTML, CSS and JavaScript</p>
                <p><b>Backend:</b> Python Flask</p>
                <p><b>Current Mode:</b> Live Kubernetes + pending integrations</p>
                <p><b>Data Source:</b> Kubernetes API and local fallback data for other modules</p>
            `)}
        `;
    }

    // =====================================================
    // 15. PAGE REGISTRY
    // =====================================================

    const pages = {
        overview: overviewPage,
        kubernetes: kubernetesPage,
        incidents: incidentsPage,
        lifecycle: lifecyclePage,
        automation: automationPage,
        aws: awsPage,
        observability: observabilityPage,
        activity: activityPage,
        settings: settingsPage
    };

    // =====================================================
    // 16. PAGE RENDERING
    // =====================================================
async function loadAutomationPlaybooks() {
    try {
        console.log("Loading playbooks from S3...");

        awsPlaybooksLoading = true;
        awsPlaybooksError = null;

        const response = await fetch("/api/aws/playbooks");
        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.error || "Failed to load playbooks");
        }

        awsPlaybooks = data.playbooks || [];

        console.log("S3 playbooks:", awsPlaybooks);

    } catch (error) {
        console.error("Playbook loading failed:", error);
        awsPlaybooksError = error.message;

    } finally {
        awsPlaybooksLoading = false;

        if (currentPage === "automation") {
            view.innerHTML = automationPage();
            attachPageEvents();
            refreshIcons();
        }
        if (currentPage === "dashboard") {
            view.innerHTML= dashboardPage();
            attachPageEvents();
            refreshIcons();
        }
        console.log("playbooks_count:",awsPlaybooks.length);
    }
}

console.log("playbooks_count:",awsPlaybooks.length);

    function renderPage() {

        if (!view) {
            console.error("Dashboard container #view was not found.");
            return;
        }

        destroyCharts();

        const page = pages[currentPage] || overviewPage;

        try {

            view.innerHTML = page();

            if (crumb) {
                const name = currentPage.charAt(0).toUpperCase()
                    + currentPage.slice(1);

                crumb.textContent = `Nexus Platform / ${name}`;
            }

            renderNavigation();

            if (currentPage === "overview") {
                overviewCharts();
            }

            // Observability refresh runs only while its page is visible.
            if (currentPage === "observability") {
                startObservabilityAutoRefresh();
                if (observabilityMetricsLoaded) {
                    renderObservabilityContent();
                } else {
                    loadObservabilityMetrics();
                }
            } else {
                stopObservabilityAutoRefresh();
            }

            // Preserve the existing AWS page data loading.
            if (currentPage === "aws") {
                loadAwsOverview();
                loadAwsHealthMetrics();
            }
            if (currentPage === "automation" || currentPage === "dashboard") {
    loadAutomationPlaybooks();
}
            attachPageEvents();
            refreshIcons();

        } catch (error) {

            console.error("Page rendering failed:", error);

            view.innerHTML = `
                <div class="card">
                    <h2>Unable to render this page</h2>
                    <p>${escapeHTML(error.message)}</p>
                    <p>Open the browser console for details.</p>
                </div>
            `;
        }
    }


    // =====================================================
    // 17. POD AND INCIDENT DRAWERS
    // =====================================================

    function openDrawer(content) {

        if (!drawer || !drawerBody) return;

        drawerBody.innerHTML = content;
        drawer.classList.add("open");

        refreshIcons();
    }

    function closeDrawer() {

        if (drawer) {
            drawer.classList.remove("open");
        }
    }

    function showPod(name) {

        const pod = pods.find(p => p.n === name);

        if (!pod) return;

        openDrawer(`
            <h2>Pod Details</h2>
            <br>

            <h3>${escapeHTML(pod.n)}</h3>
            <br>

            <p><b>Namespace:</b> ${escapeHTML(pod.ns)}</p>
            <p><b>Node:</b> ${escapeHTML(pod.node)}</p>
            <p><b>Status:</b> ${pill(pod.st)}</p>

            <p><b>CPU:</b>
                ${pod.cpu != null ? `${number(pod.cpu)} millicores` : "Not collected"}
            </p>

            <p><b>Memory:</b>
                ${pod.mem != null ? `${number(pod.mem)} MiB` : "Not collected"}
            </p>

            <p><b>Restarts:</b> ${number(pod.rs)}</p>

            <p><b>Age:</b> ${escapeHTML(pod.age || "Not collected")}</p>

            <p><b>Last termination:</b> ${escapeHTML(pod.term || "Not collected")}</p>
                        <br>

            <small>
                ${kubernetesLoaded
                    ? "Data loaded from the Kubernetes API."
                    : "Kubernetes data is not currently connected."}
            </small>
        `);
    }


function showIncident(id) {

    const incident = incidents.find(i =>
        String(i.sys_id || i.number) === String(id)
    );

    if (!incident) {
        showToast("Incident not found");
        return;
    }

    openDrawer(`
        <h2>Incident Details</h2>
        <br>

        <h3>${escapeHTML(incident.number || "Unknown")}</h3>
        <br>

        <p><b>Description:</b>
            ${escapeHTML(incident.short_description || "—")}
        </p>

        <p><b>Severity:</b>
            ${pill(incident.alert_severity || "Unknown")}
        </p>

        <p><b>Priority:</b>
            ${escapeHTML(incident.priority || "—")}
        </p>

        <p><b>Status:</b>
            ${pill(incident.alert_status || incident.state || "Unknown")}
        </p>

        <p><b>Source:</b>
            ${escapeHTML(incident.source || "—")}
        </p>

        <p><b>Incident Type:</b>
            ${escapeHTML(incident.incident_type || "—")}
        </p>

        <p><b>Pod:</b>
            ${escapeHTML(incident.pod_name || "—")}
        </p>

        <p><b>Namespace:</b>
            ${escapeHTML(incident.namespace || "—")}
        </p>

        <p><b>Restart Count:</b>
            ${escapeHTML(incident.restart_count || "—")}
        </p>

        <p><b>Threshold:</b>
            ${escapeHTML(incident.threshold || "—")}
        </p>

        <p><b>Opened At:</b>
            ${escapeHTML(incident.opened_at || "—")}
        </p>

        <br>

        <h3>Full Description</h3>

        <p style="white-space:pre-wrap">
            ${escapeHTML(incident.description || "No additional details")}
        </p>
    `);
}


    // =====================================================
    // 18. PAGE EVENTS
    // =====================================================

    function attachPageEvents() {

        const automationRefresh = $("automation-refresh");

        if (automationRefresh) {
            automationRefresh.addEventListener("click", () => {
                loadAutomationPlaybooks();
            });
        }

        const observabilityRefresh = $("obs-refresh");
        if (observabilityRefresh) {
            observabilityRefresh.addEventListener("click", () => {
                loadObservabilityMetrics(true);
            });
        }

        view.querySelectorAll("[data-pod]").forEach(button => {

            button.addEventListener("click", () => {
                showPod(button.dataset.pod);
            });

        });

        view.querySelectorAll("[data-incident]").forEach(button => {

            button.addEventListener("click", () => {
                showIncident(button.dataset.incident);
            });

        });
    }

    // =====================================================
    // 19. SEARCH
    // =====================================================

    function initializeSearch() {

        const search = $("gsearch");

        if (!search) return;

        search.addEventListener("input", () => {

            const query = search.value.toLowerCase().trim();

            if (!query) {
                renderPage();
                return;
            }

            const matchedPods = pods.filter(p =>
                `${p.n} ${p.ns} ${p.node} ${p.st}`
                    .toLowerCase()
                    .includes(query)
            );

            const matchedIncidents = incidents.filter(i =>
                `${i.id} ${i.d} ${i.sev} ${i.st}`
                    .toLowerCase()
                    .includes(query)
            );

            destroyCharts();

            view.innerHTML = `
                <div class="page-title">
                    <div>
                        <h2>Search Results</h2>
                        <p>Results matching "${escapeHTML(query)}"</p>
                    </div>
                </div>

                ${card("Matching Pods", podsTable(matchedPods))}

                <br>

                ${card("Matching Incidents", incidentTable(matchedIncidents))}
            `;

            attachPageEvents();
            refreshIcons();
        });
    }

    // =====================================================
    // 20. CHATBOT DEMO
    // =====================================================

   
// =====================================================
// NEXUS AI - FULL DASHBOARD CHATBOT
// =====================================================

function initializeChatbot() {

    const fab = document.getElementById("fab");
    const chat = document.getElementById("chat");
    const send = document.getElementById("csend");
    const input = document.getElementById("cin");
    const messages = document.getElementById("msgs");
    const suggestions = document.getElementById("sugg");
    const clear = document.getElementById("cclear");

    if (!fab || !chat || !send || !input || !messages) {
        console.warn("Nexus AI chatbot elements are missing.");
        return;
    }

    // Prevent duplicate event listeners
    if (fab.dataset.initialized === "true") return;
    fab.dataset.initialized = "true";

    // Conversation history
    let conversationHistory = [];

    // Chat state
    let isLoading = false;

    // =================================================
    // OPEN / CLOSE CHAT
    // =================================================

    fab.addEventListener("click", () => {
        chat.classList.toggle("open");
    });

    // =================================================
    // ADD MESSAGE
    // =================================================

    function addMessage(role, text) {

        const message = document.createElement("div");

        message.className =
            role === "user" ? "user-msg" : "ai-msg";

        // Safe rendering: never inject model output as HTML
        message.textContent = text;

        messages.appendChild(message);

        messages.scrollTop = messages.scrollHeight;

        return message;
    }

    // =================================================
    // LOADING INDICATOR
    // =================================================

    function showLoading() {

        const loading = document.createElement("div");

        loading.className = "ai-msg nexus-loading";
        loading.textContent = "Nexus AI is analysing ...";

        messages.appendChild(loading);

        messages.scrollTop = messages.scrollHeight;

        return loading;
    }

    // =================================================
    // SEND MESSAGE TO FLASK BACKEND
    // =================================================

    async function sendMessage() {

        if (isLoading) return;

        const question = input.value.trim();

        if (!question) return;

        // Display user message
        addMessage("user", question);

        input.value = "";
        input.focus();

        isLoading = true;
        send.disabled = true;

        const loading = showLoading();

        try {

            const response = await fetch("/api/chatbot", {

                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({

                    message: question,

                    history: conversationHistory

                })

            });

            const data = await response.json();

            loading.remove();

            if (!response.ok || !data.success) {

                throw new Error(
                    data.error || "Unable to generate response."
                );

            }

            let answer = data.answer;

if (typeof answer !== "string") {
    if (Array.isArray(answer)) {
        answer = answer.map(item =>
            typeof item === "string"
                ? item
                : item.text || JSON.stringify(item)
        ).join("\n");
    } else if (answer && typeof answer === "object") {
        answer = answer.text || JSON.stringify(answer);
    } else {
        answer = "Nexus AI returned an empty response.";
    }
}


            // Display AI response
            addMessage("assistant", answer);

            // Store conversation for this browser session
            conversationHistory.push(
                { role: "user", content: question },
                { role: "assistant", content: answer }
            );

            // Keep recent conversation context
            conversationHistory = conversationHistory.slice(-20);

        }

        catch (error) {

            loading.remove();

            console.error("Nexus AI error:", error);

            addMessage(
                "assistant",
                "I'm unable to connect to Nexus AI right now. Please check the Flask backend and /api/chatbot endpoint."
            );

        }

        finally {

            isLoading = false;
            send.disabled = false;
            input.focus();

        }
    }

    // =================================================
    // SEND BUTTON
    // =================================================

    send.addEventListener("click", sendMessage);

    // =================================================
    // ENTER KEY
    // =================================================

    input.addEventListener("keydown", event => {

        if (event.key === "Enter" && !event.shiftKey) {

            event.preventDefault();

            sendMessage();

        }

    });

    // =================================================
    // CLEAR CONVERSATION
    // =================================================

    if (clear) {

        clear.addEventListener("click", () => {

            messages.innerHTML = "";

            conversationHistory = [];

            addMessage(
                "assistant",
                "Hello! I'm YCloud AI. Your new conversation has started. How can I help with your infrastructure?"
            );

        });

    }

    // =================================================
    // DASHBOARD QUESTION SUGGESTIONS
    // =================================================

    if (suggestions) {

        const questions = [

            {
                label: "Infrastructure Overview",
                question: "Give me an overall infrastructure health report using all available dashboard services."
            },

            {
                label: "Kubernetes Health",
                question: "Analyse Kubernetes cluster health, nodes, pods and deployments."
            },

        ];

        suggestions.innerHTML = "";

        questions.forEach(item => {

            const button = document.createElement("button");

            button.type = "button";
            button.textContent = item.label;

            button.dataset.question = item.question;

            button.addEventListener("click", () => {

                input.value = item.question;

                sendMessage();

            });

            suggestions.appendChild(button);

        });

    }

    // =================================================
    // WELCOME MESSAGE
    // =================================================

    addMessage(
        "assistant",
        "Hello! YCloud AI. How I Can Help You!",

    console.log("Nexus AI chatbot initialized successfully.") );

}

// =====================================================
// INITIALIZE CHATBOT
// =====================================================

if (document.readyState === "loading") {

    document.addEventListener(
        "DOMContentLoaded",
        initializeChatbot
    );

} else {

    initializeChatbot();

}


    // =====================================================
    // 21. GLOBAL BUTTONS
    // =====================================================

    function initializeControls() {

        const refresh = $("refresh");
        const close = $("dclose");
        const burger = $("burger");
        const bell = $("bell");

        if (refresh) {

            refresh.addEventListener("click", async () => {

                await loadKubernetesData();

                showToast(
                    kubernetesLoaded
                        ? "Kubernetes data refreshed"
                        : "Kubernetes refresh failed"
                );

            });
        }

        if (close) {
            close.addEventListener("click", closeDrawer);
        }

        if (burger) {

            burger.addEventListener("click", () => {
                $("side")?.classList.toggle("open");
            });
        }

        if (bell) {

            bell.addEventListener("click", () => {
                showToast("No new notifications");
            });
        }
    }

    // =====================================================
    // 22. ICON INITIALIZATION
    // =====================================================

    function refreshIcons() {

        if (
            window.lucide &&
            typeof window.lucide.createIcons === "function"
        ) {
            window.lucide.createIcons();
        }
    }

    // =====================================================
    // 23. APPLICATION INITIALIZATION
    // =====================================================

    function initializeApp() {

        console.log("AIOps Nexus starting...");

        console.log("Nodes:", nodes.length);
        console.log("Pods:", pods.length);
        console.log("Incidents:", incidents.length);

        initializeControls();
        initializeSearch();
        initializeChatbot();

        const initialPage = location.hash.replace("#", "");

        currentPage = pages[initialPage]
            ? initialPage
            : "overview";

        renderPage();

        // Fetch real Kubernetes data after initial rendering
        loadKubernetesData();

            // fetch incident information
        loadIncidents();
        window.addEventListener("hashchange", () => {

            const page = location.hash.replace("#", "");

            if (pages[page]) {
                currentPage = page;
                renderPage();
            }

        });

        console.log("AIOps Nexus initialized successfully.");
    }

    // Start application
    initializeApp();

})();