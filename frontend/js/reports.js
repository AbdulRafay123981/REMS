(() => {
  const message = document.querySelector("#report-message");
  const money = (value) => new Intl.NumberFormat("en-PK", {style:"currency",currency:"PKR",maximumFractionDigits:0}).format(Number(value || 0));

  function fillRows(selector, rows, fields) {
    const body = document.querySelector(selector);
    body.replaceChildren();
    if (!rows.length) {
      const tr = document.createElement("tr"), td = document.createElement("td");
      td.colSpan = fields.length; td.textContent = "No records."; tr.appendChild(td); body.appendChild(tr); return;
    }
    rows.forEach((row) => {
      const tr = document.createElement("tr");
      fields.forEach(([key, format]) => {
        const td = document.createElement("td");
        td.textContent = format ? format(row[key], row) : String(row[key] ?? "—");
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
  }

  async function load() {
    const user = await REMSAuth.refresh();
    if (!user || !user.roles.includes("admin")) {
      message.textContent = "Administrator access is required to view reports.";
      return;
    }
    const report = await REMSApi.get("/api/reports/overview");
    const set = (id, value) => document.querySelector(id).textContent = value;
    set("#inventory-total", report.inventory.total || 0);
    set("#inventory-available", report.inventory.available || 0);
    set("#transaction-total", report.transactions.total || 0);
    set("#payment-total", report.payments.count || 0);
    set("#transaction-value", money(report.transactions.value));
    set("#payments-collected", money(report.payments.collected));
    set("#invoiced-total", money(report.invoices.invoiced));
    set("#invoice-open", money(report.invoices.open_amount));
    fillRows("#status-rows", report.inventory_by_status, [["status"],["count"]]);
    fillRows("#type-rows", report.inventory_by_type, [["property_type"],["count"]]);
    fillRows("#city-rows", report.inventory_by_city, [["city"],["count"]]);
    fillRows("#month-rows", report.monthly_transactions, [["month"],["transactions"],["value", money]]);
    const agentPerformance = await REMSApi.get("/api/reports/agent-performance");
    fillRows("#agent-rows", agentPerformance, [
      ["agent_name"], ["transaction_count"], ["completed_sales"],
      ["active_rentals"], ["transaction_value", money]
    ]);
    const activity = await REMSApi.get("/api/reports/activity?limit=100");
    fillRows("#activity-rows", activity, [
      ["created_at"],["actor_name"],["action"],["entity_type", (v,r) => v + (r.entity_id ? " #" + r.entity_id : "")],["details"]
    ]);
    message.textContent = "Reports loaded from the current database.";
  }

  load().catch((error) => { message.textContent = error.message || "Could not load reports."; });
})();