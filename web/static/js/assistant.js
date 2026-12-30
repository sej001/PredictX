document.addEventListener("DOMContentLoaded", () => {

    const root = document.getElementById("predictxAssistant");

    if (!root) return;

    const launcher = document.getElementById("aiLauncher");
    const panel = document.getElementById("aiPanel");
    const close = document.getElementById("aiClose");
    const form = document.getElementById("aiForm");
    const input = document.getElementById("aiInput");
    const send = document.getElementById("aiSend");
    const messages = document.getElementById("aiMessages");

    let history = [];
    let busy = false;


    // OPEN AND CLOSE CHAT

    function setPanel(open) {

        panel.hidden = !open;

        launcher.setAttribute(
            "aria-expanded",
            String(open)
        );

        if (open) {
            input.focus();
        } else {
            launcher.focus();
        }
    }

    launcher.addEventListener("click", () => {
        setPanel(panel.hidden);
    });

    close.addEventListener("click", () => {
        setPanel(false);
    });

    panel.addEventListener("keydown", event => {
        if (event.key === "Escape") {
            setPanel(false);
        }
    });


    // DISPLAY MESSAGE

    function addMessage(content, role) {

        const message = document.createElement("div");

        message.classList.add(
            "px-ai-message",
            role
        );

        message.textContent = content;

        messages.appendChild(message);

        messages.scrollTop = messages.scrollHeight;

        return message;
    }


    // SEND QUESTION TO GEMINI BACKEND

    form.addEventListener("submit", async event => {

        event.preventDefault();

        const question = input.value.trim();

        if (!question || busy) return;

        busy = true;
        send.disabled = true;

        addMessage(question, "user");

        input.value = "";

        const pending = addMessage(
            "Analyzing your machine data...",
            "assistant"
        );

        try {

            const response = await fetch(
                root.dataset.endpoint,
                {
                    method: "POST",

                    credentials: "same-origin",

                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": root.dataset.csrf
                    },

                    body: JSON.stringify({
                        question: question,
                        history: history.slice(-6)
                    })
                }
            );

            const result = await response.json()
                .catch(() => null);

            if (!response.ok || !result?.success) {

                pending.textContent =
                    result?.message ||
                    result?.response ||
                    "Request failed. Please refresh and try again.";

                return;
            }

            if (typeof result.response !== "string") {

                pending.textContent =
                    "No valid response received.";

                return;
            }

            pending.textContent = result.fallback_used
                ? "Data-based fallback\n\n" + result.response
                : result.response;

            history.push({
                role: "user",
                content: question
            });

            history.push({
                role: "assistant",
                content: result.response
            });

            history = history.slice(-6);

        } catch (error) {

            pending.textContent =
                "Unable to connect to PredictX AI.";

        } finally {

            busy = false;
            send.disabled = false;

            messages.scrollTop = messages.scrollHeight;

            if (!panel.hidden) {
                input.focus();
            }
        }

    });

});