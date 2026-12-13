(() => {
  const who = document.querySelector("#who");
  const nav = document.querySelector("#mid");

  if (!who || !nav) return;

  let logoutButton = null;
  let notifButton = null;
  let notifDropdown = null;

  function initDropdown() {
    if (notifDropdown) return;
    notifDropdown = document.createElement("div");
    notifDropdown.id = "notif-dropdown";
    notifDropdown.className = "notif-dropdown";
    notifDropdown.hidden = true;
    document.body.appendChild(notifDropdown);

    document.addEventListener("click", (e) => {
      if (!notifDropdown.hidden && !notifDropdown.contains(e.target) && e.target !== notifButton) {
        notifDropdown.hidden = true;
      }
    });
  }

  async function updateBadge() {
    if (!notifButton) return;
    try {
      const notes = await REMSApi.get("/api/notifications");
      const unread = notes.filter((n) => !n.is_read).length;
      const badge = notifButton.querySelector(".notif-badge");
      badge.hidden = unread === 0;
      if (unread > 0) badge.textContent = unread;
    } catch (e) { }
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

  function buildNav(user) {
    nav.innerHTML = ""; // Clear existing links
    const path = window.location.pathname;
    const isActive = (route) => path === route ? "act" : "";

    // 1. Build Links based on Role
    if (user.roles.includes("admin")) {
      nav.innerHTML += `<a class="pill ${isActive("/admin/properties")}" href="/admin/properties">Dashboard</a>`;
      nav.innerHTML += `<a class="pill ${isActive("/properties")}" href="/properties">View Listings</a>`;
      nav.innerHTML += `<a class="pill ${isActive("/applications")}" href="/applications">Applications</a>`;
      nav.innerHTML += `<a class="pill ${isActive("/reports")}" href="/reports">Reports</a>`;
      nav.innerHTML += `<a class="pill ${isActive("/admin/users")}" href="/admin/users">Users</a>`;
    } else if (user.roles.includes("agent")) {
      nav.innerHTML += `<a class="pill ${isActive("/my-properties")}" href="/my-properties">My Properties</a>`;
      nav.innerHTML += `<a class="pill ${isActive("/agent/profile")}" href="/agent/profile">Professional Profile</a>`;
      nav.innerHTML += `<a class="pill ${isActive("/admin/properties")}" href="/admin/properties">Agent Portal</a>`;
      nav.innerHTML += `<a class="pill ${isActive("/properties")}" href="/properties">View Listings</a>`;
    }  else {
      // Buyers / Owners
      if (user.roles.includes("owner")) {
        nav.innerHTML += `<a class="pill ${isActive("/my-properties")}" href="/my-properties">My Properties</a>`;
      }
      nav.innerHTML += `<a class="pill ${isActive("/properties")}" href="/properties">Find a Home</a>`;
      nav.innerHTML += `<a class="pill ${isActive("/agents")}" href="/agents">Our Agents</a>`;
      nav.innerHTML += `<a class="pill ${isActive("/favorites")}" href="/favorites">My Favorites ❤️</a>`;
      nav.innerHTML += `<a class="pill ${isActive("/inbox")}" href="/inbox">Inbox 📬</a>`;
      if (user.roles.includes("buyer")) {
        nav.innerHTML += `<a class="pill ${isActive("/applications")}" href="/applications">My Applications</a>`;
      }
      nav.innerHTML += `<a class="pill ${isActive("/profile")}" href="/profile">My Profile</a>`;
    }
    // ... rest of the function (Bell, Logout)
    // Billing is available to every signed-in role.
    nav.innerHTML += `<a class="pill ${isActive("/invoices")}" href="/invoices">Invoices & Payments</a>`;
    nav.innerHTML += `<a class="pill ${isActive("/security")}" href="/security">Security</a>`;

    // 2. Add Notification Bell
    if (!notifButton) {
      initDropdown();
      notifButton = document.createElement("button");
      notifButton.type = "button";
      notifButton.className = "pill";
      notifButton.innerHTML = `🔔 <span class="notif-badge" hidden>0</span>`;
      notifButton.style.position = "relative";
      notifButton.addEventListener("click", (e) => {
        e.stopPropagation();
        notifDropdown.hidden = !notifDropdown.hidden;
        if (!notifDropdown.hidden) loadNotifications();
      });
      nav.appendChild(notifButton);
      updateBadge();
    }

    // 3. Add Logout Button
    if (!logoutButton) {
      logoutButton = document.createElement("button");
      logoutButton.type = "button";
      logoutButton.className = "pill";
      logoutButton.textContent = "Logout";
      logoutButton.addEventListener("click", async () => {
        logoutButton.disabled = true;
        await REMSApi.get("/api/logout");
        window.location.assign("/");
      });
      nav.appendChild(logoutButton);
    }
  }

  function buildGuestNav() {
    nav.innerHTML = `
      <a class="pill ${window.location.pathname === "/properties" ? "act" : ""}" href="/properties">Properties</a>
      <a class="pill ${window.location.pathname === "/login" ? "act" : ""}" href="/login">Sign In</a>
      <a class="pill ${window.location.pathname === "/register" ? "act" : ""}" href="/register">Sign Up</a>
    `;
    logoutButton?.remove();
    notifButton?.remove();
    if (notifDropdown) notifDropdown.remove();
    logoutButton = null;
    notifButton = null;
    notifDropdown = null;
  }

  async function refresh() {
    try {
      const user = await REMSApi.get("/api/me");
      who.textContent = user.name;
      buildNav(user);
      return user;
    } catch (error) {
      who.textContent = "Visitor";
      buildGuestNav();
      return null;
    }
  }

  window.REMSAuth = { refresh };
  refresh();
})();