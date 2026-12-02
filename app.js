const palettes = {
  citrus: { accent: '#c6f279', label: 'Citrus' },
  lilac: { accent: '#c9afff', label: 'Lilac' },
  sky: { accent: '#9dd9ff', label: 'Sky' },
};

document.querySelectorAll('[data-palette]').forEach((button) => {
  button.addEventListener('click', () => {
    const palette = palettes[button.dataset.palette];
    document.documentElement.style.setProperty('--accent', palette.accent);
    document.querySelectorAll('[data-palette]').forEach((option) => {
      option.setAttribute('aria-pressed', String(option === button));
    });
    document.querySelector('.palette-status').textContent = `Looking fresh in ${palette.label}.`;
  });
});
