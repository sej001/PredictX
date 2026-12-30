
document.addEventListener("DOMContentLoaded", () => {

    const shell = document.getElementById("dashboardShell");
    const sidebar = document.getElementById("predictxSidebar");
    const toggle = document.getElementById("sidebarToggle");
    const navigation = document.getElementById("sidebarNavigation");
    const indicator = document.getElementById("sidebarActiveIndicator");

    const mobileToggle = document.getElementById("mobileMenuToggle");
    const backdrop = document.getElementById("sidebarBackdrop");

    if (!shell || !sidebar || !toggle ||
        !navigation || !indicator) {
        return;
    }

    const STORAGE_KEY = "predictx-sidebar-collapsed";

    const mobileQuery = window.matchMedia(
        "(max-width: 768px)"
    );


    // ==========================================
    // ACTIVE NAVIGATION INDICATOR
    // ==========================================

    function updateIndicator() {

        const activeLink = navigation.querySelector(
            ".sidebar-link.active"
        );

        if (!activeLink) {
            indicator.style.opacity = "0";
            return;
        }

        const navRect = navigation.getBoundingClientRect();
        const linkRect = activeLink.getBoundingClientRect();

        const offset =
            linkRect.top -
            navRect.top +
            navigation.scrollTop;

        indicator.style.height = `${linkRect.height}px`;

        indicator.style.transform =
            `translateY(${offset}px)`;

        indicator.style.opacity = "1";

        navigation.classList.add("indicator-ready");
    }


    // ==========================================
    // DESKTOP SIDEBAR STATE
    // ==========================================

    function applyCollapsedState(collapsed) {

        shell.classList.toggle(
            "sidebar-collapsed",
            collapsed
        );

        toggle.setAttribute(
            "aria-expanded",
            String(!collapsed)
        );

        toggle.setAttribute(
            "aria-label",
            collapsed
                ? "Expand sidebar"
                : "Collapse sidebar"
        );

        toggle.title = collapsed
            ? "Expand sidebar"
            : "Collapse sidebar";

        navigation.querySelectorAll(".sidebar-link")
            .forEach(link => {

                link.title = collapsed
                    ? link.dataset.tooltip || ""
                    : "";
            });

        requestAnimationFrame(updateIndicator);
    }


    function loadSidebarState() {

        try {

            return localStorage.getItem(
                STORAGE_KEY
            ) === "true";

        } catch (error) {

            return false;
        }
    }


    function saveSidebarState(collapsed) {

        try {

            localStorage.setItem(
                STORAGE_KEY,
                String(collapsed)
            );

        } catch (error) {

            // Sidebar remains usable without storage.
        }
    }


    applyCollapsedState(loadSidebarState());


    toggle.addEventListener("click", () => {

        const collapsed = !shell.classList.contains(
            "sidebar-collapsed"
        );

        applyCollapsedState(collapsed);

        saveSidebarState(collapsed);
    });


    // ==========================================
    // MOBILE NAVIGATION
    // ==========================================

    function setMobileSidebar(open, restoreFocus = true) {

        shell.classList.toggle(
            "mobile-sidebar-open",
            open
        );

        if (backdrop) {
            backdrop.hidden = !open;
        }

        if (mobileToggle) {

            mobileToggle.setAttribute(
                "aria-expanded",
                String(open)
            );

            mobileToggle.setAttribute(
                "aria-label",
                open ? "Close navigation" : "Open navigation"
            );
        }

        sidebar.inert = mobileQuery.matches && !open;

        if (open) {

            requestAnimationFrame(() => {

                updateIndicator();

                const firstLink = sidebar.querySelector(
                    ".sidebar-link.active"
                );

                firstLink?.focus();
            });

        } else if (restoreFocus && mobileQuery.matches) {

            mobileToggle?.focus();
        }
    }


    mobileToggle?.addEventListener("click", () => {

        const open = !shell.classList.contains(
            "mobile-sidebar-open"
        );

        setMobileSidebar(open);
    });


    backdrop?.addEventListener("click", () => {

        setMobileSidebar(false);
    });


    document.addEventListener("keydown", event => {

        if (
            event.key === "Escape" &&
            shell.classList.contains("mobile-sidebar-open")
        ) {
            setMobileSidebar(false);
        }
    });


    // ==========================================
    // RESPONSIVE UPDATES
    // ==========================================

    mobileQuery.addEventListener("change", () => {

        setMobileSidebar(false, false);

        requestAnimationFrame(updateIndicator);
    });


    if (typeof ResizeObserver !== "undefined") {

        const observer = new ResizeObserver(() => {

            updateIndicator();
        });

        observer.observe(navigation);
    }


    sidebar.inert = mobileQuery.matches;

    window.addEventListener("resize", updateIndicator);

    document.fonts?.ready.then(updateIndicator);

    requestAnimationFrame(updateIndicator);

});
