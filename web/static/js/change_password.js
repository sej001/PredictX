
document.addEventListener("DOMContentLoaded", () => {

    const root = document.documentElement;

    const themeToggle =
        document.getElementById("themeToggle");

    const form =
        document.getElementById("passwordChangeForm");

    const currentPassword =
        document.getElementById("currentPassword");

    const newPassword =
        document.getElementById("newPassword");

    const confirmPassword =
        document.getElementById("confirmPassword");

    const updateButton =
        document.getElementById("updatePasswordButton");

    const strengthBars =
        document.getElementById("strengthBars");

    const strengthText =
        document.getElementById("strengthText");

    const passwordMatch =
        document.getElementById("passwordMatch");

    const originalButtonContent =
        updateButton.innerHTML;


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

    let savedTheme = "dark";

    try {

        savedTheme =
            localStorage.getItem("predictx-theme");

    } catch {

        console.warn("Theme storage unavailable.");

    }

    applyTheme(
        savedTheme === "light" ? "light" : "dark"
    );

    themeToggle.addEventListener("click", () => {

        const theme = root.dataset.theme === "dark"
            ? "light"
            : "dark";

        applyTheme(theme);

        try {

            localStorage.setItem(
                "predictx-theme",
                theme
            );

        } catch {

            console.warn("Unable to save theme.");

        }

    });


    // ==========================================
    // PASSWORD VISIBILITY
    // ==========================================

    document.querySelectorAll(
        "[data-password-target]"
    ).forEach(button => {

        const input = document.getElementById(
            button.dataset.passwordTarget
        );

        const fieldName =
            button.getAttribute("aria-label")
                .replace(/^Show /, "");

        button.addEventListener("click", () => {

            const hidden =
                input.type === "password";

            input.type = hidden
                ? "text"
                : "password";

            button.innerHTML = hidden
                ? '<i class="bi bi-eye-slash"></i>'
                : '<i class="bi bi-eye"></i>';

            button.setAttribute(
                "aria-label",
                `${hidden ? "Hide" : "Show"} ${fieldName}`
            );

        });

    });


    // ==========================================
    // PASSWORD STRENGTH HEURISTIC
    // ==========================================

    function getPasswordStrength(password) {

        if (!password) return 0;

        if (
            [...password].length < 12 ||
            !password.trim()
        ) return 1;

        let score = 2;

        const categories = [
            /[a-z]/.test(password),
            /[A-Z]/.test(password),
            /[0-9]/.test(password),
            /[^a-zA-Z0-9\s]/.test(password)
        ].filter(Boolean).length;

        if (
            [...password].length >= 16 ||
            categories >= 3
        ) score = 3;

        if (
            [...password].length >= 20 &&
            new Set(password).size >= 10
        ) score = 4;

        if (
            /(.)\1{3,}/u.test(password) ||
            /password|123456|qwerty/i.test(password)
        ) score = Math.min(score, 2);

        return score;

    }

    function updateStrength() {

        const level = getPasswordStrength(
            newPassword.value
        );

        const labels = [
            "Not entered",
            "Weak",
            "Basic",
            "Moderate",
            "Strong estimate"
        ];

        strengthBars.dataset.level = level;
        strengthText.dataset.level = level;

        strengthText.textContent = labels[level];

    }


    // ==========================================
    // REQUIREMENT INDICATORS
    // ==========================================

    function setRequirement(id, valid) {

        const element =
            document.getElementById(id);

        element.classList.toggle(
            "requirement-met",
            valid
        );

        element.querySelector("i").className =
            valid
                ? "bi bi-check-circle-fill"
                : "bi bi-circle";

    }

    function updateRequirements() {

        const password = newPassword.value;

        const length = [...password].length;

        const validLength =
            length >= 12 &&
            length <= 128 &&
            Boolean(password.trim());

        const different =
            Boolean(currentPassword.value) &&
            Boolean(password) &&
            password !== currentPassword.value;

        setRequirement(
            "lengthRequirement",
            validLength
        );

        setRequirement(
            "differenceRequirement",
            different
        );

        let error = "";

        if (password && !validLength) {

            error =
                "Use 12 to 128 characters and avoid an all-whitespace password.";

        } else if (
            password &&
            password === currentPassword.value
        ) {

            error =
                "Your new password must differ from your temporary password.";

        }

        newPassword.setCustomValidity(error);

    }


    // ==========================================
    // PASSWORD MATCHING
    // ==========================================

    function updatePasswordMatch() {

        const wrapper =
            confirmPassword.closest(".input-wrapper");

        wrapper.classList.remove(
            "password-valid",
            "password-invalid"
        );

        passwordMatch.classList.remove(
            "is-match",
            "is-mismatch"
        );

        if (!confirmPassword.value) {

            passwordMatch.textContent = "";

            confirmPassword.setCustomValidity("");

            return;

        }

        const matches =
            newPassword.value ===
            confirmPassword.value;

        if (matches) {

            wrapper.classList.add("password-valid");

            passwordMatch.classList.add("is-match");

            passwordMatch.textContent =
                "✓ Passwords match";

            confirmPassword.setCustomValidity("");

        } else {

            wrapper.classList.add("password-invalid");

            passwordMatch.classList.add("is-mismatch");

            passwordMatch.textContent =
                "Passwords do not match";

            confirmPassword.setCustomValidity(
                "Passwords do not match."
            );

        }

    }

    function updateValidation() {

        updateStrength();
        updateRequirements();
        updatePasswordMatch();

    }

    [
        currentPassword,
        newPassword,
        confirmPassword
    ].forEach(input => {

        input.addEventListener(
            "input",
            updateValidation
        );

        input.addEventListener(
            "change",
            updateValidation
        );

    });


    // ==========================================
    // SUBMISSION LOADING STATE
    // ==========================================

    form.addEventListener("submit", event => {

        updateValidation();

        if (!form.checkValidity()) {

            event.preventDefault();

            form.reportValidity();

            return;

        }

        updateButton.disabled = true;

        updateButton.setAttribute(
            "aria-busy",
            "true"
        );

        updateButton.innerHTML = `
            <span class="login-spinner"
                  aria-hidden="true"></span>
            <span>Securing your account...</span>
        `;

    });

    window.addEventListener("pageshow", () => {

        updateButton.disabled = false;

        updateButton.removeAttribute("aria-busy");

        updateButton.innerHTML =
            originalButtonContent;

        updateValidation();

    });


    // ==========================================
    // INTERACTIVE SHIELD PARALLAX
    // ==========================================

    const panel =
        document.querySelector(".security-visual");

    const stage =
        document.querySelector(".security-stage");

    const motionToggle =
        document.getElementById("motionToggle");

    const motionPreference = window.matchMedia(
        "(prefers-reduced-motion: reduce)"
    );

    const pointerPreference = window.matchMedia(
        "(hover: hover) and (pointer: fine)"
    );

    let frameId = null;
    let motionPaused = false;

    function resetParallax() {

        if (frameId !== null) {

            cancelAnimationFrame(frameId);

            frameId = null;

        }

        stage.style.setProperty(
            "--rotate-x", "0deg"
        );

        stage.style.setProperty(
            "--rotate-y", "0deg"
        );

        stage.style.setProperty(
            "--move-x", "0px"
        );

        stage.style.setProperty(
            "--move-y", "0px"
        );

    }

    panel.addEventListener("pointermove", event => {

        if (
            motionPaused ||
            motionPreference.matches ||
            !pointerPreference.matches
        ) return;

        const rect = panel.getBoundingClientRect();

        const x =
            (event.clientX - rect.left) /
            rect.width - 0.5;

        const y =
            (event.clientY - rect.top) /
            rect.height - 0.5;

        if (frameId !== null) {

            cancelAnimationFrame(frameId);

        }

        frameId = requestAnimationFrame(() => {

            stage.style.setProperty(
                "--rotate-x",
                `${-y * 14}deg`
            );

            stage.style.setProperty(
                "--rotate-y",
                `${x * 14}deg`
            );

            stage.style.setProperty(
                "--move-x",
                `${x * 20}px`
            );

            stage.style.setProperty(
                "--move-y",
                `${y * 20}px`
            );

            frameId = null;

        });

    });

    panel.addEventListener(
        "pointerleave",
        resetParallax
    );

    motionPreference.addEventListener(
        "change",
        resetParallax
    );

    pointerPreference.addEventListener(
        "change",
        resetParallax
    );


    // ==========================================
    // PAUSE ANIMATIONS
    // ==========================================

    motionToggle.addEventListener("click", () => {

        motionPaused = !motionPaused;

        panel.classList.toggle(
            "motion-paused",
            motionPaused
        );

        motionToggle.setAttribute(
            "aria-pressed",
            String(motionPaused)
        );

        motionToggle.innerHTML = motionPaused
            ? '<i class="bi bi-play-circle"></i> Resume animations'
            : '<i class="bi bi-pause-circle"></i> Pause animations';

        resetParallax();

    });

    updateValidation();

});