(() => {
  const table = document.querySelector("#visit-table");
  const message = document.querySelector("#visit-message");
  if (!table) return;

  const NEXT_ACTIONS = {
    pending: [["approved", "Approve"], ["rescheduled", "Reschedule"], ["cancelled", "Cancel"]],
    approved: [["completed", "Complete"], ["cancelled", "Cancel"]],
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
    visits.forEach((visit) => {
      const row = document.createElement("tr");
      [
        `#${visit.property_id}`,
        `#${visit.client_id}`,
        visit.scheduled_at,
        visit.status,
      ].forEach((text) => {
        const cell = document.createElement("td");
        cell.textContent = text;
        row.appendChild(cell);
      });

      const actions = document.createElement("td");
      (NEXT_ACTIONS[visit.status] || []).forEach(([status, label]) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "admin-edit-btn";
        btn.textContent = label;
        btn.addEventListener("click", () => transition(visit.visit_id, status));
        actions.appendChild(btn);
      });
      row.appendChild(actions);
      table.appendChild(row);
    });
    message.textContent = `${visits.length} visit(s).`;
  }

  async function transition(visitId, status) {
    try {
      await REMSApi.patch(`/api/visits/${visitId}`, { status });
      await loadVisits();
    } catch (error) {
      message.textContent = error.message;
    }
  }

  loadVisits();
})();