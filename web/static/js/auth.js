document.addEventListener("DOMContentLoaded", () => {

    const root = document.documentElement;

    const themeToggle = document.getElementById("themeToggle");
    const passwordToggle = document.getElementById("passwordToggle");
    const passwordInput = document.getElementById("password");
    const loginForm = document.getElementById("loginForm");
    const loginButton = document.getElementById("loginButton");


    // ==========================================
    // THEME MANAGEMENT
    // ==========================================

    function applyTheme(theme) {

        root.dataset.theme = theme;

        const isDark = theme === "dark";

        themeToggle.innerHTML = isDark
            ? '<i class="bi bi-sun"></i>'
            : '<i class="bi bi-moon-stars"></i>';

        themeToggle.setAttribute(
            "aria-label",
            isDark
                ? "Switch to light theme"
                : "Switch to dark theme"
        );

        document.querySelector('meta[name="theme-color"]')
            ?.setAttribute(
                "content",
                isDark ? "#101016" : "#F4F2FC"
            );

    }


    // Restore saved theme

    let savedTheme = "dark";

    try {

        savedTheme = localStorage.getItem("predictx-theme");

    } catch (error) {

        console.warn("Theme storage unavailable.");

    }

    applyTheme(savedTheme === "light" ? "light" : "dark");


    // Switch theme

    themeToggle.addEventListener("click", () => {

        const newTheme = root.dataset.theme === "dark"
            ? "light"
            : "dark";

        applyTheme(newTheme);

        try {

            localStorage.setItem("predictx-theme", newTheme);

        } catch (error) {

            console.warn("Unable to save theme.");

        }

    });


    // ==========================================
    // PASSWORD VISIBILITY
    // ==========================================

    passwordToggle.addEventListener("click", () => {

        const isHidden = passwordInput.type === "password";

        passwordInput.type = isHidden
            ? "text"
            : "password";

        passwordToggle.innerHTML = isHidden
            ? '<i class="bi bi-eye-slash"></i>'
            : '<i class="bi bi-eye"></i>';

        passwordToggle.setAttribute(
            "aria-label",
            isHidden ? "Hide password" : "Show password"
        );

    });


    // ==========================================
    // LOGIN LOADING STATE
    // ==========================================

    const originalButtonContent = loginButton.innerHTML;

    loginForm.addEventListener("submit", () => {

        loginButton.disabled = true;

        loginButton.setAttribute("aria-busy", "true");

        loginButton.innerHTML = `
            <span class="login-spinner"></span>
            <span>Authenticating...</span>
        `;

    });


    // Reset button when returning through browser history

    window.addEventListener("pageshow", () => {

        loginButton.disabled = false;

        loginButton.removeAttribute("aria-busy");

        loginButton.innerHTML = originalButtonContent;

    });

});
// ==========================================
// INTERACTIVE 3D PARALLAX
// ==========================================

document.addEventListener("DOMContentLoaded", () => {

    const panel = document.querySelector(".visual-panel");
    const stage = document.querySelector(".visual-stage");

    if (!panel || !stage) return;

    const motionPreference = window.matchMedia(
        "(prefers-reduced-motion: reduce)"
    );

    const pointerPreference = window.matchMedia(
        "(hover: hover) and (pointer: fine)"
    );

    let frameId = null;

    function resetParallax() {

        if (frameId !== null) {
            cancelAnimationFrame(frameId);
            frameId = null;
        }

        stage.style.setProperty("--rotate-x", "0deg");
        stage.style.setProperty("--rotate-y", "0deg");
        stage.style.setProperty("--move-x", "0px");
        stage.style.setProperty("--move-y", "0px");

    }

    panel.addEventListener("pointermove", (event) => {

        if (
            motionPreference.matches ||
            !pointerPreference.matches
        ) return;

        const rect = panel.getBoundingClientRect();

        const x = (
            event.clientX - rect.left
        ) / rect.width - 0.5;

        const y = (
            event.clientY - rect.top
        ) / rect.height - 0.5;

        if (frameId !== null) {
            cancelAnimationFrame(frameId);
        }

        frameId = requestAnimationFrame(() => {

            stage.style.setProperty(
                "--rotate-x", `${-y * 14}deg`
            );

            stage.style.setProperty(
                "--rotate-y", `${x * 14}deg`
            );

            stage.style.setProperty(
                "--move-x", `${x * 20}px`
            );

            stage.style.setProperty(
                "--move-y", `${y * 20}px`
            );

            frameId = null;

        });

    });

    panel.addEventListener("pointerleave", resetParallax);

    motionPreference.addEventListener(
        "change", resetParallax
    );

    pointerPreference.addEventListener(
        "change", resetParallax
    );

});