(() => {
  const table = document.querySelector("#visit-table");
  const message = document.querySelector("#visit-message");
  if (!table) return;

  const NEXT_ACTIONS = {
    pending: [["approved", "Approve"], ["rescheduled", "Reschedule"], ["cancelled", "Cancel"]],
    approved: [["completed", "Complete"], ["rescheduled", "Reschedule"], ["cancelled", "Cancel"]],
    rescheduled: [["approved", "Approve"], ["cancelled", "Cancel"]],
    completed: [],
    cancelled: [],
  };

  async function loadVisits() {
    message.textContent = "Loading visits...";
    try {
      const user = await REMSAuth.refresh();
      let visits;
      if (user?.roles.includes("admin")) {
        visits = await REMSApi.get("/api/admin/visits");
      } else if (user?.roles.includes("agent")) {
        visits = await REMSApi.get("/api/agent/visits");
      } else {
        message.textContent = "Agent or admin access required.";
        table.replaceChildren();
        return;
      }
      render(visits);
    } catch (error) {
      message.textContent = error.message || "Failed to load visits.";
    }
  }

  function render(visits) {
    table.replaceChildren();

    // Empty state: prevents the headers from stretching awkwardly
    if (visits.length === 0) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 5;
      cell.textContent = "No visits scheduled yet.";
      cell.style.padding = "25px 20px";
      cell.style.fontWeight = "600";
      cell.style.color = "#657381";
      row.appendChild(cell);
      table.appendChild(row);
    } else {
      visits.forEach((visit) => {
        const row = document.createElement("tr");

        // Property
        const propCell = document.createElement("td");
        propCell.textContent = `Property #${visit.property_id}`;
        row.appendChild(propCell);

        // Client
        const clientCell = document.createElement("td");
        clientCell.textContent = `Client #${visit.client_id}`;
        row.appendChild(clientCell);

        // When
        const whenCell = document.createElement("td");
        whenCell.textContent = visit.scheduled_at;
        row.appendChild(whenCell);

        // Status Badge
        const statusCell = document.createElement("td");
        const badge = document.createElement("span");
        badge.className = `property-status status-${visit.status}`;
        badge.textContent = visit.status;
        statusCell.appendChild(badge);
        row.appendChild(statusCell);

        // Actions
        const actionsCell = document.createElement("td");
        (NEXT_ACTIONS[visit.status] || []).forEach(([status, label]) => {
          const btn = document.createElement("button");
          btn.type = "button";
          // Reuse the existing admin button colors (green for edit, red for delete)
          btn.className = status === "cancelled" ? "admin-delete-btn" : "admin-edit-btn";
          btn.textContent = label;
          btn.addEventListener("click", () => transition(visit.visit_id, status));
          actionsCell.appendChild(btn);
        });
        row.appendChild(actionsCell);

        table.appendChild(row);
      });
    }

    message.textContent = `Showing ${visits.length} visit(s).`;
  }

  async function transition(visitId, status) {
    try {
      const payload = { status };
      if (status === "rescheduled") {
        const scheduledAt = window.prompt(
          "Enter the new visit date and time (YYYY-MM-DD HH:MM):"
        );
        if (scheduledAt === null) return;
        if (!/^\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}$/.test(scheduledAt.trim())) {
          message.textContent = "Use YYYY-MM-DD HH:MM for the new visit time.";
          return;
        }
        payload.scheduled_at = scheduledAt.trim();
      }
      await REMSApi.patch(`/api/visits/${visitId}`, payload);
      await loadVisits();
    } catch (error) {
      message.textContent = error.message;
    }
  }

  loadVisits();
})();