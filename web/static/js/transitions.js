
document.addEventListener("DOMContentLoaded", () => {

    const content = document.getElementById("dashboardContent");
    const navigation = document.getElementById("sidebarNavigation");
    const indicator = document.getElementById("sidebarActiveIndicator");

    if (!content || !navigation || !indicator) {
        return;
    }

    const reducedMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)"
    );

    let navigationController = null;
    let navigationId = 0;


    // ==========================================
    // ANIMATION DELAY
    // ==========================================

    function wait(milliseconds) {

        return new Promise(resolve => {
            window.setTimeout(resolve, milliseconds);
        });
    }


    // ==========================================
    // SLIDING ACTIVE INDICATOR
    // ==========================================

    function setActiveLink(selectedLink) {

        navigation.querySelectorAll(".sidebar-link")
            .forEach(link => {

                link.classList.remove("active");
                link.removeAttribute("aria-current");

            });

        selectedLink.classList.add("active");

        selectedLink.setAttribute(
            "aria-current",
            "page"
        );

        const offset =
            selectedLink.getBoundingClientRect().top -
            navigation.getBoundingClientRect().top +
            navigation.scrollTop;

        indicator.style.height =
            `${selectedLink.offsetHeight}px`;

        indicator.style.transform =
            `translateY(${offset}px)`;

        indicator.style.opacity = "1";
    }


    // ==========================================
    // FIND NAVIGATION LINK
    // ==========================================

    function findNavigationLink(url) {

        const destination = new URL(
            url,
            window.location.href
        );

        return Array.from(
            navigation.querySelectorAll("a.sidebar-link")
        ).find(link => {

            const linkURL = new URL(link.href);

            return linkURL.pathname === destination.pathname;
        });
    }


    // ==========================================
    // SEAMLESS PAGE NAVIGATION
    // ==========================================

    async function navigateTo(url, pushHistory = true) {

        const currentId = ++navigationId;

        // Cancel an older request when the user
        // quickly selects another page.

        navigationController?.abort();

        navigationController = new AbortController();

        const signal = navigationController.signal;

        try {

            // Fetch the authorized Flask page.

            const response = await fetch(url, {

                method: "GET",

                credentials: "same-origin",

                cache: "no-store",

                signal: signal

            });


            // Let Flask handle expired sessions,
            // redirects and permission errors normally.

            if (response.redirected || !response.ok) {

                window.location.assign(
                    response.redirected
                        ? response.url
                        : url
                );

                return;
            }

            const html = await response.text();

            if (currentId !== navigationId) {
                return;
            }


            // Parse the new HTML document.

            const parser = new DOMParser();

            const nextDocument = parser.parseFromString(
                html,
                "text/html"
            );

            const nextContent = nextDocument.getElementById(
                "dashboardContent"
            );

            const nextBreadcrumb = nextDocument.querySelector(
                ".current-page"
            );

            const nextActiveLink = nextDocument.querySelector(
                "#sidebarNavigation a.sidebar-link.active"
            );


            // Fallback to normal navigation when the
            // destination is not a dashboard page.

            if (!nextContent || !nextActiveLink) {

                window.location.assign(url);

                return;
            }

            const selectedLink = findNavigationLink(
                nextActiveLink.href
            );

            if (!selectedLink) {

                window.location.assign(url);

                return;
            }


            // Animate the existing sidebar.

            setActiveLink(selectedLink);


            // Animate the old content out.

            content.classList.remove("page-entering");
            content.classList.add("page-exiting");

            if (!reducedMotion.matches) {

                await wait(180);
            }

            if (currentId !== navigationId) {
                return;
            }


            // Replace ONLY the dashboard content.

            content.innerHTML = nextContent.innerHTML;


            // Update the breadcrumb.

            const currentBreadcrumb = document.querySelector(
                ".current-page"
            );

            if (currentBreadcrumb && nextBreadcrumb) {

                currentBreadcrumb.textContent =
                    nextBreadcrumb.textContent.trim();
            }


            // Update the browser tab title.

            document.title = nextDocument.title;


            // Update the browser URL without reloading.

            if (pushHistory) {

                window.history.pushState(
                    { predictx: true },
                    "",
                    url
                );
            }


            // Animate the new content in.

            content.classList.remove("page-exiting");

            void content.offsetWidth;

            content.classList.add("page-entering");

            window.scrollTo({
                top: 0,
                behavior: "instant"
            });


            // Close the mobile navigation drawer.

            const shell = document.getElementById(
                "dashboardShell"
            );

            if (
                shell?.classList.contains("mobile-sidebar-open")
            ) {

                document.getElementById(
                    "sidebarBackdrop"
                )?.click();
            }


            // Future dashboard modules can listen
            // to this event for initialization.

            document.dispatchEvent(
                new CustomEvent("predictx:page-loaded", {

                    detail: {
                        url: url
                    }

                })
            );

        } catch (error) {

            if (error.name === "AbortError") {
                return;
            }

            if (currentId !== navigationId) {
                return;
            }

            console.error(
                "PredictX navigation failed:",
                error
            );

            window.location.assign(url);
        }
    }


    // ==========================================
    // SIDEBAR CLICK HANDLING
    // ==========================================

    navigation.addEventListener("click", event => {

        const link = event.target.closest(
            "a.sidebar-link[href]"
        );

        if (!link || event.defaultPrevented) {
            return;
        }

        if (
            event.button !== 0 ||
            event.ctrlKey ||
            event.metaKey ||
            event.shiftKey ||
            event.altKey ||
            link.hasAttribute("download") ||
            (link.target && link.target !== "_self")
        ) {
            return;
        }

        const destination = new URL(
            link.href,
            window.location.href
        );

        if (
            destination.origin !== window.location.origin
        ) {
            return;
        }

        event.preventDefault();

        if (
            destination.href === window.location.href &&
            link.classList.contains("active")
        ) {
            return;
        }

        navigateTo(destination.href);
    });


    // ==========================================
    // BROWSER BACK AND FORWARD
    // ==========================================

    window.history.replaceState(
        { predictx: true },
        "",
        window.location.href
    );

    window.addEventListener("popstate", () => {

        navigateTo(
            window.location.href,
            false
        );
    });

});
