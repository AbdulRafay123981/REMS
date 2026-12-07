(() => {
  const who = document.querySelector("#who");
  const nav = document.querySelector("#mid");

  if (!who) return;

  let logoutButton = null;
  let notifButton = null;
  let notifDropdown = null;

  // Create the dropdown element once
  function initDropdown() {
    if (notifDropdown) return;
    notifDropdown = document.createElement("div");
    notifDropdown.id = "notif-dropdown";
    notifDropdown.className = "notif-dropdown";
    notifDropdown.hidden = true;
    document.body.appendChild(notifDropdown);

    // Close when clicking outside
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
      if (unread > 0) {
        badge.textContent = unread;
        badge.hidden = false;
      } else {
        badge.hidden = true;
      }
    } catch (e) {
      console.error("Could not fetch notifications:", e);
    }
  }

  async function loadNotifications() {
    notifDropdown.innerHTML = "<p>Loading...</p>";
    try {
      const notes = await REMSApi.get("/api/notifications");
      if (notes.length === 0) {
        notifDropdown.innerHTML = "<p>No notifications yet.</p>";
        return;
      }
      notifDropdown.innerHTML = notes
        .map(
          (n) => `
          <div class="notif-item ${n.is_read ? "read" : "unread"}">
            <strong>${n.title}</strong>
            <p>${n.message}</p>
            <small>${new Date(n.created_at + "Z").toLocaleString()}</small>
          </div>
        `
        )
        .join("");

      // Mark as read since they opened it
      await REMSApi.patch("/api/notifications/read", {});
      updateBadge();
    } catch (error) {
      notifDropdown.innerHTML = `<p style="color:red">Failed to load.</p>`;
    }
  }

  function showLoggedIn(user) {
    who.textContent = user.name;

    nav?.querySelectorAll('a[href="/login"], a[href="/register"]')
      .forEach((link) => {
        link.hidden = true;
      });

    if (!nav) return;

    // Add Notification Bell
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

    // Add Logout Button
    if (!logoutButton) {
      logoutButton = document.createElement("button");
      logoutButton.type = "button";
      logoutButton.className = "pill";
      logoutButton.textContent = "Logout";

      logoutButton.addEventListener("click", async () => {
        logoutButton.disabled = true;
        try {
          await REMSApi.get("/api/logout");
          window.location.assign("/");
        } catch (error) {
          console.error("Logout failed:", error);
          logoutButton.disabled = false;
        }
      });
      nav.appendChild(logoutButton);
    }
  }

  function showVisitor() {
    who.textContent = "Visitor";

    nav?.querySelectorAll('a[href="/login"], a[href="/register"]')
      .forEach((link) => {
        link.hidden = false;
      });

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
      showLoggedIn(user);
      return user;
    } catch (error) {
      showVisitor();
      return null;
    }
  }

  window.REMSAuth = { refresh };

  refresh();
})();