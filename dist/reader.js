(() => {
  const content = document.getElementById("chapter-content");
  const modeBtns = document.querySelectorAll(".mode-btn");
  const popover = document.getElementById("morph-popover");
  const mpSurface = document.getElementById("mp-surface");
  const mpLemma = document.getElementById("mp-lemma");
  const mpParse = document.getElementById("mp-parse");
  const mpCode = document.getElementById("mp-code");
  const mpLexSrc = document.getElementById("mp-lex-src");
  const mpAsHead = document.getElementById("mp-as-head");
  const mpAsGloss = document.getElementById("mp-as-gloss");
  const mpAsExcerpt = document.getElementById("mp-as-excerpt");
  const mpClose = document.getElementById("mp-close");

  let LEX = {};
  const lexEl = document.getElementById("chapter-lex");
  if (lexEl) {
    try {
      LEX = JSON.parse(lexEl.textContent);
    } catch (_) {}
  }

  const MODES = ["full", "primary-only", "bilingual", "zh-only"];
  let selectedWord = null;

  function setMode(mode) {
    if (!content) return;
    MODES.forEach((m) => content.classList.remove(`mode-${m}`));
    content.classList.add(`mode-${mode}`);
    modeBtns.forEach((btn) => {
      const active = btn.dataset.mode === mode;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
    try {
      localStorage.setItem("bible-reader-mode", mode);
    } catch (_) {}
  }

  modeBtns.forEach((btn) => {
    btn.addEventListener("click", () => setMode(btn.dataset.mode));
  });

  try {
    const saved = localStorage.getItem("bible-reader-mode");
    if (saved && MODES.includes(saved)) {
      setMode(saved);
    }
  } catch (_) {}

  function closePopover() {
    if (!popover) return;
    popover.classList.remove("open");
    popover.setAttribute("aria-hidden", "true");
    if (selectedWord) {
      selectedWord.classList.remove("selected");
      selectedWord = null;
    }
  }

  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".gr-word");
    if (btn) {
      if (selectedWord) selectedWord.classList.remove("selected");
      selectedWord = btn;
      btn.classList.add("selected");

      const lemma = btn.dataset.l || "";
      const info = LEX[lemma] || {};
      mpSurface.textContent = btn.textContent.trim();
      mpLemma.textContent = lemma;
      mpParse.textContent = btn.dataset.p || "";
      mpCode.textContent = btn.dataset.c || "";
      if (mpLexSrc) mpLexSrc.textContent = info.s || "Abbott-Smith (1922, PD)";
      mpAsHead.textContent = info.h || lemma;
      mpAsGloss.textContent = info.g || "";
      mpAsExcerpt.textContent = info.e || "";

      popover.classList.add("open");
      popover.setAttribute("aria-hidden", "false");
      return;
    }
    if (popover && popover.classList.contains("open") && !e.target.closest("#morph-popover")) {
      closePopover();
    }
  });

  if (mpClose) mpClose.addEventListener("click", closePopover);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closePopover();
  });
})();
