// The selector changes presentation without replacing the current document.
const switcher = document.querySelector("[data-experience-switch]");
if (switcher) {
    const status = switcher.querySelector("[role=status]");
    let saving = false;
    switcher.addEventListener("submit", async event => {
        event.preventDefault();
        if (saving) return;
        const values = new FormData(switcher);
        saving = true;
        switcher.setAttribute("aria-busy", "true");
        status.textContent = "";
        try {
            const response = await fetch(switcher.action, {
                method: "POST",
                body: values,
                headers: {Accept: "application/json"},
                credentials: "same-origin",
                redirect: "error",
            });
            if (response.status !== 204) throw new Error("Preference was not saved");
            document.body.dataset.experience = values.get("experience");
            status.textContent = switcher.dataset.saved;
        } catch {
            status.textContent = switcher.dataset.error;
        } finally {
            saving = false;
            switcher.removeAttribute("aria-busy");
        }
    });
}
