(() => {
  const box = document.getElementById('slider-box');
  if (!box) return;
  const slides = Array.from(box.children);
  if (!slides.length) return;
  let index = 0;
  const show = n => {
    index = (n + slides.length) % slides.length;
    slides.forEach((slide, i) => {
      slide.classList.toggle('local-active', i === index);
      slide.setAttribute('aria-hidden', String(i !== index));
    });
  };
  show(0);
  box.classList.add('local-slider-ready');
  setInterval(() => show(index + 1), Number(box.dataset.timeout) || 3000);
})();
