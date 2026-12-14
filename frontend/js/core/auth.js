(() => {
  const who = document.querySelector("#who");
  const nav = document.querySelector("#mid");

  if (!who || !nav) return;

  let notifButton = null;
  let notifDropdown = null;
  let whoMenu = null;

  // ---------- outside-click handling (shared) ----------
  document.addEventListener("click", (e) => {
    if (notifDropdown && !notifDropdown.hidden && !notifDropdown.contains(e.target) && e.target !== notifButton) {
      notifDropdown.hidden = true;
    }
    if (whoMenu && !whoMenu.hidden && !whoMenu.contains(e.target) && e.target !== who) {
      whoMenu.hidden = true;
    }
  });

  function positionMenu(menu, trigger, width) {
    const rect = trigger.getBoundingClientRect();
    menu.style.position = "fixed";
    menu.style.top = (rect.bottom + 6) + "px";
    const leftPos = rect.right - width;
    menu.style.left = Math.max(8, Math.min(leftPos, window.innerWidth - width - 8)) + "px";
    menu.style.right = "auto";
  }

  // ---------- notifications ----------
  function initNotifDropdown() {
    if (notifDropdown) return;
    notifDropdown = document.createElement("div");
    notifDropdown.id = "notif-dropdown";
    notifDropdown.className = "notif-dropdown";
    notifDropdown.hidden = true;
    document.body.appendChild(notifDropdown);
  }

  async function updateBadge() {
    if (!notifButton) return;
    try {
      const notes = await REMSApi.get("/api/notifications");
      const unread = notes.filter((n) => !n.is_read).length;
      const badge = notifButton.querySelector(".notif-badge");
      badge.hidden = unread === 0;
      if (unread > 0) badge.textContent = unread;
    } catch (e) { /* not signed in */ }
  }

  async function loadNotifications() {
    notifDropdown.innerHTML = "<p>Loading...</p>";
    try {
      const notes = await REMSApi.get("/api/notifications");
      if (notes.length === 0) {
        notifDropdown.innerHTML = "<p>No notifications yet.</p>";
        return;
      }
      notifDropdown.innerHTML = notes.map((n) => `
        <div class="notif-item ${n.is_read ? "read" : "unread"}">
          <strong>${n.title}</strong>
          <p>${n.message}</p>
          <small>${new Date(n.created_at + "Z").toLocaleString()}</small>
        </div>
      `).join("");
      await REMSApi.patch("/api/notifications/read", {});
      updateBadge();
    } catch (error) {
      notifDropdown.innerHTML = `<p style="color:red">Failed to load.</p>`;
    }
  }

  // ---------- who menu ----------
  function buildWhoMenu(items) {
    if (whoMenu) whoMenu.remove();
    whoMenu = document.createElement("div");
    whoMenu.id = "who-menu";
    whoMenu.className = "who-menu";
    whoMenu.hidden = true;

    items.forEach((item) => {
      if (item.action === "logout") {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "who-menu-item who-menu-logout";
        btn.textContent = item.label;
        btn.addEventListener("click", async () => {
          btn.disabled = true;
          await REMSApi.get("/api/logout");
          window.location.assign("/");
        });
        whoMenu.appendChild(btn);
      } else {
        const link = document.createElement("a");
        link.className = "who-menu-item" + (window.location.pathname === item.href ? " act" : "");
        link.href = item.href;
        link.textContent = item.label;
        whoMenu.appendChild(link);
      }
    });

    document.body.appendChild(whoMenu);

    who.style.cursor = "pointer";
    who.onclick = (e) => {
      e.stopPropagation();
      whoMenu.hidden = !whoMenu.hidden;
      if (!whoMenu.hidden) positionMenu(whoMenu, who, 220);
    };
  }

  // ---------- build nav per role ----------
  function buildNav(user) {
    nav.innerHTML = "";
    const path = window.location.pathname;
    const isActive = (route) => (path === route ? "act" : "");

    let primary = [];
    let accountItems = [];

    if (user.roles.includes("admin")) {
      primary = [
        { label: "Dashboard", href: "/admin/properties" },
        { label: "View Listings", href: "/properties" },
        { label: "Applications", href: "/applications" },
        { label: "Reports", href: "/reports" },
        { label: "Users", href: "/admin/users" },
      ];
      accountItems = [
        { label: "Invoices & Payments", href: "/invoices" },
        { label: "Security", href: "/security" },
      ];
       } else if (user.roles.includes("agent")) {
      primary = [
        { label: "My Properties", href: "/my-properties" },
        { label: "Agent Portal", href: "/admin/properties" },
        { label: "Applications", href: "/applications" },
        { label: "View Listings", href: "/properties" },
      ];
      accountItems = [
        { label: "Professional Profile", href: "/agent/profile" },
        { label: "Invoices & Payments", href: "/invoices" },
        { label: "Security", href: "/security" },
      ];
    } else {
      // buyer or owner
      if (user.roles.includes("owner")) {
        primary.push({ label: "My Properties", href: "/my-properties" });
      }
      primary.push(
        { label: "Find a Home", href: "/properties" },
        { label: "Our Agents", href: "/agents" },
        { label: "Favorites ❤️", href: "/favorites" },
        { label: "Inbox 📬", href: "/inbox" },
      );
      if (user.roles.includes("buyer")) {
        accountItems.push({ label: "My Applications", href: "/applications" });
      }
      accountItems.push(
        { label: "My Profile", href: "/profile" },
        { label: "Invoices & Payments", href: "/invoices" },
        { label: "Security", href: "/security" },
      );
    }

    primary.forEach((item) => {
      const a = document.createElement("a");
      a.className = `pill ${isActive(item.href)}`;
      a.href = item.href;
      a.textContent = item.label;
      nav.appendChild(a);
    });

    // Bell — create once, re-append every build (fixes "disappears on re-render")
    if (!notifButton) {
      initNotifDropdown();
      notifButton = document.createElement("button");
      notifButton.type = "button";
      notifButton.className = "pill notif-trigger";
      notifButton.innerHTML = `🔔 <span class="notif-badge" hidden>0</span>`;
      notifButton.addEventListener("click", (e) => {
        e.stopPropagation();
        notifDropdown.hidden = !notifDropdown.hidden;
        if (!notifDropdown.hidden) {
          positionMenu(notifDropdown, notifButton, 320);
          loadNotifications();
        }
      });
    }
    nav.appendChild(notifButton);
    updateBadge();

    // Who -> account dropdown
    who.textContent = user.name + " ▾";
    who.title = user.email;
    buildWhoMenu([...accountItems, { label: "Logout", action: "logout" }]);
  }

  function buildGuestNav() {
    nav.innerHTML = "";
    [
      { label: "Properties", href: "/properties" },
      { label: "Sign In", href: "/login" },
      { label: "Sign Up", href: "/register" },
    ].forEach((item) => {
      const a = document.createElement("a");
      a.className = `pill ${window.location.pathname === item.href ? "act" : ""}`;
      a.href = item.href;
      a.textContent = item.label;
      nav.appendChild(a);
    });
    notifButton?.remove();
    if (notifDropdown) notifDropdown.remove();
    if (whoMenu) whoMenu.remove();
    notifButton = null;
    notifDropdown = null;
    whoMenu = null;
    who.textContent = "Visitor";
    who.title = "Browse as a visitor";
    who.onclick = null;
    who.style.cursor = "";
  }

  async function refresh() {
    try {
      const user = await REMSApi.get("/api/me");
      buildNav(user);
      return user;
    } catch (error) {
      buildGuestNav();
      return null;
    }
  }

  window.REMSAuth = { refresh };
  refresh();
})();