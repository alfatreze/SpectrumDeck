const lightboxDialog = document.getElementById("media-lightbox");
const lightboxImg = document.getElementById("lightbox-img");
const lightboxCaption = document.getElementById("lightbox-caption");
const toastEl = document.getElementById("toast");

let toastTimer = null;

/**
 * Display a brief status toast to the user.
 * @param {string} msg
 * @param {number} [durationMs=3400]
 */
export function toast(msg, durationMs = 3400) {
  if (!toastEl || !msg) return;
  toastEl.textContent = msg;
  toastEl.hidden = false;
  if (toastTimer) {
    window.clearTimeout(toastTimer);
  }
  toastTimer = window.setTimeout(() => {
    toastEl.hidden = true;
  }, durationMs);
}

/* --------------------------------------------------------------------------
 * Invokers Polyfill (conditional) + Declarative Lightbox Sync
 * -------------------------------------------------------------------------- */
if (!("commandForElement" in HTMLButtonElement.prototype)) {
  import("https://esm.run/invokers-polyfill").catch(() => {
    // Graceful fallback below handles showModal()/close() if offline or blocked.
  });
}

function initLightbox() {
  if (!lightboxDialog || !lightboxImg || !lightboxCaption) return;

  document.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-lightbox-src]");
    if (trigger) {
      const src = trigger.getAttribute("data-lightbox-src") || "";
      const caption = trigger.getAttribute("data-lightbox-caption") || "Preview";
      const thumbImg = trigger.querySelector("img");
      lightboxImg.src = src;
      lightboxImg.alt = thumbImg?.alt || caption;
      lightboxImg.classList.toggle("is-pixelated", src.includes("/media/ui/"));
      lightboxCaption.textContent = caption;

      if (typeof lightboxDialog.showModal === "function" && !lightboxDialog.open) {
        queueMicrotask(() => {
          if (!lightboxDialog.open) {
            lightboxDialog.showModal();
          }
        });
      }
      return;
    }

    const closeBtn = event.target.closest("#lightbox-close-btn");
    if (closeBtn && lightboxDialog.open && typeof lightboxDialog.close === "function") {
      queueMicrotask(() => {
        if (lightboxDialog.open) {
          lightboxDialog.close();
        }
      });
    }
  });

  lightboxDialog.addEventListener("click", (event) => {
    if (event.target === lightboxDialog && typeof lightboxDialog.close === "function") {
      lightboxDialog.close();
    }
  });
}

/* --------------------------------------------------------------------------
 * Accessible Tabs (WAI-ARIA roving focus + arrow/home/end navigation)
 * -------------------------------------------------------------------------- */
function initTabs() {
  const tabLists = document.querySelectorAll('[role="tablist"]');
  for (const tabList of tabLists) {
    const tabs = Array.from(tabList.querySelectorAll('[role="tab"]'));
    if (tabs.length === 0) continue;

    const activateTab = (nextTab, { focus = false } = {}) => {
      for (const tab of tabs) {
        const isSelected = tab === nextTab;
        tab.setAttribute("aria-selected", String(isSelected));
        tab.tabIndex = isSelected ? 0 : -1;

        const panelId = tab.getAttribute("aria-controls");
        const panel = panelId ? document.getElementById(panelId) : null;
        if (panel) {
          panel.hidden = !isSelected;
          if (!isSelected) {
            for (const video of panel.querySelectorAll("video")) {
              video.pause();
            }
          }
        }
      }
      if (focus) {
        nextTab.focus();
      }
    };

    for (const tab of tabs) {
      tab.addEventListener("click", () => activateTab(tab));
      tab.addEventListener("keydown", (event) => {
        const index = tabs.indexOf(tab);
        let nextIndex = -1;
        if (event.key === "ArrowRight") {
          nextIndex = (index + 1) % tabs.length;
        } else if (event.key === "ArrowLeft") {
          nextIndex = (index - 1 + tabs.length) % tabs.length;
        } else if (event.key === "Home") {
          nextIndex = 0;
        } else if (event.key === "End") {
          nextIndex = tabs.length - 1;
        }
        if (nextIndex !== -1) {
          event.preventDefault();
          activateTab(tabs[nextIndex], { focus: true });
        }
      });
    }
  }
}

/* --------------------------------------------------------------------------
 * Single-Screen Cinema Stage Video Player (#fx-stage-video)
 * -------------------------------------------------------------------------- */
function initCinemaStage() {
  const stage = document.getElementById("fx-cinema-stage");
  const video = document.getElementById("fx-stage-video");
  const prevBtn = document.getElementById("fx-prev-btn");
  const nextBtn = document.getElementById("fx-next-btn");
  const playBtn = document.getElementById("fx-play-btn");
  const counterEl = document.getElementById("fx-reel-counter");
  const titleEl = document.getElementById("fx-stage-title");
  const descEl = document.getElementById("fx-stage-desc");
  const reelButtons = Array.from(document.querySelectorAll(".fx-reel-btn"));

  if (!stage || !video || reelButtons.length === 0) return;

  const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  let activeIndex = Math.max(
    0,
    reelButtons.findIndex((b) => b.classList.contains("is-active") || b.getAttribute("aria-pressed") === "true"),
  );

  const syncPlayButton = () => {
    if (!playBtn) return;
    const isPlaying = !video.paused && !video.ended;
    playBtn.textContent = isPlaying ? "Pause" : "Play";
    playBtn.setAttribute("aria-pressed", String(isPlaying));
  };

  const applyReducedMotion = () => {
    if (reducedMotionQuery.matches) {
      video.autoplay = false;
      video.removeAttribute("autoplay");
      video.pause();
    }
    syncPlayButton();
  };

  const selectReel = async (nextIndex, { autoPlay = false } = {}) => {
    const wrapped = (nextIndex + reelButtons.length) % reelButtons.length;
    const btn = reelButtons[wrapped];
    if (!btn) return;

    const src = btn.dataset.reelSrc;
    const poster = btn.dataset.reelPoster || "";
    const title = btn.dataset.reelTitle || "";
    const desc = btn.dataset.reelDesc || "";
    if (!src) return;

    const wasPlaying = !video.paused && !video.ended;
    activeIndex = wrapped;

    video.pause();
    if (poster) video.poster = poster;
    const sourceEl = video.querySelector("source");
    if (sourceEl) {
      sourceEl.src = src;
      video.load();
    } else {
      video.src = src;
    }

    if (counterEl) {
      counterEl.textContent = `${String(wrapped + 1).padStart(2, "0")} / ${String(reelButtons.length).padStart(2, "0")}`;
    }
    if (titleEl) titleEl.textContent = title;
    if (descEl) descEl.textContent = desc;

    for (let i = 0; i < reelButtons.length; i += 1) {
      const active = i === wrapped;
      reelButtons[i].classList.toggle("is-active", active);
      reelButtons[i].setAttribute("aria-pressed", String(active));
    }

    if ((autoPlay || wasPlaying) && !reducedMotionQuery.matches) {
      try {
        await video.play();
      } catch {
        // Browser may require gesture; button state stays accurate.
      }
    }
    syncPlayButton();
  };

  const togglePlayback = async () => {
    if (video.paused || video.ended) {
      try {
        await video.play();
      } catch {
        // Ignore playback rejection.
      }
    } else {
      video.pause();
    }
    syncPlayButton();
  };

  if (prevBtn) {
    prevBtn.addEventListener("click", () => selectReel(activeIndex - 1));
  }
  if (nextBtn) {
    nextBtn.addEventListener("click", () => selectReel(activeIndex + 1));
  }
  if (playBtn) {
    playBtn.addEventListener("click", togglePlayback);
  }

  for (let i = 0; i < reelButtons.length; i += 1) {
    reelButtons[i].addEventListener("click", () => selectReel(i, { autoPlay: true }));
  }

  stage.addEventListener("keydown", (event) => {
    if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) {
      return;
    }
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      selectReel(activeIndex - 1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      selectReel(activeIndex + 1);
    }
  });

  video.addEventListener("play", syncPlayButton);
  video.addEventListener("pause", syncPlayButton);
  video.addEventListener("ended", syncPlayButton);

  applyReducedMotion();
  reducedMotionQuery.addEventListener("change", applyReducedMotion);
}

/* --------------------------------------------------------------------------
 * Pocket UI Preview Switcher
 * -------------------------------------------------------------------------- */
function initUiSwitcher() {
  const stageImg = document.getElementById("ui-stage-img");
  const stageCode = document.getElementById("ui-stage-code");
  const stageTitle = document.getElementById("ui-stage-title");
  const stageDesc = document.getElementById("ui-stage-desc");
  const stageZoom = document.getElementById("ui-stage-zoom");
  const stageZoomBtn = document.getElementById("ui-stage-open-lightbox");
  const thumbButtons = Array.from(document.querySelectorAll(".ui-thumb-btn"));

  if (!stageImg || thumbButtons.length === 0) return;

  for (const btn of thumbButtons) {
    btn.addEventListener("click", () => {
      const src = btn.dataset.uiSrc;
      const w = btn.dataset.uiW || "960";
      const h = btn.dataset.uiH || "864";
      const code = btn.dataset.uiCode || "";
      const title = btn.dataset.uiTitle || "";
      const desc = btn.dataset.uiDesc || "";
      if (!src) return;

      stageImg.src = src;
      stageImg.width = Number(w);
      stageImg.height = Number(h);
      stageImg.alt = `${title} preview`;

      if (stageCode) stageCode.textContent = code;
      if (stageTitle) stageTitle.textContent = title;
      if (stageDesc) stageDesc.textContent = desc;

      const caption = `${title} — ${desc}`;
      if (stageZoom) {
        stageZoom.setAttribute("data-lightbox-src", src);
        stageZoom.setAttribute("data-lightbox-caption", caption);
      }
      if (stageZoomBtn) {
        stageZoomBtn.setAttribute("data-lightbox-src", src);
        stageZoomBtn.setAttribute("data-lightbox-caption", caption);
      }

      for (const other of thumbButtons) {
        const active = other === btn;
        other.classList.toggle("is-active", active);
        other.setAttribute("aria-pressed", String(active));
      }
    });
  }
}

/* --------------------------------------------------------------------------
 * Sibling Feature Modules (Gallery, Installer & Categorized Feedback)
 * -------------------------------------------------------------------------- */
async function initSiblingModules() {
  let galleryApi = null;
  let installerApi = null;

  const [galleryResult, installerResult, feedbackResult] = await Promise.allSettled([
    import("./gallery.js"),
    import("./installer.js"),
    import("./feedback.js"),
  ]);

  if (installerResult.status === "fulfilled" && typeof installerResult.value.initInstaller === "function") {
    try {
      installerApi = installerResult.value.initInstaller({
        toast,
        getSelectedGames: () =>
          galleryApi?.getSelectedGamesForInstall() || {
            curated: [],
            custom: [],
            all: [],
            totalCount: 0,
          },
        onSelectStarterPack: () =>
          galleryApi?.selectStarterPack() || {
            curated: [],
            custom: [],
            all: [],
            totalCount: 0,
          },
        onCardLibraryChange: (state) => {
          galleryApi?.refreshCardGames(state?.onCardGames);
        },
        onInstallComplete: () => {
          galleryApi?.clearSelectionsAfterInstall();
        },
      });
    } catch (err) {
      console.warn("Installer initialization failed:", err);
    }
  } else if (installerResult.status === "rejected") {
    console.warn("Could not load ./js/installer.js:", installerResult.reason);
  }

  if (galleryResult.status === "fulfilled" && typeof galleryResult.value.initGallery === "function") {
    try {
      galleryApi = await galleryResult.value.initGallery({
        toast,
        getCardState: () => installerApi?.getCardState() || null,
        onSelectionChange: () => {
          installerApi?.syncActionButtons();
        },
        onRequestInstallBundle: async (bundle) => {
          const scrollTarget =
            document.getElementById("install") || document.getElementById("games-sd-panel");
          scrollTarget?.scrollIntoView({ behavior: "smooth", block: "start" });
          if (!installerApi) return;

          let state = installerApi.getCardState();
          if (!state?.identified || state?.disconnected) {
            state = await installerApi.connectCard();
            if (!state?.identified) return;
          }

          await installerApi.installGamesBundle({
            coreMode: state.coreInstalled ? null : "latest",
            games: bundle?.all || [],
          });
        },
      });

      const currentState = installerApi?.getCardState();
      if (currentState) {
        galleryApi?.refreshCardGames(currentState.onCardGames);
      }
      installerApi?.syncActionButtons();
    } catch (err) {
      console.warn("Gallery initialization failed:", err);
    }
  } else if (galleryResult.status === "rejected") {
    console.warn("Could not load ./js/gallery.js:", galleryResult.reason);
  }

  if (feedbackResult.status === "fulfilled" && typeof feedbackResult.value.initFeedback === "function") {
    try {
      await feedbackResult.value.initFeedback({ toast });
    } catch (err) {
      console.warn("Feedback initialization failed:", err);
    }
  } else if (feedbackResult.status === "rejected") {
    console.warn("Could not load ./js/feedback.js:", feedbackResult.reason);
  }
}

initLightbox();
initTabs();
initCinemaStage();
initUiSwitcher();
initSiblingModules();
