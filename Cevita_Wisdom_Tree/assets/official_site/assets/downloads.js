(() => {
  const trigger = document.querySelector("#download-center-trigger");
  const dialog = document.querySelector("#download-center");
  const closeButtons = dialog?.querySelectorAll("[data-download-close]") || [];
  const pwaButton = document.querySelector("#install-web-app");
  const pwaStatus = document.querySelector("#pwa-install-status");
  let deferredInstallPrompt = null;
  let previousFocus = null;

  const openDialog = () => {
    if (!dialog) return;
    previousFocus = document.activeElement;
    dialog.hidden = false;
    document.body.classList.add("download-center-open");
    dialog.querySelector(".download-center-close")?.focus();
  };

  const closeDialog = () => {
    if (!dialog) return;
    dialog.hidden = true;
    document.body.classList.remove("download-center-open");
    previousFocus?.focus?.();
  };

  trigger?.addEventListener("click", openDialog);
  closeButtons.forEach((button) => button.addEventListener("click", closeDialog));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && dialog && !dialog.hidden) closeDialog();
  });

  const detectPlatform = () => {
    const value = `${navigator.userAgent || ""} ${navigator.platform || ""}`.toLowerCase();
    if (value.includes("windows")) return "windows";
    if (value.includes("mac")) return "macos";
    if (value.includes("linux") && !value.includes("android")) return "linux";
    return "web";
  };

  document.querySelector(`[data-platform-card="${detectPlatform()}"]`)?.classList.add("is-recommended");

  const humanSize = (bytes) => {
    if (!Number.isFinite(bytes) || bytes <= 0) return "在线版";
    if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    return `${Math.ceil(bytes / 1024)} KB`;
  };

  fetch("/downloads/releases.json", { cache: "no-store" })
    .then((response) => {
      if (!response.ok) throw new Error(`release manifest HTTP ${response.status}`);
      return response.json();
    })
    .then((release) => {
      document.querySelectorAll("[data-release-version]").forEach((node) => {
        node.textContent = release.version || release.core_version || "0.3.25";
      });
      const artifacts = release.artifacts || {};
      document.querySelectorAll("[data-artifact]").forEach((link) => {
        const item = artifacts[link.dataset.artifact];
        if (item?.url) link.href = item.url;
      });
      document.querySelectorAll("[data-size-for]").forEach((node) => {
        const key = node.dataset.sizeFor;
        const item = artifacts[key] || (key === "linux" ? artifacts.macos_linux : null);
        node.textContent = humanSize(Number(item?.size_bytes));
      });
      document.querySelectorAll("[data-sha-for]").forEach((node) => {
        const key = node.dataset.shaFor;
        const item = artifacts[key] || (key === "linux" ? artifacts.macos_linux : null);
        node.textContent = item?.sha256 ? `SHA256 ${item.sha256}` : "SHA256 见发布清单";
      });
    })
    .catch((error) => {
      console.warn("Cevita release manifest unavailable", error);
    });

  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    deferredInstallPrompt = event;
    if (pwaStatus) pwaStatus.textContent = "可直接安装到桌面或主屏幕";
  });

  pwaButton?.addEventListener("click", async () => {
    if (deferredInstallPrompt) {
      deferredInstallPrompt.prompt();
      const choice = await deferredInstallPrompt.userChoice;
      if (pwaStatus) pwaStatus.textContent = choice.outcome === "accepted" ? "已接受安装" : "您可以稍后从浏览器菜单安装";
      deferredInstallPrompt = null;
      return;
    }
    if (pwaStatus) {
      pwaStatus.textContent = "请在浏览器菜单选择“安装应用”或“添加到主屏幕”";
      pwaStatus.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  });

  if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost")) {
    navigator.serviceWorker.register("/service-worker.js").catch((error) => {
      console.warn("Cevita service worker registration failed", error);
    });
  }

  const params = new URLSearchParams(location.search);
  if (params.get("download") === "1" || params.get("install") === "pwa") openDialog();
})();
