(() => {
  "use strict";

  const pageSize = () => window.matchMedia("(max-width: 639px)").matches ? 2 : 6;
  const grid = document.querySelector("#entry-grid");
  if (!grid) return;

  const cards = Array.from(grid.querySelectorAll(".entry-card"));
  const heroForm = document.querySelector("#hero-search-form");
  const heroInput = document.querySelector("#hero-search-input");
  const catalogInput = document.querySelector("#catalog-search-input");
  const filterButtons = Array.from(document.querySelectorAll(".category-filters .filter-button[data-category]"));
  const sortSelect = document.querySelector("#sort-select");
  const clearButton = document.querySelector("#clear-filters");
  const emptyClearButton = document.querySelector("[data-clear-filters]");
  const resultsCount = document.querySelector("#results-count");
  const pageStatus = document.querySelector("#page-status");
  const emptyState = document.querySelector("#empty-state");
  const pagination = document.querySelector("#pagination");
  const pageButtons = document.querySelector("#page-buttons");
  const previousButton = document.querySelector("#previous-page");
  const nextButton = document.querySelector("#next-page");
  const collator = new Intl.Collator("zh-CN", { numeric: true, sensitivity: "base" });

  let activeCategory = "all";
  let currentPage = 1;
  let filteredCards = cards.slice();

  const normalize = (value) => value.trim().toLocaleLowerCase("zh-CN");
  const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
  const scrollBehavior = () => motionPreference.matches ? "auto" : "smooth";

  function filtered() {
    const query = normalize(catalogInput.value);
    return cards.filter((card) => {
      const categoryMatch = activeCategory === "all" || card.dataset.category === activeCategory;
      const searchMatch = !query || normalize(card.dataset.search).includes(query);
      return categoryMatch && searchMatch;
    });
  }

  function compareCards(a, b) {
    if (sortSelect.value === "title") return collator.compare(a.dataset.title, b.dataset.title);
    return b.dataset.date.localeCompare(a.dataset.date) || collator.compare(a.dataset.title, b.dataset.title);
  }

  function sortCards() {
    filteredCards.sort(compareCards);
    filteredCards.forEach((card) => grid.append(card));
  }

  function render(options = {}) {
    const { scroll = false, focusPage = false } = options;
    filteredCards = filtered();
    sortCards();

    const itemsPerPage = pageSize();
    const totalPages = Math.max(1, Math.ceil(filteredCards.length / itemsPerPage));
    currentPage = Math.min(Math.max(currentPage, 1), totalPages);
    const start = (currentPage - 1) * itemsPerPage;
    const visible = new Set(filteredCards.slice(start, start + itemsPerPage));

    cards.forEach((card) => {
      card.hidden = !visible.has(card);
    });

    const hasFilters = activeCategory !== "all" || normalize(catalogInput.value) !== "";
    clearButton.hidden = !hasFilters;
    emptyState.hidden = filteredCards.length !== 0;
    grid.hidden = filteredCards.length === 0;

    if (filteredCards.length === 0) {
      resultsCount.textContent = "没有匹配的记录";
      pageStatus.textContent = "";
    } else {
      const end = Math.min(start + itemsPerPage, filteredCards.length);
      resultsCount.textContent = hasFilters
        ? `找到 ${filteredCards.length} 条记录，当前显示第 ${start + 1}–${end} 条`
        : `共 ${filteredCards.length} 条记录，当前显示第 ${start + 1}–${end} 条`;
      pageStatus.textContent = totalPages > 1 ? `第 ${currentPage} 页，共 ${totalPages} 页` : "全部结果在一页";
    }

    pagination.hidden = totalPages <= 1;
    previousButton.disabled = currentPage === 1;
    nextButton.disabled = currentPage === totalPages;
    pageButtons.replaceChildren();

    for (let page = 1; page <= totalPages; page += 1) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn--secondary page-button";
      button.textContent = String(page);
      button.setAttribute("aria-label", `第 ${page} 页`);
      if (page === currentPage) {
        button.classList.add("is-active");
        button.setAttribute("aria-current", "page");
      }
      button.addEventListener("click", () => {
        currentPage = page;
        render({ scroll: true, focusPage: true });
      });
      pageButtons.append(button);
    }

    if (scroll) {
      document.querySelector("#library").scrollIntoView({ behavior: scrollBehavior(), block: "start" });
    }
    if (focusPage) {
      pageButtons.querySelector('[aria-current="page"]')?.focus({ preventScroll: true });
    }
  }

  function setCategory(category) {
    activeCategory = category;
    currentPage = 1;
    filterButtons.forEach((button) => {
      const active = button.dataset.category === category;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    render();
  }

  function clearFilters() {
    activeCategory = "all";
    heroInput.value = "";
    catalogInput.value = "";
    filterButtons.forEach((button) => {
      const active = button.dataset.category === "all";
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    currentPage = 1;
    render();
    catalogInput.focus();
  }

  function revealEntry(id) {
    const target = document.getElementById(id);
    if (!target || !target.classList.contains("entry-card")) return;
    activeCategory = "all";
    heroInput.value = "";
    catalogInput.value = "";
    filterButtons.forEach((button) => {
      const active = button.dataset.category === "all";
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    const matches = filtered().sort(compareCards);
    const index = matches.indexOf(target);
    currentPage = index >= 0 ? Math.floor(index / pageSize()) + 1 : 1;
    render();
    target.hidden = false;
    requestAnimationFrame(() => {
      target.scrollIntoView({ behavior: scrollBehavior(), block: "start" });
      target.focus({ preventScroll: true });
    });
  }

  heroForm.addEventListener("submit", (event) => {
    event.preventDefault();
    catalogInput.value = heroInput.value;
    currentPage = 1;
    render({ scroll: true });
    document.querySelector("#hero-search-status").textContent = `找到 ${filteredCards.length} 条记录`;
  });

  heroInput.addEventListener("input", () => {
    catalogInput.value = heroInput.value;
    currentPage = 1;
    render();
  });

  catalogInput.addEventListener("input", () => {
    heroInput.value = catalogInput.value;
    currentPage = 1;
    render();
  });

  filterButtons.forEach((button) => {
    button.addEventListener("click", () => setCategory(button.dataset.category));
  });

  sortSelect.addEventListener("change", () => {
    currentPage = 1;
    render();
  });

  clearButton.addEventListener("click", clearFilters);
  emptyClearButton.addEventListener("click", clearFilters);
  previousButton.addEventListener("click", () => {
    currentPage -= 1;
    render({ scroll: true, focusPage: true });
  });
  nextButton.addEventListener("click", () => {
    currentPage += 1;
    render({ scroll: true, focusPage: true });
  });

  document.querySelectorAll('a[href^="#entry-"]').forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      revealEntry(link.getAttribute("href").slice(1));
      try {
        history.replaceState(null, "", link.getAttribute("href"));
      } catch {
        // Local file URLs can reject history updates; navigation still works.
      }
    });
  });

  document.querySelectorAll("[data-topic-link]").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      setCategory(link.dataset.topicLink);
      document.querySelector("#library").scrollIntoView({ behavior: scrollBehavior(), block: "start" });
    });
  });

  let previousPageSize = pageSize();
  window.addEventListener("resize", () => {
    if (pageSize() === previousPageSize) return;
    previousPageSize = pageSize();
    currentPage = 1;
    render();
  });

  document.addEventListener("keydown", (event) => {
    const target = event.target;
    const isTyping = target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement || target.isContentEditable;
    if (event.key === "/" && !isTyping && !event.metaKey && !event.ctrlKey && !event.altKey) {
      event.preventDefault();
      catalogInput.focus();
    }
    if (event.key === "Escape" && (target === catalogInput || target === heroInput) && target.value) {
      clearFilters();
    }
  });

  const sectionLinks = [...document.querySelectorAll(".nav__item > .nav__link[href^='#']")].map((link) => ({
    link,
    section: document.querySelector(link.getAttribute("href"))
  })).filter((item) => item.section);
  let navigationFrame = 0;
  const updateCurrentSection = () => {
    navigationFrame = 0;
    const readingLine = window.scrollY + window.innerHeight * 0.35;
    let current = null;
    sectionLinks.forEach((item) => {
      if (item.section.offsetTop <= readingLine) current = item;
      item.link.removeAttribute("aria-current");
    });
    if (current) current.link.setAttribute("aria-current", "location");
  };
  window.addEventListener("scroll", () => {
    if (!navigationFrame) navigationFrame = requestAnimationFrame(updateCurrentSection);
  }, { passive: true });
  updateCurrentSection();

  render();

  if (location.hash.startsWith("#entry-")) {
    revealEntry(location.hash.slice(1));
  }
})();
