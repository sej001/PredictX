(() => {

    function formatAlertTimes() {

        document.querySelectorAll(".ac-local-time").forEach(element => {

            const timestamp = element.getAttribute("datetime");

            if (!timestamp) return;

            const date = new Date(timestamp);

            if (Number.isNaN(date.getTime())) return;

            element.textContent = new Intl.DateTimeFormat("en-IN", {
                timeZone: "Asia/Kolkata",
                day: "2-digit",
                month: "short",
                year: "numeric",
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
                hour12: true
            }).format(date);

        });

    }

    document.addEventListener("DOMContentLoaded", formatAlertTimes);

    document.addEventListener("predictx:page-loaded", formatAlertTimes);

})();