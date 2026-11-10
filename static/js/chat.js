document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("chatForm");
  if (!form) return;
  const input = document.getElementById("chatQuestion");
  const messages = document.getElementById("chatMessages");
  const select = document.getElementById("chatDocument");
  const welcome = messages.querySelector(".chat-welcome");

  function addMessage(role, text, sources = []) {
    const row = document.createElement("div");
    row.className = "message-row " + role;
    const avatar = document.createElement("div");
    avatar.className = "message-avatar";
    avatar.innerHTML = role === "assistant" ? '<i class="bi bi-stars"></i>' : '<i class="bi bi-person"></i>';
    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    const label = document.createElement("small");
    label.textContent = role === "assistant" ? "StudyMate AI" : "You";
    const body = document.createElement("div");
    body.className = "message-text";
    body.textContent = text;
    bubble.append(label, body);
    if (sources.length) {
      const source = document.createElement("div");
      source.className = "source-tags";
      source.textContent = "Sources: " + sources.join(", ");
      bubble.append(source);
    }
    row.append(avatar, bubble);
    messages.append(row);
    messages.scrollTop = messages.scrollHeight;
    return body;
  }

  async function sendQuestion(question) {
    if (!question.trim()) return;
    if (welcome) welcome.remove();
    addMessage("user", question);
    input.value = "";
    const pending = addMessage("assistant", "Thinking through your study material…");
    pending.parentElement.classList.add("pending");
    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({question, document_id: select.value || null})
      });
      const data = await response.json();
      pending.parentElement.classList.remove("pending");
      pending.textContent = data.answer || data.error || "Something went wrong.";
      if (data.sources?.length) {
        const source = document.createElement("div");
        source.className = "source-tags";
        source.textContent = "Sources: " + data.sources.join(", ");
        pending.parentElement.append(source);
      }
    } catch (error) {
      pending.parentElement.classList.remove("pending");
      pending.textContent = "Unable to reach the server. Please try again.";
    }
  }

  form.addEventListener("submit", e => { e.preventDefault(); sendQuestion(input.value); });
  input.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); }
  });
  document.querySelectorAll(".suggestion-chip").forEach(button => {
    button.addEventListener("click", () => sendQuestion(button.dataset.prompt));
  });
});
