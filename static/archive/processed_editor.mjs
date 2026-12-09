const root = document.getElementById("pdf-preview");
const form = document.getElementById("ocr-selection");
const editor = document.getElementById("processed-sequence");
const list = document.getElementById("processed-items");
const source = form.elements.namedItem("selections");
const pages = new Set(JSON.parse(document.getElementById("processed-pages").textContent));
const fields = ["left", "top", "right", "bottom"].map(name => form.elements.namedItem(name));
const pageField = form.elements.namedItem("page");
const regionName = document.getElementById("processed-name");
const addRegion = document.getElementById("processed-add-region");
const addPage = document.getElementById("processed-add-page");
const replace = document.getElementById("processed-replace");
const up = document.getElementById("processed-up");
const down = document.getElementById("processed-down");
const remove = document.getElementById("processed-remove");
const unavailable = document.getElementById("processed-unavailable");

let selection = -1;
let rendered;
let lastPage;
let requestedSelection;
let items = [];
let validDraft = true;

function readDraft() {
    try {
        items = JSON.parse(source.value || "[]") ?? [];
        validDraft = Array.isArray(items) && items.length <= 500 && items.every(item =>
            Number.isInteger(item?.page) && item.page >= 1 && item.page <= 500 &&
            (item.bounds === undefined || (Array.isArray(item.bounds) && item.bounds.length === 4 &&
                item.bounds.every(Number.isFinite))));
    } catch {
        validDraft = false;
    }
    if (!validDraft) items = [];
    selection = -1;
    requestedSelection = undefined;
    paintList();
}

function rectangle() {
    if (!rendered || fields.some(field => field.value === "" || !field.validity.valid)) return null;
    const [left, top, right, bottom] = fields.map(field => Number(field.value) / 100);
    if (left >= right || top >= bottom) return null;
    const { viewport } = rendered;
    const lowerLeft = viewport.convertToPdfPoint(left * viewport.width, bottom * viewport.height);
    const upperRight = viewport.convertToPdfPoint(right * viewport.width, top * viewport.height);
    return [...lowerLeft, ...upperRight];
}

function updateButtons() {
    const ready = validDraft && rendered && root.dataset.rendered === "true" && pages.has(rendered.number);
    addRegion.disabled = !ready || !rectangle() || items.length >= 500;
    addPage.disabled = !ready || items.length >= 500;
    replace.disabled = !ready || !rectangle() || !items[selection]?.bounds ||
        items[selection].page !== rendered?.number;
    up.disabled = selection <= 0;
    down.disabled = selection < 0 || selection >= items.length - 1;
    remove.disabled = selection < 0;
    unavailable.hidden = !rendered || pages.has(rendered.number);
}

function showSelection(item) {
    const { viewport } = rendered;
    regionName.value = item.name ?? "";
    if (item.bounds) {
        const [left, bottom, right, top] = item.bounds;
        const upperLeft = viewport.convertToViewportPoint(left, top);
        const lowerRight = viewport.convertToViewportPoint(right, bottom);
        const percentages = [...upperLeft, ...lowerRight].map((value, index) =>
            Math.round(value / (index % 2 ? viewport.height : viewport.width) * 100000) / 1000);
        fields.forEach((field, index) => { field.value = percentages[index]; });
    } else {
        document.getElementById("ocr-reset").click();
    }
    fields[0].dispatchEvent(new Event("input", { bubbles: true }));
}

function selectItem(index) {
    selection = index;
    const item = items[index];
    requestedSelection = item;
    if (rendered?.number === item.page) {
        showSelection(item);
        requestedSelection = undefined;
    } else {
        pageField.value = item.page;
        pageField.dispatchEvent(new Event("change"));
    }
    list.querySelectorAll("button").forEach((button, position) => {
        button.setAttribute("aria-pressed", String(position === selection));
    });
    updateButtons();
}

function paintList() {
    list.replaceChildren(...items.map((item, index) => {
        const entry = document.createElement("li");
        const button = document.createElement("button");
        button.type = "button";
        const kind = item.bounds ? editor.dataset.region : item.map_region ? editor.dataset.mapped : editor.dataset.whole;
        button.textContent = [item.name, kind, `${editor.dataset.page} ${item.page}`].filter(Boolean).join(" · ");
        button.setAttribute("aria-pressed", String(index === selection));
        button.addEventListener("click", () => selectItem(index));
        entry.append(button);
        return entry;
    }));
    updateButtons();
}

function commit() {
    source.value = items.length ? JSON.stringify(items) : "";
    paintList();
}

function named(item) {
    const name = regionName.value.trim();
    return name ? { ...item, name } : item;
}

function append(item) {
    items.push(named(item));
    selection = items.length - 1;
    commit();
}

function move(step) {
    const target = selection + step;
    [items[selection], items[target]] = [items[target], items[selection]];
    selection = target;
    commit();
    list.children[selection].firstElementChild.focus();
}

root.addEventListener("archive:page-loading", () => {
    rendered = undefined;
    updateButtons();
});
root.addEventListener("archive:page-rendered", event => {
    rendered = event.detail;
    if (requestedSelection?.page === rendered.number) {
        showSelection(requestedSelection);
    } else if (lastPage !== rendered.number) {
        document.getElementById("ocr-reset").click();
        regionName.value = "";
    }
    requestedSelection = undefined;
    lastPage = rendered.number;
    updateButtons();
});
form.addEventListener("input", updateButtons);
root.addEventListener("pointermove", updateButtons);
document.getElementById("ocr-reset").addEventListener("click", () => queueMicrotask(updateButtons));
source.addEventListener("change", readDraft);
addRegion.addEventListener("click", () => append({ page: rendered.number, bounds: rectangle() }));
addPage.addEventListener("click", () => append({ page: rendered.number }));
replace.addEventListener("click", () => {
    items[selection] = named({ page: rendered.number, bounds: rectangle() });
    commit();
});
up.addEventListener("click", () => move(-1));
down.addEventListener("click", () => move(1));
remove.addEventListener("click", () => {
    items.splice(selection, 1);
    selection = -1;
    commit();
    addPage.focus();
});
readDraft();
editor.hidden = false;
if (validDraft && !source.closest("details").querySelector(".errorlist")) {
    document.getElementById("processed-advanced").open = false;
}
