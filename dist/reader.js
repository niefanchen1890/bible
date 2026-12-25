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

  const fnPopover = document.getElementById("fn-popover");
  const fpTitle = document.getElementById("fp-title");
  const fpBody = document.getElementById("fp-body");
  const fpClose = document.getElementById("fp-close");

  let LEX = {};
  const lexEl = document.getElementById("chapter-lex");
  if (lexEl) {
    try {
      LEX = JSON.parse(lexEl.textContent);
    } catch (_) {}
  }

  const MODES = ["full", "primary-only", "bilingual", "zh-only"];
  let selectedWord = null;
  let activeFnBtn = null;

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

  const ssebToggle = document.getElementById("sseb-toggle");

  function setSsebVisible(show) {
    if (!content) return;
    content.classList.toggle("hide-sseb", !show);
    if (ssebToggle) {
      ssebToggle.classList.toggle("active", show);
      ssebToggle.setAttribute("aria-pressed", String(show));
    }
    try {
      localStorage.setItem("bible-reader-sseb", show ? "1" : "0");
    } catch (_) {}
  }

  if (ssebToggle) {
    ssebToggle.addEventListener("click", () => {
      const currentlyHidden = content && content.classList.contains("hide-sseb");
      setSsebVisible(Boolean(currentlyHidden));
    });
  }

  try {
    const saved = localStorage.getItem("bible-reader-mode");
    if (saved && MODES.includes(saved)) {
      setMode(saved);
    }
    const savedSseb = localStorage.getItem("bible-reader-sseb");
    if (savedSseb === "0") {
      setSsebVisible(false);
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

  function closeFnPopover() {
    if (!fnPopover) return;
    fnPopover.classList.remove("open");
    fnPopover.setAttribute("aria-hidden", "true");
    if (activeFnBtn) {
      activeFnBtn.classList.remove("active");
      activeFnBtn = null;
    }
  }

  function openFnPopover(btn) {
    if (!fnPopover) return;
    if (activeFnBtn === btn && fnPopover.classList.contains("open")) {
      closeFnPopover();
      return;
    }
    closePopover();
    if (activeFnBtn) activeFnBtn.classList.remove("active");
    activeFnBtn = btn;
    btn.classList.add("active");

    const fnId = btn.dataset.fnId || "";
    const fnText = btn.dataset.fn || "（原底本未附註文）";
    if (fpTitle) fpTitle.textContent = fnId ? `原註 [註${fnId}]` : "原註";
    if (fpBody) {
      fpBody.textContent = "";
      const parts = fnText.split(/(<u>.*?<\/u>)/g);
      parts.forEach((part) => {
        const m = part.match(/^<u>(.*)<\/u>$/);
        if (m) {
          const u = document.createElement("u");
          u.textContent = m[1];
          fpBody.appendChild(u);
        } else if (part) {
          fpBody.appendChild(document.createTextNode(part));
        }
      });
    }

    fnPopover.classList.add("open");
    fnPopover.setAttribute("aria-hidden", "false");

    // Position right next to the clicked [註N] button within viewport bounds
    const rect = btn.getBoundingClientRect();
    const popRect = fnPopover.getBoundingClientRect();
    const pad = 12;
    let left = rect.left + rect.width / 2 - popRect.width / 2;
    left = Math.max(pad, Math.min(left, window.innerWidth - popRect.width - pad));

    let top = rect.bottom + 8;
    if (top + popRect.height > window.innerHeight - pad) {
      top = rect.top - popRect.height - 8;
    }
    top = Math.max(pad, top);

    fnPopover.style.left = `${Math.round(left)}px`;
    fnPopover.style.top = `${Math.round(top)}px`;
  }

  document.addEventListener("click", (e) => {
    const fnBtn = e.target.closest(".orig-fn");
    if (fnBtn) {
      e.preventDefault();
      openFnPopover(fnBtn);
      return;
    }

    const btn = e.target.closest(".gr-word");
    if (btn) {
      closeFnPopover();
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
    if (fnPopover && fnPopover.classList.contains("open") && !e.target.closest("#fn-popover")) {
      closeFnPopover();
    }
  });

  if (mpClose) mpClose.addEventListener("click", closePopover);
  if (fpClose) fpClose.addEventListener("click", closeFnPopover);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closePopover();
      closeFnPopover();
    }
  });
})();
