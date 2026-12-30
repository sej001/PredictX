(() => {

    "use strict";

    let activePage = null;
    let cleanup = () => {};


    // ==========================================
    // PAGE INITIALIZATION
    // ==========================================

    function initializePage() {

        const root = document.getElementById(
            "userManagement"
        );

        if (root === activePage) {
            return;
        }

        cleanup();

        activePage = root;

        cleanup = root
            ? initializeUserManagement(root)
            : () => {};

    }


    // ==========================================
    // USER MANAGEMENT MODULE
    // ==========================================

    function initializeUserManagement(root) {

        const $ = id => root.querySelector("#" + id);

        const api = root.dataset.api;

        const statisticsApi = root.dataset.stats;

        const currentUserId = Number(
            root.dataset.currentUser
        );

        let currentPage = 1;
        let searchTimer;

        let usersController;
        let statisticsController;

        let disposed = false;

        const counterFrames = new Map();

        const isActive = () =>
            !disposed && root.isConnected;


        // ==========================================
        // SAFE HTML ELEMENT CREATION
        // ==========================================

        function createElement(tag, className, text) {

            const element = document.createElement(tag);

            if (className) {
                element.className = className;
            }

            if (text !== undefined) {
                element.textContent = text;
            }

            return element;

        }


        // ==========================================
        // API REQUEST
        // ==========================================

        async function request(url, signal) {

            const response = await fetch(url, {

                method: "GET",

                credentials: "same-origin",

                cache: "no-store",

                headers: {
                    "Accept": "application/json"
                },

                signal: signal

            });

            if (
                response.redirected ||
                response.status === 401
            ) {

                throw new Error(
                    "Your session has expired. Please sign in again."
                );

            }

            let result;

            try {

                result = await response.json();

            } catch {

                throw new Error(
                    "The server returned an unexpected response."
                );

            }

            if (
                !response.ok ||
                result.success !== true
            ) {

                throw new Error(
                    result.message ||
                    "Unable to retrieve account information."
                );

            }

            return result.data;

        }


        // ==========================================
        // ANIMATED COUNTERS
        // ==========================================

        function animateCounter(element, target) {

            cancelAnimationFrame(
                counterFrames.get(element)
            );

            if (!Number.isFinite(target)) {

                element.textContent = "—";
                return;

            }

            if (
                window.matchMedia(
                    "(prefers-reduced-motion: reduce)"
                ).matches
            ) {

                element.textContent = target;
                return;

            }

            const start = Number(
                element.textContent.trim()
            ) || 0;

            const duration = 650;

            const startTime = performance.now();

            function update(timestamp) {

                if (!isActive()) {
                    return;
                }

                const progress = Math.min(
                    (timestamp - startTime) / duration,
                    1
                );

                const eased =
                    1 - Math.pow(1 - progress, 3);

                element.textContent = Math.round(
                    start + (target - start) * eased
                );

                if (progress < 1) {

                    counterFrames.set(
                        element,
                        requestAnimationFrame(update)
                    );

                } else {

                    counterFrames.delete(element);

                }

            }

            counterFrames.set(
                element,
                requestAnimationFrame(update)
            );

        }


        // ==========================================
        // LOAD ACCOUNT STATISTICS
        // ==========================================

        async function loadStatistics() {

            statisticsController?.abort();

            const controller = new AbortController();

            statisticsController = controller;

            $("umStatsError").hidden = true;

            try {

                const data = await request(
                    statisticsApi,
                    controller.signal
                );

                if (
                    !isActive() ||
                    controller.signal.aborted
                ) {
                    return;
                }

                root.querySelectorAll("[data-stat]")
                    .forEach(element => {

                        const key = element.dataset.stat;

                        animateCounter(
                            element,
                            data[key]
                        );

                    });

            } catch (error) {

                if (
                    !isActive() ||
                    controller.signal.aborted
                ) {
                    return;
                }

                root.querySelectorAll("[data-stat]")
                    .forEach(element => {

                        cancelAnimationFrame(
                            counterFrames.get(element)
                        );

                        element.textContent = "—";

                    });

                $("umStatsError").textContent =
                    "Unable to load account statistics. " +
                    error.message;

                $("umStatsError").hidden = false;

            }

        }


        // ==========================================
        // DATE FORMATTING
        // ==========================================

        function formatDate(value) {

            if (!value) {
                return "Never signed in";
            }

            const normalized = /(?:Z|[+-]\d{2}:\d{2})$/i
                .test(value)
                ? value
                : value + "Z";

            const date = new Date(normalized);

            if (Number.isNaN(date.getTime())) {
                return "Unavailable";
            }

            return new Intl.DateTimeFormat("en-IN", {

                dateStyle: "medium",
                timeStyle: "short",
                timeZone: "UTC"

            }).format(date);

        }


        // ==========================================
        // STATUS BADGES
        // ==========================================

        function createBadge(label, tone) {

            return createElement(
                "span",
                "um-badge um-" + tone,
                label
            );

        }


        // ==========================================
        // USER AVATAR
        // ==========================================

        function getInitials(name) {

            return name.trim()
                .split(/\s+/)
                .slice(0, 2)
                .map(word => Array.from(word)[0])
                .join("")
                .toUpperCase() || "U";

        }


        // ==========================================
        // CREATE USER TABLE ROW
        // ==========================================

        function createUserRow(user) {

            const row = createElement("tr");


            // USER IDENTITY

            const userCell = createElement("td");

            const profile = createElement(
                "div",
                "um-user"
            );

            const avatar = createElement(
                "div",
                "um-avatar",
                getInitials(
                    user.full_name || user.username || "User"
                )
            );

            const details = createElement(
                "div",
                "um-user-details"
            );

            const name = createElement(
                "strong",
                "um-user-name",
                user.full_name
            );

            if (Number(user.id) === currentUserId) {

                const selfBadge = createElement(
                    "span",
                    "um-self-badge",
                    "You"
                );

                name.append(selfBadge);

            }

            const username = createElement(
                "span",
                "um-username",
                "@" + user.username
            );

            const email = createElement(
                "span",
                "um-email",
                user.email
            );

            details.append(
                name,
                username,
                email
            );

            profile.append(
                avatar,
                details
            );

            userCell.append(profile);


            // ACCOUNT ROLE

            const roleCell = createElement("td");

            roleCell.append(

                user.role === "admin"

                    ? createBadge(
                        "Administrator", "purple"
                    )

                    : createBadge(
                        "Worker", "blue"
                    )

            );


            // ACCOUNT STATUS

            const statusCell = createElement("td");

            const statusGroup = createElement(
                "div",
                "um-status-group"
            );

            statusGroup.append(

                user.account_active

                    ? createBadge("Active", "green")

                    : createBadge("Disabled", "red")

            );

            if (user.must_change_password) {

                statusGroup.append(

                    createBadge(
                        "Password change",
                        "amber"
                    )

                );

            }

            statusCell.append(statusGroup);


            // LAST SIGN-IN

            const loginCell = createElement(
                "td",
                "um-date",
                formatDate(user.last_login)
            );


            // MANAGEMENT BUTTON

            const actionCell = createElement("td");

            const manageButton = createElement(
                "button",
                "um-btn um-outline um-manage",
                "Manage"
            );

            manageButton.type = "button";

            manageButton.setAttribute(
                "aria-label",
                "Manage " + user.full_name
            );

            // Enabled when we implement account dialogs.

            manageButton.disabled =
                root.dataset.actionsReady !== "true";

            manageButton.addEventListener(
                "click",
                () => {

                    root.dispatchEvent(
                        new CustomEvent(
                            "predictx:manage-user",
                            { detail: user }
                        )
                    );

                }
            );

            actionCell.append(manageButton);


            // BUILD COMPLETE ROW

            row.append(
                userCell,
                roleCell,
                statusCell,
                loginCell,
                actionCell
            );

            return row;

        }


        // ==========================================
        // TABLE LOADING STATE
        // ==========================================

        function showLoading() {

            const rows = $("umRows");

            rows.replaceChildren();

            rows.setAttribute(
                "aria-busy",
                "true"
            );

            $("umRange").textContent =
                "Loading accounts...";

            $("umPrevious").disabled = true;

            $("umNext").disabled = true;

            for (let i = 0; i < 3; i++) {

                const row = createElement(
                    "tr",
                    "um-loading"
                );

                const cell = createElement("td");

                cell.colSpan = 5;

                cell.append(

                    createElement(
                        "div",
                        "um-skeleton"
                    )

                );

                row.append(cell);

                rows.append(row);

            }

        }


        // ==========================================
        // EMPTY OR ERROR STATE
        // ==========================================

        function showTableMessage(message) {

            const row = createElement("tr");

            const cell = createElement(
                "td",
                "um-empty",
                message
            );

            cell.colSpan = 5;

            row.append(cell);

            $("umRows").replaceChildren(row);

        }


        // ==========================================
        // LOAD USERS
        // ==========================================

        async function loadUsers() {

            if (!isActive()) {
                return;
            }

            usersController?.abort();

            const controller = new AbortController();

            usersController = controller;

            showLoading();

            const params = new URLSearchParams({

                page: currentPage,

                per_page: $("umPageSize").value

            });

            const search = $("umSearch").value.trim();

            const role = $("umRole").value;

            const status = $("umStatus").value;

            if (search) {
                params.set("search", search);
            }

            if (role) {
                params.set("role", role);
            }

            if (status) {
                params.set("status", status);
            }

            try {

                const data = await request(

                    api + "?" + params.toString(),

                    controller.signal

                );

                if (
                    !isActive() ||
                    controller.signal.aborted
                ) {
                    return;
                }

                const users = data.users;

                const pagination = data.pagination;

                const totalPages = Math.max(
                    1,
                    pagination.pages
                );

                if (currentPage > totalPages) {

                    currentPage = totalPages;

                    return loadUsers();

                }

                $("umCount").textContent =
                    pagination.total;

                const rows = $("umRows");

                rows.replaceChildren();

                if (!users.length) {

                    showTableMessage(
                        "No matching accounts found."
                    );

                } else {

                    users.forEach(user => {

                        rows.append(
                            createUserRow(user)
                        );

                    });

                }


                // PAGINATION INFORMATION

                const first = pagination.total

                    ? (pagination.page - 1) *
                        pagination.per_page + 1

                    : 0;

                const last = pagination.total

                    ? first + users.length - 1

                    : 0;

                $("umRange").textContent =
                    `Showing ${first}–${last} of ` +
                    `${pagination.total} accounts`;

                $("umPage").textContent =
                    `${pagination.page} / ${totalPages}`;

                $("umPrevious").disabled =
                    !pagination.has_prev;

                $("umNext").disabled =
                    !pagination.has_next;

            } catch (error) {

                if (
                    !isActive() ||
                    controller.signal.aborted
                ) {
                    return;
                }

                showTableMessage(error.message);

                $("umCount").textContent = "—";

                $("umRange").textContent =
                    "Unable to load accounts.";

                $("umPage").textContent = "—";

            } finally {

                if (
                    isActive() &&
                    usersController === controller
                ) {

                    $("umRows").setAttribute(
                        "aria-busy",
                        "false"
                    );

                }

            }

        }


        // ==========================================
        // SEARCH & FILTER EVENTS
        // ==========================================

        function resetPagination() {

            clearTimeout(searchTimer);

            currentPage = 1;

            loadUsers();

        }

        $("umSearch").addEventListener(
            "input",
            () => {

                clearTimeout(searchTimer);

                usersController?.abort();

                $("umPrevious").disabled = true;

                $("umNext").disabled = true;

                searchTimer = setTimeout(

                    resetPagination,

                    300

                );

            }
        );

        $("umRole").addEventListener(
            "change",
            resetPagination
        );

        $("umStatus").addEventListener(
            "change",
            resetPagination
        );

        $("umPageSize").addEventListener(
            "change",
            resetPagination
        );


        // ==========================================
        // PAGINATION EVENTS
        // ==========================================

        $("umPrevious").addEventListener(
            "click",
            () => {

                if (currentPage > 1) {

                    currentPage--;

                    loadUsers();

                }

            }
        );

        $("umNext").addEventListener(
            "click",
            () => {

                currentPage++;

                loadUsers();

            }
        );


        // ==========================================
        // REFRESH
        // ==========================================

        function refresh() {

            clearTimeout(searchTimer);

            loadStatistics();

            loadUsers();

        }

        $("umRefresh").addEventListener(
            "click",
            refresh
        );

        root.addEventListener(
            "predictx:users-refresh",
            refresh
        );


        // Account creation will be implemented next.

        $("umCreate").disabled =
            root.dataset.actionsReady !== "true";


        // ==========================================
        // INITIAL DATA LOAD
        // ==========================================

        refresh();


        // ==========================================
        // CLEANUP ON PAGE NAVIGATION
        // ==========================================

        return () => {

            disposed = true;

            clearTimeout(searchTimer);

            usersController?.abort();

            statisticsController?.abort();

            counterFrames.forEach(
                frame => cancelAnimationFrame(frame)
            );

            counterFrames.clear();

        };

    }


    // ==========================================
    // SUPPORT SEAMLESS DASHBOARD NAVIGATION
    // ==========================================

    document.addEventListener(
        "DOMContentLoaded",
        initializePage
    );

    document.addEventListener(
        "predictx:page-loaded",
        initializePage
    );

})();