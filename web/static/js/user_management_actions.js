(() => {

    "use strict";

    let activeRoot = null;

    let cleanup = () => {};


    // ==========================================
    // INITIALIZE ACCOUNT ACTIONS
    // ==========================================

    function initialize() {

        const root = document.getElementById(
            "userManagement"
        );

        if (root === activeRoot) {
            return;
        }

        cleanup();

        activeRoot = root;

        cleanup = root
            ? initializeActions(root)
            : () => {};

    }


    function initializeActions(root) {

        const $ = id => root.querySelector("#" + id);

        const api = root.dataset.api;

        const currentUserId = Number(
            root.dataset.currentUser
        );

        const dialog = $("umDialog");

        const form = $("umAccountForm");

        const fields = form.elements;

        const notification = $("umActionNotification");

        document.body.append(notification);

        let selectedUser = null;

        let pendingAction = null;

        let mode = "create";

        let busy = false;

        let disposed = false;

        let notificationTimer;

        let focusReturn = null;

        const isActive = () =>
            !disposed && root.isConnected;


        // ==========================================
        // ENABLE MANAGEMENT BUTTONS
        // ==========================================

        root.dataset.actionsReady = "true";

        $("umCreate").disabled = false;

        root.querySelectorAll(".um-manage")
            .forEach(button => {

                button.disabled = false;

            });


        // ==========================================
        // ERROR HANDLING
        // ==========================================

        function showError(message = "") {

            $("umFormError").textContent = message;

            $("umFormError").hidden = !message;

        }


        // ==========================================
        // NOTIFICATIONS
        // ==========================================

        function notify(message) {

            if (!isActive()) {
                return;
            }

            clearTimeout(notificationTimer);

            notification.textContent = message;

            notification.hidden = false;

            notificationTimer = setTimeout(() => {

                notification.hidden = true;

            }, 5000);

        }


        // ==========================================
        // API REQUEST
        // ==========================================

        async function request(url, method, data) {

            const headers = {

                "Accept": "application/json",

                "X-CSRFToken": root.dataset.csrf

            };

            if (data !== undefined) {

                headers["Content-Type"] =
                    "application/json";

            }

            const response = await fetch(url, {

                method: method,

                credentials: "same-origin",

                cache: "no-store",

                headers: headers,

                body: data === undefined

                    ? undefined

                    : JSON.stringify(data)

            });

            if (
                response.redirected ||
                response.status === 401
            ) {

                throw new Error(
                    "Your session has expired. Please refresh and sign in again."
                );

            }

            let result;

            try {

                result = await response.json();

            } catch {

                throw new Error(

                    response.status === 400

                        ? "Request validation failed. Refresh the page and try again."

                        : "Unexpected server response."

                );

            }

            if (
                !response.ok ||
                result.success !== true
            ) {

                throw new Error(

                    result.message ||

                    "The requested action could not be completed."

                );

            }

            return result;

        }


        // ==========================================
        // DIALOG STATE
        // ==========================================

        function showPanel(panel) {

            form.hidden = panel !== "form";

            $("umConfirmation").hidden =
                panel !== "confirmation";

            $("umTemporaryPassword").hidden =
                panel !== "password";

            $("umCloseDialog").hidden =
                panel === "password";

            showError();

        }

        function setDialogTitle(title, description) {

            $("umDialogTitle").textContent = title;

            $("umDialogDescription").textContent =
                description;

        }


        // ==========================================
        // ROLE DESCRIPTION
        // ==========================================

        function updateRoleHint() {

            $("umRoleHint").textContent =

                fields.role.value === "admin"

                    ? "Administrators can manage accounts and system settings."

                    : "Workers can monitor machines and start or stop monitoring.";

        }

        fields.role.addEventListener(
            "change",
            updateRoleHint
        );


        // ==========================================
        // OPEN CREATE ACCOUNT
        // ==========================================

        function openCreateAccount() {

            focusReturn = document.activeElement;

            mode = "create";

            selectedUser = null;

            pendingAction = null;

            form.reset();

            fields.username.disabled = false;

            fields.role.disabled = false;

            fields.role.value = "worker";

            $("umUsernameHint").textContent =
                "Letters, numbers, dots, underscores and hyphens.";

            $("umSecurityActions").hidden = true;

            $("umSaveAccount").textContent =
                "Create account";

            showPanel("form");

            updateRoleHint();

            setDialogTitle(

                "Create account",

                "A temporary password will be generated automatically."

            );

            dialog.showModal();

            fields.full_name.focus();

        }

        $("umCreate").addEventListener(
            "click",
            openCreateAccount
        );


        // ==========================================
        // OPEN MANAGE ACCOUNT
        // ==========================================

        function openManageAccount(user) {

            focusReturn = document.activeElement;

            mode = "edit";

            selectedUser = user;

            pendingAction = null;

            form.reset();

            fields.full_name.value = user.full_name;

            fields.username.value = user.username;

            fields.email.value = user.email;

            fields.role.value = user.role;

            fields.username.disabled = true;

            $("umUsernameHint").textContent =
                "Username cannot be changed.";

            const isSelf =
                Number(user.id) === currentUserId;

            fields.role.disabled = isSelf;

            $("umSecurityActions").hidden = false;

            $("umSaveAccount").textContent =
                "Save changes";

            $("umAccountInfo").textContent =

                isSelf

                    ? "You cannot disable, demote, reset or revoke your own account here."

                    : user.account_active

                        ? "This account is currently enabled."

                        : "This account is currently disabled.";

            $("umToggleAccount")
                .querySelector("span")
                .textContent = user.account_active

                    ? "Disable account"

                    : "Enable account";

            $("umToggleAccount").disabled = isSelf;

            $("umResetPassword").disabled =
                isSelf || !user.account_active;

            $("umRevokeSessions").disabled = isSelf;

            showPanel("form");

            updateRoleHint();

            setDialogTitle(

                "Manage account",

                "Update account information and access permissions."

            );

            dialog.showModal();

            fields.full_name.focus();

        }


        // Receive the selected user from our table module.

        root.addEventListener(
            "predictx:manage-user",
            event => {

                openManageAccount(event.detail);

            }
        );


        // ==========================================
        // BUSY STATE
        // ==========================================

        function setBusy(value) {

            busy = value;

            dialog.setAttribute(
                "aria-busy",
                String(value)
            );

            dialog.querySelectorAll(
                "button, input, select"
            ).forEach(element => {

                if (value) {

                    if (!element.disabled) {

                        element.dataset.busyDisabled =
                            "true";

                        element.disabled = true;

                    }

                } else if (
                    element.dataset.busyDisabled
                ) {

                    element.disabled = false;

                    delete element.dataset.busyDisabled;

                }

            });

        }


        // ==========================================
        // CLEAR TEMPORARY PASSWORD
        // ==========================================

        function clearPassword() {

            $("umGeneratedUsername").value = "";

            $("umGeneratedPassword").value = "";

            $("umCopyStatus").textContent = "";

        }


        // ==========================================
        // CLOSE DIALOG
        // ==========================================

        function closeDialog() {

            if (busy || !dialog.open) {
                return;
            }

            clearPassword();

            dialog.close();

        }

        $("umCloseDialog").addEventListener(
            "click",
            closeDialog
        );

        $("umCancel").addEventListener(
            "click",
            closeDialog
        );

        $("umPasswordDone").addEventListener(
            "click",
            closeDialog
        );

        dialog.addEventListener(
            "cancel",
            event => {

                if (
                    busy ||
                    !$("umTemporaryPassword").hidden
                ) {

                    event.preventDefault();

                }

            }
        );

        dialog.addEventListener(
            "close",
            () => {

                clearPassword();

                selectedUser = null;

                pendingAction = null;

                if (isActive()) {

                    const target = focusReturn?.isConnected

                        ? focusReturn

                        : $("umCreate");

                    target.focus();

                }

                focusReturn = null;

            }
        );


        // ==========================================
        // TEMPORARY PASSWORD DISPLAY
        // ==========================================

        function showTemporaryPassword(data) {

            showPanel("password");

            setDialogTitle(

                "Temporary password",

                "Account credentials generated successfully."

            );

            $("umGeneratedUsername").value =
                data.user.username;

            $("umGeneratedPassword").value =
                data.temporary_password;

            $("umPasswordDone").focus();

        }


        // ==========================================
        // COPY PASSWORD
        // ==========================================

        $("umCopyPassword").addEventListener(
            "click",
            async () => {

                const passwordInput =
                    $("umGeneratedPassword");

                if (!passwordInput.value) {
                    return;
                }

                try {

                    await navigator.clipboard.writeText(
                        passwordInput.value
                    );

                    if (isActive() && dialog.open) {

                        $("umCopyStatus").textContent =
                            "Copied. Share privately and clear your clipboard afterward.";

                    }

                } catch {

                    passwordInput.focus();

                    passwordInput.select();

                    $("umCopyStatus").textContent =
                        "Automatic copy is unavailable. Press Ctrl+C to copy the selected password.";

                }

            }
        );


        // ==========================================
        // EXECUTE ACCOUNT ACTION
        // ==========================================

        async function executeAction(
            url,
            method,
            data,
            returnsPassword = false
        ) {

            if (busy) {
                return;
            }

            showError();

            setBusy(true);

            let result;

            try {

                result = await request(
                    url,
                    method,
                    data
                );

            } catch (error) {

                if (isActive()) {

                    showError(

                        error.message +

                        " If the connection was interrupted, refresh the directory before retrying."

                    );

                }

                return;

            } finally {

                setBusy(false);

            }

            if (!isActive()) {
                return;
            }

            if (returnsPassword) {

                if (
                    typeof result.data?.temporary_password
                        !== "string" ||
                    !result.data?.user
                ) {

                    showError(
                        "The operation succeeded, but the temporary password was not returned."
                    );

                    root.dispatchEvent(
                        new CustomEvent(
                            "predictx:users-refresh"
                        )
                    );

                    return;

                }

                showTemporaryPassword(result.data);

            } else {

                closeDialog();

            }

            notify(
                result.message ||
                "Account updated successfully."
            );

            root.dispatchEvent(
                new CustomEvent(
                    "predictx:users-refresh"
                )
            );

        }


        // ==========================================
        // CREATE & EDIT ACCOUNT FORM
        // ==========================================

        form.addEventListener(
            "submit",
            event => {

                event.preventDefault();

                if (busy) {
                    return;
                }

                const data = {

                    full_name:
                        fields.full_name.value.trim(),

                    email:
                        fields.email.value.trim(),

                    role:
                        fields.role.value

                };

                if (mode === "create") {

                    data.username =
                        fields.username.value
                            .trim()
                            .toLowerCase();

                    executeAction(

                        api,

                        "POST",

                        data,

                        true

                    );

                } else if (selectedUser) {

                    const url =
                        api + "/" + selectedUser.id;

                    if (data.role !== selectedUser.role) {

                        confirmAction({

                            url: url,

                            method: "PATCH",

                            data: data,

                            title: "Change account role",

                            message:
                                "Changing this role will modify permissions and invalidate existing sessions.",

                            label: "Change role"

                        });

                    } else {

                        executeAction(

                            url,

                            "PATCH",

                            data

                        );

                    }

                }

            }
        );


        // ==========================================
        // CONFIRM ACCOUNT ACTION
        // ==========================================

        function confirmAction(action) {

            if (busy) {
                return;
            }

            pendingAction = action;

            showPanel("confirmation");

            setDialogTitle(

                action.title,

                "Review this action before continuing."

            );

            $("umConfirmationText").textContent =
                action.message;

            $("umConfirmAction").textContent =
                action.label;

            $("umConfirmBack").focus();

        }

        $("umConfirmBack").addEventListener(
            "click",
            () => {

                pendingAction = null;

                showPanel("form");

                setDialogTitle(

                    "Manage account",

                    "Update account information and access permissions."

                );

                fields.full_name.focus();

            }
        );

        $("umConfirmAction").addEventListener(
            "click",
            () => {

                if (pendingAction) {

                    executeAction(

                        pendingAction.url,

                        pendingAction.method,

                        pendingAction.data,

                        pendingAction.returnsPassword

                    );

                }

            }
        );


        // ==========================================
        // ENABLE / DISABLE ACCOUNT
        // ==========================================

        $("umToggleAccount").addEventListener(
            "click",
            () => {

                if (!selectedUser) {
                    return;
                }

                const active =
                    selectedUser.account_active;

                const action = active

                    ? "disable"

                    : "enable";

                const label = active

                    ? "Disable account"

                    : "Enable account";

                confirmAction({

                    url:
                        api +
                        "/" +
                        selectedUser.id +
                        "/" +
                        action,

                    method: "POST",

                    title: label,

                    message: active

                        ? "This user will lose access and existing sessions will be invalidated."

                        : "This user will be allowed to sign in again with valid credentials.",

                    label: label

                });

            }
        );


        // ==========================================
        // RESET PASSWORD
        // ==========================================

        $("umResetPassword").addEventListener(
            "click",
            () => {

                if (!selectedUser) {
                    return;
                }

                confirmAction({

                    url:
                        api +
                        "/" +
                        selectedUser.id +
                        "/reset-password",

                    method: "POST",

                    title: "Reset password",

                    message:
                        "A new temporary password will be generated. The existing password and active sessions will be invalidated.",

                    label: "Reset password",

                    returnsPassword: true

                });

            }
        );


        // ==========================================
        // REVOKE SESSIONS
        // ==========================================

        $("umRevokeSessions").addEventListener(
            "click",
            () => {

                if (!selectedUser) {
                    return;
                }

                confirmAction({

                    url:
                        api +
                        "/" +
                        selectedUser.id +
                        "/revoke-sessions",

                    method: "POST",

                    title: "Revoke sessions",

                    message:
                        "All existing sessions for this account will be invalidated. The user's password will remain unchanged.",

                    label: "Revoke sessions"

                });

            }
        );


        // Clear displayed credentials on browser exit.

        function handlePageHide() {

            clearPassword();

            if (dialog.open) {
                dialog.close();
            }

        }

        window.addEventListener(
            "pagehide",
            handlePageHide
        );


        // ==========================================
        // CLEANUP ON NAVIGATION
        // ==========================================

        return () => {

            disposed = true;

            clearTimeout(notificationTimer);

            notification.remove();

            clearPassword();

            if (dialog.open) {
                dialog.close();
            }

            window.removeEventListener(
                "pagehide",
                handlePageHide
            );

        };

    }


    // ==========================================
    // DASHBOARD NAVIGATION SUPPORT
    // ==========================================

    document.addEventListener(
        "DOMContentLoaded",
        initialize
    );

    document.addEventListener(
        "predictx:page-loaded",
        initialize
    );

})();