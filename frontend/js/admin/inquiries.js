(() => {
  const table = document.querySelector("#inquiry-table");
  const message = document.querySelector("#inquiry-message");
  if (!table) return;

  async function loadInquiries() {
    message.textContent = "Loading inquiries...";
    try {
      const user = await REMSAuth.refresh();
      if (!user || (!user.roles.includes("agent") && !user.roles.includes("admin"))) {
        message.textContent = "Agent access required.";
        return;
      }

      const inquiries = await REMSApi.get("/api/agent/inquiries");
      render(inquiries);
    } catch (error) {
      message.textContent = error.message || "Failed to load inquiries.";
    }
  }

  function render(inquiries) {
    table.replaceChildren();

    if (inquiries.length === 0) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 4;
      cell.textContent = "No inquiries yet.";
      cell.style.padding = "25px 20px";
      cell.style.fontWeight = "600";
      cell.style.color = "#657381";
      row.appendChild(cell);
      table.appendChild(row);
    } else {
      inquiries.forEach((inq) => {
        const row = document.createElement("tr");

        const propCell = document.createElement("td");
        propCell.textContent = inq.property_title;
        row.appendChild(propCell);

        const buyerCell = document.createElement("td");
        buyerCell.textContent = inq.buyer_name;
        row.appendChild(buyerCell);

        const msgCell = document.createElement("td");
        msgCell.textContent = inq.message;
        row.appendChild(msgCell);

        const dateCell = document.createElement("td");
        dateCell.textContent = new Date(inq.created_at + "Z").toLocaleDateString();
        row.appendChild(dateCell);

        table.appendChild(row);
      });
    }
    message.textContent = `Showing ${inquiries.length} inquiry(s).`;
  }

  loadInquiries();
})();