(() => {
  const root = document.getElementById("trading");
  const modal = document.createElement("dialog");
  modal.style.cssText =
    "margin:0;border:0;padding:0;width:100vw;max-width:none;height:100dvh;max-height:none;background:#0b1017";
  document.body.append(modal);
  root.addEventListener("click", (e) => {
    if (!e.target.closest("[data-sol-pulse]") || modal.open || root.hidden)
      return;
    const frame = document.createElement("iframe");
    frame.title = "SOL Pulse";
    frame.src = "sol-pulse/index.html";
    frame.style.cssText = "display:block;width:100%;height:100%;border:0";
    modal.replaceChildren(frame);
    modal.showModal();
  });
  window.addEventListener("message", (e) => {
    if (
      modal.open &&
      e.origin === location.origin &&
      e.source === modal.firstChild?.contentWindow &&
      e.data === "sol-close"
    )
      modal.close();
  });
  modal.onclose = () => {
    modal.replaceChildren();
    root.querySelector("[data-sol-pulse]")?.focus();
  };
  new MutationObserver(() => {
    if (root.hidden && modal.open) modal.close();
  }).observe(root, { attributes: true, attributeFilter: ["hidden"] });
})();
