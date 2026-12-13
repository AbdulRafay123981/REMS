const list = document.querySelector("#list");
const search = document.querySelector("#q");
const maxPrice = document.querySelector("#pmax");
const maxSize = document.querySelector("#msz");
const propertyType = document.querySelector("#propertyType");
const listingType = document.querySelector("#listingType");
const bedrooms = document.querySelector("#bedrooms");
const bathrooms = document.querySelector("#bathrooms");

let properties = [];
let searchTimer;

const money = (amount) => "Rs. " + Number(amount).toLocaleString("en-PK");

const escapeHTML = (value) =>
  String(value ?? "").replace(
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

function propertyImage(property) {
  const image = property.images?.[0]?.image_path;

  return image
    ? image.startsWith("/")
      ? image
      : `/${image}`
    : "/images/green-house.jpg";
}

function renderProperties() {
  const sizeLimit = Number(maxSize.value) || Infinity;
  const filtered = properties.filter(
    (property) =>
      property.area_marla == null ||
      Number(property.area_marla) <= sizeLimit,
  );

  if (filtered.length === 0) {
    list.innerHTML = "<p>No matching properties found. Try adjusting your filters.</p>";
    return;
  }

  list.innerHTML = filtered
    .map((property) => {
      const location = [property.address, property.area, property.city]
        .filter(Boolean)
        .map(escapeHTML)
        .join(", ");

      const price = money(property.price);
      const priceLabel =
        property.listing_type === "rent"
          ? `${price} / ${escapeHTML(property.price_period || "month")}`
          : price;

      const size =
        property.area_marla == null
          ? "—"
          : `${escapeHTML(property.area_marla)}<small>Marla</small>`;

      return `
        <a class="pc" href="/property/${property.property_id}">
          <div class="im">
            <img src="${escapeHTML(propertyImage(property))}" alt="${escapeHTML(property.title)}">
          </div>
          <div class="tx">
            <h4>${escapeHTML(property.title)}</h4>
            <p class="pr">${priceLabel}</p>
            <p>${location}</p>
            <p>${escapeHTML(property.property_type)} · ${escapeHTML(property.listing_type)}</p>
            <p>${property.bedrooms == null ? "—" : escapeHTML(property.bedrooms)} beds · ${property.bathrooms == null ? "—" : escapeHTML(property.bathrooms)} baths</p>
          </div>
          <div class="marla">${size}</div>
        </a>
      `;
    })
    .join("");
}

async function loadProperties() {
  list.innerHTML = "<p>Loading properties...</p>";

  const params = new URLSearchParams();
  const filters = {
    q: search.value.trim(),
    max_price: maxPrice.value,
    property_type: propertyType.value,
    listing_type: listingType.value,
    min_bedrooms: bedrooms.value,
    min_bathrooms: bathrooms.value,
  };

  Object.entries(filters).forEach(([key, value]) => {
    if (value !== "") params.set(key, value);
  });

  try {
    const query = params.toString();
    properties = await REMSApi.get(
      query ? `/api/properties?${query}` : "/api/properties",
    );
    renderProperties();
  } catch (error) {
    console.error("Property loading failed:", error);
    list.innerHTML = "<p>Could not load properties. Please try again.</p>";
  }
}

function scheduleSearch() {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadProperties, 250);
}

search.addEventListener("input", scheduleSearch);
[maxPrice, maxSize, propertyType, listingType, bedrooms, bathrooms].forEach(
  (control) => control.addEventListener("change", loadProperties),
);

loadProperties();
