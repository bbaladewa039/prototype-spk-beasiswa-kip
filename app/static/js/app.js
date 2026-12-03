// Konfirmasi hapus tanpa inline handler (agar CSP script-src 'self' tetap ketat).
document.querySelectorAll("form[data-confirm]").forEach(function (form) {
  form.addEventListener("submit", function (event) {
    if (!window.confirm(form.dataset.confirm)) {
      event.preventDefault();
    }
  });
});
