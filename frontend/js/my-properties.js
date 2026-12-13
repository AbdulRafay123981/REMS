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
      rows.innerHTML = '<tr><td colspan="6">No listings yet. Submit your first property above.</td></tr>';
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
        <td>${canChangeStatus ? `<button type="button" data-save="${p.property_id}">Save status</button>` : "—"}</td>
        <td><button type="button" data-manage="${p.property_id}">Manage</button></td>
      </tr>
      <tr id="manage-row-${p.property_id}" hidden><td colspan="6"><div class="property-manager" data-manager="${p.property_id}">Loading...</div></td></tr>`;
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


  async function openManager(propertyId, refresh = false) {
    const row = document.querySelector(`#manage-row-${propertyId}`);
    const panel = row.querySelector("[data-manager]");
    if (!row.hidden && !refresh) { row.hidden = true; return; }
    row.hidden = false;
    panel.textContent = "Loading property media and features...";
    try {
      const property = await REMSApi.get(`/api/properties/${propertyId}`);
      const features = (property.features || []).map(f =>
        `${f.feature_name}${f.feature_value ? "=" + f.feature_value : ""}`).join("\n");
      panel.innerHTML = `
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:20px;padding:18px">
          <section><h3>Feature checklist</h3><p>One feature per line. Add a value after "=" if useful.</p>
            <textarea data-feature-text rows="8" style="width:100%">${escapeHTML(features)}</textarea>
            <button type="button" data-save-features="${propertyId}">Save features</button>
          </section>
          <section><h3>Property gallery</h3>
            <form data-image-form="${propertyId}">
              <label>Image file (JPG, PNG, WEBP; max 8 MB)<input name="image" type="file" accept=".jpg,.jpeg,.png,.webp" required></label>
              <label>Image description<input name="alt_text" maxlength="200" placeholder="Describe the photo"></label>
              <button type="submit">Upload image</button>
            </form>
            <div style="display:flex;flex-wrap:wrap;gap:12px;margin-top:14px">
              ${(property.images || []).map(image => `
                <div style="width:140px">
                  <img src="/${escapeHTML(image.image_path)}" alt="${escapeHTML(image.alt_text)}" style="width:130px;height:90px;object-fit:cover;border-radius:8px">
                  <small>${image.is_cover ? "Cover image" : "Gallery image"}</small>
                  <button type="button" data-delete-image="${propertyId}" data-image-id="${image.image_id}">Remove</button>
                </div>`).join("") || "<p>No images uploaded yet.</p>"}
            </div>
          </section>
        </div>`;
    } catch (error) { panel.textContent = error.message; }
  }

  rows.addEventListener("click", async event => {
    const manageButton = event.target.closest("[data-manage]");
    if (manageButton) { await openManager(Number(manageButton.dataset.manage)); return; }
    const saveFeatures = event.target.closest("[data-save-features]");
    if (saveFeatures) {
      const id = Number(saveFeatures.dataset.saveFeatures);
      const textarea = rows.querySelector(`[data-manager="${id}"] [data-feature-text]`);
      const features = textarea.value.split("\n").map(line => line.trim()).filter(Boolean).map(line => {
        const separator = line.indexOf("=");
        return {feature_name: separator < 0 ? line : line.slice(0, separator).trim(),
          feature_value: separator < 0 ? null : line.slice(separator + 1).trim() || null};
      });
      saveFeatures.disabled = true;
      try { await REMSApi.put(`/api/my/properties/${id}/features`, {features}); message(listMessage, "Property features saved."); }
      catch (error) { message(listMessage, error.message, true); }
      finally { saveFeatures.disabled = false; }
      return;
    }
    const deleteImage = event.target.closest("[data-delete-image]");
    if (deleteImage) {
      const id = Number(deleteImage.dataset.deleteImage), imageId = Number(deleteImage.dataset.imageId);
      deleteImage.disabled = true;
      try { await REMSApi.delete(`/api/my/properties/${id}/images/${imageId}`); await openManager(id, true); message(listMessage, "Image removed."); }
      catch (error) { message(listMessage, error.message, true); }
      finally { deleteImage.disabled = false; }
    }
  });

  rows.addEventListener("submit", async event => {
    const imageForm = event.target.closest("[data-image-form]");
    if (!imageForm) return;
    event.preventDefault();
    const id = Number(imageForm.dataset.imageForm);
    const formData = new FormData(imageForm);
    const button = imageForm.querySelector('[type="submit"]');
    button.disabled = true;
    try {
      const response = await fetch(`/api/my/properties/${id}/images`, {method:"POST", body:formData});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Image upload failed");
      await openManager(id, true);
      message(listMessage, "Image uploaded.");
    } catch (error) { message(listMessage, error.message, true); }
    finally { button.disabled = false; }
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