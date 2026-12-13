// Local-only progressive enhancement; GET works without JavaScript.
(() => {
    const form = document.querySelector('#library-search');
    if (!form) return;
    let timer, controller, sequence = 0;
    async function update() {
        controller?.abort(); controller = new AbortController();
        const current = ++sequence;
        const url = new URL(form.action || location.href);
        url.search = new URLSearchParams(new FormData(form)).toString();
        try {
            const response = await fetch(url, { signal: controller.signal, credentials: 'same-origin' });
            if (!response.ok) {
                if (current === sequence) {
                    const status = window.document.querySelector('#library-search-status');
                    status.textContent = status.dataset.invalid;
                    window.document.querySelector('#library-results').replaceChildren();
                }
                return;
            }
            const document = new DOMParser().parseFromString(await response.text(), 'text/html');
            const results = document.querySelector('#library-results');
            if (current !== sequence || !results) return;
            window.document.querySelector('#library-results').replaceWith(results);
            const toggle = window.document.querySelector('#library-filter-toggle');
            const state = window.document.querySelector('#id_state');
            if (toggle) toggle.href = document.querySelector('#library-filter-toggle').getAttribute('href');
            if (state) state.value = document.querySelector('#id_state').value;
            window.document.querySelector('#library-search-status').textContent = '';
            history.replaceState(null, '', url);
        } catch (error) { if (error.name !== 'AbortError') return; }
    }
    form.addEventListener('input', event => { if (event.target.name) { clearTimeout(timer); timer = setTimeout(update, 250); } });
    form.addEventListener('change', event => { if (event.target.name) { clearTimeout(timer); update(); } });
    const initialQuery = document.querySelector('#library-results').dataset.query;
    if (form.elements.namedItem('q').value !== initialQuery) update();
    form.dataset.enhanced = 'ready';
})();
