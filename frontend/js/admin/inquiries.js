(() => {
  const table = document.querySelector("#inquiry-table");
  const message = document.querySelector("#inquiry-message");
  if (!table) return;

  let currentUser;
  let agents = [];

  function say(text, error = false) {
    message.textContent = text;
    message.style.color = error ? "#c0503a" : "var(--teal)";
  }

  async function loadInquiries() {
    say("Loading inquiries...");
    try {
      currentUser = await REMSAuth.refresh();
      if (!currentUser) {
        say("Please sign in to view inquiries.", true);
        return;
      }

      if (currentUser.roles.includes("admin")) {
        const results = await Promise.all([
          REMSApi.get("/api/admin/inquiries"),
          REMSApi.get("/api/admin/agents"),
        ]);
        agents = results[1];
        render(results[0], true);
      } else if (currentUser.roles.includes("agent")) {
        render(await REMSApi.get("/api/agent/inquiries"), false);
      } else {
        say("Agent or administrator access required.", true);
      }
    } catch (error) {
      say(error.message || "Failed to load inquiries.", true);
    }
  }

  function render(inquiries, isAdmin) {
    table.replaceChildren();

    if (!inquiries.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = isAdmin ? 5 : 4;
      cell.textContent = "No inquiries yet.";
      cell.style.padding = "25px 20px";
      row.appendChild(cell);
      table.appendChild(row);
    } else {
      inquiries.forEach(inq => {
        const row = document.createElement("tr");
        const property = document.createElement("td");
        property.textContent = inq.property_title || "—";
        row.appendChild(property);

        const buyer = document.createElement("td");
        buyer.textContent = inq.buyer_name || "—";
        row.appendChild(buyer);

        const messageCell = document.createElement("td");
        const buyerMessage = document.createElement("p");
        buyerMessage.textContent = inq.message || "";
        messageCell.appendChild(buyerMessage);
        if (inq.reply) {
          const reply = document.createElement("p");
          reply.textContent = "Reply: " + inq.reply;
          reply.style.cssText = "background:#e2f4ed;padding:8px;border-radius:6px;";
          messageCell.appendChild(reply);
        } else if (!isAdmin) {
          const input = document.createElement("input");
          input.type = "text";
          input.placeholder = "Type your reply...";
          input.maxLength = 2000;
          const send = document.createElement("button");
          send.type = "button";
          send.className = "admin-edit-btn";
          send.textContent = "Send";
          send.addEventListener("click", async () => {
            if (!input.value.trim()) return;
            send.disabled = true;
            try {
              await REMSApi.patch("/api/inquiries/" + inq.inquiry_id + "/reply", {reply: input.value.trim()});
              await loadInquiries();
            } catch (error) {
              say(error.message, true);
              send.disabled = false;
            }
          });
          messageCell.append(input, send);
        }
        row.appendChild(messageCell);

        if (isAdmin) {
          const assignmentCell = document.createElement("td");
          const select = document.createElement("select");
          select.setAttribute("aria-label", "Assign inquiry " + inq.inquiry_id);
          const unassigned = document.createElement("option");
          unassigned.value = "";
          unassigned.textContent = inq.agent_name ? "Assigned: " + inq.agent_name : "Unassigned";
          select.appendChild(unassigned);
          agents.forEach(agent => {
            const option = document.createElement("option");
            option.value = agent.user_id;
            option.textContent = agent.full_name;
            option.selected = Number(inq.assigned_agent_id) === Number(agent.user_id);
            select.appendChild(option);
          });
          const assign = document.createElement("button");
          assign.type = "button";
          assign.className = "admin-edit-btn";
          assign.textContent = "Assign";
          assign.disabled = !agents.length;
          assign.addEventListener("click", async () => {
            if (!select.value) {
              say("Choose an agent first.", true);
              return;
            }
            assign.disabled = true;
            try {
              await REMSApi.patch("/api/admin/inquiries/" + inq.inquiry_id + "/assign", {
                agent_id: Number(select.value)
              });
              say("Inquiry assigned. The agent has been notified.");
              await loadInquiries();
            } catch (error) {
              say(error.message, true);
              assign.disabled = false;
            }
          });
          assignmentCell.append(select, assign);
          row.appendChild(assignmentCell);
        }

        const date = document.createElement("td");
        date.textContent = new Date(inq.created_at + "Z").toLocaleDateString();
        row.appendChild(date);
        table.appendChild(row);
      });
    }
    if (!message.textContent.startsWith("Inquiry assigned")) {
      say("Showing " + inquiries.length + " inquiry(s).");
    }
  }

  loadInquiries();
})();
