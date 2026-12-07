document.addEventListener("DOMContentLoaded", () => {
  const loading = document.querySelector("#page-loading");
  const selected = document.querySelector(".student-row.selected");
  if (selected && window.matchMedia("(max-width: 760px)").matches) {
    selected.scrollIntoView({ block: "nearest", inline: "center" });
  }
  for (const form of document.querySelectorAll(".enroll-form")) {
    form.addEventListener("submit", () => {
      const button = form.querySelector("button");
      button.disabled = true;
      button.textContent = "Enrolling…";
      loading.hidden = false;
      loading.lastChild.textContent = " Enrolling learner…";
    });
  }
  for (const link of document.querySelectorAll(".student-row")) {
    link.addEventListener("click", () => {
      if (!link.classList.contains("selected")) {
        link.setAttribute("aria-busy", "true");
        loading.hidden = false;
      }
    });
  }
});
