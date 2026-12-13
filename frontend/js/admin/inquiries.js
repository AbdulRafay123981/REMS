(() => {
  const table = document.querySelector("#inquiry-table");
  const message = document.querySelector("#inquiry-message");
  if (!table) return;

  async function loadInquiries() {
    message.textContent = "Loading inquiries...";
    try {
      const user = await REMSAuth.refresh();
      if (!user || (!user.roles.includes("agent") && !user.roles.includes("admin"))) {
        message.textContent = "Agent access required.";
        return;
      }

      const inquiries = await REMSApi.get("/api/agent/inquiries");
      render(inquiries);
    } catch (error) {
      message.textContent = error.message || "Failed to load inquiries.";
    }
  }

  function render(inquiries) {
    table.replaceChildren();

    if (inquiries.length === 0) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 4;
      cell.textContent = "No inquiries yet.";
      cell.style.padding = "25px 20px";
      cell.style.fontWeight = "600";
      cell.style.color = "#657381";
      row.appendChild(cell);
      table.appendChild(row);
    } else {
            inquiries.forEach((inq) => {
        const row = document.createElement("tr");
        
        // Property
        const propCell = document.createElement("td");
        propCell.textContent = inq.property_title;
        row.appendChild(propCell);

        // Buyer
        const buyerCell = document.createElement("td");
        buyerCell.textContent = inq.buyer_name;
        row.appendChild(buyerCell);

        // Message & Reply Area
        const msgCell = document.createElement("td");
        const buyerMessage = document.createElement("div");
        buyerMessage.style.marginBottom = "10px";
        const buyerLabel = document.createElement("strong");
        buyerLabel.textContent = "Buyer: ";
        buyerMessage.append(buyerLabel, document.createTextNode(inq.message || ""));
        msgCell.appendChild(buyerMessage);

        if (inq.reply) {
          const replyBox = document.createElement("div");
          replyBox.style.cssText = "background:#e2f4ed;padding:10px;border-radius:8px;margin-bottom:10px;";
          const replyLabel = document.createElement("strong");
          replyLabel.textContent = "You replied: ";
          replyBox.append(replyLabel, document.createTextNode(inq.reply));
          msgCell.appendChild(replyBox);
        } else {
          const replyRow = document.createElement("div");
          replyRow.style.cssText = "display:flex;gap:10px;";
          const input = document.createElement("input");
          input.type = "text";
          input.id = `reply-input-${inq.inquiry_id}`;
          input.placeholder = "Type your reply...";
          input.style.cssText = "padding:8px;border:1px solid #ccc;border-radius:4px;flex:1;";
          const send = document.createElement("button");
          send.type = "button";
          send.className = "admin-edit-btn";
          send.textContent = "Send";
          send.addEventListener("click", () => window.submitReply(inq.inquiry_id));
          replyRow.append(input, send);
          msgCell.appendChild(replyRow);
        }
        row.appendChild(msgCell);

        const dateCell = document.createElement("td");
        dateCell.textContent = new Date(inq.created_at + "Z").toLocaleDateString();
        row.appendChild(dateCell);

        table.appendChild(row);
      });
    }
    message.textContent = `Showing ${inquiries.length} inquiry(s).`;
  }


    window.submitReply = async function(inquiryId) {
    const input = document.getElementById(`reply-input-${inquiryId}`);
    if (!input || !input.value.trim()) return;

    try {
      await REMSApi.patch(`/api/inquiries/${inquiryId}/reply`, { reply: input.value.trim() });
      alert("Reply sent to buyer!");
      loadInquiries(); // Reload to show the reply
    } catch (error) {
      alert(error.message);
    }
  };

  loadInquiries();
})();

