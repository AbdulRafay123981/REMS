const detail = document.querySelector("#detail");

let currentProperty = null;
let currentImages = [];
let currentImageIndex = 0;

const money = (amount) => "Rs. " + Number(amount).toLocaleString("en-PK");

const escapeHTML = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[char]);

function imagePath(path) {
  return path.startsWith("/") ? path : `/${path}`;
}

function getGallery(property) {
  if (property.images?.length) {
    return property.images.map((image) => imagePath(image.image_path));
  }
  return IMAGES.gallery.map(imagePath);
}

function renderGallery() {
  const image = detail.querySelector(".detail-gallery img");
  const count = detail.querySelector(".photo-count");
  image.src = currentImages[currentImageIndex];
  count.textContent = `${currentImageIndex + 1} / ${currentImages.length}`;
}

function changeImage(direction) {
  currentImageIndex = (currentImageIndex + direction + currentImages.length) % currentImages.length;
  renderGallery();
}

function renderProperty(property) {
  currentProperty = property;
  currentImages = getGallery(property);
  currentImageIndex = 0;

  const location = [property.address, property.area, property.city].filter(Boolean).join(", ");
  const priceLabel = property.listing_type === "rent" && property.price_period
      ? `${money(property.price)} / ${escapeHTML(property.price_period)}`
      : money(property.price);

  const facts = [
    ["Bedrooms", property.bedrooms],
    ["Bathrooms", property.bathrooms],
    ["Area", property.area_marla == null ? null : `${escapeHTML(property.area_marla)} Marla`],
    ["Size", property.area_sqft ? `${escapeHTML(property.area_sqft)} sq ft` : null],
  ];

  detail.innerHTML = `
    <div class="detail-page">
      <a class="back-btn" href="/properties">&larr; Back to properties</a>
      <div class="detail-gallery">
        <img src="${escapeHTML(currentImages[0])}" alt="${escapeHTML(property.title)}">
        <button class="gallery-btn prev" id="prev-image" aria-label="Previous image">&larr;</button>
        <button class="gallery-btn next" id="next-image" aria-label="Next image">&rarr;</button>
        <span class="photo-count">1 / ${currentImages.length}</span>
      </div>

      <div class="detail-content">
        <div class="detail-heading">
          <div style="display: flex; align-items: flex-start; justify-content: space-between; width: 100%; gap: 10px;">
            <div>
              <span class="property-type">
                ${escapeHTML(property.property_type || "Property")}
                ${property.listing_type ? " • " + escapeHTML(property.listing_type) : ""}
              </span>
              <h1>${escapeHTML(property.title)}</h1>
              <p class="detail-location">${escapeHTML(location || "Location not specified")}</p>
            </div>
            <button id="fav-btn" style="background: #fff; border: 2px solid #edf1f4; border-radius: 50%; width: 50px; height: 50px; display: grid; place-items: center; cursor: pointer; font-size: 24px; transition: 0.2s;">❤️</button>
          </div>
          <div class="detail-price">${priceLabel}</div>
        </div>

        <section class="detail-section">
          <h2>Property Overview</h2>
          <div class="property-facts">
            ${facts.filter((fact) => fact[1] != null && fact[1] !== "").map((fact) => `
              <div class="fact">
                <strong>${fact[1]}</strong>
                <span>${fact[0]}</span>
              </div>
            `).join("")}
          </div>
        </section>

        ${property.features?.length ? `
        <section class="detail-section">
          <h2>Features & Amenities</h2>
          <ul class="property-features">${property.features.map(feature => `<li><strong>${escapeHTML(feature.feature_name)}</strong>${feature.feature_value ? `: ${escapeHTML(feature.feature_value)}` : ""}</li>`).join("")}</ul>
        </section>` : ""}

        <section class="detail-section">
          <h2>Description</h2>
          <p class="description">${escapeHTML(property.description || "No property description has been provided yet.")}</p>
        </section>

        <section class="agent-info">
          <div>
            <strong>Listed by</strong>
            <span>Owner #${escapeHTML(property.owner_id)}</span>
          </div>
          <button id="contact-agent">Contact Agent</button>
        </section>

        <div class="detail-actions">
          <button id="schedule-visit">Schedule Visit</button>
          <button id="apply-property">Apply Now</button>
        </div>
      </div>
    </div>
  `;

  detail.querySelector("#prev-image").addEventListener("click", () => changeImage(-1));
  detail.querySelector("#next-image").addEventListener("click", () => changeImage(1));
  detail.querySelector("#contact-agent").addEventListener("click", () => openInquiryModal(property));
  detail.querySelector("#schedule-visit").addEventListener("click", () => openScheduleVisit(property));
  detail.querySelector("#apply-property").addEventListener("click", () => openApplicationModal(property));

  // Handle Favorites (Corrected placement)
  const favBtn = detail.querySelector("#fav-btn");
  if (favBtn) {
    REMSApi.get("/api/favorites").then(favs => {
      const isFav = favs.some(f => f.property_id === property.property_id);
      if (isFav) {
        favBtn.style.background = "#ffebee";
        favBtn.style.borderColor = "#ffcdd2";
      }
    }).catch(() => {});

    favBtn.addEventListener("click", async () => {
      try {
        const res = await REMSApi.post(`/api/favorites/${property.property_id}`, {});
        if (res.saved) {
          favBtn.style.background = "#ffebee";
          favBtn.style.borderColor = "#ffcdd2";
        } else {
          favBtn.style.background = "#fff";
          favBtn.style.borderColor = "#edf1f4";
        }
      } catch (error) {
        alert("Could not save favorite: " + error.message);
      }
    });
  }
}

async function loadProperty() {
  const propertyId = window.location.pathname.split("/").pop();
  try {
    const property = await REMSApi.get(`/api/properties/${propertyId}`);
    renderProperty(property);
  } catch (error) {
    console.error("Property loading failed:", error);
    detail.innerHTML = `
      <div class="detail-page">
        <h2>Property not found</h2>
        <p>We couldn't load this property's details.</p>
        <a href="/properties">Back to properties</a>
      </div>
    `;
  }
}

function openScheduleVisit(property) {
  const overlay = document.querySelector("#ov");
  const body = document.querySelector("#mb");
  if (!overlay || !body) return;

  const today = new Date();
  const localDate = new Date(today.getTime() - today.getTimezoneOffset() * 60000)
    .toISOString().slice(0, 10);

  body.innerHTML = `
    <h3>Schedule Visit</h3>
    <p>Choose an available one-hour viewing slot.</p>
    <label for="visit-date">Date</label>
    <input id="visit-date" type="date" min="${localDate}" value="${localDate}">
    <label for="visit-slot">Available time</label>
    <select id="visit-slot"><option value="">Choose a date first</option></select>
    <label for="visit-note">Note (optional)</label>
    <textarea id="visit-note" rows="2" maxlength="1000"></textarea>
    <div class="err" id="visit-error" role="alert"></div>
    <div class="row">
      <button type="button" id="visit-cancel">Cancel</button>
      <button type="button" id="visit-submit" style="background:var(--gold);color:var(--navy)">Request Visit</button>
    </div>
  `;
  overlay.classList.add("on");

  const dateInput = body.querySelector("#visit-date");
  const slotSelect = body.querySelector("#visit-slot");
  const errorBox = body.querySelector("#visit-error");
  const submitButton = body.querySelector("#visit-submit");

  body.querySelector("#visit-cancel").addEventListener("click", () => overlay.classList.remove("on"));

  async function loadSlots() {
    slotSelect.innerHTML = '<option value="">Loading available times…</option>';
    errorBox.textContent = "";
    try {
      const result = await REMSApi.get(
        `/api/visits/availability?property_id=${encodeURIComponent(property.property_id)}&date=${encodeURIComponent(dateInput.value)}`
      );
      const available = result.slots.filter(slot => slot.available);
      slotSelect.innerHTML = available.length
        ? '<option value="">Select a time</option>' + available.map(slot =>
            `<option value="${escapeHTML(slot.scheduled_at)}">${escapeHTML(slot.scheduled_at.slice(11))}</option>`
          ).join("")
        : '<option value="">No available slots on this date</option>';
    } catch (error) {
      slotSelect.innerHTML = '<option value="">Availability unavailable</option>';
      errorBox.textContent = error.message;
    }
  }

  dateInput.addEventListener("change", loadSlots);
  loadSlots();

  submitButton.addEventListener("click", async () => {
    const scheduledAt = slotSelect.value;
    errorBox.textContent = "";
    if (!scheduledAt) {
      errorBox.textContent = "Please choose an available time slot.";
      return;
    }

    submitButton.disabled = true;
    try {
      await REMSApi.post("/api/visits", {
        property_id: property.property_id,
        scheduled_at: scheduledAt,
        note: body.querySelector("#visit-note").value.trim(),
      });
      overlay.classList.remove("on");
      alert("Visit requested. An agent will confirm shortly.");
    } catch (error) {
      errorBox.textContent = error.message;
      await loadSlots();
    } finally {
      submitButton.disabled = false;
    }
  });
}

function openInquiryModal(property) {
  const overlay = document.querySelector("#ov");
  const body = document.querySelector("#mb");
  if (!overlay || !body) return;

  body.innerHTML = `
    <h3>Contact Agent</h3>
    <p style="color:#cbd5e1; margin-bottom: 15px;">Regarding: ${property.title}</p>
    <label>Your Message</label>
    <textarea id="inquiry-msg" rows="4" placeholder="I am interested in this property..."></textarea>
    <div class="err" id="inquiry-error"></div>
    <div class="row">
      <button type="button" id="inquiry-cancel">Cancel</button>
      <button type="button" id="inquiry-submit" style="background:var(--teal);color:#fff">Send Message</button>
    </div>
  `;
  overlay.classList.add("on");

  document.querySelector("#inquiry-cancel").addEventListener("click", () => overlay.classList.remove("on"));

  document.querySelector("#inquiry-submit").addEventListener("click", async () => {
    const button = document.querySelector("#inquiry-submit");
    const errorBox = document.querySelector("#inquiry-error");
    const message = document.querySelector("#inquiry-msg").value.trim();

    errorBox.textContent = "";
    if (!message) {
      errorBox.textContent = "Please write a message.";
      return;
    }

    button.disabled = true;
    try {
      await REMSApi.post("/api/inquiries", {
        property_id: property.property_id,
        message: message,
      });
      overlay.classList.remove("on");
      alert("Message sent! The agent will contact you soon.");
    } catch (error) {
      errorBox.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
}

loadProperty();

function openApplicationModal(property) {
  const overlay = document.querySelector("#ov");
  const body = document.querySelector("#mb");
  if (!overlay || !body) return;

  body.innerHTML = `
    <h3>${property.listing_type === "rent" ? "Rental" : "Purchase"} Application</h3>
    <p>Applying for: ${escapeHTML(property.title)}</p>
    <label for="application-offer">Proposed amount (PKR, optional)</label>
    <input id="application-offer" type="number" min="0" step="any">
    ${property.listing_type === "rent" ? `
      <label for="application-period">Rent period (optional)</label>
      <select id="application-period">
        <option value="">Use listed period</option>
        <option value="daily">Daily</option><option value="weekly">Weekly</option>
        <option value="monthly">Monthly</option><option value="yearly">Yearly</option>
      </select>` : ""}
    <label for="application-message">Message (optional)</label>
    <textarea id="application-message" rows="3" maxlength="2000"></textarea>
    <div class="err" id="application-error"></div>
    <div class="row">
      <button type="button" id="application-cancel">Cancel</button>
      <button type="button" id="application-submit" style="background:var(--gold);color:var(--navy)">Submit Application</button>
    </div>
  `;
  overlay.classList.add("on");
  body.querySelector("#application-cancel").addEventListener("click", () => overlay.classList.remove("on"));
  body.querySelector("#application-submit").addEventListener("click", async () => {
    const button = body.querySelector("#application-submit");
    const error = body.querySelector("#application-error");
    const amount = body.querySelector("#application-offer").value;
    const payload = {
      property_id: property.property_id,
      proposed_amount: amount === "" ? null : Number(amount),
      message: body.querySelector("#application-message").value.trim(),
    };
    const period = body.querySelector("#application-period");
    if (period && period.value) payload.proposed_rent_period = period.value;
    button.disabled = true;
    error.textContent = "";
    try {
      await REMSApi.post("/api/applications", payload);
      overlay.classList.remove("on");
      alert("Application submitted! You can track its status under My Applications.");
    } catch (err) {
      error.textContent = err.message;
    } finally {
      button.disabled = false;
    }
  });
}
