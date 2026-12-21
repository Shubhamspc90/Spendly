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

var navToggle = document.querySelector(".nav-toggle");
var navMenu = document.getElementById("primary-navigation");

if (navToggle && navMenu) {
    function closeNavMenu() {
        navToggle.setAttribute("aria-expanded", "false");
        navToggle.setAttribute("aria-label", "Open navigation menu");
        navMenu.classList.remove("is-open");
    }

    navToggle.addEventListener("click", function () {
        var isExpanded = navToggle.getAttribute("aria-expanded") === "true";
        navToggle.setAttribute("aria-expanded", String(!isExpanded));
        navToggle.setAttribute(
            "aria-label",
            isExpanded ? "Open navigation menu" : "Close navigation menu"
        );
        navMenu.classList.toggle("is-open", !isExpanded);
    });

    navMenu.addEventListener("click", function (event) {
        if (event.target instanceof Element && event.target.closest("a")) {
            closeNavMenu();
        }
    });

    document.addEventListener("click", function (event) {
        if (
            navToggle.getAttribute("aria-expanded") === "true"
            && !navToggle.contains(event.target)
            && !navMenu.contains(event.target)
        ) {
            closeNavMenu();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (
            event.key === "Escape"
            && navToggle.getAttribute("aria-expanded") === "true"
        ) {
            closeNavMenu();
            navToggle.focus();
        }
    });

    window.addEventListener("resize", function () {
        if (window.matchMedia("(min-width: 601px)").matches) {
            closeNavMenu();
        }
    });
}

document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
        if (!window.confirm(form.dataset.confirm)) {
            event.preventDefault();
        }
    });
});
