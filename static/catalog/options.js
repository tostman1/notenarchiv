// Filter existing options locally. Selected values stay visible and submitted.
document.querySelectorAll('select[data-option-search]').forEach(select => {
    const label = document.createElement('label');
    const input = document.createElement('input');
    input.type = 'search';
    input.autocomplete = 'off';
    label.textContent = select.dataset.optionSearch + ' ';
    label.append(input);
    select.before(label);
    const normalize = value => value.normalize('NFKC').toLocaleLowerCase('de').replaceAll('ß', 'ss').trim().replace(/\s+/g, ' ');
    const update = () => {
        const term = normalize(input.value);
        for (const option of select.options) {
            option.hidden = Boolean(option.value && !option.selected && !normalize(option.textContent).includes(term));
        }
    };
    input.addEventListener('input', update);
    select.addEventListener('change', update);
});
