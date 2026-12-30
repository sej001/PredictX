
document.addEventListener("DOMContentLoaded", () => {

    const toggle = document.getElementById(
        "dashboardThemeToggle"
    );

    const root = document.documentElement;

    const STORAGE_KEY = "predictx-theme";


    function loadTheme() {

        try {

            const saved = localStorage.getItem(
                STORAGE_KEY
            );

            return saved === "light"
                ? "light"
                : "dark";

        } catch (error) {

            return "dark";
        }
    }


    function applyTheme(theme) {

        root.setAttribute("data-theme", theme);

        const icon = toggle?.querySelector("i");

        if (icon) {

            icon.className = theme === "dark"
                ? "bi bi-sun"
                : "bi bi-moon-stars";
        }

        const label = theme === "dark"
            ? "Switch to light theme"
            : "Switch to dark theme";

        toggle?.setAttribute("aria-label", label);

        if (toggle) {
            toggle.title = label;
        }

        const metaTheme = document.querySelector(
            'meta[name="theme-color"]'
        );

        metaTheme?.setAttribute(
            "content",
            theme === "dark"
                ? "#101016"
                : "#F4F2FC"
        );
    }


    applyTheme(loadTheme());


    toggle?.addEventListener("click", () => {

        const currentTheme = root.getAttribute(
            "data-theme"
        );

        const nextTheme = currentTheme === "dark"
            ? "light"
            : "dark";

        applyTheme(nextTheme);

        try {

            localStorage.setItem(
                STORAGE_KEY,
                nextTheme
            );

        } catch (error) {

            // Theme still works without storage.
        }
    });

});
