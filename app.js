const state = {
  faqData: {},
  activeCategory: null,
  activeQuestion: null,
  lastInteraction: null
};

const categoryButtons = document.getElementById("categoryButtons");
const questionList = document.getElementById("questionList");
const questionPanelHint = document.getElementById("questionPanelHint");
const conversationHistory = document.getElementById("conversationHistory");
const relatedQuestionsBlock = document.getElementById("relatedQuestionsBlock");
const relatedQuestions = document.getElementById("relatedQuestions");
const searchInput = document.getElementById("searchInput");
const searchButton = document.getElementById("searchButton");
const voiceButton = document.getElementById("voiceButton");
const voiceStatus = document.getElementById("voiceStatus");
const chatLauncher = document.getElementById("chatLauncher");
const chatWidget = document.getElementById("chatWidget");
const closeChatButton = document.getElementById("closeChatButton");
const questionPanel = questionList.closest(".panel");
const fallbackKeywordHint =
  "Please try using keywords like: IMPRENT, participation, funding, eligibility, training, entrepreneurship, rural, business.";

function syncInlineCategoryButtons() {
  document.querySelectorAll(".inline-category-button").forEach((button) => {
    button.classList.toggle("active", button.textContent === state.activeCategory);
  });
}

function appendConversation(queryText, answerText, category = "", isSuggestion = false) {
  const emptyState = conversationHistory.querySelector(".history-empty");
  if (emptyState) {
    emptyState.remove();
  }

  const message = document.createElement("div");
  message.className = "message";

  const userBubble = document.createElement("div");
  userBubble.className = "message-user";
  userBubble.textContent = queryText;

  const assistantBubble = document.createElement("div");
  assistantBubble.className = "message-assistant";

  const meta = document.createElement("div");
  meta.className = "message-meta";

  const label = document.createElement("span");
  label.className = "message-label";
  label.textContent = isSuggestion ? "Suggestion" : "Answer";
  meta.appendChild(label);

  if (category) {
    const categoryPill = document.createElement("span");
    categoryPill.className = "message-category";
    categoryPill.textContent = category;
    meta.appendChild(categoryPill);
  }

  const answerBody = document.createElement("div");
  answerBody.textContent = answerText;

  assistantBubble.appendChild(meta);
  assistantBubble.appendChild(answerBody);

  const categoryRepeat = document.createElement("div");
  categoryRepeat.className = "message-category-repeat";
  Object.keys(state.faqData).forEach((itemCategory) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `inline-category-button${state.activeCategory === itemCategory ? " active" : ""}`;
    button.textContent = itemCategory;
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      selectCategory(itemCategory);
    });
    categoryRepeat.appendChild(button);
  });
  assistantBubble.appendChild(categoryRepeat);

  message.appendChild(userBubble);
  message.appendChild(assistantBubble);
  conversationHistory.appendChild(message);
  message.scrollIntoView({ behavior: "smooth", block: "end" });
  conversationHistory.scrollTop = conversationHistory.scrollHeight;
}

function renderCategories() {
  categoryButtons.innerHTML = "";
  Object.keys(state.faqData).forEach((category) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `category-button${state.activeCategory === category ? " active" : ""}`;
    button.textContent = category;
    button.addEventListener("click", () => selectCategory(category));
    categoryButtons.appendChild(button);
  });
}

function setChatOpen(isOpen) {
  chatWidget.classList.toggle("hidden", !isOpen);
  chatWidget.setAttribute("aria-hidden", String(!isOpen));
  chatLauncher.setAttribute("aria-expanded", String(isOpen));
  chatLauncher.textContent = isOpen ? "Close Chat" : "Open Chat";
  if (isOpen) {
    searchInput.focus();
  }
}

function renderQuestions(category) {
  questionList.innerHTML = "";
  const questions = state.faqData[category] || [];
  questionPanelHint.textContent = questions.length
    ? `Showing ${questions.length} question${questions.length > 1 ? "s" : ""} in ${category}.`
    : "No questions found in this category.";

  questions.forEach((faq) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "question-button";
    button.textContent = faq.question;
    button.addEventListener("click", () => showAnswer(category, faq.question, faq.answer, true));
    item.appendChild(button);
    questionList.appendChild(item);
  });
}

function renderRelated(matches) {
  relatedQuestions.innerHTML = "";
  if (!matches.length) {
    relatedQuestionsBlock.classList.add("hidden");
    return;
  }

  relatedQuestionsBlock.classList.remove("hidden");
  matches.forEach((match) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "related-question";
    button.textContent = match.question;
    button.addEventListener("click", () => showAnswer(match.category, match.question, match.answer, true));
    relatedQuestions.appendChild(button);
  });
}

function buildGeneralFallbackMessage() {
  return `For anymore queries regarding IMPRENT, mail us at cedau.outreach@gmail.com or call us at 044 2235 9290 / 9289

Please try using keywords like:
IMPRENT, participation, funding, eligibility, training, entrepreneurship, rural, business

For anymore queries regarding IMPRENT,
mail us at cedau.outreach@gmail.com
or call us at 044 2235 9290 / 9289`;
}

function showAnswer(category, question, answer, exact = false) {
  state.activeCategory = category;
  state.activeQuestion = question;
  state.lastInteraction = { category, question };
  appendConversation(question, answer, category, !exact);
  renderCategories();
  renderQuestions(category);
  syncInlineCategoryButtons();
  renderRelated([]);
}

function selectCategory(category) {
  state.activeCategory = category;
  state.activeQuestion = null;
  renderCategories();
  renderQuestions(category);
  syncInlineCategoryButtons();
  renderRelated([]);
  questionPanel.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function bootstrapApp() {
  const response = await fetch("/api/bootstrap");
  const data = await response.json();
  state.faqData = data.faq_data;
  renderCategories();
}

async function handleSearch(query, source = "text") {
  const trimmed = query.trim();
  if (!trimmed) {
    appendConversation("Empty search", "Would you like to browse categories, search, or use voice input?");
    syncInlineCategoryButtons();
    renderRelated([]);
    return;
  }

  searchInput.value = "";

  const response = await fetch("/api/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query: trimmed })
  });
  const result = await response.json();

  if (result.match_type === "exact" || result.match_type === "semantic") {
    const queryLabel = source === "voice" ? `Voice: ${trimmed}` : trimmed;
    showAnswer(result.category, queryLabel, result.answer, true);
    renderRelated(result.related_questions || []);
    return;
  }

  if (result.related_questions && result.related_questions.length) {
    appendConversation(
      trimmed,
      "I did not find an exact answer, but these related questions are the closest matches.",
      state.activeCategory || "Search results",
      true
    );
    syncInlineCategoryButtons();
    renderRelated(result.related_questions);
    return;
  }

  appendConversation(
    trimmed,
    buildGeneralFallbackMessage(),
    "General",
    true
  );
  syncInlineCategoryButtons();
  renderRelated([]);
}

function attachSpeechRecognition() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    voiceButton.disabled = true;
    voiceStatus.textContent = "Voice input is not supported in this browser. You can still search by typing.";
    return;
  }

  const recognition = new SpeechRecognition();
  recognition.lang = "en-US";
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;

  recognition.addEventListener("start", () => {
    voiceButton.classList.add("listening");
    voiceButton.setAttribute("aria-pressed", "true");
    voiceStatus.textContent = "Listening now. Please speak your question.";
  });

  recognition.addEventListener("end", () => {
    voiceButton.classList.remove("listening");
    voiceButton.setAttribute("aria-pressed", "false");
  });

  recognition.addEventListener("result", (event) => {
    const transcript = event.results[0][0].transcript;
    searchInput.value = transcript;
    voiceStatus.textContent = `Voice query captured: "${transcript}"`;
    handleSearch(transcript, "voice");
  });

  recognition.addEventListener("error", (event) => {
    voiceStatus.textContent = `Voice input error: ${event.error}. Please try again or use typed search.`;
  });

  voiceButton.addEventListener("click", () => recognition.start());
}

function registerEvents() {
  searchButton.addEventListener("click", () => handleSearch(searchInput.value, "text"));
  searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      handleSearch(searchInput.value, "text");
    }
  });

  chatLauncher.addEventListener("click", () => {
    const isOpen = chatWidget.classList.contains("hidden");
    setChatOpen(isOpen);
  });
  closeChatButton.addEventListener("click", () => setChatOpen(false));
}

async function initializeApp() {
  registerEvents();
  attachSpeechRecognition();
  await bootstrapApp();
}

initializeApp();
