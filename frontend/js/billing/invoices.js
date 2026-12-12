(() => {
  const money = (value) => new Intl.NumberFormat("en-PK", {
    style: "currency", currency: "PKR", maximumFractionDigits: 2,
  }).format(Number(value || 0));

  const escapeHTML = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);

  const invoiceRows = document.querySelector("#invoice-rows");
  const paymentRows = document.querySelector("#payment-rows");
  const message = document.querySelector("#billing-message");
  const staffTools = document.querySelector("#staff-tools");
  const form = document.querySelector("#invoice-form");
  let user = null;
  let invoices = [];

  function showMessage(text, error = false) {
    message.textContent = text;
    message.style.color = error ? "#b54735" : "#176b65";
  }

  function renderStats() {
    const totals = invoices.reduce((sum, invoice) => {
      sum.invoiced += Number(invoice.amount || 0);
      sum.paid += Number(invoice.paid_amount || 0);
      sum.outstanding += Number(invoice.outstanding_amount || 0);
      return sum;
    }, { invoiced: 0, paid: 0, outstanding: 0 });

    document.querySelector("#total-invoiced").textContent = money(totals.invoiced);
    document.querySelector("#total-paid").textContent = money(totals.paid);
    document.querySelector("#total-outstanding").textContent = money(totals.outstanding);
  }

  function renderInvoices() {
    invoiceRows.replaceChildren();
    if (!invoices.length) {
      invoiceRows.innerHTML = '<tr><td colspan="9">No invoices found.</td></tr>';
      return;
    }

    invoices.forEach((invoice) => {
      const row = document.createElement("tr");
      const details = invoice.property_title
        ? invoice.property_title
        : (invoice.description || "—");
      const cells = [
        invoice.invoice_number,
        String(invoice.invoice_type || "").replaceAll("_", " "),
        details,
        money(invoice.amount),
        money(invoice.paid_amount),
        money(invoice.outstanding_amount),
        invoice.due_date || "—",
      ];
      cells.forEach((value) => {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.appendChild(cell);
      });

      const status = document.createElement("td");
      status.innerHTML = '<span class="billing-status ' + escapeHTML(invoice.status) + '">' +
        escapeHTML(invoice.status) + '</span>';
      row.appendChild(status);

      const action = document.createElement("td");
      const detailButton = document.createElement("button");
      detailButton.type = "button";
      detailButton.textContent = "Details";
      detailButton.addEventListener("click", () => showInvoiceDetails(invoice.invoice_id));
      action.appendChild(detailButton);

      if (user.roles.includes("admin") || user.roles.includes("agent")) {
        if (invoice.outstanding_amount > 0 && !["draft", "cancelled"].includes(invoice.status)) {
          const payButton = document.createElement("button");
          payButton.type = "button";
          payButton.textContent = "Record payment";
          payButton.style.marginLeft = "6px";
          payButton.addEventListener("click", () => recordPayment(invoice));
          action.appendChild(payButton);
        }
      }
      row.appendChild(action);
      invoiceRows.appendChild(row);
    });
  }

  async function loadPayments() {
    const all = [];
    for (const invoice of invoices) {
      try {
        const detail = await REMSApi.get("/api/invoices/" + invoice.invoice_id);
        (detail.payments || []).forEach((payment) => all.push({
          ...payment, invoice_number: invoice.invoice_number,
        }));
      } catch (error) {
        console.warn("Could not load invoice payment history", error);
      }
    }

    all.sort((a, b) => String(b.paid_at || "").localeCompare(String(a.paid_at || "")));
    paymentRows.replaceChildren();
    if (!all.length) {
      paymentRows.innerHTML = '<tr><td colspan="6">No recorded payments yet.</td></tr>';
      return;
    }

    all.forEach((payment) => {
      const row = document.createElement("tr");
      [
        payment.paid_at || "—",
        payment.invoice_number,
        String(payment.payment_method || "").replaceAll("_", " "),
        payment.reference_number || "—",
        money(payment.amount),
        payment.status,
      ].forEach((value) => {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.appendChild(cell);
      });
      paymentRows.appendChild(row);
    });
  }

  async function showInvoiceDetails(invoiceId) {
    try {
      const invoice = await REMSApi.get("/api/invoices/" + invoiceId);
      const lines = [
        "Invoice: " + invoice.invoice_number,
        "Client: " + invoice.client_name,
        "Type: " + invoice.invoice_type,
        "Amount: " + money(invoice.amount),
        "Paid: " + money(invoice.paid_amount),
        "Outstanding: " + money(invoice.outstanding_amount),
        "Due date: " + (invoice.due_date || "Not specified"),
        "Status: " + invoice.status,
        "Description: " + (invoice.description || "—"),
      ];
      window.alert(lines.join("\n"));
    } catch (error) {
      showMessage(error.message || "Could not load invoice details.", true);
    }
  }

  async function recordPayment(invoice) {
    const amountText = window.prompt(
      "Outstanding balance: " + money(invoice.outstanding_amount) +
      "\nEnter amount received (PKR):"
    );
    if (amountText === null) return;
    const amount = Number(amountText);
    if (!Number.isFinite(amount) || amount <= 0) {
      showMessage("Enter a valid positive payment amount.", true);
      return;
    }
    const method = window.prompt(
      "Payment method: cash, credit_card, bank_transfer, cheque, other",
      "cash"
    );
    if (method === null) return;
    const reference = window.prompt("Reference / receipt number (optional):", "") || "";

    try {
      await REMSApi.post("/api/invoices/" + invoice.invoice_id + "/payments", {
        amount, payment_method: method.trim(), reference_number: reference.trim(),
      });
      showMessage("Payment recorded successfully.");
      await loadDashboard();
    } catch (error) {
      showMessage(error.message || "Could not record payment.", true);
    }
  }

  async function loadRecipients() {
    const select = document.querySelector("#invoice-client");
    const recipients = await REMSApi.get("/api/invoice-recipients");
    select.replaceChildren(new Option("Select a client", ""));
    recipients.forEach((client) => {
      select.add(new Option(client.full_name + " (" + client.email + ")", client.user_id));
    });
  }

  async function loadDashboard() {
    invoices = await REMSApi.get("/api/invoices");
    renderStats();
    renderInvoices();
    await loadPayments();
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    const data = new FormData(form);
    const payload = {
      issued_to_user_id: Number(data.get("issued_to_user_id")),
      invoice_type: data.get("invoice_type"),
      amount: Number(data.get("amount")),
      description: data.get("description").trim(),
    };
    if (data.get("property_id")) payload.property_id = Number(data.get("property_id"));
    if (data.get("transaction_id")) payload.transaction_id = Number(data.get("transaction_id"));
    if (data.get("due_date")) payload.due_date = data.get("due_date");

    try {
      await REMSApi.post("/api/invoices", payload);
      form.reset();
      showMessage("Invoice issued and client notified.");
      await loadDashboard();
    } catch (error) {
      showMessage(error.message || "Could not issue invoice.", true);
    } finally {
      button.disabled = false;
    }
  });

  (async () => {
    try {
      user = await REMSAuth.refresh();
      if (!user) {
        invoiceRows.innerHTML = '<tr><td colspan="9">Please sign in to view invoices.</td></tr>';
        return;
      }
      const isStaff = user.roles.includes("admin") || user.roles.includes("agent");
      staffTools.hidden = !isStaff;
      if (isStaff) await loadRecipients();
      await loadDashboard();
    } catch (error) {
      showMessage(error.message || "Could not load billing information.", true);
      invoiceRows.innerHTML = '<tr><td colspan="9">Failed to load invoices.</td></tr>';
    }
  })();
})();