import { getDocument, GlobalWorkerOptions } from "../vendor/pdfjs/build/pdf.mjs";

const root = document.getElementById("pdf-preview");
const canvas = document.getElementById("pdf-canvas");
const status = document.getElementById("pdf-status");
const pageInput = document.getElementById("pdf-page");
const zoom = document.getElementById("pdf-zoom");
const previous = document.getElementById("pdf-previous");
const next = document.getElementById("pdf-next");
const rotate = document.getElementById("pdf-rotate");
const expand = document.getElementById("pdf-expand");
const surface = root.querySelector(".preview-surface");
const workspace = document.getElementById(root.dataset.expandTarget) ?? root;
const thumbnails = document.getElementById("pdf-thumbnails");
const thumbnailList = document.getElementById("pdf-thumbnail-list");
const controls = [pageInput, zoom, previous, next, rotate, expand];
let pdf, current = 1, rendering = false, requested = false;
let loadingTask, viewRotation = 0, thumbnailKey = "";
const selection = document.getElementById("ocr-selection");
const regionButtons = [...document.querySelectorAll("[data-region-id]")];
let overlay, moveHandle, drawing = false, start;
const corners = [];
const selectionFields = selection && Object.fromEntries(
    ["page", "left", "top", "right", "bottom"].map(name => [name, selection.elements.namedItem(name)])
);

const draftNotice = document.getElementById("region-draft-context");
const draftPageLabel = document.getElementById("region-draft-page");
const regionIdentity = selection?.elements.namedItem("region_id");
const regionName = selection?.elements.namedItem("region_name");
const regionNumber = selection?.elements.namedItem("expected_region_number");
const resetBounds = { left: 0, top: 0, right: 100, bottom: 100 };
const regionControls = selection ? [...selection.querySelectorAll(
    'button:not([type="button"]), #ocr-draw, #ocr-reset'
)].filter(button => !button.disabled) : [];
let draftPage = Number(selectionFields?.page.value);

function hasRegionDraft() {
    return Boolean(regionIdentity.value || regionName.value) || Object.entries(resetBounds).some(
        ([name, value]) => selectionFields[name].value === "" || Number(selectionFields[name].value) !== value
    );
}

function setDraftPage(number) {
    draftPage = number;
    selectionFields.page.value = number;
}

function updateRegionControls() {
    if (!draftNotice) return;
    const rendered = root.dataset.rendered === "true";
    const offPage = draftPage !== Number(root.dataset.page);
    draftPageLabel.textContent = draftPage;
    draftNotice.hidden = !rendered || !offPage;
    if (offPage && drawing) {
        drawing = false;
        start = undefined;
        overlay.classList.remove("drawing");
        document.getElementById("ocr-draw").setAttribute("aria-pressed", "false");
    }
    for (const control of regionControls) control.disabled = !rendered || offPage;
}

function paintSelection() {
    if (!overlay) return;
    corners.forEach(handle => { handle.hidden = true; });
    moveHandle.hidden = true;
    overlay.width = canvas.width;
    overlay.height = canvas.height;
    const context = overlay.getContext("2d");
    if (Number(selectionFields.page.value) !== Number(root.dataset.page)) return;
    const values = ["left", "top", "right", "bottom"].map(name => Number(selectionFields[name].value));
    if (!values.every(value => Number.isFinite(value) && value >= 0 && value <= 100)) return;
    const [left, top, right, bottom] = values;
    if (left >= right || top >= bottom) return;
    context.strokeStyle = "#0057b8";
    context.lineWidth = 3;
    context.fillStyle = "rgba(0, 87, 184, 0.12)";
    const rectangle = [left * overlay.width / 100, top * overlay.height / 100,
        (right - left) * overlay.width / 100, (bottom - top) * overlay.height / 100];
    context.fillRect(...rectangle);
    context.strokeRect(...rectangle);
    const hidden = drawing || root.dataset.rendered !== "true";
    corners.forEach(handle => {
        handle.hidden = hidden;
        handle.style.left = `${selectionFields[handle.dataset.x].value}%`;
        handle.style.top = `${selectionFields[handle.dataset.y].value}%`;
    });
    moveHandle.hidden = hidden || (left === 0 && top === 0 && right === 100 && bottom === 100);
    moveHandle.style.left = `${(left + right) / 2}%`;
    moveHandle.style.top = `${(top + bottom) / 2}%`;
}

if (selection) {
    rotate.hidden = true;
    const wrapper = document.createElement("div");
    wrapper.className = "ocr-canvas-stack";
    canvas.before(wrapper);
    wrapper.append(canvas);
    overlay = document.createElement("canvas");
    overlay.className = "ocr-selection-overlay";
    overlay.setAttribute("aria-hidden", "true");
    wrapper.append(overlay);
    selection.addEventListener("input", paintSelection);
    selection.addEventListener("submit", event => {
        if (draftNotice && (root.dataset.rendered !== "true" || draftPage !== Number(root.dataset.page))) event.preventDefault();
    });
    document.getElementById("region-return")?.addEventListener("click", () => {
        if (go(draftPage)) pageInput.focus();
    });
    document.getElementById("region-new")?.addEventListener("click", () => {
        if (root.dataset.rendered !== "true") return;
        const number = Number(root.dataset.page);
        if (draftPage !== number) {
            for (const [name, value] of Object.entries(resetBounds)) selectionFields[name].value = value;
            setDraftPage(number);
            updateRegionControls();
        }
        regionIdentity.value = "";
        regionNumber.value = "0";
        regionName.value = "";
        paintSelection();
    });
    regionButtons.forEach(button => {
        button.addEventListener("click", () => {
            if (!pdf || rendering || root.dataset.rendered !== "true") return;
            regionIdentity.value = button.dataset.regionId;
            regionNumber.value = button.dataset.regionNumber;
            regionName.value = button.dataset.regionName;
            for (const name of Object.keys(resetBounds)) {
                selectionFields[name].value = button.dataset["region" + name[0].toUpperCase() + name.slice(1)];
            }
            setDraftPage(Number(button.dataset.regionPage));
            go(draftPage);
        });
    });
    selectionFields.page.addEventListener("change", () => {
        const value = Number(selectionFields.page.value);
        if (pdf && Number.isInteger(value) && value >= 1 && value <= pdf.numPages) {
            if (!draftNotice || !hasRegionDraft()) setDraftPage(value);
            go(value);
        }
        selectionFields.page.value = draftPage;
    });
    document.getElementById("ocr-draw").addEventListener("click", () => {
        if (root.dataset.rendered !== "true") return;
        drawing = !drawing;
        overlay.classList.toggle("drawing", drawing);
        document.getElementById("ocr-draw").setAttribute("aria-pressed", String(drawing));
        paintSelection();
    });
    document.getElementById("ocr-reset").addEventListener("click", () => {
        for (const [name, value] of Object.entries(resetBounds)) selectionFields[name].value = value;
        paintSelection();
    });
    const point = event => {
        const box = overlay.getBoundingClientRect();
        return [Math.min(100, Math.max(0, (event.clientX - box.left) / box.width * 100)),
            Math.min(100, Math.max(0, (event.clientY - box.top) / box.height * 100))];
    };
    for (const [label, x, y, otherX, otherY] of [
        ["cornerTopLeft", "left", "top", "right", "bottom"],
        ["cornerTopRight", "right", "top", "left", "bottom"],
        ["cornerBottomRight", "right", "bottom", "left", "top"],
        ["cornerBottomLeft", "left", "bottom", "right", "top"],
    ]) {
        const handle = document.createElement("button");
        handle.type = "button";
        handle.hidden = true;
        handle.className = "scan-handle region-handle";
        handle.dataset.x = x;
        handle.dataset.y = y;
        handle.setAttribute("aria-label", root.dataset[label]);
        const adjust = ([horizontal, vertical]) => {
            if (root.dataset.rendered !== "true") return;
            const limits = (name, other, start) => start
                ? [0, Math.max(0, Number(selectionFields[other].value) - 0.001)]
                : [Math.min(100, Number(selectionFields[other].value) + 0.001), 100];
            const clamp = (value, [lower, upper]) => Math.min(upper, Math.max(lower, value)).toFixed(3);
            selectionFields[x].value = clamp(horizontal, limits(x, otherX, x === "left"));
            selectionFields[y].value = clamp(vertical, limits(y, otherY, y === "top"));
            selectionFields[x].dispatchEvent(new Event("input", { bubbles: true }));
        };
        handle.addEventListener("pointerdown", event => {
            if (event.button === 0) handle.setPointerCapture(event.pointerId);
        });
        handle.addEventListener("pointermove", event => {
            if (handle.hasPointerCapture(event.pointerId)) adjust(point(event));
        });
        handle.addEventListener("keydown", event => {
            const delta = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
            if (!delta) return;
            event.preventDefault();
            adjust([x, y].map((name, axis) => Number(selectionFields[name].value) + delta[axis] * (event.shiftKey ? 1 : .1)));
        });
        wrapper.append(handle);
        corners.push(handle);
    }
    moveHandle = document.createElement("button");
    moveHandle.type = "button";
    moveHandle.className = "scan-handle region-handle region-move";
    moveHandle.hidden = true;
    moveHandle.textContent = "✥";
    moveHandle.setAttribute("aria-label", root.dataset.moveLabel);
    wrapper.append(moveHandle);
    const names = ["left", "top", "right", "bottom"];
    const bounds = () => names.map(name => Number(selectionFields[name].value));
    const translate = (values, delta) => {
        if (root.dataset.rendered !== "true") return;
        const shift = delta.map((value, axis) => Math.min(100 - values[axis + 2], Math.max(-values[axis], value)));
        names.forEach((name, axis) => { selectionFields[name].value = (values[axis] + shift[axis % 2]).toFixed(3); });
        selectionFields.left.dispatchEvent(new Event("input", { bubbles: true }));
    };
    let moveStart;
    moveHandle.addEventListener("pointerdown", event => {
        if (event.button !== 0) return;
        moveStart = { point: point(event), bounds: bounds() };
        moveHandle.setPointerCapture(event.pointerId);
    });
    moveHandle.addEventListener("pointermove", event => {
        if (!moveHandle.hasPointerCapture(event.pointerId)) return;
        translate(moveStart.bounds, point(event).map((value, axis) => value - moveStart.point[axis]));
    });
    moveHandle.addEventListener("keydown", event => {
        const delta = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
        if (!delta) return;
        event.preventDefault();
        translate(bounds(), delta.map(value => value * (event.shiftKey ? 1 : .1)));
    });
    overlay.addEventListener("pointerdown", event => {
        if (!drawing || rendering || event.button !== 0 || draftPage !== Number(root.dataset.page)) return;
        start = point(event);
        overlay.setPointerCapture(event.pointerId);
        event.preventDefault();
    });
    overlay.addEventListener("pointermove", event => {
        if (!start) return;
        const end = point(event);
        ["left", "top", "right", "bottom"].forEach((name, index) => {
            selectionFields[name].value = [Math.min(start[0], end[0]), Math.min(start[1], end[1]),
                Math.max(start[0], end[0]), Math.max(start[1], end[1])][index].toFixed(3);
        });
        paintSelection();
    });
    const stop = () => { start = undefined; };
    overlay.addEventListener("pointerup", stop);
    overlay.addEventListener("pointercancel", stop);
    overlay.addEventListener("lostpointercapture", stop);
}
GlobalWorkerOptions.workerSrc = root.dataset.workerUrl;

function fail() {
    root.dataset.rendered = "false";
    regionButtons.forEach(button => { button.disabled = true; });
    if (selection) updateRegionControls();
    status.textContent = root.dataset.error;
    status.setAttribute("role", "alert");
    for (const control of controls) control.disabled = true;
    thumbnails.hidden = true;
    canvas.width = canvas.height = 0;
    if (overlay) overlay.width = overlay.height = 0;
    pdf?.destroy();
}

function go(number) {
    if (!pdf || !Number.isInteger(number) || number < 1 || number > pdf.numPages) return false;
    current = number;
    renderPage();
    return true;
}

function fragmentPage() {
    return Number(new URLSearchParams(location.hash.slice(1)).get("page") || root.dataset.initialPage);
}

function viewportFor(page, zoomValue, rotationOffset) {
    const rotation = (page.rotate + rotationOffset) % 360;
    const original = page.getViewport({ scale: 1, rotation });
    const widthRatio = Math.max(80, surface.clientWidth - 20) / original.width;
    const heightRatio = Math.max(80, window.innerHeight * .74 - 20) / original.height;
    let scale = Number(zoomValue);
    if (zoomValue === "width") scale = widthRatio;
    if (zoomValue === "page") scale = Math.min(widthRatio, heightRatio);
    if (!Number.isFinite(original.width * original.height) || original.width <= 0 || original.height <= 0) {
        throw new Error("limit");
    }
    // Keep the main canvas at most 64 MiB with a margin for pixel rounding.
    scale = Math.min(scale, 8190 / original.width, 8190 / original.height,
        Math.sqrt(15_980_000 / (original.width * original.height)));
    return page.getViewport({ scale, rotation });
}

async function updateThumbnails(number) {
    if (!thumbnails.open) return;
    const start = Math.max(1, Math.min(number - 2, pdf.numPages - 4));
    const end = Math.min(pdf.numPages, start + 4);
    const key = `${start}:${end}:${viewRotation}`;
    if (key !== thumbnailKey) {
        thumbnailList.replaceChildren();
        for (let index = start; index <= end; index++) {
            if (requested || !thumbnails.open) return;
            const page = await pdf.getPage(index);
            const rotation = (page.rotate + viewRotation) % 360;
            const original = page.getViewport({ scale: 1, rotation });
            const viewport = page.getViewport({ scale: 96 / Math.max(original.width, original.height), rotation });
            const miniature = document.createElement("canvas");
            miniature.width = Math.ceil(viewport.width);
            miniature.height = Math.ceil(viewport.height);
            miniature.setAttribute("aria-hidden", "true");
            await page.render({ canvasContext: miniature.getContext("2d"), viewport }).promise;
            page.cleanup();
            const button = document.createElement("button");
            button.type = "button";
            button.dataset.page = String(index);
            button.append(miniature, `${root.dataset.pageLabel} ${index}`);
            button.addEventListener("click", () => go(index));
            thumbnailList.append(button);
        }
        thumbnailKey = key;
    }
    for (const button of thumbnailList.children) {
        if (Number(button.dataset.page) === number) button.setAttribute("aria-current", "page");
        else button.removeAttribute("aria-current");
    }
}

async function renderPage() {
    requested = true;
    if (rendering) return;
    rendering = true;
    regionButtons.forEach(button => { button.disabled = true; });
    try {
        while (requested) {
            requested = false;
            root.dataset.rendered = "false";
            if (selection) updateRegionControls();
            status.textContent = root.dataset.loading;
            root.dispatchEvent(new Event("archive:page-loading"));
            const number = current;
            const zoomValue = zoom.value;
            const rotationOffset = viewRotation;
            const page = await pdf.getPage(number);
            const viewport = viewportFor(page, zoomValue, rotationOffset);
            canvas.width = Math.ceil(viewport.width);
            canvas.height = Math.ceil(viewport.height);
            await page.render({ canvasContext: canvas.getContext("2d"), viewport }).promise;
            page.cleanup();
            pageInput.value = number;
            previous.disabled = number === 1;
            next.disabled = number === pdf.numPages;
            status.textContent = root.dataset.ready;
            root.dataset.rendered = "true";
            const priorPage = Number(root.dataset.page || root.dataset.initialPage);
            root.dataset.page = String(number);
            root.dataset.zoom = zoomValue;
            root.dataset.viewRotation = String(rotationOffset);
            if (selection) {
                if (!draftNotice || !hasRegionDraft()) setDraftPage(number);
                updateRegionControls();
                paintSelection();
                if (draftNotice && priorPage !== number) {
                    const url = new URL(location.href);
                    const query = new URLSearchParams(root.dataset.reviewQuery);
                    query.set("source_page", number);
                    url.search = query.toString();
                    history.replaceState(null, "", url);
                }
            } else {
                history.replaceState(null, "", `#page=${number}`);
            }
            root.dispatchEvent(new CustomEvent("archive:page-rendered", { detail: { number, viewport } }));
            try {
                await updateThumbnails(number);
            } catch {
                // A failed optional miniature must never hide a successfully rendered main page.
                thumbnailList.replaceChildren();
                thumbnails.hidden = true;
            }
        }
    } catch { fail(); } finally {
        rendering = false;
        if (root.dataset.rendered === "true") regionButtons.forEach(button => { button.disabled = false; });
    }
}

previous.addEventListener("click", () => go(current - 1));
next.addEventListener("click", () => go(current + 1));
pageInput.addEventListener("change", () => {
    const value = Number(pageInput.value);
    if (Number.isInteger(value) && value >= 1 && value <= pdf.numPages) current = value;
    else pageInput.value = current;
    renderPage();
});
zoom.addEventListener("change", renderPage);
rotate.addEventListener("click", () => {
    viewRotation = (viewRotation + 90) % 360;
    renderPage();
});
function toggleExpanded() {
    const expanded = workspace.classList.toggle("preview-expanded");
    expand.setAttribute("aria-pressed", String(expanded));
    if (expanded) surface.focus();
    else expand.focus();
    if (["width", "page"].includes(zoom.value)) renderPage();
}
expand.addEventListener("click", toggleExpanded);
workspace.addEventListener("keydown", event => {
    if (workspace.classList.contains("preview-expanded")) {
        if (event.key === "Escape") {
            event.preventDefault();
            toggleExpanded();
        }
        if (event.key === "Tab") {
            const controls = [...workspace.querySelectorAll("button, input, select, textarea, summary, a[href], [tabindex]")].filter(
                item => !item.disabled && item.tabIndex >= 0 && item.getClientRects().length);
            const boundary = event.shiftKey ? controls.at(0) : controls.at(-1);
            if (event.target === boundary) {
                event.preventDefault();
                (event.shiftKey ? controls.at(-1) : controls.at(0))?.focus();
            }
        }
    }
    if (event.target !== surface) return;
    const pages = { ArrowLeft: current - 1, ArrowRight: current + 1, Home: 1, End: pdf?.numPages };
    if (go(pages[event.key])) event.preventDefault();
});
window.addEventListener("resize", () => {
    if (pdf && ["width", "page"].includes(zoom.value)) renderPage();
});
window.addEventListener("hashchange", () => { if (!selection) go(fragmentPage()); });
thumbnails.addEventListener("toggle", () => {
    if (pdf && thumbnails.open) renderPage();
    else {
        thumbnailList.replaceChildren();
        thumbnailKey = "";
    }
});
document.querySelectorAll("[data-preview-page]").forEach(button => {
    button.addEventListener("click", () => {
        const value = Number(button.dataset.previewPage);
        if (pdf && Number.isInteger(value) && value >= 1 && value <= pdf.numPages) {
            current = value;
            renderPage();
        }
    });
});

try {
    const response = await fetch(root.dataset.documentUrl, { credentials: "same-origin", redirect: "error", cache: "no-store" });
    if (!response.ok || response.headers.get("content-type") !== "application/pdf") throw new Error("unavailable");
    loadingTask = getDocument({
        data: new Uint8Array(await response.arrayBuffer()),
        isEvalSupported: false,
        enableXfa: false,
        useWasm: false,
        disableAutoFetch: true,
        disableRange: true,
        disableStream: true,
        cMapUrl: root.dataset.assetsUrl + "cmaps/",
        cMapPacked: true,
        standardFontDataUrl: root.dataset.assetsUrl + "standard_fonts/",
        useWorkerFetch: true,
        maxImageSize: 16_000_000,
        canvasMaxAreaInBytes: 64_000_000,
    });
    // No scripting manager, annotation/link/form layer, attachments, external
    // actions, document metadata DOM injection or download/print UI is installed.
    pdf = await loadingTask.promise;
    if (pdf.numPages > 500) throw new Error("limit");
    document.getElementById("pdf-count").textContent = pdf.numPages;
    pageInput.max = pdf.numPages;
    if (selection) selectionFields.page.max = pdf.numPages;
    const desired = selection ? Number(root.dataset.initialPage) : fragmentPage();
    if (Number.isInteger(desired) && desired > 0 && desired <= pdf.numPages) current = desired;
    for (const control of [pageInput, zoom, rotate, expand]) control.disabled = false;
    thumbnails.hidden = pdf.numPages < 2 || (Boolean(selection) && root.dataset.editorThumbnails !== "true");
    await renderPage();
} catch { loadingTask?.destroy(); fail(); }
window.addEventListener("pagehide", () => { loadingTask?.destroy(); });
