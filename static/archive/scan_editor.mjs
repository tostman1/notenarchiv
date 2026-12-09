const editor = document.getElementById("scan-editor");
const form = document.getElementById("scan-form");
const data = JSON.parse(document.getElementById("scan-editor-data").textContent);
const original = document.getElementById("scan-original");
const pageSettings = document.getElementById("scan-page-settings");
const pagesInput = form.elements.namedItem("pages");
const legacyInput = form.elements.namedItem("corners");
const coordinates = [...editor.querySelectorAll("[data-scan-coordinate]")];
const offsets = [...editor.querySelectorAll("[data-scan-edge-value]")];
const handles = [...original.querySelectorAll(".scan-handle")];
const draftEdges = [...original.querySelectorAll(".scan-draft-edge")];
const tone = document.getElementById("scan-tone");
const bilevel = document.getElementById("scan-bilevel");
const angle = document.getElementById("scan-angle");
const padding = document.getElementById("scan-padding");
const width = document.getElementById("scan-width");
const height = document.getElementById("scan-height");
const status = document.getElementById("scan-dirty");
const create = form.querySelector('[value="create"]');
const expand = document.getElementById("scan-expand");

function settings() {
    try {
        const value = JSON.parse(pagesInput.value || "{}") ?? {};
        return typeof value === "object" && !Array.isArray(value) ? value : null;
    } catch {
        return null;
    }
}

function defaultPage() {
    return {
        corners: structuredClone(data.fullFrame), edges: [0, 0, 0, 0],
        angle: 0, target_mm: [null, null], padding_mm: 0, tone: "color", bilevel: false,
    };
}

const persisted = settings();
const savedPage = persisted?.[data.page];
const editable = !savedPage || (
    Array.isArray(savedPage.corners) && savedPage.corners.length === 4 &&
    savedPage.corners.every(point => Array.isArray(point) && point.length === 2 && point.every(Number.isFinite)) &&
    Array.isArray(savedPage.edges) && savedPage.edges.length === 4 && savedPage.edges.every(Number.isFinite) &&
    Array.isArray(savedPage.target_mm) && savedPage.target_mm.length === 2
);
let page = (editable && savedPage) || defaultPage();

function markDirty() {
    status.hidden = false;
    if (create) create.disabled = true;
}

function position(node, x, y) {
    node.style.left = `${100 * x}%`;
    node.style.top = `${100 * y}%`;
}

function edge(index) {
    const [x, y] = page.corners[index];
    const [nextX, nextY] = page.corners[(index + 1) % 4];
    const length = Math.hypot(nextX - x, nextY - y);
    const normal = length ? [(y - nextY) / length, (nextX - x) / length] : [0, 0];
    return { start: [x, y], end: [nextX, nextY], midpoint: [(x + nextX) / 2, (y + nextY) / 2], normal };
}

function polygon(id, corners) {
    document.getElementById(id).setAttribute("points",
        (corners || []).map(([x, y]) => `${x * 1000},${y * 1000}`).join(" "));
}

function updateControls() {
    angle.value = page.angle;
    padding.value = page.padding_mm;
    [width.value, height.value] = page.target_mm.map(value => value ?? "");
    tone.value = page.tone;
    bilevel.disabled = !["global", "adaptive"].includes(page.tone);
    bilevel.checked = page.bilevel;
    draftEdges.forEach((line, index) => {
        const { start, end, normal } = edge(index);
        [start, end].forEach((point, endpoint) => {
            ["x", "y"].forEach((axis, dimension) => {
                const value = point[dimension] + normal[dimension] * page.edges[index];
                line.setAttribute(axis + (endpoint + 1), value * 1000);
            });
        });
    });
    coordinates.forEach(input => {
        input.value = round(page.corners[input.dataset.scanCoordinate][input.dataset.axis] * 100);
    });
    offsets.forEach(input => { input.value = round(page.edges[input.dataset.scanEdgeValue] * 100); });
    handles.forEach(handle => {
        if (handle.dataset.scanCorner !== undefined) {
            position(handle, ...page.corners[handle.dataset.scanCorner]);
        } else {
            const index = Number(handle.dataset.scanEdge);
            const { midpoint, normal } = edge(index);
            position(handle, ...midpoint.map((value, axis) => value + normal[axis] * page.edges[index]));
        }
    });
}

const round = value => Math.round(value * 10000) / 10000;
const bounded = (value, min, max) => round(Math.min(max, Math.max(min, value)));

function setPage(value) {
    const all = settings();
    if (!all) return;
    if (value) all[data.page] = value;
    else delete all[data.page];
    pagesInput.value = Object.keys(all).length ? JSON.stringify(all) : "";
    page = value || defaultPage();
    markDirty();
    updateControls();
}

function setMode(mode) {
    editor.dataset.mode = mode;
    form.elements.namedItem("view_mode").value = mode;
    editor.querySelectorAll("[data-scan-view]").forEach(button => {
        button.setAttribute("aria-pressed", String(button.dataset.scanView === mode));
    });
    editor.querySelectorAll("[data-scan-pane]").forEach(pane => {
        pane.hidden = mode !== "both" && pane.dataset.scanPane !== mode;
    });
}

function setExpanded(expanded) {
    editor.classList.toggle("preview-expanded", expanded);
    expand.setAttribute("aria-pressed", String(expanded));
    form.elements.namedItem("expanded").value = expanded ? "1" : "0";
}

function move(handle, delta, absolute) {
    if (handle.dataset.scanCorner !== undefined) {
        const index = Number(handle.dataset.scanCorner);
        page.corners[index] = (absolute ?? page.corners[index].map((value, axis) => value + delta[axis]))
            .map(value => bounded(value, 0, 1));
    } else {
        const index = Number(handle.dataset.scanEdge);
        const { midpoint, normal } = edge(index);
        const displacement = absolute ? absolute.map((value, axis) => value - midpoint[axis]) : delta;
        const projected = displacement[0] * normal[0] + displacement[1] * normal[1];
        page.edges[index] = bounded((absolute ? 0 : page.edges[index]) + projected, -0.15, 0.15);
    }
    setPage(page);
}

editor.querySelectorAll("[data-scan-view]").forEach(button => {
    button.addEventListener("click", () => setMode(button.dataset.scanView));
});
expand.addEventListener("click", () => setExpanded(!editor.classList.contains("preview-expanded")));
editor.addEventListener("keydown", event => {
    if (!editor.classList.contains("preview-expanded")) return;
    if (event.key === "Escape") {
        setExpanded(false);
        expand.focus();
    } else if (event.key === "Tab") {
        const controls = [...editor.querySelectorAll("button, input, select, textarea, summary")].filter(
            control => !control.disabled && control.tabIndex >= 0 && control.getClientRects().length);
        const boundary = event.shiftKey ? controls.at(0) : controls.at(-1);
        if (event.target === boundary) {
            event.preventDefault();
            (event.shiftKey ? controls.at(-1) : controls.at(0))?.focus();
        }
    }
});
document.getElementById("scan-view-options").hidden = false;
setMode(data.mode);
setExpanded(data.expanded);

form.addEventListener("input", event => {
    if (event.target.name && !["name", "page_number"].includes(event.target.name)) markDirty();
    if (event.target === pagesInput || event.target === legacyInput) {
        pageSettings.hidden = true;
        handles.forEach(handle => { handle.hidden = true; });
        document.getElementById("scan-outline").setAttribute("hidden", "");
    }
});

if (persisted && (!legacyInput.value || legacyInput.value === "null")) {
    pageSettings.hidden = false;
    document.getElementById("scan-outline").removeAttribute("hidden");
    polygon("scan-proposed-frame", data.frame);
    polygon("scan-applied-frame", data.applied);
    const accept = document.getElementById("scan-accept-frame");
    accept.hidden = !data.frame;
    accept.addEventListener("click", () => {
        setPage({ ...page, corners: structuredClone(data.frame), edges: [0, 0, 0, 0] });
        setMode("before");
    });
    document.getElementById("scan-reset-page").addEventListener("click", () => setPage(null));
    document.getElementById("scan-full-frame").addEventListener("click", () => {
        setPage({ ...page, corners: structuredClone(data.fullFrame), edges: [0, 0, 0, 0] });
        setMode("before");
    });
    pageSettings.addEventListener("change", event => {
        const input = event.target;
        if (!input.validity.valid) return;
        if (input.dataset.scanCoordinate !== undefined && input.value !== "") {
            page.corners[input.dataset.scanCoordinate][input.dataset.axis] = Number(input.value) / 100;
        }
        if (input.dataset.scanEdgeValue !== undefined && input.value !== "") {
            page.edges[input.dataset.scanEdgeValue] = Number(input.value) / 100;
        }
        page.angle = Number(angle.value);
        page.padding_mm = Number(padding.value);
        page.target_mm = [width, height].map(field => field.value === "" ? null : Number(field.value));
        page.tone = tone.value;
        page.bilevel = ["global", "adaptive"].includes(page.tone) && bilevel.checked;
        setPage(page);
    });
    handles.forEach(handle => {
        handle.hidden = false;
        let grab;
        const pointer = event => {
            const rect = original.getBoundingClientRect();
            return [(event.clientX - rect.left) / rect.width, (event.clientY - rect.top) / rect.height];
        };
        handle.addEventListener("pointerdown", event => {
            if (event.button !== 0) return;
            grab = pointer(event).map((value, axis) => value - parseFloat(axis ? handle.style.top : handle.style.left) / 100);
            handle.setPointerCapture(event.pointerId);
        });
        handle.addEventListener("pointermove", event => {
            if (!handle.hasPointerCapture(event.pointerId)) return;
            move(handle, null, pointer(event).map((value, axis) => value - grab[axis]));
        });
        handle.addEventListener("keydown", event => {
            const direction = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
            if (!direction) return;
            event.preventDefault();
            move(handle, direction.map(value => value * (event.shiftKey ? 0.01 : 0.001)));
        });
    });
    updateControls();
}
