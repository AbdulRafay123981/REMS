(() => {
  const table = document.querySelector("#property-table");
  const message = document.querySelector("#admin-message");
  const modal = document.querySelector("#ov");
  const modalBody = document.querySelector("#mb");

  function showMessage(text, isError = false) {
    message.textContent = text;
    message.style.color = isError ? "#c0503a" : "var(--teal)";
  }

  function formatPrice(price) {
    return new Intl.NumberFormat("en-PK", {
      style: "currency",
      currency: "PKR",
      maximumFractionDigits: 0,
    }).format(price);
  }

  function createCell(text) {
    const cell = document.createElement("td");
    cell.textContent = text ?? "—";
    return cell;
  }

  function escapeHTML(value) {
    return String(value ?? "").replace(
      /[&<>"']/g,
      (char) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[char],
    );
  }

  function renderProperties(properties, owners) {
    table.replaceChildren();

    if (properties.length === 0) {
      const row = document.createElement("tr");
      const cell = createCell("No properties found.");
      cell.colSpan = 6;
      row.appendChild(cell);
      table.appendChild(row);
      return;
    }

    const ownerMap = new Map(
      owners.map((owner) => [owner.user_id, owner.full_name]),
    );

    properties.forEach((property) => {
      const row = document.createElement("tr");

      row.appendChild(createCell(property.title));
      row.appendChild(
        createCell(ownerMap.get(property.owner_id) || "Unknown owner"),
      );
      row.appendChild(createCell(`${property.address}, ${property.city}`));
      row.appendChild(createCell(formatPrice(property.price)));
      row.appendChild(createCell(property.status));

      const actions = document.createElement("td");

      const editButton = document.createElement("button");
      editButton.type = "button";
      editButton.textContent = "Edit";
      editButton.addEventListener("click", () => {
        openEditProperty(property);
      });

      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.textContent = "Delete";
      deleteButton.style.marginLeft = "6px";
      deleteButton.style.background = "#c0503a";
      deleteButton.style.color = "#fff";

      deleteButton.addEventListener("click", () => {
        deleteProperty(property);
      });

      actions.append(editButton, deleteButton);
      row.appendChild(actions);

      table.appendChild(row);
    });
  }

  async function loadProperties() {
    try {
      showMessage("Loading properties...");

      const user = await REMSAuth.refresh();

      if (!user || !user.roles.includes("admin")) {
        showMessage("Administrator access required.", true);
        table.replaceChildren();
        return;
      }

      const [properties, owners] = await Promise.all([
        REMSApi.get("/api/properties"),
        REMSApi.get("/api/admin/owners"),
      ]);

      renderProperties(properties, owners);
      showMessage(`${properties.length} properties loaded.`);
    } catch (error) {
      console.error("Failed to load admin properties:", error);
      showMessage(error.message || "Failed to load properties.", true);
    }
  }

  function renderPropertyForm(property, owners = []) {
    const isEditing = property !== null;

    const ownerOptions = owners
      .map(
        (owner) => `
      <option
        value="${owner.user_id}"
        ${owner.user_id === property?.owner_id ? "selected" : ""}
      >
        ${escapeHTML(owner.full_name)}
      </option>
    `,
      )
      .join("");

    const statuses = [
      "draft",
      "available",
      "pending",
      "under_offer",
      "under_contract",
      "sold",
      "rented",
      "archived",
    ];

    const statusOptions = statuses
      .map(
        (status) => `
      <option
        value="${status}"
        ${status === property?.status ? "selected" : ""}
      >
        ${status.replaceAll("_", " ")}
      </option>
    `,
      )
      .join("");

    modalBody.innerHTML = `
      <h3>${isEditing ? "Edit Property" : "Add Property"}</h3>

      <form id="property-form">

        ${
          isEditing
            ? `
              <label>Owner</label>
              <input
                value="${escapeHTML(
                  owners.find((owner) => owner.user_id === property.owner_id)
                    ?.full_name || "Unknown owner",
                )}"
                disabled
              >
            `
            : `
              <label for="property-owner">Owner</label>
              <select id="property-owner" name="owner_id" required>
                ${ownerOptions}
              </select>
            `
        }

        <label for="property-title">Property Title</label>
        <input
          id="property-title"
          name="title"
          value="${escapeHTML(property?.title || "")}"
          required
        >

        <label for="property-type">Property Type</label>
        <select id="property-type" name="property_type">
          <option value="residential" ${property?.property_type === "residential" ? "selected" : ""}>Residential</option>
          <option value="commercial" ${property?.property_type === "commercial" ? "selected" : ""}>Commercial</option>
          <option value="industrial" ${property?.property_type === "industrial" ? "selected" : ""}>Industrial</option>
          <option value="land" ${property?.property_type === "land" ? "selected" : ""}>Land</option>
          <option value="other" ${property?.property_type === "other" ? "selected" : ""}>Other</option>
        </select>

        <label for="listing-type">Listing Type</label>
        <select id="listing-type" name="listing_type">
          <option value="sale" ${property?.listing_type === "sale" ? "selected" : ""}>For Sale</option>
          <option value="rent" ${property?.listing_type === "rent" ? "selected" : ""}>For Rent</option>
        </select>

        <label for="property-price">Price (PKR)</label>
        <input
          id="property-price"
          name="price"
          type="number"
          min="0"
          step="any"
          value="${escapeHTML(property?.price ?? "")}"
          required
        >

        <div id="rent-period-field" ${property?.listing_type !== "rent" ? "hidden" : ""}>
          <label for="price-period">Rent Period</label>
          <select id="price-period" name="price_period">
            <option value="daily" ${property?.price_period === "daily" ? "selected" : ""}>Daily</option>
            <option value="weekly" ${property?.price_period === "weekly" ? "selected" : ""}>Weekly</option>
            <option value="monthly" ${!property?.price_period || property.price_period === "monthly" ? "selected" : ""}>Monthly</option>
            <option value="yearly" ${property?.price_period === "yearly" ? "selected" : ""}>Yearly</option>
          </select>
        </div>

        <label for="property-address">Street Address</label>
        <input
          id="property-address"
          name="address"
          value="${escapeHTML(property?.address || "")}"
          required
        >

        <label for="property-city">City</label>
        <input
          id="property-city"
          name="city"
          value="${escapeHTML(property?.city || "")}"
          required
        >

        <label for="property-description">Description (Optional)</label>
        <textarea
          id="property-description"
          name="description"
          rows="3"
        >${escapeHTML(property?.description || "")}</textarea>

        ${
          isEditing
            ? `
              <label for="property-status">Status</label>
              <select id="property-status" name="status">
                ${statusOptions}
              </select>
            `
            : ""
        }

        <div class="err" id="form-error"></div>

        <div class="row">
          <button type="button" id="cancel-property">Cancel</button>
          <button
            type="submit"
            style="background:var(--gold);color:var(--navy)"
          >
            ${isEditing ? "Save Changes" : "Create Property"}
          </button>
        </div>

      </form>
    `;

    modal.classList.add("on");

    const form = document.querySelector("#property-form");
    const listingType = form.querySelector("#listing-type");
    const rentPeriodField = form.querySelector("#rent-period-field");

    listingType.addEventListener("change", () => {
      rentPeriodField.hidden = listingType.value !== "rent";
    });

    document.querySelector("#cancel-property").addEventListener("click", () => {
      modal.classList.remove("on");
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();

      const errorBox = document.querySelector("#form-error");
      const submitButton = form.querySelector('[type="submit"]');
      const formData = new FormData(form);

      const selectedListingType = formData.get("listing_type");
      const price = Number(formData.get("price"));

      if (!Number.isFinite(price) || price < 0) {
        errorBox.textContent = "Enter a valid non-negative price.";
        return;
      }

      const data = {
        title: formData.get("title").trim(),
        property_type: formData.get("property_type"),
        listing_type: selectedListingType,
        price,
        price_period:
          selectedListingType === "rent" ? formData.get("price_period") : null,
        address: formData.get("address").trim(),
        city: formData.get("city").trim(),
        description: formData.get("description").trim(),
      };

      if (isEditing) {
        data.status = formData.get("status");
      } else {
        data.owner_id = Number(formData.get("owner_id"));
      }

      submitButton.disabled = true;
      errorBox.textContent = "";

      try {
        if (isEditing) {
          await REMSApi.patch(`/api/properties/${property.property_id}`, data);
        } else {
          await REMSApi.post("/api/properties", data);
        }

        modal.classList.remove("on");
        await loadProperties();

        showMessage(
          isEditing
            ? "Property updated successfully!"
            : "Property created successfully!",
        );
      } catch (error) {
        errorBox.textContent = error.message || "Something went wrong.";
      } finally {
        submitButton.disabled = false;
      }
    });
  }

  async function openAddProperty() {
    try {
      showMessage("Loading owners...");

      const owners = await REMSApi.get("/api/admin/owners");

      if (owners.length === 0) {
        showMessage("No registered owners found. Add an owner first.", true);
        return;
      }

      renderPropertyForm(null, owners);
    } catch (error) {
      console.error("Failed to load owners:", error);
      showMessage(error.message || "Could not load owners.", true);
    }
  }

  async function openEditProperty(property) {
    try {
      showMessage("Loading property details...");

      const owners = await REMSApi.get("/api/admin/owners");

      renderPropertyForm(property, owners);
    } catch (error) {
      console.error("Failed to open property editor:", error);
      showMessage(error.message || "Could not open editor.", true);
    }
  }

  async function deleteProperty(property) {
    const confirmed = window.confirm(
      `Are you sure you want to delete "${property.title}"?\n\nThis action cannot be undone.`,
    );

    if (!confirmed) return;

    try {
      await REMSApi.delete(`/api/properties/${property.property_id}`);

      await loadProperties();
      showMessage("Property deleted successfully!");
    } catch (error) {
      console.error("Failed to delete property:", error);
      showMessage(error.message || "Could not delete property.", true);
    }
  }

  document
    .querySelector("#add-property")
    .addEventListener("click", openAddProperty);

  loadProperties();
})();
