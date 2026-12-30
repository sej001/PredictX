(() => {

    const labels = {
        air_temperature: "Air temperature",
        process_temperature: "Process temperature",
        rotational_speed: "Rotational speed",
        torque: "Torque",
        tool_wear: "Tool wear",
        failure_score: "Failure risk score"
    };

    const units = {
        air_temperature: "K",
        process_temperature: "K",
        rotational_speed: "rpm",
        torque: "Nm",
        tool_wear: "min",
        failure_score: "%"
    };

    let mounted = null;
    let cleanup = () => {};

    // ==========================================
    // DATA FORMATTING
    // ==========================================

    function numeric(value) {

        if (value == null || value === "") return null;

        const n = Number(value);

        return Number.isFinite(n) ? n : null;

    }

    function format(value, suffix = "", digits = 2) {

        const n = numeric(value);

        return n === null
            ? "—"
            : n.toLocaleString(undefined, {
                maximumFractionDigits: digits
            }) + suffix;

    }

    // ==========================================
    // PAGE INITIALIZATION
    // ==========================================

    function mount() {

        const root = document.getElementById(
            "historicalAnalytics"
        );

        if (root === mounted) return;

        cleanup();

        mounted = root;

        cleanup = root
            ? initialize(root)
            : () => {};

    }

    function initialize(root) {

        const get = id => root.querySelector("#" + id);

        const form = get("haFilters");
        const canvas = get("haTrend");
        const apply = get("haApply");
        const exportButton = get("haExport");
        const error = get("haError");

        let data = null;
        let applied = null;
        let geometry = null;

        let controller, exportController;

        let disposed = false;
        let exporting = false;

        function parameters() {

            return new URLSearchParams({

                start: get("haStart").value,
                end: get("haEnd").value,
                dataset: get("haDataset").value,
                metric: get("haMetric").value

            });

        }

        // ==========================================
        // HISTORICAL TREND CHART
        // ==========================================

        function drawTrend() {

            if (disposed || !root.isConnected) return;

            geometry = null;

            const w = canvas.clientWidth;
            const h = canvas.clientHeight;

            if (!w || !h) return;

            const dpr = window.devicePixelRatio || 1;

            canvas.width = Math.round(w * dpr);
            canvas.height = Math.round(h * dpr);

            const ctx = canvas.getContext("2d");

            if (!ctx) return;

            ctx.scale(dpr, dpr);

            const styles = getComputedStyle(canvas);

            const ink = styles.getPropertyValue(
                "--text-muted"
            ).trim();

            const color = styles.getPropertyValue(
                "--primary"
            ).trim();

            const grid = styles.getPropertyValue(
                "--border-color"
            ).trim();

            ctx.font = "12px Inter, sans-serif";
            ctx.fillStyle = ink;

            const points = (data?.trend || [])
                .map(p => numeric(p.value));

            const valid = points.filter(n => n !== null);

            if (!valid.length) {

                ctx.textAlign = "center";

                ctx.fillText(
                    "No matching values",
                    w / 2,
                    h / 2
                );

                return;

            }

            const fixed = data.metric === "failure_score";

            let min = fixed ? 0 : Math.min(...valid);
            let max = fixed ? 100 : Math.max(...valid);

            if (!fixed) {

                const pad =
                    (max - min) * .1 ||
                    Math.max(Math.abs(max) * .02, 1);

                min -= pad;
                max += pad;

            }

            const left = 68;
            const right = w - 18;
            const top = 22;
            const bottom = h - 35;

            if (right <= left || bottom <= top) return;

            const x = i => points.length === 1
                ? (left + right) / 2
                : left +
                    (right - left) * i / (points.length - 1);

            const y = n =>
                bottom -
                (bottom - top) * (n - min) / (max - min);

            geometry = {
                left,
                right,
                count: points.length
            };

            // Grid and axis labels

            ctx.textAlign = "right";
            ctx.textBaseline = "middle";
            ctx.strokeStyle = grid;

            for (let i = 0; i <= 4; i++) {

                const val = min + (max - min) * i / 4;
                const py = y(val);

                ctx.beginPath();
                ctx.moveTo(left, py);
                ctx.lineTo(right, py);
                ctx.stroke();

                ctx.fillText(
                    format(val, fixed ? "%" : ""),
                    left - 8,
                    py
                );

            }

            ctx.textAlign = "left";

            ctx.fillText(data.unit, left, 8);

            ctx.textAlign = "center";
            ctx.textBaseline = "alphabetic";

            ctx.fillText(
                "Chronological sample order",
                (left + right) / 2,
                h - 8
            );

            // Draw trend line

            ctx.strokeStyle = color;
            ctx.lineWidth = 2;

            ctx.beginPath();

            let connected = false;

            points.forEach((value, i) => {

                if (value === null) {
                    connected = false;
                    return;
                }

                if (connected) {
                    ctx.lineTo(x(i), y(value));
                } else {
                    ctx.moveTo(x(i), y(value));
                }

                connected = true;

            });

            ctx.stroke();

            // Draw individual samples

            ctx.fillStyle = color;

            points.forEach((value, i) => {

                if (value === null) return;

                ctx.beginPath();

                ctx.arc(
                    x(i),
                    y(value),
                    2,
                    0,
                    Math.PI * 2
                );

                ctx.fill();

            });

        }

        // ==========================================
        // DISTRIBUTION CHART ENGINE
        // ==========================================

        function renderBars(container, items, scale) {

            container.replaceChildren();

            if (!items.length) {

                container.textContent = "No matching values.";

                return;

            }

            items.forEach(item => {

                const row = document.createElement("div");

                const head = document.createElement("div");

                head.className = "ha-bar-label";

                const name = document.createElement("span");
                const count = document.createElement("strong");

                name.textContent = item.name;
                count.textContent = format(item.count, "", 0);

                head.append(name, count);

                const track = document.createElement("div");

                track.className = "ha-track";

                const bar = document.createElement("div");

                bar.dataset.tone = item.tone || "purple";

                bar.style.width = Math.min(
                    100,
                    Math.max(0, 100 * item.count / scale)
                ) + "%";

                track.append(bar);

                row.append(head, track);

                container.append(row);

            });

        }

        // ==========================================
        // RENDER ANALYTICS RESULTS
        // ==========================================

        function render(result, selected) {

            data = result;

            // Dataset options

            const datasets = get("haDataset");

            datasets.replaceChildren(
                new Option("All datasets", "all")
            );

            result.datasets.forEach(item => {

                const label = item.id === "__legacy__"
                    ? "Unrecorded dataset"
                    : item.name + " · " + item.id.slice(-8);

                datasets.add(
                    new Option(label, item.id)
                );

            });

            if (
                ![...datasets.options].some(
                    o => o.value === selected
                )
            ) {

                datasets.add(
                    new Option(
                        "Selected dataset (no records)",
                        selected
                    )
                );

            }

            datasets.value = selected;

            // Update KPI cards

            root.querySelectorAll("[data-stat]")

                .forEach(el => {

                    const key = el.dataset.stat;

                    el.textContent = format(
                        result.summary[key],
                        key.endsWith("_score") ? "%" : ""
                    );

                });

            get("haTrendTitle").textContent =
                labels[result.metric] + " trend";

            get("haHistogramTitle").textContent =
                labels[result.metric] + " distribution";

            get("haPoint").textContent = result.trend.length
                ? "Hover over the trend to inspect an individual reading."
                : "No matching readings.";

            // Prediction distribution

            const d = result.distribution;

            renderBars(

                get("haDistribution"),

                [
                    {
                        name: "Not flagged",
                        count: d.normal,
                        tone: "good"
                    },
                    {
                        name: "Failure only",
                        count: d.failure_only,
                        tone: "bad"
                    },
                    {
                        name: "Anomaly only",
                        count: d.anomaly_only,
                        tone: "warn"
                    },
                    {
                        name: "Failure + anomaly",
                        count: d.combined,
                        tone: "purple"
                    },
                    {
                        name: "Unknown",
                        count: d.unknown,
                        tone: "neutral"
                    }
                ],

                Math.max(1, result.summary.total)

            );

            // Sensor histogram

            const bins = result.histogram.map(bin => ({

                name:
                    format(bin.lower, "", 4) +
                    (
                        bin.lower === bin.upper
                            ? ""
                            : " – " + format(bin.upper, "", 4)
                    ) +
                    " " + result.unit,

                count: bin.count

            }));

            renderBars(

                get("haHistogram"),

                bins,

                Math.max(1, ...bins.map(b => b.count))

            );

            // Sensor statistics table

            const table = get("haStatistics");

            table.replaceChildren();

            result.statistics.forEach(sensor => {

                const row = table.insertRow();

                const suffix = " " + units[sensor.metric];

                [
                    labels[sensor.metric],
                    format(sensor.minimum, suffix),
                    format(sensor.average, suffix),
                    format(sensor.maximum, suffix),
                    format(sensor.standard_deviation, suffix)

                ].forEach(value => {

                    row.insertCell().textContent = value;

                });

            });

            drawTrend();

        }

        // ==========================================
        // LOAD FILTERED ANALYTICS
        // ==========================================

        async function refresh() {

            if (disposed || !root.isConnected) return;

            controller?.abort();

            const active = new AbortController();

            controller = active;

            const params = parameters();

            applied = null;

            apply.disabled = true;
            exportButton.disabled = true;

            error.hidden = true;

            get("haStatus").textContent =
                "Loading selected readings…";

            const deadline = setTimeout(
                () => active.abort(),
                20000
            );

            try {

                const url = new URL(
                    root.dataset.url,
                    window.location.origin
                );

                url.search = params.toString();

                const response = await fetch(url, {

                    credentials: "same-origin",
                    cache: "no-store",
                    headers: {
                        Accept: "application/json"
                    },
                    signal: active.signal

                });

                if (
                    disposed ||
                    controller !== active ||
                    !root.isConnected
                ) return;

                if (
                    response.redirected ||
                    [401, 403].includes(response.status)
                ) {

                    throw new Error(
                        "Session expired or access denied. Sign in again."
                    );

                }

                if (!response.ok) {

                    throw new Error(
                        "Check the date range and analytics filters."
                    );

                }

                const payload = await response.json();

                if (
                    disposed ||
                    controller !== active ||
                    !root.isConnected
                ) return;

                if (!payload.success || !payload.data) {

                    throw new Error(
                        "Invalid analytics response."
                    );

                }

                render(
                    payload.data,
                    params.get("dataset")
                );

                applied = params;

                get("haStatus").textContent =
                    format(data.summary.total, "", 0) +
                    " matching readings · Updated " +
                    new Date().toLocaleTimeString();

            } catch (err) {

                if (
                    disposed ||
                    controller !== active ||
                    !root.isConnected
                ) return;

                error.textContent = err.name === "AbortError"
                    ? "Analytics request timed out."
                    : err.message;

                error.hidden = false;

                get("haStatus").textContent =
                    "Displayed analytics may be outdated.";

            } finally {

                clearTimeout(deadline);

                if (
                    !disposed &&
                    controller === active &&
                    root.isConnected
                ) {

                    apply.disabled = false;

                    exportButton.disabled =
                        !applied ||
                        !data?.summary.total ||
                        exporting;

                }

            }

        }

        function dirty() {

            controller?.abort();

            controller = null;

            applied = null;

            apply.disabled = false;
            exportButton.disabled = true;

            get("haStatus").textContent =
                "Filters changed. Click Apply to update analytics.";

        }

        // ==========================================
        // DOWNLOAD FILTERED CSV REPORT
        // ==========================================

        async function download() {

            if (!applied || exporting || disposed) return;

            const params = new URLSearchParams(applied);

            params.delete("metric");

            const url = new URL(
                root.dataset.export,
                window.location.origin
            );

            url.search = params.toString();

            const active = new AbortController();

            exportController = active;

            exporting = true;

            exportButton.disabled = true;

            const deadline = setTimeout(
                () => active.abort(),
                60000
            );

            try {

                const response = await fetch(url, {

                    credentials: "same-origin",
                    cache: "no-store",
                    signal: active.signal

                });

                if (
                    !response.ok ||
                    !response.headers.get("Content-Type")
                        ?.includes("text/csv")
                ) {

                    throw new Error(
                        "Export failed. Check your session and try again."
                    );

                }

                const blob = await response.blob();

                if (disposed || !root.isConnected) return;

                const objectURL = URL.createObjectURL(blob);

                const link = document.createElement("a");

                link.href = objectURL;

                link.download = "predictx_history.csv";

                document.body.append(link);

                link.click();

                link.remove();

                setTimeout(
                    () => URL.revokeObjectURL(objectURL),
                    1000
                );

            } catch (err) {

                if (!disposed && root.isConnected) {

                    error.textContent = err.name === "AbortError"
                        ? "Export timed out."
                        : err.message;

                    error.hidden = false;

                }

            } finally {

                clearTimeout(deadline);

                exporting = false;

                if (!disposed && root.isConnected) {

                    exportButton.disabled =
                        !applied || !data?.summary.total;

                }

            }

        }

        // ==========================================
        // CHART INTERACTION
        // ==========================================

        canvas.addEventListener("mousemove", event => {

            if (!geometry || !data?.trend.length) return;

            const x = event.clientX -
                canvas.getBoundingClientRect().left;

            const index = Math.min(

                geometry.count - 1,

                Math.max(

                    0,

                    Math.round(
                        (x - geometry.left) /
                        (geometry.right - geometry.left) *
                        (geometry.count - 1)
                    )

                )

            );

            const row = data.trend[index];

            get("haPoint").textContent =
                "Reading #" + row.id +
                " · " + (row.timestamp || "Unknown time") +
                " · " + format(row.value, " " + data.unit);

        });

        // ==========================================
        // EVENT LISTENERS
        // ==========================================

        form.addEventListener(
            "change",
            dirty
        );

        form.addEventListener("submit", event => {

            event.preventDefault();

            refresh();

        });

        get("haReset").addEventListener("click", () => {

            form.reset();

            refresh();

        });

        exportButton.addEventListener(
            "click",
            download
        );

        const resize = new ResizeObserver(drawTrend);

        resize.observe(canvas);

        const theme = new MutationObserver(drawTrend);

        theme.observe(
            document.documentElement,
            {
                attributes: true,
                attributeFilter: ["data-theme"]
            }
        );

        refresh();

        // Cleanup during page navigation

        return () => {

            disposed = true;

            controller?.abort();

            exportController?.abort();

            resize.disconnect();

            theme.disconnect();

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