(() => {

    const POLL_INTERVAL = 5000;

    const units = {
        air_temperature: "K",
        process_temperature: "K",
        rotational_speed: "rpm",
        torque: "Nm",
        tool_wear: "min"
    };

    let currentRoot = null;
    let cleanup = () => {};

    // ==========================================
    // DATA FORMATTING
    // ==========================================

    function number(value) {

        if (
            value == null ||
            value === "" ||
            typeof value === "boolean"
        ) return null;

        const n = Number(value);

        return Number.isFinite(n) ? n : null;

    }

    function format(value, digits = 1) {

        const n = number(value);

        return n === null ? "—" : n.toLocaleString(
            undefined,
            { maximumFractionDigits: digits }
        );

    }

    function riskScore(row) {

        const n = number(row?.failure_probability);

        return n !== null && n >= 0 && n <= 1
            ? n * 100
            : null;

    }

    function timestamp(value) {

        if (!value) return "—";

        const date = new Date(value);

        return Number.isNaN(date.getTime())
            ? "—"
            : date.toLocaleString();

    }

    function flag(value) {

        if (
            value === true ||
            value === 1 ||
            value === "1"
        ) return true;

        if (
            value === false ||
            value === 0 ||
            value === "0"
        ) return false;

        return null;

    }

    // ==========================================
    // CHART ENGINE
    // ==========================================

    function drawChart(
        canvas,
        data,
        unit,
        fixedRange = false
    ) {

        const width = canvas.clientWidth;
        const height = canvas.clientHeight;

        if (!width || !height) return;

        const ratio = window.devicePixelRatio || 1;

        canvas.width = Math.round(width * ratio);
        canvas.height = Math.round(height * ratio);

        const ctx = canvas.getContext("2d");

        if (!ctx) return;

        ctx.scale(ratio, ratio);

        const theme = getComputedStyle(canvas);

        const ink = theme.getPropertyValue(
            "--text-muted"
        ).trim();

        const grid = theme.getPropertyValue(
            "--border-color"
        ).trim();

        const color = theme.getPropertyValue(
            "--primary"
        ).trim();

        ctx.font = "12px Inter, sans-serif";
        ctx.fillStyle = ink;

        const valid = data.filter(n => n !== null);

        if (!valid.length) {

            ctx.textAlign = "center";

            ctx.fillText(
                "No readings available",
                width / 2,
                height / 2
            );

            return;

        }

        let min = fixedRange ? 0 : Math.min(...valid);
        let max = fixedRange ? 100 : Math.max(...valid);

        if (!fixedRange) {

            const padding =
                (max - min) * 0.12 ||
                Math.max(Math.abs(max) * 0.02, 1);

            min -= padding;
            max += padding;

        }

        const left = 64;
        const right = width - 16;
        const top = 18;
        const bottom = height - 35;

        if (right <= left || bottom <= top) return;

        const x = i => data.length === 1
            ? (left + right) / 2
            : left + i * (right - left) / (data.length - 1);

        const y = n =>
            bottom -
            (n - min) * (bottom - top) / (max - min);

        ctx.textAlign = "right";
        ctx.textBaseline = "middle";
        ctx.strokeStyle = grid;
        ctx.lineWidth = 1;

        // Grid lines and Y-axis labels

        for (let i = 0; i <= 4; i++) {

            const value = min + (max - min) * i / 4;
            const py = y(value);

            ctx.beginPath();
            ctx.moveTo(left, py);
            ctx.lineTo(right, py);
            ctx.stroke();

            ctx.fillText(
                format(value) + (fixedRange ? "%" : ""),
                left - 8,
                py
            );

        }

        ctx.textAlign = "left";
        ctx.fillText(unit, left, 7);

        ctx.textBaseline = "alphabetic";
        ctx.textAlign = "center";

        ctx.fillText(
            "Stored sample order",
            (left + right) / 2,
            height - 8
        );

        // Chart line

        ctx.strokeStyle = color;
        ctx.lineWidth = 2.5;
        ctx.lineJoin = "round";

        ctx.beginPath();

        let connected = false;

        data.forEach((value, index) => {

            if (value === null) {
                connected = false;
                return;
            }

            if (connected) {
                ctx.lineTo(x(index), y(value));
            } else {
                ctx.moveTo(x(index), y(value));
            }

            connected = true;

        });

        ctx.stroke();

        // Chart points

        ctx.fillStyle = color;

        data.forEach((value, index) => {

            if (value === null) return;

            ctx.beginPath();

            ctx.arc(
                x(index),
                y(value),
                data.length > 30 ? 2 : 3,
                0,
                Math.PI * 2
            );

            ctx.fill();

        });

    }

    // ==========================================
    // PAGE INITIALIZATION
    // ==========================================

    function mount() {

        const root = document.getElementById(
            "liveMonitoring"
        );

        if (root === currentRoot) return;

        cleanup();

        currentRoot = root;

        cleanup = root
            ? initialize(root)
            : () => {};

    }

    function initialize(root) {

        const get = id => root.querySelector("#" + id);

        const put = (id, value, tone = "neutral") => {

            const el = get(id);

            if (el.textContent !== String(value)) {
                el.textContent = value;
            }

            el.dataset.tone = tone;

        };

        const refreshButton = get("lmRefresh");
        const selector = get("lmMetric");
        const notice = get("lmNotice");

        let rows = [];
        let signature = null;
        let timer;
        let controller;
        let disposed = false;
        let blocked = false;
        let lastReadingID = null;

        // ==========================================
        // UPDATE CHARTS
        // ==========================================

        function redraw() {

            if (disposed || !root.isConnected) return;

            drawChart(
                get("lmRiskChart"),
                rows.map(riskScore),
                "%",
                true
            );

            drawChart(
                get("lmSensorChart"),
                rows.map(row => number(row[selector.value])),
                units[selector.value]
            );

        }

        // ==========================================
        // MONITORING STATUS
        // ==========================================

        function renderStatus(status) {

            const state = String(
                status?.status || "unknown"
            ).toLowerCase();

            const tones = {
                running: "good",
                starting: "warn",
                stopping: "warn",
                stopped: "neutral",
                error: "bad"
            };

            put(
                "lmStatus",
                "Monitoring " + state,
                tones[state] || "warn"
            );

            put(
                "lmMode",
                status?.mode?.replaceAll("_", " ") || "—"
            );

            const interval = number(status?.interval);

            put(
                "lmInterval",
                interval === null ? "—" : interval + " s"
            );

        }

        // ==========================================
        // UPDATE MACHINE READINGS
        // ==========================================

        function renderHistory(nextRows) {

            const nextSignature = JSON.stringify(nextRows);

            if (nextSignature === signature) return;

            signature = nextSignature;

            rows = nextRows;

            const latest = rows.at(-1);
            const risk = riskScore(latest);

            put(
                "lmRisk",
                risk === null
                    ? "—"
                    : format(risk, 2) + "%"
            );

            get("lmRiskBar").style.width =
                (risk ?? 0) + "%";

            const failure = flag(
                latest?.failure_prediction
            );

            const anomaly = flag(
                latest?.anomaly_detected
            );

            put(
                "lmFailure",
                failure === null
                    ? "—"
                    : failure ? "Flagged" : "Not flagged",
                failure === null
                    ? "neutral"
                    : failure ? "bad" : "good"
            );

            put(
                "lmAnomaly",
                anomaly === null
                    ? "—"
                    : anomaly ? "Detected" : "Not detected",
                anomaly === null
                    ? "neutral"
                    : anomaly ? "warn" : "good"
            );

            put(
                "lmTimestamp",
                timestamp(latest?.timestamp)
            );

            put(
                "lmDataset",
                latest?.dataset_filename ||
                (latest ? "Not recorded" : "—")
            );

            root.querySelectorAll("[data-reading]")
                .forEach(el => {

                    const key = el.dataset.reading;

                    el.textContent = key === "product_type"
                        ? latest?.[key] ?? "—"
                        : format(latest?.[key]);

                });

            // Animate new readings

            if (
                latest &&
                latest.id !== lastReadingID &&
                !window.matchMedia(
                    "(prefers-reduced-motion: reduce)"
                ).matches
            ) {

                root.querySelectorAll(".lm-value")
                    .forEach(el => {

                        el.animate(
                            [
                                {
                                    opacity: .5,
                                    transform: "translateY(3px)"
                                },
                                {
                                    opacity: 1,
                                    transform: "translateY(0)"
                                }
                            ],
                            { duration: 350 }
                        );

                    });

            }

            lastReadingID = latest?.id ?? null;

            // ==========================================
            // RECENT READINGS TABLE
            // ==========================================

            const body = get("lmRows");

            body.replaceChildren();

            if (!rows.length) {

                const td = body.insertRow().insertCell();

                td.colSpan = 10;

                td.textContent =
                    "No stored readings. Start monitoring in Control Center.";

            }

            rows.slice(-10).reverse().forEach(row => {

                const score = riskScore(row);

                const f = flag(row.failure_prediction);
                const a = flag(row.anomaly_detected);

                const result = f === true
                    ? (
                        a === true
                            ? "Failure + anomaly"
                            : "Failure flagged"
                    )
                    : a === true
                        ? "Anomaly"
                        : f === false && a === false
                            ? "Not flagged"
                            : "Unknown";

                const tr = body.insertRow();

                [
                    row.id ?? "—",
                    timestamp(row.timestamp),
                    format(row.air_temperature),
                    format(row.process_temperature),
                    format(row.rotational_speed),
                    format(row.torque),
                    format(row.tool_wear),
                    score === null
                        ? "—"
                        : format(score, 2) + "%",
                    result,
                    row.dataset_filename || "Not recorded"

                ].forEach(value => {

                    tr.insertCell().textContent = value;

                });

                tr.cells[8].dataset.tone =
                    f === true
                        ? "bad"
                        : a === true
                            ? "warn"
                            : f === false && a === false
                                ? "good"
                                : "neutral";

            });

            put(
                "lmReadingCount",
                "Showing " +
                Math.min(rows.length, 10) +
                " of " +
                rows.length +
                " fetched readings"
            );

            redraw();

        }

        // ==========================================
        // API COMMUNICATION
        // ==========================================

        async function requestData(
            url,
            automatic,
            signal
        ) {

            const headers = {
                Accept: "application/json"
            };

            if (automatic) {

                headers["X-PredictX-Poll"] = "1";

            }

            const response = await fetch(url, {

                headers,
                signal,
                credentials: "same-origin",
                cache: "no-store"

            });

            if (
                response.redirected ||
                [401, 403].includes(response.status)
            ) {

                const error = new Error(
                    "Session expired or access denied."
                );

                error.accessDenied = true;

                throw error;

            }

            if (!response.ok) {

                throw new Error("Request failed.");

            }

            const payload = await response.json();

            if (!payload.success) {

                throw new Error("Could not load data.");

            }

            return payload.data;

        }

        // ==========================================
        // AUTOMATIC REFRESH
        // ==========================================

        async function refresh(automatic = true) {

            if (
                disposed ||
                blocked ||
                !root.isConnected
            ) return;

            clearTimeout(timer);

            controller?.abort();

            const active = new AbortController();

            controller = active;

            const deadline = setTimeout(
                () => active.abort(),
                15000
            );

            refreshButton.disabled = true;

            const results = await Promise.allSettled([

                requestData(
                    root.dataset.statusUrl,
                    automatic,
                    active.signal
                ),

                requestData(
                    root.dataset.historyUrl,
                    automatic,
                    active.signal
                )

            ]);

            clearTimeout(deadline);

            if (
                disposed ||
                controller !== active ||
                !root.isConnected
            ) return;

            const [status, history] = results;

            if (
                results.some(
                    r => r.status === "rejected" &&
                    r.reason?.accessDenied
                )
            ) {

                blocked = true;

                put(
                    "lmStatus",
                    "Access unavailable",
                    "warn"
                );

                notice.textContent =
                    "Session expired or access denied. " +
                    "Sign in again. Displayed readings may be stale.";

                notice.hidden = false;

                return;

            }

            const warnings = [];

            if (
                status.status === "fulfilled" &&
                status.value?.status
            ) {

                renderStatus(status.value);

            } else {

                renderStatus(null);

                warnings.push(
                    "Monitoring status unavailable."
                );

            }

            if (
                history.status === "fulfilled" &&
                Array.isArray(history.value)
            ) {

                renderHistory(history.value);

            } else {

                warnings.push(
                    "Readings unavailable. " +
                    "Previously displayed data may be stale."
                );

            }

            notice.textContent = warnings.join(" ");

            notice.hidden = !warnings.length;

            refreshButton.disabled = false;

            timer = setTimeout(
                () => refresh(true),
                POLL_INTERVAL
            );

        }

        // ==========================================
        // EVENT LISTENERS
        // ==========================================

        const manualRefresh = () => refresh(false);

        refreshButton.addEventListener(
            "click",
            manualRefresh
        );

        selector.addEventListener(
            "change",
            redraw
        );

        // Resize charts when sidebar expands or collapses

        const resizeObserver = new ResizeObserver(
            redraw
        );

        resizeObserver.observe(get("lmRiskChart"));
        resizeObserver.observe(get("lmSensorChart"));

        // Update chart colors when theme changes

        const themeObserver = new MutationObserver(
            redraw
        );

        themeObserver.observe(
            document.documentElement,
            {
                attributes: true,
                attributeFilter: ["data-theme"]
            }
        );

        refresh();

        // Cleanup when navigating to another page

        return () => {

            disposed = true;

            clearTimeout(timer);

            controller?.abort();

            resizeObserver.disconnect();
            themeObserver.disconnect();

            refreshButton.removeEventListener(
                "click",
                manualRefresh
            );

            selector.removeEventListener(
                "change",
                redraw
            );

        };

    }

    document.addEventListener(
        "DOMContentLoaded",
        mount
    );

    document.addEventListener(
        "predictx:page-loaded",
        mount
    );

})();