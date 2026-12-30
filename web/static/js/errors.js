document.addEventListener("DOMContentLoaded", () => {

    let savedTheme = "dark";

    try {

        const theme = localStorage.getItem(
            "predictx-theme"
        );

        if (theme === "light" || theme === "dark") {

            savedTheme = theme;

        }

    } catch (error) {

        // Use the default theme if storage is unavailable.

    }

    document.documentElement.setAttribute(
        "data-theme",
        savedTheme
    );

});