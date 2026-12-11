import { CONFIG } from "../config.js";
import { trackEvent } from "./analytics.js";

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
  const compareOffBtn = document.getElementById("fx-compare-off-btn");
  const counterEl = document.getElementById("fx-reel-counter");
  const titleEl = document.getElementById("fx-stage-title");
  const descEl = document.getElementById("fx-stage-desc");
  const categoryButtons = Array.from(stage?.querySelectorAll(".fx-category-pills [data-fx-cat]") || []);
  const reelButtons = Array.from(stage?.querySelectorAll(".fx-reel-btn") || []);
  const scaleButtons = Array.from(stage?.querySelectorAll(".fx-scale-btn") || []);

  if (!stage || !video || reelButtons.length === 0) return;

  const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  const offButton = reelButtons.find((btn) => btn.dataset.reelSlug === "01-off") || reelButtons[0];
  const validScales = new Set(["1", "2", "4"]);
  let userSelectedScale = false;
  let activeButton =
    reelButtons.find((btn) => btn.classList.contains("is-active") || btn.getAttribute("aria-pressed") === "true") ||
    reelButtons[0];
  let lastNonOffButton =
    activeButton !== offButton
      ? activeButton
      : reelButtons.find((btn) => btn !== offButton) || offButton;
  let activeCategory =
    categoryButtons.find((btn) => btn.classList.contains("is-active") || btn.getAttribute("aria-pressed") === "true")
      ?.dataset.fxCat || "all";
  let loadToken = 0;
  let pendingMetadataHandler = null;

  const getVisibleButtons = () => reelButtons.filter((btn) => !btn.hidden);

  const syncPlayButton = () => {
    if (!playBtn) return;
    const isPlaying = !video.paused && !video.ended;
    playBtn.textContent = isPlaying ? "Pause" : "Play";
    playBtn.setAttribute("aria-pressed", String(isPlaying));
  };

  const syncCompareButton = () => {
    if (!compareOffBtn) return;
    const isComparingOff = activeButton === offButton;
    compareOffBtn.setAttribute("aria-pressed", String(isComparingOff));
    compareOffBtn.classList.toggle("is-active", isComparingOff);
    compareOffBtn.textContent = isComparingOff ? "Back to Filter" : "Compare Original";
  };

  const syncCounter = () => {
    if (!counterEl) return;
    const visible = getVisibleButtons();
    const visibleIndex = visible.indexOf(activeButton);
    const total = String(visible.length || reelButtons.length).padStart(2, "0");
    if (visibleIndex !== -1) {
      counterEl.textContent = `${String(visibleIndex + 1).padStart(2, "0")} / ${total}`;
    } else if (activeButton === offButton) {
      counterEl.textContent = `OFF / ${total}`;
    } else {
      counterEl.textContent = `01 / ${total}`;
    }
  };

  const applyReducedMotion = () => {
    if (reducedMotionQuery.matches) {
      video.autoplay = false;
      video.removeAttribute("autoplay");
      video.pause();
    }
    syncPlayButton();
  };

  const clearPendingMetadata = () => {
    if (pendingMetadataHandler) {
      video.removeEventListener("loadedmetadata", pendingMetadataHandler);
      pendingMetadataHandler = null;
    }
  };

  const selectFilter = async (targetBtn, { autoPlay = false, fromUser = false } = {}) => {
    if (!targetBtn) return;
    const src = targetBtn.dataset.reelSrc;
    const poster = targetBtn.dataset.reelPoster || "";
    const title = targetBtn.dataset.reelTitle || "";
    const desc = targetBtn.dataset.reelDesc || "";
    if (!src) return;

    if (fromUser && targetBtn !== activeButton) {
      trackEvent("fx_preset_select", {
        preset: targetBtn.dataset.reelSlug || title,
        category: targetBtn.dataset.reelGroup || "all",
      });
    }

    if (targetBtn === activeButton) {
      if (autoPlay && (video.paused || video.ended) && !reducedMotionQuery.matches) {
        try {
          await video.play();
        } catch {
          // Ignore playback rejection.
        }
        syncPlayButton();
      }
      return;
    }

    const wasPlaying = !video.paused && !video.ended;
    const shouldPlay = (autoPlay || wasPlaying) && !reducedMotionQuery.matches;
    const resumeTime = Number.isFinite(video.currentTime) ? video.currentTime : 0;

    if (targetBtn !== offButton) {
      lastNonOffButton = targetBtn;
    }
    activeButton = targetBtn;

    for (const btn of reelButtons) {
      const isActive = btn === targetBtn;
      btn.classList.toggle("is-active", isActive);
      btn.setAttribute("aria-pressed", String(isActive));
    }

    if (titleEl) titleEl.textContent = title;
    if (descEl) descEl.textContent = desc;
    syncCounter();
    syncCompareButton();

    loadToken += 1;
    const token = loadToken;
    clearPendingMetadata();

    video.pause();
    if (poster) video.poster = poster;

    const onLoadedMetadata = async () => {
      video.removeEventListener("loadedmetadata", onLoadedMetadata);
      if (pendingMetadataHandler === onLoadedMetadata) {
        pendingMetadataHandler = null;
      }
      if (token !== loadToken) return;

      if (resumeTime > 0 && Number.isFinite(video.duration) && video.duration > 0) {
        video.currentTime = resumeTime % video.duration;
      }

      if (shouldPlay && !reducedMotionQuery.matches) {
        try {
          await video.play();
        } catch {
          // Browser may require gesture; button state stays accurate.
        }
      }
      syncPlayButton();
    };

    pendingMetadataHandler = onLoadedMetadata;
    video.addEventListener("loadedmetadata", onLoadedMetadata);

    const sourceEl = video.querySelector("source");
    if (sourceEl) {
      sourceEl.src = src;
      video.load();
    } else {
      video.src = src;
    }

    syncPlayButton();
  };

  const stepVisibleFilter = (delta, { fromUser = false } = {}) => {
    const visible = getVisibleButtons();
    if (visible.length === 0) return;
    const currentIndex = visible.indexOf(activeButton);
    let nextIndex;
    if (currentIndex === -1) {
      nextIndex = delta >= 0 ? 0 : visible.length - 1;
    } else {
      nextIndex = (currentIndex + delta + visible.length) % visible.length;
    }
    selectFilter(visible[nextIndex], { fromUser });
  };

  const applyCategoryFilter = (cat, { fromUser = false } = {}) => {
    activeCategory = cat || "all";
    if (fromUser) {
      trackEvent("fx_category_filter", { category: activeCategory });
    }

    for (const pill of categoryButtons) {
      const isActive = (pill.dataset.fxCat || "all") === activeCategory;
      pill.classList.toggle("is-active", isActive);
      pill.setAttribute("aria-pressed", String(isActive));
    }

    for (const btn of reelButtons) {
      const matches = activeCategory === "all" || btn.dataset.reelGroup === activeCategory;
      btn.hidden = !matches;
    }

    const visible = getVisibleButtons();
    if (activeButton.hidden && visible.length > 0) {
      const wasPlaying = !video.paused && !video.ended;
      selectFilter(visible[0], { autoPlay: wasPlaying });
    } else {
      syncCounter();
    }
  };

  const toggleCompareOriginal = () => {
    const isComparingOff = activeButton === offButton;
    trackEvent("fx_compare_toggle", { comparing_original: !isComparingOff });
    if (isComparingOff) {
      const target =
        lastNonOffButton && !lastNonOffButton.hidden
          ? lastNonOffButton
          : getVisibleButtons().find((btn) => btn !== offButton) || lastNonOffButton || reelButtons[0];
      selectFilter(target);
    } else {
      lastNonOffButton = activeButton;
      selectFilter(offButton);
    }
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

  const getResponsiveScale = () => {
    if (window.innerWidth >= 540) return "2";
    return "1";
  };

  const applyScale = (scale, { fromUser = false } = {}) => {
    const normalized = validScales.has(String(scale)) ? String(scale) : "2";
    if (fromUser) {
      userSelectedScale = true;
      trackEvent("fx_scale_change", { scale: `${normalized}x` });
    }
    video.dataset.scale = normalized;
    for (const btn of scaleButtons) {
      const isActive = btn.dataset.fxScale === normalized;
      btn.classList.toggle("is-active", isActive);
      btn.setAttribute("aria-pressed", String(isActive));
    }
  };

  if (prevBtn) {
    prevBtn.addEventListener("click", () => stepVisibleFilter(-1, { fromUser: true }));
  }
  if (nextBtn) {
    nextBtn.addEventListener("click", () => stepVisibleFilter(1, { fromUser: true }));
  }
  if (playBtn) {
    playBtn.addEventListener("click", togglePlayback);
  }
  if (compareOffBtn) {
    compareOffBtn.addEventListener("click", toggleCompareOriginal);
  }

  for (const btn of scaleButtons) {
    btn.addEventListener("click", () => applyScale(btn.dataset.fxScale || "2", { fromUser: true }));
  }

  for (const pill of categoryButtons) {
    pill.addEventListener("click", () => applyCategoryFilter(pill.dataset.fxCat || "all", { fromUser: true }));
  }

  for (const btn of reelButtons) {
    btn.addEventListener("click", () => selectFilter(btn, { autoPlay: true, fromUser: true }));
  }

  stage.addEventListener("keydown", (event) => {
    if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) {
      return;
    }
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      stepVisibleFilter(-1, { fromUser: true });
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      stepVisibleFilter(1, { fromUser: true });
    }
  });

  video.addEventListener("play", syncPlayButton);
  video.addEventListener("pause", syncPlayButton);
  video.addEventListener("ended", syncPlayButton);

  applyScale(getResponsiveScale());
  window.addEventListener("resize", () => {
    if (!userSelectedScale) {
      applyScale(getResponsiveScale());
    }
  });
  applyCategoryFilter(activeCategory);
  syncCounter();
  syncCompareButton();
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
      trackEvent("ui_screen_preview", { screen: code || title });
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

/* --------------------------------------------------------------------------
 * Tau Omega Launch Email Subscription
 * -------------------------------------------------------------------------- */
function initTauOmegaSubscribe() {
  const form = document.getElementById("tau-omega-subscribe-form");
  const emailInput = document.getElementById("tau-omega-email");
  const statusEl = document.getElementById("tau-omega-subscribe-status");
  const submitBtn = document.getElementById("tau-omega-submit");
  if (!form || !emailInput || !statusEl || !submitBtn) return;

  const companyInput = form.querySelector('input[name="company"]');
  const defaultBtnText = submitBtn.textContent || "Notify Me";
  const emailRe = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

  const setStatus = (message = "", kind = "") => {
    statusEl.classList.remove("is-success", "is-error");
    if (!message) {
      statusEl.textContent = "";
      statusEl.hidden = true;
      return;
    }
    statusEl.textContent = message;
    if (kind === "success") statusEl.classList.add("is-success");
    if (kind === "error") statusEl.classList.add("is-error");
    statusEl.hidden = false;
  };

  const setInvalid = (invalid) => {
    emailInput.classList.toggle("is-invalid", invalid);
    emailInput.setAttribute("aria-invalid", invalid ? "true" : "false");
    const statusId = statusEl.id;
    const describedBy = (emailInput.getAttribute("aria-describedby") || "")
      .split(/\s+/)
      .filter((id) => id && id !== statusId);
    if (invalid && statusId) {
      describedBy.push(statusId);
    }
    if (describedBy.length) {
      emailInput.setAttribute("aria-describedby", describedBy.join(" "));
    } else {
      emailInput.removeAttribute("aria-describedby");
    }
  };

  emailInput.addEventListener("input", () => {
    setInvalid(false);
    if (statusEl.classList.contains("is-error")) {
      setStatus();
    }
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = emailInput.value.trim().toLowerCase();
    if (!email || email.length > 254 || !emailRe.test(email)) {
      const msg = "Please enter a valid email address.";
      setStatus(msg, "error");
      setInvalid(true);
      emailInput.focus();
      return;
    }

    const company = companyInput ? companyInput.value : "";
    submitBtn.disabled = true;
    submitBtn.textContent = "Sending…";
    setInvalid(false);

    try {
      const res = await fetch(CONFIG.subscribeUrl || "/api/subscribe", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, company }),
      });

      let data = null;
      try {
        data = await res.json();
      } catch {
        data = null;
      }

      if (!res.ok || !data?.ok) {
        const errMsg = data?.error || "Could not subscribe right now. Please try again.";
        setStatus(errMsg, "error");
        if (res.status === 400) {
          setInvalid(true);
          emailInput.focus();
        }
        toast(errMsg);
        return;
      }

      const okMsg = data.message || "You're on the list!";
      trackEvent("tau_omega_subscribe", {
        status: data.alreadySubscribed ? "already_subscribed" : "subscribed",
      });
      setInvalid(false);
      setStatus(okMsg, "success");
      toast(okMsg);
      if (!data.alreadySubscribed) {
        emailInput.value = "";
      }
    } catch {
      const netMsg = "Network error while subscribing. Please try again.";
      setStatus(netMsg, "error");
      toast(netMsg);
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = defaultBtnText;
    }
  });
}

initLightbox();
initTabs();
initCinemaStage();
initUiSwitcher();
initTauOmegaSubscribe();
initSiblingModules();

// Featured games carousel: arrow buttons page the single row; touch/trackpad scroll works natively.
document.querySelectorAll('[data-carousel]').forEach((root) => {
  const track = root.querySelector('.featured-games-grid');
  const prev = root.querySelector('[data-carousel-prev]');
  const next = root.querySelector('[data-carousel-next]');
  if (!track || !prev || !next) return;
  const update = () => {
    prev.disabled = track.scrollLeft <= 2;
    next.disabled = track.scrollLeft + track.clientWidth >= track.scrollWidth - 2;
  };
  const page = (dir) => track.scrollBy({ left: dir * track.clientWidth, behavior: 'smooth' });
  prev.addEventListener('click', () => page(-1));
  next.addEventListener('click', () => page(1));
  track.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowLeft') { e.preventDefault(); page(-1); }
    if (e.key === 'ArrowRight') { e.preventDefault(); page(1); }
  });
  track.addEventListener('scroll', update, { passive: true });
  new ResizeObserver(update).observe(track);
  new MutationObserver(update).observe(track, { childList: true });
  update();
});
