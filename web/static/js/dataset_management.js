(() => {
    "use strict";

    function mount() {

        const root = document.getElementById("datasetManagement");

        if (!root || root.dataset.mounted) return;

        root.dataset.mounted = "true";

        const $ = id => root.querySelector("#" + id);

        const api = root.dataset.api;
        const csrf = root.dataset.csrf;
        const input = $("dmFile");
        const progress = $("dmProgress");
        const number = new Intl.NumberFormat();

        let selectedFile = null;
        let busy = false;
        let ready = false;

        let pollNeeded = false;
        let pollTimer = null;
        let rollbackModel = null;


        // ==========================================
        // STATUS AND BUTTON MANAGEMENT
        // ==========================================

        function message(text, error = false) {

            $("dmMessage").textContent = text;

            $("dmMessage").classList.toggle(
                "dm-error", error
            );

            $("dmMessage").hidden = !text;
        }

        function updateButtons() {

            $("dmRefresh").disabled = busy;

            $("dmUpload").disabled =
                busy || !selectedFile || !ready;

            input.disabled = busy;

            root.querySelectorAll("[data-dm-action]")
                .forEach(button => {
                    button.disabled = busy || !ready;
                });
        }

        function formatSize(bytes) {

            return bytes < 1024 * 1024
                ? (bytes / 1024).toFixed(1) + " KiB"
                : (bytes / (1024 * 1024)).toFixed(2) + " MiB";
        }

        function percent(value) {

            return typeof value === "number"
                && Number.isFinite(value)
                ? (value * 100).toFixed(1) + "%"
                : "—";
        }


        // ==========================================
        // API COMMUNICATION
        // ==========================================

        function decode(status, data) {

            if (status === 401) {

                throw new Error(
                    "Session expired. Sign in again."
                );
            }

            if (
                status < 200 ||
                status >= 300 ||
                data?.success !== true
            ) {

                throw new Error(
                    data?.message || (
                        status === 403
                            ? "Access denied."
                            : "Request failed. Refresh and try again."
                    )
                );
            }

            return data;
        }

        async function request(url, method = "GET") {

            const response = await fetch(url, {

                method,

                credentials: "same-origin",

                cache: "no-store",

                headers: {
                    Accept: "application/json",
                    "X-CSRFToken": csrf
                }
            });

            if (response.redirected) {

                throw new Error(
                    "Session expired. Refresh and sign in again."
                );
            }

            const data = await response.json()
                .catch(() => null);

            return decode(
                response.status,
                data
            );
        }


        // ==========================================
        // SAFE ELEMENT CREATION
        // ==========================================

        function cell(row, value) {

            const td = document.createElement("td");

            td.textContent = value;

            row.append(td);

            return td;
        }

        function action(
            container,
            label,
            callback,
            danger = false
        ) {

            const button = document.createElement("button");

            button.type = "button";

            button.className = "dm-button" + (
                danger ? " dm-danger" : ""
            );

            button.dataset.dmAction = "";

            button.textContent = label;

            button.addEventListener(
                "click",
                callback
            );

            container.append(button);
        }


        // ==========================================
        // RENDER DATASET INFORMATION
        // ==========================================

        function render(data) {

            const active = data.datasets.find(
                item => item.is_active
            );

            if (!active) {

                throw new Error(
                    "No active dataset found."
                );
            }

            $("dmActiveName").textContent =
                active.filename;

            $("dmRows").textContent =
                number.format(active.row_count);

            $("dmSize").textContent =
                formatSize(active.size_bytes);

            $("dmLabels").textContent =
                active.has_failure_labels
                    ? number.format(active.failure_label_count)
                    : "Not provided";

            $("dmLabelNote").textContent =
                active.has_failure_labels
                    ? number.format(active.normal_label_count)
                        + " normal labels"
                    : "No ground-truth labels available";

            const modes = $("dmModes");

            modes.replaceChildren();

            for (const mode of active.supported_modes) {

                const tag = document.createElement("span");

                tag.className = "dm-pill";

                tag.textContent = mode.replaceAll("_", " ");

                modes.append(tag);
            }

            $("dmCount").textContent =
                number.format(data.datasets.length);

            const rows = $("dmTableRows");

            rows.replaceChildren();

            for (const dataset of data.datasets) {

                const row = document.createElement("tr");

                cell(row, dataset.filename);

                cell(
                    row,
                    number.format(dataset.row_count)
                );

                cell(
                    row,
                    formatSize(dataset.size_bytes)
                );

                cell(
                    row,
                    dataset.has_failure_labels
                        ? "Included"
                        : "None"
                );

                const status = cell(row, "");

                const badge = document.createElement("span");

                badge.className = "dm-pill" + (
                    dataset.is_active ? " dm-live" : ""
                );

                badge.textContent =
                    dataset.is_active
                        ? "Active"
                        : "Inactive";

                status.append(badge);

                if (dataset.is_builtin) {

                    status.append(" · Built-in");
                }

                const actions = cell(row, "");

                const group = document.createElement("div");

                group.className = "dm-actions";

                actions.append(group);

                const url = api + "/" +
                    encodeURIComponent(dataset.id);


                // Activate simulation dataset

                if (!dataset.is_active) {

                    action(group, "Activate", () => {

                        if (!confirm(
                            "Activate " + dataset.filename +
                            "? Future simulated readings will use this CSV. " +
                            "Check that your simulation mode is supported."
                        )) return;

                        run(async () => {

                            const result = await request(
                                url + "/activate",
                                "POST"
                            );

                            await afterMutation(result.message);
                        });
                    });
                }


                // Protect deployed models

                const protectedByModel =
                    data.deployment?.active?.dataset_id === dataset.id ||
                    data.deployment?.previous?.dataset_id === dataset.id;

                if (
                    !dataset.is_active &&
                    !dataset.is_builtin &&
                    !protectedByModel
                ) {

                    action(group, "Delete", () => {

                        if (!confirm(
                            "Permanently remove " +
                            dataset.filename + "?"
                        )) return;

                        run(async () => {

                            const result = await request(
                                url,
                                "DELETE"
                            );

                            await afterMutation(result.message);
                        });

                    }, true);
                }

                if (protectedByModel) {

                    const note = document.createElement("small");

                    note.className = "dm-muted";

                    note.textContent = "Model protected";

                    group.append(note);

                } else if (!group.children.length) {

                    group.textContent = "Protected";
                }

                rows.append(row);
            }

            renderTraining(data);
        }


        // ==========================================
        // MODEL TRAINING AND DEPLOYMENT
        // ==========================================

        function renderTraining(data) {

            const deployment = data.deployment;

            if (!deployment) {

                throw new Error(
                    "Model deployment API is missing. Check the update."
                );
            }

            const active = deployment.active;

            const report = active.report;

            $("dmModelName").textContent =
                active.filename;

            $("dmModelVersion").textContent =
                "Version: " + active.version;

            $("dmModelThreshold").textContent =
                percent(active.threshold ?? report?.threshold);

            $("dmModelF1").textContent =
                percent(report?.test?.failure_prediction?.f1);

            $("dmModelAP").textContent =
                percent(report?.test?.average_precision);


            // Rollback controls

            rollbackModel = deployment.previous;

            $("dmRollback").hidden =
                !deployment.can_rollback;

            $("dmRollback").style.display =
                deployment.can_rollback ? "" : "none";

            $("dmOriginal").hidden =
                active.version === "original";

            $("dmOriginal").style.display =
                active.version === "original" ? "none" : "";

            $("dmRollbackInfo").textContent =
                rollbackModel
                    ? "Rollback target: " + rollbackModel.filename
                    : "No previous deployment.";


            // Training candidates

            const table = $("dmTrainingRows");

            table.replaceChildren();

            let pending = 0;

            const labels = {

                not_started: "Not started",
                queued: "Queued",
                running: "Training",
                ready: "Ready for review",
                skipped: "Simulation only",
                failed: "Training failed",
                interrupted: "Interrupted",
                unavailable: "Unavailable"
            };

            for (const dataset of data.datasets) {

                const training = dataset.training || {};

                const status =
                    training.status || "not_started";

                const isDeployed =
                    active.dataset_id === dataset.id;

                if (
                    status === "queued" ||
                    status === "running"
                ) {

                    pending++;
                }

                const row = document.createElement("tr");

                cell(row, dataset.filename);

                const statusCell = cell(row, "");

                const badge = document.createElement("span");

                badge.className = "dm-pill" + (
                    isDeployed ? " dm-live" : ""
                );

                badge.textContent = isDeployed
                    ? "Deployed"
                    : (labels[status] || status);

                statusCell.append(badge);

                if (training.message && !isDeployed) {

                    const note = document.createElement("p");

                    note.className = "dm-muted";

                    note.textContent = training.message;

                    statusCell.append(note);
                }


                // Candidate performance metrics

                const report = training.report;

                const metrics =
                    report?.test?.failure_prediction;

                cell(row, percent(report?.threshold));

                cell(row, percent(metrics?.precision));

                cell(row, percent(metrics?.recall));

                cell(row, percent(metrics?.f1));

                cell(
                    row,
                    percent(report?.test?.average_precision)
                );


                // Candidate actions

                const actions = cell(row, "");

                const group = document.createElement("div");

                group.className = "dm-actions";

                actions.append(group);

                const url = api + "/" +
                    encodeURIComponent(dataset.id);

                if (
                    training.candidate_ready &&
                    !isDeployed
                ) {

                    action(group, "Activate model", () => {

                        if (!confirm(
                            "Deploy the candidate trained on " +
                            dataset.filename +
                            "? Future predictions and SHAP will use it. " +
                            "The simulation dataset is unchanged."
                        )) return;

                        run(async () => {

                            const result = await request(
                                url + "/model/activate",
                                "POST"
                            );

                            await afterMutation(result.message);
                        });
                    });

                } else if (
                    [
                        "not_started",
                        "failed",
                        "interrupted",
                        "unavailable"
                    ].includes(status)
                ) {

                    action(
                        group,

                        status === "not_started"
                            ? "Train model"
                            : "Retry training",

                        () => {

                            run(async () => {

                                const result = await request(
                                    url + "/training",
                                    "POST"
                                );

                                await afterMutation(
                                    result.data?.message ||
                                    "Training requested."
                                );
                            });
                        }
                    );

                } else {

                    group.textContent =
                        isDeployed ? "Active" : "—";
                }

                table.append(row);
            }

            pollNeeded = pending > 0;

            $("dmTrainingLive").textContent = pending

                ? pending +
                    " training job(s) in progress. " +
                    "Status refreshes automatically."

                : "";
        }


        // ==========================================
        // AUTOMATIC TRAINING STATUS REFRESH
        // ==========================================

        function schedulePoll() {

            clearTimeout(pollTimer);

            if (!pollNeeded || !root.isConnected) return;

            pollTimer = setTimeout(async () => {

                if (!root.isConnected) return;

                if (busy) {

                    schedulePoll();

                    return;
                }

                busy = true;

                updateButtons();

                try {

                    await refresh();

                } catch (error) {

                    pollNeeded = false;

                    message(
                        "Training status refresh failed. " +
                        error.message,
                        true
                    );

                } finally {

                    busy = false;

                    if (root.isConnected) {

                        updateButtons();

                        schedulePoll();
                    }
                }

            }, 2000);
        }


        // ==========================================
        // REFRESH AND OPERATION HANDLING
        // ==========================================

        async function refresh() {

            ready = false;

            const result = await request(api);

            if (!root.isConnected) return;

            render(result.data);

            ready = true;
        }

        async function afterMutation(text) {

            try {

                await refresh();

                message(
                    text || "Dataset updated."
                );

            } catch (error) {

                message(
                    (text || "Dataset updated.") +
                    " Refresh failed: " +
                    error.message,
                    true
                );
            }
        }

        async function run(task) {

            if (busy || !root.isConnected) return;

            busy = true;

            updateButtons();

            message("");

            try {

                await task();

            } catch (error) {

                if (root.isConnected) {

                    message(
                        error.message,
                        true
                    );
                }

            } finally {

                busy = false;

                if (root.isConnected) {

                    updateButtons();

                    schedulePoll();
                }
            }
        }


        // ==========================================
        // CSV FILE SELECTION
        // ==========================================

        function choose(files) {

            selectedFile = null;

            message("");

            if (files.length !== 1) {

                input.value = "";

                $("dmSelected").textContent =
                    "No file selected";

                if (files.length) {

                    message(
                        "Select exactly one CSV.",
                        true
                    );
                }

            } else {

                const file = files[0];

                if (
                    !file.name.toLowerCase().endsWith(".csv") ||
                    file.size === 0 ||
                    file.size > 10 * 1024 * 1024
                ) {

                    input.value = "";

                    $("dmSelected").textContent =
                        "No file selected";

                    message(
                        "Choose a non-empty CSV up to 10 MiB.",
                        true
                    );

                } else {

                    selectedFile = file;

                    $("dmSelected").textContent =
                        file.name + " · " +
                        formatSize(file.size);
                }
            }

            updateButtons();
        }


        // ==========================================
        // UPLOAD PROGRESS
        // ==========================================

        function sendFile(file) {

            return new Promise((resolve, reject) => {

                const xhr = new XMLHttpRequest();

                const body = new FormData();

                body.append("file", file);

                xhr.open("POST", api);

                xhr.responseType = "json";

                xhr.setRequestHeader(
                    "Accept", "application/json"
                );

                xhr.setRequestHeader(
                    "X-CSRFToken", csrf
                );

                progress.hidden = false;

                progress.value = 0;

                $("dmUploadState").textContent =
                    "Uploading CSV…";

                xhr.upload.onprogress = event => {

                    if (event.lengthComputable) {

                        progress.value =
                            event.loaded /
                            event.total * 100;

                    } else {

                        progress.removeAttribute("value");
                    }
                };

                xhr.upload.onload = () => {

                    progress.removeAttribute("value");

                    $("dmUploadState").textContent =
                        "Validating dataset…";
                };

                xhr.onload = () => {

                    try {

                        resolve(
                            decode(xhr.status, xhr.response)
                        );

                    } catch (error) {

                        reject(error);
                    }
                };

                xhr.onerror = () => reject(
                    new Error(
                        "Upload connection lost. Refresh before retrying."
                    )
                );

                xhr.send(body);
            });
        }


        // ==========================================
        // DRAG AND DROP
        // ==========================================

        input.addEventListener("change", () => {

            choose(input.files);
        });

        const drop = $("dmDrop");

        drop.addEventListener("dragover", event => {

            event.preventDefault();

            if (!busy) {

                drop.classList.add("dm-drag");
            }
        });

        drop.addEventListener("dragleave", () => {

            drop.classList.remove("dm-drag");
        });

        drop.addEventListener("drop", event => {

            event.preventDefault();

            drop.classList.remove("dm-drag");

            if (!busy) {

                input.value = "";

                choose(event.dataTransfer.files);
            }
        });


        // ==========================================
        // UPLOAD BUTTON
        // ==========================================

        $("dmUpload").addEventListener("click", () => {

            if (!selectedFile || !ready) return;

            run(async () => {

                try {

                    const result = await sendFile(
                        selectedFile
                    );

                    input.value = "";

                    selectedFile = null;

                    $("dmSelected").textContent =
                        "No file selected";

                    await afterMutation(result.message);

                } finally {

                    progress.hidden = true;

                    $("dmUploadState").textContent = "";
                }
            });
        });


        // ==========================================
        // MODEL ROLLBACK
        // ==========================================

        $("dmRollback").addEventListener("click", () => {

            if (
                !rollbackModel ||
                !confirm(
                    "Restore " + rollbackModel.filename +
                    "? Future predictions and SHAP will use the previous model."
                )
            ) return;

            run(async () => {

                const result = await request(
                    api + "/models/rollback",
                    "POST"
                );

                await afterMutation(result.message);
            });
        });


        // ==========================================
        // RESTORE ORIGINAL MODEL
        // ==========================================

        $("dmOriginal").addEventListener("click", () => {

            if (!confirm(
                "Restore the original AI4I models? " +
                "Future predictions and SHAP will use them."
            )) return;

            run(async () => {

                const result = await request(
                    api + "/models/original",
                    "POST"
                );

                await afterMutation(result.message);
            });
        });


        // ==========================================
        // REFRESH BUTTON
        // ==========================================

        $("dmRefresh").addEventListener("click", () => {

            run(refresh);
        });

        run(refresh);
    }


    // ==========================================
    // INITIALIZE DATASET MANAGEMENT
    // ==========================================

    document.addEventListener(
        "DOMContentLoaded",
        mount
    );

    document.addEventListener(
        "predictx:page-loaded",
        mount
    );

})();   