(() => {
  const form = document.querySelector("#agent-profile-form");
  const message = document.querySelector("#agent-profile-message");
  if (!form) return;

  const say = (value, error = false) => {
    message.textContent = value;
    message.style.color = error ? "#c0503a" : "var(--teal)";
  };

  function fill(data = {}) {
    ["bio", "license_number", "specialties", "years_experience"].forEach((k) => {
      if (form.elements[k]) form.elements[k].value = data[k] ?? "";
    });
  }

  async function init() {
    try {
      const user = await REMSAuth.refresh();
      if (!user || !user.roles.includes("agent")) {
        form.hidden = true;
        say("Agent access required.", true);
        return;
      }
      fill(await REMSApi.get("/api/agents/me"));
    } catch (e) {
      say(e.message, true);
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector('[type="submit"]');
    button.disabled = true;
    const raw = form.elements.years_experience.value;
    const payload = {
      bio: form.elements.bio.value.trim() || null,
      license_number: form.elements.license_number.value.trim() || null,
      specialties: form.elements.specialties.value.trim() || null,
      years_experience: raw === "" ? null : Number(raw),
    };
    try {
      fill(await REMSApi.put("/api/agents/me", payload));
      say("Professional profile saved.");
    } catch (e) {
      say(e.message, true);
    } finally {
      button.disabled = false;
    }
  });

  init();
})();