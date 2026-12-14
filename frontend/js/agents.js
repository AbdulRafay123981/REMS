(() => {
  const cards = document.querySelector("#agent-cards");
  const message = document.querySelector("#directory-message");

  const escapeHTML = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[ch]));

  async function load() {
    try {
      const agents = await REMSApi.get("/api/agents");
      if (!agents.length) {
        message.textContent = "No agents are currently available.";
        return;
      }
      cards.innerHTML = agents.map(a => `
        <article class="agent-card">
          <span class="admin-eyebrow">PROPERTY PROFESSIONAL</span>
          <h2>${escapeHTML(a.full_name)}</h2>
          <p>${escapeHTML(a.bio || "Contact this agent to discuss your property requirements.")}</p>
          <p><strong>Specialties:</strong> ${escapeHTML(a.specialties || "Not specified")}</p>
          <p><strong>Experience:</strong> ${a.years_experience === null ? "Not specified" : escapeHTML(a.years_experience + " years")}</p>
          <p><strong>Active listings:</strong> ${escapeHTML(a.active_listings)}</p>
          ${a.license_number ? `<p><strong>License:</strong> ${escapeHTML(a.license_number)}</p>` : ""}
          <p><a href="mailto:${encodeURIComponent(a.email)}">${escapeHTML(a.email)}</a></p>
          ${a.phone ? `<p><a href="tel:${encodeURIComponent(a.phone)}">${escapeHTML(a.phone)}</a></p>` : ""}
        </article>
      `).join("");
    } catch (e) {
      message.textContent = e.message;
    }
  }

  load();
})();