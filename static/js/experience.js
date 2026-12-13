// The selector changes presentation without replacing the current document.
const switcher = document.querySelector("[data-experience-switch]");
if (switcher) {
    const status = switcher.querySelector("[role=status]");
    const choice = switcher.elements.experience;
    const apply = switcher.querySelector("button");
    let saving = false;
    switcher.addEventListener("submit", async event => {
        event.preventDefault();
        if (saving) return;
        const values = new FormData(switcher);
        const restoreChoiceFocus = document.activeElement === choice;
        saving = true;
        switcher.setAttribute("aria-busy", "true");
        choice.disabled = true;
        apply.setAttribute("aria-disabled", "true");
        status.textContent = switcher.dataset.saving;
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
            choice.value = document.body.dataset.experience;
            status.textContent = switcher.dataset.error;
        } finally {
            saving = false;
            choice.disabled = false;
            apply.removeAttribute("aria-disabled");
            switcher.removeAttribute("aria-busy");
            if (restoreChoiceFocus && document.activeElement === document.body) choice.focus();
        }
    });
}
