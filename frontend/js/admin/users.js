(() => {
  const table = document.querySelector("#users-table");
  const message = document.querySelector("#user-message");
  const search = document.querySelector("#user-search");
  const status = document.querySelector("#user-status");
  const form = document.querySelector("#create-user-form");
  const roles = ["admin", "agent", "buyer", "owner"];
  let users = [];
  let currentUser = null;

  function say(text, error = false) {
    message.textContent = text;
    message.style.color = error ? "#c0503a" : "var(--teal)";
  }

  function cell(row, value) {
    const td = document.createElement("td");
    td.textContent = value ?? "—";
    row.appendChild(td);
    return td;
  }

  function render() {
    const query = search.value.trim().toLowerCase();
    const active = status.value;
    table.replaceChildren();
    const visible = users.filter(user =>
      (!active || String(user.is_active) === active) &&
      (user.full_name.toLowerCase().includes(query) || user.email.toLowerCase().includes(query))
    );
    if (!visible.length) {
      const row = document.createElement("tr");
      const td = cell(row, "No users match this filter.");
      td.colSpan = 5; table.appendChild(row); return;
    }
    visible.forEach(user => {
      const row = document.createElement("tr");
      cell(row, user.full_name);
      cell(row, user.email);
      const roleCell = document.createElement("td");
      const roleSelect = document.createElement("select");
      roleSelect.multiple = true;
      roleSelect.size = 3;
      roleSelect.setAttribute("aria-label", "Roles for " + user.full_name);
      roles.forEach(role => {
        const option = document.createElement("option");
        option.value = role; option.textContent = role;
        option.selected = user.roles.includes(role);
        roleSelect.appendChild(option);
      });
      roleCell.appendChild(roleSelect); row.appendChild(roleCell);
      cell(row, user.is_active ? "Active" : "Inactive");
      const actionCell = document.createElement("td");
      const save = document.createElement("button");
      save.className = "admin-edit-btn"; save.textContent = "Save Roles";
      save.addEventListener("click", async () => {
        const selected = [...roleSelect.selectedOptions].map(option => option.value);
        if (!selected.length) { say("A user must have at least one role.", true); return; }
        save.disabled = true;
        try { await REMSApi.patch("/api/admin/users/" + user.user_id, {roles: selected}); say("Roles updated."); await load(); }
        catch (error) { say(error.message, true); save.disabled = false; }
      });
      const toggle = document.createElement("button");
      toggle.className = user.is_active ? "admin-delete-btn" : "admin-edit-btn";
      toggle.textContent = user.is_active ? "Deactivate" : "Activate";
      toggle.addEventListener("click", async () => {
        toggle.disabled = true;
        try { await REMSApi.patch("/api/admin/users/" + user.user_id, {is_active: !user.is_active}); say("Account status updated."); await load(); }
        catch (error) { say(error.message, true); toggle.disabled = false; }
      });

            const reset = document.createElement("button");
      reset.className = "admin-edit-btn";
      reset.textContent = "Reset password";
      reset.addEventListener("click", async () => {
        const newPass = window.prompt(
          "Enter a new temporary password for " + user.full_name + " (min 8 characters):"
        );
        if (newPass === null) return;
        if (newPass.length < 8) {
          say("Password must be at least 8 characters.", true);
          return;
        }
        reset.disabled = true;
        try {
          await REMSApi.patch("/api/admin/users/" + user.user_id + "/reset-password", {
            password: newPass,
          });
          say("Password reset for " + user.full_name + ".");
        } catch (error) {
          say(error.message, true);
        } finally {
          reset.disabled = false;
        }
      });
      actionCell.append(save, toggle, reset);
       row.appendChild(actionCell); table.appendChild(row);
    });
  }

  async function load() {
    try { users = await REMSApi.get("/api/admin/users"); render(); }
    catch (error) { say(error.message || "Could not load users.", true); }
  }

  form.addEventListener("submit", async event => {
    event.preventDefault();
    const submit = form.querySelector('[type="submit"]');
    const values = new FormData(form);
    submit.disabled = true;
    try {
      await REMSApi.post("/api/admin/users", {
        full_name: values.get("full_name"), email: values.get("email"),
        password: values.get("password"), roles: [values.get("role")]
      });
      form.reset(); say("User account created successfully."); await load();
    } catch (error) { say(error.message, true); }
    finally { submit.disabled = false; }
  });

  search.addEventListener("input", render);
  status.addEventListener("change", render);
  (async () => {
    currentUser = await REMSAuth.refresh();
    if (!currentUser || !currentUser.roles.includes("admin")) {
      say("Administrator access required.", true); return;
    }
    await load();
  })();
})();