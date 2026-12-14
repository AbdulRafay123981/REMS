(() => {
  const form = document.querySelector("#password-form");
  const message = document.querySelector("#password-message");
  if (!form) return;

  const say = (text, error = false) => {
    message.textContent = text;
    message.style.color = error ? "#c0503a" : "var(--teal)";
  };

  REMSAuth.refresh().then((user) => {
    if (!user) {
      form.hidden = true;
      say("Please sign in first.", true);
    }
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const values = new FormData(form);
    const current = values.get("current_password");
    const next = values.get("new_password");
    const confirm = values.get("confirm_password");

    if (next !== confirm) {
      say("New passwords do not match.", true);
      return;
    }
    if (next.length < 8) {
      say("New password must be at least 8 characters.", true);
      return;
    }
    if (next === current) {
      say("New password must differ from current password.", true);
      return;
    }

    const button = form.querySelector('[type="submit"]');
    button.disabled = true;
    say("");
    try {
      await REMSApi.patch("/api/password", {
        current_password: current,
        new_password: next,
      });
      form.reset();
      say("Password changed successfully.");
    } catch (error) {
      say(error.message, true);
    } finally {
      button.disabled = false;
    }
  });
})();