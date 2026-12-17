document.querySelectorAll(".toggle-visibility").forEach(function (button) {
    button.addEventListener("click", function () {
        var input = document.getElementById(button.dataset.target);
        if (!input) {
            return;
        }

        var isVisible = input.type === "password";
        input.type = isVisible ? "text" : "password";
        button.textContent = isVisible ? "Hide" : "Show";
        button.setAttribute("aria-pressed", String(isVisible));
    });
});
