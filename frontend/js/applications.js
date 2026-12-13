(() => {
  const rows = document.querySelector("#application-rows");
  const message = document.querySelector("#application-message");
  let user = null;

  const escapeHTML = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);

  function render(applications) {
    rows.replaceChildren();
    if (!applications.length) {
      rows.innerHTML = '<tr><td colspan="7">No applications found.</td></tr>';
      return;
    }

    applications.forEach((application) => {
      const row = document.createElement("tr");
      const values = [
        application.property_title,
        application.property_city,
        application.applicant_name || "You",
        application.application_type,
        application.proposed_amount == null ? "—" : Number(application.proposed_amount).toLocaleString("en-PK"),
        application.status.replaceAll("_", " "),
      ];
      values.forEach((value) => {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.appendChild(cell);
      });

      const action = document.createElement("td");
      if ((user.roles.includes("admin") || user.roles.includes("agent")) &&
          ["submitted", "under_review"].includes(application.status)) {
        ["under_review", "accepted", "rejected"].forEach((status) => {
          if (status === application.status) return;
          const button = document.createElement("button");
          button.type = "button";
          button.textContent = status.replaceAll("_", " ");
          button.addEventListener("click", async () => {
            button.disabled = true;
            try {
              await REMSApi.patch(`/api/applications/${application.application_id}`, {status});
              await load();
            } catch (error) {
              message.textContent = error.message;
              button.disabled = false;
            }
          });
          action.appendChild(button);
        });
      } else if (user.roles.includes("buyer") &&
                 ["submitted", "under_review"].includes(application.status)) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = "Withdraw";
        button.addEventListener("click", async () => {
          button.disabled = true;
          try {
            await REMSApi.patch(`/api/applications/${application.application_id}`, {status: "withdrawn"});
            await load();
          } catch (error) {
            message.textContent = error.message;
            button.disabled = false;
          }
        });
        action.appendChild(button);
      }
      row.appendChild(action);
      rows.appendChild(row);
    });
  }

  async function load() {
    message.textContent = "Loading applications...";
    try {
      user = await REMSAuth.refresh();
      if (!user) {
        message.textContent = "Please sign in to view applications.";
        return;
      }
      const applications = await REMSApi.get("/api/applications");
      render(applications);
      message.textContent = `${applications.length} application(s).`;
    } catch (error) {
      message.textContent = error.message || "Could not load applications.";
    }
  }

  load();
})();
