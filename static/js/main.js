document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.getElementById("menuToggle");
  const sidebar = document.getElementById("sidebar");
  if (toggle && sidebar) toggle.addEventListener("click", () => sidebar.classList.toggle("open"));

  document.querySelectorAll("[data-toggle-password]").forEach(button => {
    button.addEventListener("click", () => {
      const input = document.getElementById(button.dataset.togglePassword);
      if (!input) return;
      input.type = input.type === "password" ? "text" : "password";
      button.innerHTML = input.type === "password" ? '<i class="bi bi-eye"></i>' : '<i class="bi bi-eye-slash"></i>';
    });
  });

  const fileInput = document.getElementById("fileInput");
  const browse = document.getElementById("browseFiles");
  const dropzone = document.getElementById("uploadForm");
  const selected = document.getElementById("selectedFile");
  if (browse && fileInput) browse.addEventListener("click", () => fileInput.click());
  if (fileInput && selected) fileInput.addEventListener("change", () => {
    selected.textContent = fileInput.files.length ? "Selected: " + fileInput.files[0].name : "";
  });
  if (dropzone && fileInput) {
    dropzone.addEventListener("dragover", e => { e.preventDefault(); dropzone.classList.add("dragover"); });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone.addEventListener("drop", e => {
      e.preventDefault(); dropzone.classList.remove("dragover");
      if (e.dataTransfer.files.length) {
        fileInput.files = e.dataTransfer.files;
        selected.textContent = "Selected: " + fileInput.files[0].name;
      }
    });
  }
});
