
/* =========================================
   DARE2MATE - HOMEPAGE INTERACTIONS
   ========================================= */

document.addEventListener("DOMContentLoaded", () => {

    const authModal = document.getElementById("authModal");
    const closeModalButton = document.getElementById("closeModal");
    const authForm = document.getElementById("authForm");

    const modalTitle = document.getElementById("modalTitle");
    const authSubmit = document.getElementById("authSubmit");
    const authError = document.getElementById("authError");

    const passwordInput = document.getElementById("password");
    const usernameInput = document.getElementById("username");

    const authTabs = document.querySelectorAll("[data-auth-tab]");
    const playButtons = document.querySelectorAll("[data-open-auth]");

    let currentMode = "register";

    /* -------------------------------------
       OPEN MODAL
    ------------------------------------- */

    function openModal() {
        authModal.classList.add("show");
        authModal.setAttribute("aria-hidden", "false");

        document.body.style.overflow = "hidden";

        clearError();

        setTimeout(() => {
            usernameInput.focus();
        }, 100);
    }

    /* -------------------------------------
       CLOSE MODAL
    ------------------------------------- */

    function closeModal() {
        authModal.classList.remove("show");
        authModal.setAttribute("aria-hidden", "true");

        document.body.style.overflow = "";

        authForm.reset();

        clearError();
    }

    playButtons.forEach(button => {
        button.addEventListener("click", openModal);
    });

    closeModalButton.addEventListener("click", closeModal);

    authModal.addEventListener("click", event => {
        if (event.target === authModal) {
            closeModal();
        }
    });

    document.addEventListener("keydown", event => {
        if (
            event.key === "Escape" &&
            authModal.classList.contains("show")
        ) {
            closeModal();
        }
    });

    /* -------------------------------------
       ERROR MESSAGE
    ------------------------------------- */

    function showError(message) {
        authError.textContent = message;
        authError.classList.add("show");
    }

    function clearError() {
        authError.textContent = "";
        authError.classList.remove("show");
    }

    /* -------------------------------------
       SWITCH REGISTER / LOGIN
    ------------------------------------- */

    function switchMode(mode) {
        currentMode = mode;

        clearError();

        authTabs.forEach(tab => {
            tab.classList.toggle(
                "active",
                tab.dataset.authTab === mode
            );
        });

        if (mode === "register") {
            modalTitle.textContent = "Join Dare2Mate";
            authSubmit.textContent = "Create Account";
            passwordInput.autocomplete = "new-password";
        } else {
            modalTitle.textContent = "Welcome Back";
            authSubmit.textContent = "Login";
            passwordInput.autocomplete = "current-password";
        }
    }

    authTabs.forEach(tab => {
        tab.addEventListener("click", () => {
            switchMode(tab.dataset.authTab);
        });
    });

    /* -------------------------------------
       ROLE-BASED REDIRECTION
    ------------------------------------- */

    function redirectAfterLogin(profile) {

        sessionStorage.setItem(
            "dare2mate_username",
            profile.username
        );

        closeModal();

        const isAdmin =
            profile.is_staff === true ||
            profile.is_superuser === true;

        if (isAdmin) {
            window.location.replace("admin-dashboard.html");
        } else {
            window.location.replace("lobby.html");
        }
    }

    /* -------------------------------------
       FORM SUBMISSION
    ------------------------------------- */

    authForm.addEventListener("submit", async event => {

        event.preventDefault();

        clearError();

        const submittedMode = currentMode;

        const username = usernameInput.value.trim();
        const password = passwordInput.value;

        if (!username || !password) {
            showError("Please enter your username and password.");
            return;
        }

        if (
            submittedMode === "register" &&
            password.length < 8
        ) {
            showError("Password must contain at least 8 characters.");
            return;
        }

        authSubmit.disabled = true;
        authSubmit.textContent = "Please wait...";

        try {

            if (submittedMode === "register") {
                await registerUser(username, password);
                await loginUser(username, password);
            } else {
                await loginUser(username, password);
            }

            const profile = await getUserProfile();

            if (!profile || !profile.username) {
                throw new Error(
                    "Could not verify your account. Please try again."
                );
            }

            redirectAfterLogin(profile);

        } catch (error) {

            console.error("Authentication error:", error);

            showError(error.message);

        } finally {

            authSubmit.disabled = false;

            authSubmit.textContent =
                currentMode === "register"
                    ? "Create Account"
                    : "Login";
        }
    });

});
