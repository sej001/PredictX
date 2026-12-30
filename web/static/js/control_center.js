(() => {
    "use strict";

    let mounted = null;
    let dispose = () => {};

    function mount() {

        const root = document.getElementById("controlCenter");

        if (root === mounted) return;

        dispose();

        mounted = root;

        dispose = root ? initialize(root) : () => {};
    }

    function initialize(root) {

        const $ = id => root.querySelector("#" + id);

        const mode = $("ccMode");
        const interval = $("ccInterval");

        let state = null;
        let config = null;

        let busy = false;
        let dirty = false;
        let blocked = false;
        let disposed = false;

        let timer;
        let reader;
        let lastConfigAt = 0;

        const alive = () => !disposed && root.isConnected;

        // ==========================================
        // DISPLAY HELPERS
        // ==========================================

        function label(value) {

            return value
                ? String(value).replaceAll("_", " ")
                : "—";
        }

        function date(value) {

            if (!value) return "—";

            const parsed = new Date(value);

            return Number.isNaN(parsed.getTime())
                ? "—"
                : parsed.toLocaleString();
        }

        function message(text = "", error = false) {

            if (!alive()) return;

            $("ccMessage").textContent = text;

            $("ccMessage").hidden = !text;

            $("ccMessage").classList.toggle(
                "cc-error", error
            );
        }

        // ==========================================
        // API REQUEST HANDLER
        // ==========================================

        async function request(url, {
            method = "GET",
            data,
            signal,
            poll = false
        } = {}) {

            const headers = {
                Accept: "application/json"
            };

            if (poll) {

                headers["X-PredictX-Poll"] = "1";
            }

            if (method !== "GET") {

                headers["X-CSRFToken"] = root.dataset.csrf;

                if (data !== undefined) {

                    headers["Content-Type"] = "application/json";
                }
            }

            const response = await fetch(url, {
                method,
                headers,
                signal,
                credentials: "same-origin",
                cache: "no-store",
                body: data === undefined
                    ? undefined
                    : JSON.stringify(data),
            });

            if (!alive()) {

                throw new DOMException(
                    "Page closed",
                    "AbortError"
                );
            }

            if (
                response.status === 401 ||
                response.redirected
            ) {

                blocked = true;

                clearTimeout(timer);

                state = null;

                renderStatus(null);

                $("ccConnection").textContent =
                    "Session disconnected";

                message(
                    "Session expired. Refresh the page and sign in again.",
                    true
                );

                throw new Error(
                    "Session expired. Sign in again."
                );
            }

            const result = await response.json()
                .catch(() => null);

            if (
                !response.ok ||
                result?.success !== true
            ) {

                throw new Error(
                    result?.message || (
                        response.status === 403
                            ? "Access denied."
                            : "Request failed. Refresh and try again."
                    )
                );
            }

            return result;
        }

        // ==========================================
        // RENDER MONITORING STATUS
        // ==========================================

        function renderStatus(value) {

            state = value;

            const status = value?.status || "unknown";

            $("ccMachine").dataset.state = status;

            $("ccState").textContent = label(status);

            const descriptions = {

                stopped:
                    "Ready to start simulated monitoring.",

                starting:
                    "Preparing the dataset and monitoring database.",

                running:
                    "Generating simulated readings and model predictions.",

                stopping:
                    "Waiting for the current operation to finish.",

                error:
                    value?.last_error ||
                    "Monitoring stopped with an error.",

                unknown:
                    "Monitoring status is unavailable.",
            };

            $("ccStateText").textContent =
                descriptions[status] || descriptions.unknown;

            $("ccReadings").textContent = value
                ? new Intl.NumberFormat().format(
                    value.readings_saved
                )
                : "—";

            $("ccRunMode").textContent =
                label(value?.mode);

            $("ccRunInterval").textContent =
                value?.interval
                    ? value.interval + " sec"
                    : "—";

            $("ccLastReading").textContent =
                date(value?.last_reading_at);

            updateButtons();
        }

        // ==========================================
        // CONFIGURATION MANAGEMENT
        // ==========================================

        function updateDraft() {

            dirty = !!(mode && config && (

                mode.value !== config.simulation_mode ||

                Number(interval.value) !==
                    config.monitoring_interval
            ));
        }

        function renderConfig(value, reset = false) {

            const oldMode = mode?.value;

            const oldInterval = Number(interval?.value);

            const preserve = dirty && !reset;

            config = value;

            $("ccDataset").textContent =
                value.dataset_filename;

            $("ccSavedMode").textContent =
                label(value.simulation_mode);

            $("ccSavedInterval").textContent =
                value.monitoring_interval + " sec";

            $("ccSupported").replaceChildren();

            for (const item of value.supported_modes) {

                const tag = document.createElement("span");

                tag.className = "cc-tag";

                tag.textContent = label(item);

                $("ccSupported").append(tag);
            }

            if (mode && interval) {

                mode.replaceChildren();

                if (
                    !value.supported_modes.includes(
                        value.simulation_mode
                    )
                ) {

                    const option = new Option(
                        label(value.simulation_mode) +
                        " (unsupported)",
                        value.simulation_mode
                    );

                    option.disabled = true;

                    mode.add(option);
                }

                for (const item of value.supported_modes) {

                    mode.add(
                        new Option(label(item), item)
                    );
                }

                interval.replaceChildren();

                for (const seconds of value.allowed_intervals) {

                    interval.add(
                        new Option(
                            seconds + " seconds",
                            seconds
                        )
                    );
                }

                mode.value =
                    preserve &&
                    value.supported_modes.includes(oldMode)
                        ? oldMode
                        : value.simulation_mode;

                interval.value =
                    preserve &&
                    value.allowed_intervals.includes(oldInterval)
                        ? oldInterval
                        : value.monitoring_interval;
            }

            updateDraft();

            updateButtons();
        }

        // ==========================================
        // ENABLE AND DISABLE BUTTONS
        // ==========================================

        function updateButtons() {

            const status = state?.status;

            const idle =
                status === "stopped" ||
                status === "error";

            const active =
                status === "starting" ||
                status === "running";

            const supported =
                config?.supported_modes.includes(
                    config.simulation_mode
                );

            $("ccStart").disabled =
                blocked || busy || !idle ||
                !supported || dirty;

            $("ccStop").disabled =
                blocked || busy || !active;

            $("ccRefresh").disabled =
                blocked || busy;

            if (mode) {

                mode.disabled =
                    blocked || busy || !idle || !config;

                interval.disabled = mode.disabled;

                $("ccSave").disabled =
                    mode.disabled ||
                    !dirty ||
                    !config?.supported_modes.includes(mode.value);

                $("ccDiscard").disabled =
                    mode.disabled || !dirty;
            }

            $("ccConfigHint").textContent =

                !config
                    ? "Configuration unavailable. Refresh to try again."

                    : !supported
                    ? "The saved simulation mode is unsupported. An administrator must select a supported mode."

                    : dirty
                    ? "Save or discard unsaved changes before starting."

                    : !idle && mode
                    ? "Stop monitoring before changing the configuration."

                    : !mode
                    ? "Only administrators can modify these settings."

                    : "";
        }

        // ==========================================
        // AUTOMATIC STATUS REFRESH
        // ==========================================

        async function refresh(
            poll = false,
            includeConfig = false
        ) {

            if (!alive() || blocked) return;

            reader?.abort();

            const controller = new AbortController();

            reader = controller;

            const current = () =>
                alive() &&
                reader === controller &&
                !controller.signal.aborted &&
                !blocked;

            async function read(url, onSuccess, onError) {

                try {

                    const result = await request(url, {
                        signal: controller.signal,
                        poll,
                    });

                    if (current()) {

                        onSuccess(result.data);
                    }

                } catch (error) {

                    if (
                        current() &&
                        error.name !== "AbortError"
                    ) {

                        onError(error);
                    }
                }
            }

            const jobs = [

                read(root.dataset.status, value => {

                    renderStatus(value);

                    $("ccConnection").textContent =
                        "Status connected";

                }, error => {

                    renderStatus(null);

                    $("ccConnection").textContent =
                        error.message;
                })
            ];

            if (includeConfig) {

                lastConfigAt = Date.now();

                jobs.push(

                    read(root.dataset.config, value => {

                        renderConfig(value);

                    }, () => {

                        config = null;

                        $("ccDataset").textContent =
                            "Unavailable";

                        $("ccSavedMode").textContent = "—";

                        $("ccSavedInterval").textContent = "—";

                        $("ccSupported").replaceChildren();

                        updateButtons();
                    })
                );
            }

            await Promise.all(jobs);

            if (reader === controller) {

                reader = null;
            }
        }

        function schedule() {

            clearTimeout(timer);

            if (!alive() || blocked || busy) return;

            timer = setTimeout(async () => {

                await refresh(
                    true,
                    Date.now() - lastConfigAt >= 15000
                );

                schedule();

            }, 3000);
        }

        // ==========================================
        // START, STOP AND SAVE OPERATIONS
        // ==========================================

        async function mutate(url, method, data) {

            if (busy || blocked || !alive()) return;

            busy = true;

            clearTimeout(timer);

            reader?.abort();

            updateButtons();

            message();

            try {

                const result = await request(url, {
                    method,
                    data
                });

                if (!alive()) return;

                if (method === "PUT") {

                    renderConfig(result.data, true);

                } else {

                    renderStatus(result.data);
                }

                message(
                    result.message || "Request accepted."
                );

            } catch (error) {

                if (alive()) {

                    message(error.message, true);
                }

            } finally {

                if (alive()) {

                    await refresh(true, true);

                    busy = false;

                    updateButtons();

                    schedule();
                }
            }
        }

        // ==========================================
        // BUTTON EVENTS
        // ==========================================

        $("ccStart").addEventListener("click", () => {

            mutate(root.dataset.start, "POST");
        });

        $("ccStop").addEventListener("click", () => {

            mutate(root.dataset.stop, "POST");
        });

        $("ccRefresh").addEventListener("click", async () => {

            clearTimeout(timer);

            await refresh(false, true);

            schedule();
        });

        if (mode && interval) {

            const change = () => {

                updateDraft();

                updateButtons();
            };

            mode.addEventListener("change", change);

            interval.addEventListener("change", change);

            $("ccDiscard").addEventListener("click", () => {

                if (config) {

                    renderConfig(config, true);
                }
            });

            $("ccForm").addEventListener("submit", event => {

                event.preventDefault();

                if ($("ccSave").disabled) return;

                mutate(root.dataset.config, "PUT", {

                    simulation_mode: mode.value,

                    monitoring_interval: Number(interval.value)
                });
            });
        }

        updateButtons();

        refresh(false, true).then(schedule);

        // Clean up polling when switching dashboard pages.

        return () => {

            disposed = true;

            clearTimeout(timer);

            reader?.abort();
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