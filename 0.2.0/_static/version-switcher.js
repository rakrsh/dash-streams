(() => {
  const mount = () => {
    if (!document.querySelector("#dash-streams-version-switcher-style")) {
      const style = document.createElement("style");
      style.id = "dash-streams-version-switcher-style";
      style.textContent = `
        .version-switcher label {
          position: static !important;
          display: block !important;
          float: none !important;
          width: 100% !important;
          margin: 0 0 6px !important;
        }
        .version-switcher select {
          position: static !important;
          display: block !important;
          float: none !important;
          width: 100% !important;
        }
      `;
      document.head.append(style);
    }

    const sidebar =
      document.querySelector(".sidebar-tree") ||
      document.querySelector("aside.sidebar") ||
      document.querySelector(".sidebar-drawer");
    if (!sidebar || document.querySelector(".version-switcher")) return;

    const wrapper = document.createElement("div");
    wrapper.className = "version-switcher";

    const label = document.createElement("label");
    label.textContent = "Documentation version";
    label.htmlFor = "dash-streams-version-select";

    const select = document.createElement("select");
    select.id = "dash-streams-version-select";
    select.setAttribute("aria-label", "Documentation version");

    const pathParts = window.location.pathname.split("/").filter(Boolean);
    const repoIndex = pathParts.indexOf("dash-streams");
    const baseParts = repoIndex >= 0
      ? pathParts.slice(0, repoIndex + 1)
      : pathParts.slice(0, 2);
    const base = `${window.location.origin}/${baseParts.join("/")}`.replace(/\/$/, "");

    wrapper.append(label, select);
    sidebar.prepend(wrapper);

    fetch(`${base}/versions.json`)
      .then((response) => (response.ok ? response.json() : []))
      .then((versions) => {
        const entries = Array.isArray(versions) && versions.length
          ? versions
          : [
              { version: "dev", title: "dev", aliases: [] },
              { version: "latest", title: "latest", aliases: [] },
            ];

        const seen = new Set();
        const addOption = (name, title) => {
          if (!name || seen.has(name)) return;
          seen.add(name);
          const option = document.createElement("option");
          option.value = name;
          option.textContent = title || name;
          if (window.location.pathname.includes(`/${name}/`)) option.selected = true;
          select.append(option);
        };

        for (const entry of entries) {
          const aliases = entry.aliases || [];
          if (entry.version === "dev") {
            addOption("dev", "dev");
            continue;
          }
          if (aliases.includes("latest")) addOption("latest", "latest");
          addOption(entry.version, entry.title || entry.version);
        }
      })
      .catch(() => {
        const option = document.createElement("option");
        option.value = "latest";
        option.textContent = "latest";
        option.selected = true;
        select.append(option);
      });

    select.addEventListener("change", () => {
      const target = select.value;
      if (!target) return;
      const marker = window.location.pathname.match(/\/(?:dev|latest|\d+\.\d+(?:\.\d+)?)\//);
      let suffix = "";
      if (marker) {
        suffix = window.location.pathname.slice(
          marker.index + marker[0].length,
        );
      }
      const normalizedSuffix = suffix.replace(/^\/+/, "");
      window.location.href = `${base}/${target}/${normalizedSuffix}`;
    });
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();
