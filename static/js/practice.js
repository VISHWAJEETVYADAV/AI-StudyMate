document.addEventListener("DOMContentLoaded", () => {
  const output = document.getElementById("practiceOutput");
  const docSelect = document.getElementById("practiceDocument");
  if (!output || !docSelect) return;
  let activeKind = "mcq";
  let quizData = [];
  let selectedAnswers = {};

  document.querySelectorAll(".practice-type").forEach(button => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".practice-type").forEach(b => b.classList.remove("active"));
      button.classList.add("active");
      activeKind = button.dataset.kind;
      generate(activeKind);
    });
  });
  document.getElementById("generateSummary")?.addEventListener("click", () => generate("summary"));

  function showError(message) {
    output.innerHTML = "";
    const p = document.createElement("p"); p.className = "inline-error"; p.textContent = message; output.append(p);
  }
  async function generate(kind) {
    output.innerHTML = '<div class="loading-state"><span class="spinner"></span><b>Creating your study activity…</b><small>This can take a few moments.</small></div>';
    try {
      const response = await fetch("/api/generate", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({kind,document_id:docSelect.value})});
      const data = await response.json();
      if (!response.ok) return showError(data.error || "Generation failed.");
      renderResult(data, kind);
    } catch (e) { showError("Could not connect to the server. Try again."); }
  }
  function renderResult(data, kind) {
    output.innerHTML = "";
    const heading = document.createElement("div"); heading.className = "generated-heading";
    const h = document.createElement("h3"); h.textContent = ({summary:"Study summary",mcq:"Practice quiz",flashcards:"Your flashcards",viva:"Viva preparation",paper:"Question paper insights"})[kind] || "Generated study material";
    const sub = document.createElement("p"); sub.textContent = "Generated from " + data.document;
    heading.append(h, sub); output.append(heading);
    if (kind === "mcq" && Array.isArray(data.result)) return renderQuiz(data.result);
    if (kind === "flashcards" && Array.isArray(data.result)) return renderFlashcards(data.result);
    if (kind === "viva" && Array.isArray(data.result)) return renderViva(data.result);
    const content = document.createElement("div"); content.className = "generated-text"; content.textContent = typeof data.result === "string" ? data.result : JSON.stringify(data.result, null, 2); output.append(content);
  }
  function renderQuiz(items) {
    quizData = items; selectedAnswers = {};
    const wrap = document.createElement("div"); wrap.className = "quiz-list";
    items.forEach((item, i) => {
      const card = document.createElement("div"); card.className = "quiz-question";
      const title = document.createElement("h4"); title.textContent = `${i+1}. ${item.question}`;
      card.append(title);
      (item.options || []).forEach(option => {
        const label = document.createElement("label"); label.className = "quiz-option";
        const radio = document.createElement("input"); radio.type = "radio"; radio.name = "q"+i; radio.value = option;
        radio.addEventListener("change", () => selectedAnswers[i] = option);
        const span = document.createElement("span"); span.textContent = option;
        label.append(radio, span); card.append(label);
      });
      wrap.append(card);
    });
    const submit = document.createElement("button"); submit.className = "btn btn-primary"; submit.textContent = "Submit answers";
    submit.addEventListener("click", async () => {
      let score = 0;
      items.forEach((item, i) => { if (selectedAnswers[i] === item.answer) score++; });
      items.forEach((item, i) => {
        const card = wrap.children[i];
        const result = document.createElement("div"); result.className = "answer-feedback";
        result.textContent = (selectedAnswers[i] === item.answer ? "Correct. " : "Review this one. ") + "Answer: " + item.answer + (item.explanation ? " — " + item.explanation : "");
        card.append(result);
      });
      submit.disabled = true; submit.textContent = `Your score: ${score}/${items.length}`;
      try { await fetch("/api/quiz/submit", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({score,total:items.length,topic:"Generated practice"})}); } catch(e) {}
    });
    output.append(wrap, submit);
  }
  function renderFlashcards(items) {
    const grid = document.createElement("div"); grid.className = "flashcard-grid";
    items.forEach(item => {
      const card = document.createElement("button"); card.className = "flashcard";
      const front = document.createElement("span"); front.className = "flash-front"; front.textContent = item.front || "Question";
      const back = document.createElement("span"); back.className = "flash-back"; back.textContent = item.back || "Answer";
      const hint = document.createElement("small"); hint.textContent = "Click to flip";
      card.append(front, back, hint); card.addEventListener("click", () => card.classList.toggle("flipped")); grid.append(card);
    });
    output.append(grid);
  }
  function renderViva(items) {
    const list = document.createElement("div"); list.className = "viva-list";
    items.forEach((item, i) => {
      const details = document.createElement("details"); details.className = "viva-item";
      const summary = document.createElement("summary"); summary.textContent = `${i+1}. ${item.question}`;
      const answer = document.createElement("p"); answer.textContent = item.answer;
      details.append(summary, answer); list.append(details);
    });
    output.append(list);
  }
});
