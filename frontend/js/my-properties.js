(() => {
  const form = document.querySelector("#property-form");
  const rows = document.querySelector("#property-rows");
  const formMessage = document.querySelector("#form-message");
  const listMessage = document.querySelector("#list-message");
  let user = null;
  let properties = [];

  const escapeHTML = (value) => String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[ch]));

  function message(node, text, error = false) {
    node.textContent = text;
    node.style.color = error ? "#c0503a" : "var(--teal)";
  }

  function syncFields() {
    const renting = form.elements.listing_type.value === "rent";
    document.querySelector("#price-period-wrap").hidden = !renting;
    document.querySelector("#owner-wrap").hidden = !user?.roles.includes("agent");
    form.elements.owner_id.required = user?.roles.includes("agent") || false;
  }

  function render() {
    if (!properties.length) {
      rows.innerHTML = '<tr><td colspan="5">No listings yet. Submit your first property above.</td></tr>';
      return;
    }
    rows.innerHTML = properties.map(p => {
      const canChangeStatus = user.roles.includes("agent") || user.roles.includes("admin");
      const statusControl = canChangeStatus
        ? `<select data-status="${p.property_id}" aria-label="Status for ${escapeHTML(p.title)}">
             ${["draft","available","pending","under_offer","under_contract","sold","rented","archived"].map(s =>
               `<option value="${s}" ${p.status === s ? "selected" : ""}>${s.replaceAll("_"," ")}</option>`).join("")}
           </select>`
        : escapeHTML(p.status);
      return `<tr>
        <td><strong>${escapeHTML(p.title)}</strong><br><small>#${p.property_id}</small></td>
        <td>${escapeHTML(p.address)}, ${escapeHTML(p.city)}</td>
        <td>Rs ${Number(p.price).toLocaleString("en-PK")}${p.price_period ? " / " + escapeHTML(p.price_period) : ""}</td>
        <td>${statusControl}</td>
        <td><button type="button" data-save="${p.property_id}">Save status</button></td>
      </tr>`;
    }).join("");
  }

  async function load() {
    try {
      properties = await REMSApi.get("/api/my/properties");
      render();
    } catch (error) {
      message(listMessage, error.message, true);
    }
  }

  form.elements.listing_type.addEventListener("change", syncFields);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const button = form.querySelector('[type="submit"]');
    const data = {
      title: form.elements.title.value.trim(),
      property_type: form.elements.property_type.value,
      listing_type: form.elements.listing_type.value,
      price: Number(form.elements.price.value),
      price_period: form.elements.listing_type.value === "rent" ? form.elements.price_period.value : null,
      address: form.elements.address.value.trim(),
      city: form.elements.city.value.trim(),
      description: form.elements.description.value.trim()
    };
    if (user.roles.includes("agent")) data.owner_id = Number(form.elements.owner_id.value);
    button.disabled = true;
    try {
      await REMSApi.post("/api/my/properties", data);
      form.reset();
      syncFields();
      message(formMessage, user.roles.includes("owner") && !user.roles.includes("agent")
        ? "Listing submitted. It will remain pending until reviewed."
        : "Listing created and assigned to your workspace.");
      await load();
    } catch (error) {
      message(formMessage, error.message, true);
    } finally {
      button.disabled = false;
    }
  });

  rows.addEventListener("click", async event => {
    const button = event.target.closest("[data-save]");
    if (!button) return;
    const id = Number(button.dataset.save);
    const select = rows.querySelector(`[data-status="${id}"]`);
    if (!select) return;
    button.disabled = true;
    try {
      await REMSApi.patch(`/api/my/properties/${id}`, {status: select.value});
      message(listMessage, "Property status updated.");
      await load();
    } catch (error) {
      message(listMessage, error.message, true);
    } finally {
      button.disabled = false;
    }
  });

  async function init() {
    user = await REMSAuth.refresh();
    if (!user || !user.roles.some(role => ["admin","agent","owner"].includes(role))) {
      form.hidden = true;
      message(formMessage, "Please sign in with an owner, agent, or administrator account.", true);
      return;
    }
    syncFields();
    await load();
  }
  init();
})();