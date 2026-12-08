import { normalizeTitle } from './catalog.js';
import { processCoverToTile, renderTilePreviewDataUrl } from './cover-processor.js';
import {
  CONTROL_PRESETS,
  buildControlsFromPresetId,
  lookupOmegaMetadata,
  lookupSpectrumControls,
  normalizeGameKey,
  validateSpectrumMediaFile,
} from './custom-games.js';

const COVER_EXT_RE = /\.(?:png|jpe?g|webp|bmp|gif|scr)$/i;
const STORAGE_KEY = 'spectrumdeck.selectedCuratedSlugs';

const FILTER_OPTIONS = [
  { id: 'all', label: 'All Genres' },
  { id: 'starter', label: 'Starter Pack' },
  { id: 'Platformer', label: 'Platformer' },
  { id: 'Action', label: 'Action' },
  { id: 'Arcade', label: 'Arcade' },
  { id: 'Puzzle / Adventure', label: 'Puzzle / Adventure' },
  { id: '128K Showcase', label: '128K Showcase' },
];

const MACHINE_OPTIONS = [
  { id: 'all', label: 'All Machines' },
  { id: '48k', label: '48K' },
  { id: '128k', label: '128K' },
];

function fmtBytes(bytes) {
  if (!bytes || bytes <= 0) return '0 B';
  if (bytes >= 1048576) return `${(bytes / 1048576).toFixed(1)} MB`;
  return `${Math.max(1, Math.ceil(bytes / 1024))} KB`;
}

function getFileStemKey(filename) {
  return normalizeGameKey(String(filename || ''));
}

function getControlsBadgeClass(source) {
  if (/custom/i.test(source)) return 'badge-cyan';
  if (/pre-mapped|4,813|zxdb/i.test(source)) return 'badge-green';
  return 'badge-yellow';
}

function getControlsBadgeText(source) {
  if (/custom/i.test(source)) return 'Custom Mapped';
  if (/pre-mapped|4,813|zxdb/i.test(source)) return 'Auto-Matched (4,813 Games)';
  return 'Default Kempston';
}

function loadStoredSelection() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter((s) => typeof s === 'string') : [];
  } catch {
    return [];
  }
}

function saveStoredSelection(slugsSet) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(Array.from(slugsSet)));
  } catch {
    // Ignore storage quota or private mode restrictions.
  }
}

export async function initGallery({ toast, onRequestInstallBundle, getCardState, onSelectionChange } = {}) {
  const notify = (msg) => {
    if (typeof toast === 'function') toast(msg);
  };

  const el = {
    filterChips: document.getElementById('gallery-filter-chips'),
    machineChips: document.getElementById('gallery-machine-chips'),
    searchInput: document.getElementById('gallery-search'),
    selectStarterBtn: document.getElementById('gallery-select-starter'),
    selectAllBtn: document.getElementById('gallery-select-all'),
    clearSelectionBtn: document.getElementById('gallery-clear-selection'),
    resultsCount: document.getElementById('gallery-results-count'),
    grid: document.getElementById('gallery-grid'),
    featuredGrid: document.getElementById('featured-games-grid'),
    featuredSelectionNote: document.getElementById('featured-selection-note'),
    customDropzone: document.getElementById('custom-dropzone'),
    customInput: document.getElementById('custom-media-input'),
    customErrorsList: document.getElementById('custom-errors-list'),
    customStagedList: document.getElementById('custom-staged-list'),
    actionBar: document.getElementById('gallery-action-bar'),
    actionSummary: document.getElementById('gallery-action-summary'),
    actionBreakdown: document.getElementById('gallery-action-breakdown'),
    barClearBtn: document.getElementById('gallery-bar-clear'),
    barInstallBtn: document.getElementById('gallery-bar-install'),
  };

  let curatedGames = [];
  const selectedCuratedSlugs = new Set(loadStoredSelection());
  const customGames = [];
  const customErrors = [];

  let activeFilter = 'all';
  let activeMachine = 'all';
  let searchQuery = '';
  let onCardState = {
    sha256s: new Set(),
    paths: new Set(),
    basenames: new Set(),
    normTitles: new Set(),
  };

  function persistSelection() {
    saveStoredSelection(selectedCuratedSlugs);
  }

  function isCuratedOnCard(game) {
    if (!onCardState) return false;
    if (game.mediaSha256 && onCardState.sha256s.has(game.mediaSha256.toLowerCase())) {
      return true;
    }
    if (game.filename && onCardState.basenames.has(game.filename.toLowerCase())) {
      return true;
    }
    if (game.zipMember) {
      const zipBase = game.zipMember.split(/[\\/]/).pop()?.toLowerCase();
      if (zipBase && onCardState.basenames.has(zipBase)) return true;
    }
    const normTitle = normalizeTitle(game.title);
    if (normTitle && onCardState.normTitles.has(normTitle)) {
      return true;
    }
    return false;
  }

  function isCustomOnCard(game) {
    if (!onCardState) return false;
    if (game.sha256Hex && onCardState.sha256s.has(game.sha256Hex.toLowerCase())) {
      return true;
    }
    if (game.filename && onCardState.basenames.has(game.filename.toLowerCase())) {
      return true;
    }
    const norm = normalizeTitle(game.title);
    return Boolean(norm && onCardState.normTitles.has(norm));
  }

  function getFilteredCuratedGames() {
    const q = searchQuery.trim().toLowerCase();
    return curatedGames.filter((game) => {
      if (activeFilter === 'starter' && !game.starterPack) return false;
      if (activeFilter !== 'all' && activeFilter !== 'starter' && game.genre !== activeFilter) {
        return false;
      }
      if (activeMachine !== 'all' && (game.model || '48k').toLowerCase() !== activeMachine) {
        return false;
      }
      if (!q) return true;
      const haystack = [
        game.title,
        game.author,
        game.genre,
        game.blurb,
        game.controlsSummary,
        String(game.year || ''),
        game.model,
        game.format,
      ]
        .join(' ')
        .toLowerCase();
      return haystack.includes(q);
    });
  }

  function getSelectedGamesForInstall() {
    const curated = curatedGames
      .filter((g) => selectedCuratedSlugs.has(g.slug))
      .map((g) => ({ ...g, kind: 'curated' }));
    const custom = customGames
      .filter((g) => g.selected)
      .map((g) => ({ ...g, kind: 'custom' }));
    return {
      curated,
      custom,
      all: [...curated, ...custom],
      totalCount: curated.length + custom.length,
    };
  }

  function updateActionBar() {
    if (typeof onSelectionChange === 'function') {
      onSelectionChange(getSelectedGamesForInstall());
    }
    if (el.featuredSelectionNote) {
      const count = selectedCuratedSlugs.size;
      if (count > 0) {
        const noun = count === 1 ? 'game' : 'games';
        el.featuredSelectionNote.textContent = `${count} free ${noun} selected for your Pocket SD card — ready to install below or keep browsing.`;
        el.featuredSelectionNote.hidden = false;
      } else {
        el.featuredSelectionNote.hidden = true;
      }
    }
    if (!el.actionBar || !el.actionSummary || !el.actionBreakdown || !el.barInstallBtn) return;

    const { curated, custom, totalCount } = getSelectedGamesForInstall();
    if (totalCount === 0) {
      el.actionBar.hidden = true;
      return;
    }

    el.actionBar.hidden = false;
    const noun = totalCount === 1 ? 'game' : 'games';
    el.actionSummary.textContent = `${totalCount} ${noun} ready for your Pocket SD card`;
    el.actionBreakdown.textContent = `${curated.length} free gallery · ${custom.length} your files`;

    const card = typeof getCardState === 'function' ? getCardState() : null;
    const connected = Boolean(card?.identified && !card?.disconnected);

    if (!connected) {
      el.barInstallBtn.textContent = `Connect SD Card to Install (${totalCount})`;
    } else if (!card.coreInstalled) {
      el.barInstallBtn.textContent = `Install Core + ${totalCount} ${totalCount === 1 ? 'Game' : 'Games'}`;
    } else {
      el.barInstallBtn.textContent = `Add ${totalCount} ${totalCount === 1 ? 'Game' : 'Games'} to Card`;
    }
  }

  function renderFilterChips() {
    if (el.filterChips) {
      el.filterChips.replaceChildren();
      for (const opt of FILTER_OPTIONS) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'filter-chip';
        const active = activeFilter === opt.id;
        btn.classList.toggle('is-active', active);
        btn.setAttribute('aria-pressed', String(active));
        btn.textContent = opt.label;
        btn.addEventListener('click', () => {
          activeFilter = opt.id;
          renderFilterChips();
          renderCuratedGrid();
        });
        el.filterChips.append(btn);
      }
    }

    if (el.machineChips) {
      el.machineChips.replaceChildren();
      for (const opt of MACHINE_OPTIONS) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'filter-chip';
        const active = activeMachine === opt.id;
        btn.classList.toggle('is-active', active);
        btn.setAttribute('aria-pressed', String(active));
        btn.textContent = opt.label;
        btn.addEventListener('click', () => {
          activeMachine = opt.id;
          renderFilterChips();
          renderCuratedGrid();
        });
        el.machineChips.append(btn);
      }
    }
  }

  function buildGameCardElement(game, { compact = false } = {}) {
    const selected = selectedCuratedSlugs.has(game.slug);
    const onCard = isCuratedOnCard(game);

    const card = document.createElement('article');
    card.className = 'game-card';
    if (selected) card.classList.add('is-selected');

    // Clean cover artwork container — ZERO overlaid badges or pills.
    const mediaWrap = document.createElement('div');
    mediaWrap.className = 'game-cover-wrap';

    const img = document.createElement('img');
    img.src = `./${game.coverImage}`;
    img.alt = `${game.title} cover art`;
    img.width = 320;
    img.height = 416;
    img.loading = 'lazy';
    img.decoding = 'async';
    mediaWrap.append(img);

    const body = document.createElement('div');
    body.className = 'game-card-body';

    const pillsRow = document.createElement('div');
    pillsRow.className = 'game-pills-row';

    const modelPill = document.createElement('span');
    modelPill.className = 'meta-pill meta-pill-model';
    modelPill.textContent = (game.model || '48k').toUpperCase();
    pillsRow.append(modelPill);

    if (game.genre) {
      const genrePill = document.createElement('span');
      genrePill.className = 'meta-pill';
      genrePill.textContent = game.genre;
      pillsRow.append(genrePill);
    }

    if (game.starterPack) {
      const starterPill = document.createElement('span');
      starterPill.className = 'meta-pill meta-pill-starter';
      starterPill.textContent = 'Starter Pack';
      pillsRow.append(starterPill);
    }

    if (onCard) {
      const onCardPill = document.createElement('span');
      onCardPill.className = 'meta-pill meta-pill-oncard';
      onCardPill.textContent = 'On Your Card';
      pillsRow.append(onCardPill);
    }

    if (!compact) {
      const formatPill = document.createElement('span');
      formatPill.className = 'meta-pill meta-pill-format';
      formatPill.textContent = (game.format || 'tap').toUpperCase();
      pillsRow.append(formatPill);

      const licensePill = document.createElement('span');
      licensePill.className = 'meta-pill meta-pill-license';
      licensePill.textContent = game.license || 'Freeware';
      pillsRow.append(licensePill);
    }

    const titleRow = document.createElement('div');
    titleRow.className = 'game-title-row';
    const titleEl = document.createElement('h3');
    titleEl.textContent = game.title;
    const yearEl = document.createElement('span');
    yearEl.className = 'game-year';
    yearEl.textContent = String(game.year || '');
    titleRow.append(titleEl, yearEl);

    const authorP = document.createElement('p');
    authorP.className = 'game-author';
    authorP.append('By ');
    if (game.creatorUrl) {
      const link = document.createElement('a');
      link.href = game.creatorUrl;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = game.author;
      authorP.append(link);
    } else {
      authorP.append(game.author);
    }

    const blurbEl = document.createElement('p');
    blurbEl.className = 'game-blurb';
    blurbEl.textContent = game.blurb;

    body.append(pillsRow, titleRow, authorP, blurbEl);

    if (!compact) {
      const ctlBox = document.createElement('div');
      ctlBox.className = 'game-controls-box';

      const ctlSummary = document.createElement('div');
      ctlSummary.className = 'game-controls-summary';
      ctlSummary.textContent = game.controlsSummary || 'Pre-mapped Pocket controls';
      ctlBox.append(ctlSummary);

      if (Array.isArray(game.controlsGuide) && game.controlsGuide.length > 0) {
        const details = document.createElement('details');
        details.className = 'game-controls-details';
        const summary = document.createElement('summary');
        summary.textContent = 'Pocket Controls';
        details.append(summary);

        const listEl = document.createElement('dl');
        listEl.className = 'controls-guide-list';
        for (const item of game.controlsGuide) {
          const row = document.createElement('div');
          const dt = document.createElement('dt');
          dt.textContent = item.button;
          const dd = document.createElement('dd');
          dd.textContent = item.action;
          row.append(dt, dd);
          listEl.append(row);
        }
        details.append(listEl);
        ctlBox.append(details);
      }

      body.append(ctlBox);
    }

    const footer = document.createElement('div');
    footer.className = 'game-card-footer';

    const selectBtn = document.createElement('button');
    selectBtn.type = 'button';
    selectBtn.className = selected
      ? 'btn btn-sm btn-accent game-select-btn'
      : 'btn btn-sm btn-secondary game-select-btn';
    selectBtn.setAttribute('aria-pressed', String(selected));
    selectBtn.textContent = selected ? 'Selected for Card ✓' : 'Select for Card';
    selectBtn.addEventListener('click', () => {
      if (selectedCuratedSlugs.has(game.slug)) {
        selectedCuratedSlugs.delete(game.slug);
      } else {
        selectedCuratedSlugs.add(game.slug);
      }
      persistSelection();
      renderAllGrids();
    });

    footer.append(selectBtn);
    body.append(footer);
    card.append(mediaWrap, body);
    return card;
  }

  function renderCuratedGrid() {
    if (!el.grid) return;
    const list = getFilteredCuratedGames();
    if (el.resultsCount) {
      el.resultsCount.textContent = `Showing ${list.length} of ${curatedGames.length} free Spectrum games · ${selectedCuratedSlugs.size} selected`;
    }

    el.grid.replaceChildren();
    if (list.length === 0) {
      const empty = document.createElement('div');
      empty.className = 'gallery-empty-state';
      empty.textContent = 'No games match that filter or search yet.';
      el.grid.append(empty);
      updateActionBar();
      return;
    }

    const frag = document.createDocumentFragment();
    for (const game of list) {
      frag.append(buildGameCardElement(game, { compact: false }));
    }

    el.grid.append(frag);
    updateActionBar();
  }

  function renderFeaturedGrid() {
    if (!el.featuredGrid) return;
    el.featuredGrid.replaceChildren();
    if (curatedGames.length === 0) return;

    const starters = curatedGames.filter((g) => g.starterPack);
    const extras = curatedGames.filter((g) => !g.starterPack);
    const sample = [...starters, ...extras].slice(0, 6);

    const frag = document.createDocumentFragment();
    for (const game of sample) {
      frag.append(buildGameCardElement(game, { compact: true }));
    }
    el.featuredGrid.append(frag);
    updateActionBar();
  }

  function renderAllGrids() {
    renderCuratedGrid();
    renderFeaturedGrid();
    if (!el.grid && !el.featuredGrid) {
      updateActionBar();
    }
  }

  function renderCustomErrors() {
    if (!el.customErrorsList) return;
    el.customErrorsList.replaceChildren();
    if (customErrors.length === 0) return;

    for (let i = 0; i < customErrors.length; i++) {
      const errItem = customErrors[i];
      const box = document.createElement('div');
      box.className = 'custom-error-card';
      box.setAttribute('role', 'alert');

      const textWrap = document.createElement('div');
      const strong = document.createElement('strong');
      strong.textContent = `${errItem.filename} — Could not add file`;
      const p = document.createElement('p');
      p.textContent = errItem.errors.join(' ');
      textWrap.append(strong, p);

      const dismiss = document.createElement('button');
      dismiss.type = 'button';
      dismiss.className = 'btn btn-xs btn-ghost';
      dismiss.setAttribute('aria-label', `Dismiss error for ${errItem.filename}`);
      dismiss.textContent = '×';
      dismiss.addEventListener('click', () => {
        customErrors.splice(i, 1);
        renderCustomErrors();
      });

      box.append(textWrap, dismiss);
      el.customErrorsList.append(box);
    }
  }

  async function applyCoverFileToCustomGame(game, coverFile) {
    try {
      const tile = await processCoverToTile(coverFile);
      game.tileBytes = tile.tileBytes;
      game.previewUrl = renderTilePreviewDataUrl(tile.tileBytes);
      game.coverLabel = `${tile.width}×${tile.height} Cover (${coverFile.name})`;
      renderCustomStagedList();
      notify(`Cover artwork ready for "${game.title}".`);
    } catch (err) {
      notify(`Could not load cover "${coverFile.name}": ${err?.message || err}`);
    }
  }

  async function runOmegaLookup(game) {
    if (game.omegaBusy) return;
    game.omegaBusy = true;
    game.omegaStatus = 'Searching ZX Spectrum game database…';
    renderCustomStagedList();

    try {
      const meta = await lookupOmegaMetadata(game.title || game.filename, game.crc32Hex);
      if (!meta.found) {
        game.omegaStatus = 'No online match found (you can still attach your own cover image).';
        return;
      }

      if (meta.year) game.year = meta.year;
      if (meta.genre) game.genre = meta.genre;
      if (meta.publisher || meta.developer) {
        game.author = meta.publisher || meta.developer;
      }
      if (meta.detailsString) {
        game.details = meta.detailsString;
      }

      if (meta.matchedName && !game.presetOverride && !game.controlsMatched) {
        const ctl = await lookupSpectrumControls(meta.matchedName);
        if (ctl.matched) {
          game.matchedControls = ctl.controls;
          game.matchedSource = ctl.source;
          game.matchedSummary = ctl.summary;
          game.controls = ctl.controls;
          game.controlsSource = ctl.source;
          game.controlsSummary = ctl.summary;
          game.controlsMatched = true;
        }
      }

      if (meta.coverUrl) {
        const tile = await processCoverToTile(meta.coverUrl);
        game.tileBytes = tile.tileBytes;
        game.previewUrl = renderTilePreviewDataUrl(tile.tileBytes);
        game.coverLabel = `${tile.width}×${tile.height} Cover (Matched Online)`;
        game.omegaStatus = `Matched "${meta.matchedName}" · ${meta.detailsString || 'cover art loaded'}`;
      } else {
        game.omegaStatus = `Matched "${meta.matchedName}" (${meta.detailsString || 'info loaded'}), no online cover image available.`;
      }
    } catch {
      game.omegaStatus = 'Online cover lookup is currently unavailable (you can still attach a local image).';
    } finally {
      game.omegaBusy = false;
      renderCustomStagedList();
    }
  }

  function renderCustomStagedList() {
    if (!el.customStagedList) return;
    el.customStagedList.replaceChildren();
    if (customGames.length === 0) {
      updateActionBar();
      return;
    }

    const frag = document.createDocumentFragment();
    for (let i = 0; i < customGames.length; i++) {
      const game = customGames[i];
      const onCard = isCustomOnCard(game);

      const row = document.createElement('article');
      row.className = 'staged-game-row';
      if (game.selected) row.classList.add('is-selected');

      // Left: 80x104 cover preview
      const previewCol = document.createElement('div');
      previewCol.className = 'staged-cover-col';
      if (game.previewUrl) {
        const previewImg = document.createElement('img');
        previewImg.src = game.previewUrl;
        previewImg.alt = `${game.title} cover preview`;
        previewImg.width = 80;
        previewImg.height = 104;
        previewImg.className = 'staged-cover-img';
        previewCol.append(previewImg);
      } else {
        const placeholder = document.createElement('div');
        placeholder.className = 'staged-cover-placeholder';
        placeholder.innerHTML = '<span>80×104</span><small>NO COVER</small>';
        previewCol.append(placeholder);
      }
      if (game.coverLabel) {
        const cap = document.createElement('span');
        cap.className = 'staged-cover-caption';
        cap.textContent = game.coverLabel;
        previewCol.append(cap);
      }

      // Main column
      const mainCol = document.createElement('div');
      mainCol.className = 'staged-main-col';

      const topBar = document.createElement('div');
      topBar.className = 'staged-top-bar';

      const fileMeta = document.createElement('div');
      fileMeta.className = 'staged-file-meta';

      const fname = document.createElement('code');
      fname.textContent = game.filename;

      const validPill = document.createElement('span');
      validPill.className = 'badge badge-green';
      validPill.textContent = `Ready · ${game.format.toUpperCase()} ${game.model.toUpperCase()}`;

      const sizeSpan = document.createElement('span');
      sizeSpan.className = 'staged-size';
      sizeSpan.textContent = fmtBytes(game.bytes.byteLength);

      fileMeta.append(fname, validPill, sizeSpan);

      if (game.warnings.length > 0) {
        const warnBadge = document.createElement('span');
        warnBadge.className = 'badge badge-yellow';
        warnBadge.textContent = `${game.warnings.length} Playback Note${game.warnings.length > 1 ? 's' : ''}`;
        warnBadge.title = game.warnings.join('\n');
        fileMeta.append(warnBadge);
      }

      if (onCard) {
        const onCardBadge = document.createElement('span');
        onCardBadge.className = 'badge badge-cyan';
        onCardBadge.textContent = 'On Your Card ✓';
        fileMeta.append(onCardBadge);
      }

      const rowActionsTop = document.createElement('div');
      rowActionsTop.className = 'staged-include-wrap';

      const includeLabel = document.createElement('label');
      includeLabel.className = 'staged-include-label';
      const includeCb = document.createElement('input');
      includeCb.type = 'checkbox';
      includeCb.checked = Boolean(game.selected);
      includeCb.addEventListener('change', () => {
        game.selected = includeCb.checked;
        row.classList.toggle('is-selected', game.selected);
        updateActionBar();
      });
      const includeText = document.createElement('span');
      includeText.textContent = 'Include';
      includeLabel.append(includeCb, includeText);

      const removeBtn = document.createElement('button');
      removeBtn.type = 'button';
      removeBtn.className = 'btn btn-xs btn-ghost';
      removeBtn.setAttribute('aria-label', `Remove ${game.title}`);
      removeBtn.textContent = '×';
      removeBtn.addEventListener('click', () => {
        customGames.splice(i, 1);
        renderCustomStagedList();
      });

      rowActionsTop.append(includeLabel, removeBtn);
      topBar.append(fileMeta, rowActionsTop);

      // Editable fields grid
      const fieldsGrid = document.createElement('div');
      fieldsGrid.className = 'staged-fields-grid';

      const titleField = document.createElement('div');
      titleField.className = 'field-group';
      const titleLabel = document.createElement('label');
      titleLabel.htmlFor = `staged-title-${game.id}`;
      titleLabel.textContent = 'Game Title';
      const titleInput = document.createElement('input');
      titleInput.id = `staged-title-${game.id}`;
      titleInput.type = 'text';
      titleInput.maxLength = 255;
      titleInput.value = game.title;
      titleInput.addEventListener('input', () => {
        game.title = titleInput.value.trim() || game.filename;
      });
      titleField.append(titleLabel, titleInput);

      const modelField = document.createElement('div');
      modelField.className = 'field-group';
      const modelLabel = document.createElement('label');
      modelLabel.htmlFor = `staged-model-${game.id}`;
      modelLabel.textContent = 'Spectrum Model';
      const modelSelect = document.createElement('select');
      modelSelect.id = `staged-model-${game.id}`;
      for (const opt of [
        ['48k', 'ZX Spectrum 48K'],
        ['128k', 'ZX Spectrum 128K'],
        ['pentagon', 'Pentagon 128'],
      ]) {
        const o = document.createElement('option');
        o.value = opt[0];
        o.textContent = opt[1];
        modelSelect.append(o);
      }
      modelSelect.value = game.model;
      modelSelect.addEventListener('change', () => {
        game.model = modelSelect.value;
        validPill.textContent = `Ready · ${game.format.toUpperCase()} ${game.model.toUpperCase()}`;
      });
      modelField.append(modelLabel, modelSelect);

      const presetField = document.createElement('div');
      presetField.className = 'field-group';
      const presetLabel = document.createElement('label');
      presetLabel.htmlFor = `staged-preset-${game.id}`;
      presetLabel.textContent = 'Controller Layout';
      const presetSelect = document.createElement('select');
      presetSelect.id = `staged-preset-${game.id}`;

      const autoOpt = document.createElement('option');
      autoOpt.value = 'auto';
      autoOpt.textContent = `Auto (${game.matchedSummary || 'Kempston'})`;
      presetSelect.append(autoOpt);

      for (const preset of CONTROL_PRESETS) {
        const o = document.createElement('option');
        o.value = String(preset.id);
        o.textContent = preset.displayName;
        presetSelect.append(o);
      }
      presetSelect.value = game.presetOverride ?? 'auto';
      presetSelect.addEventListener('change', () => {
        const val = presetSelect.value;
        if (val === 'auto') {
          game.presetOverride = null;
          game.controls = game.matchedControls;
          game.controlsSource = game.matchedSource;
          game.controlsSummary = game.matchedSummary;
        } else {
          const pid = Number.parseInt(val, 10);
          const preset = CONTROL_PRESETS.find((p) => p.id === pid);
          game.presetOverride = val;
          game.controls = buildControlsFromPresetId(pid);
          game.controlsSource = 'Manual Preset';
          game.controlsSummary = preset ? preset.displayName : 'Kempston';
        }
        renderCustomStagedList();
      });
      presetField.append(presetLabel, presetSelect);

      fieldsGrid.append(titleField, modelField, presetField);

      const toolsRow = document.createElement('div');
      toolsRow.className = 'staged-tools-row';

      const ctlInfo = document.createElement('div');
      ctlInfo.className = 'staged-ctl-info';
      const ctlBadge = document.createElement('span');
      ctlBadge.className = `badge ${getControlsBadgeClass(game.controlsSource)}`;
      ctlBadge.textContent = game.presetOverride ? 'Manual Layout' : getControlsBadgeText(game.controlsSource);
      const ctlSummarySpan = document.createElement('span');
      ctlSummarySpan.className = 'staged-ctl-summary';
      ctlSummarySpan.textContent = game.controlsSummary;
      ctlInfo.append(ctlBadge, ctlSummarySpan);

      const btnGroup = document.createElement('div');
      btnGroup.className = 'staged-btn-group';

      const omegaBtn = document.createElement('button');
      omegaBtn.type = 'button';
      omegaBtn.className = 'btn btn-xs btn-secondary';
      omegaBtn.disabled = Boolean(game.omegaBusy);
      omegaBtn.textContent = game.omegaBusy ? 'Searching…' : 'Auto-Find Cover & Info';
      omegaBtn.addEventListener('click', () => runOmegaLookup(game));

      const coverFileLabel = document.createElement('label');
      coverFileLabel.className = 'file-pill file-pill-xs';
      const coverSpan = document.createElement('span');
      coverSpan.textContent = 'Attach Cover Image';
      const coverInput = document.createElement('input');
      coverInput.type = 'file';
      coverInput.accept = '.png,.jpg,.jpeg,.webp,.bmp,.gif,.scr';
      coverInput.addEventListener('change', async () => {
        const file = coverInput.files?.[0];
        coverInput.value = '';
        if (file) await applyCoverFileToCustomGame(game, file);
      });
      coverFileLabel.append(coverSpan, coverInput);

      btnGroup.append(omegaBtn, coverFileLabel);
      toolsRow.append(ctlInfo, btnGroup);

      mainCol.append(topBar, fieldsGrid, toolsRow);

      if (game.warnings.length > 0) {
        const warnNote = document.createElement('p');
        warnNote.className = 'staged-status-note is-warn';
        warnNote.textContent = game.warnings[0];
        mainCol.append(warnNote);
      }

      if (game.omegaStatus) {
        const omegaNote = document.createElement('p');
        omegaNote.className = 'staged-status-note';
        omegaNote.textContent = game.omegaStatus;
        mainCol.append(omegaNote);
      }

      row.append(previewCol, mainCol);
      frag.append(row);
    }

    el.customStagedList.append(frag);
    updateActionBar();
  }

  async function handleCustomFiles(fileList) {
    const files = Array.from(fileList || []);
    if (files.length === 0) return;

    const coverFiles = [];
    const mediaFiles = [];
    for (const file of files) {
      if (COVER_EXT_RE.test(file.name)) {
        coverFiles.push(file);
      } else {
        mediaFiles.push(file);
      }
    }

    let addedCount = 0;
    for (const file of mediaFiles) {
      const bytes = new Uint8Array(await file.arrayBuffer());
      const res = validateSpectrumMediaFile(file.name, bytes);
      if (!res.valid) {
        customErrors.unshift({
          filename: file.name,
          errors: res.errors,
        });
        continue;
      }

      const ctl = await lookupSpectrumControls(res.suggestedTitle || res.safeFilename);
      const record = {
        id: crypto.randomUUID(),
        title: res.suggestedTitle,
        author: '',
        year: '',
        genre: '',
        details: `${res.inferredModel.toUpperCase()} · ${res.format.toUpperCase()}`,
        format: res.format,
        model: res.inferredModel,
        filename: res.safeFilename,
        relPath: res.relPath,
        bytes: res.bytes,
        sha256Hex: res.sha256Hex,
        crc32Hex: res.crc32Hex,
        warnings: res.warnings,
        matchedControls: ctl.controls,
        matchedSource: ctl.source,
        matchedSummary: ctl.summary,
        controls: ctl.controls,
        controlsSource: ctl.source,
        controlsSummary: ctl.summary,
        controlsMatched: ctl.matched,
        presetOverride: null,
        tileBytes: null,
        previewUrl: '',
        coverLabel: '',
        omegaStatus: '',
        omegaBusy: false,
        selected: true,
      };

      const existingIdx = customGames.findIndex(
        (g) => g.sha256Hex === record.sha256Hex || g.filename === record.filename,
      );
      if (existingIdx >= 0) {
        customGames[existingIdx] = record;
      } else {
        customGames.push(record);
      }
      addedCount += 1;
    }

    let pairedCovers = 0;
    for (const coverFile of coverFiles) {
      const coverKey = getFileStemKey(coverFile.name);
      const match = customGames.find(
        (g) =>
          coverKey &&
          (getFileStemKey(g.filename) === coverKey || getFileStemKey(g.title) === coverKey),
      );
      if (match) {
        await applyCoverFileToCustomGame(match, coverFile);
        pairedCovers += 1;
      }
    }

    if (coverFiles.length > 0 && pairedCovers === 0 && mediaFiles.length === 0) {
      notify('Drop a game file with a matching filename, or click "Attach Cover Image" on a staged game.');
    } else if (addedCount > 0) {
      notify(`Added ${addedCount} ZX Spectrum game file${addedCount > 1 ? 's' : ''} ready for your SD card.`);
    } else if (customErrors.length > 0 && mediaFiles.length > 0) {
      notify(customErrors[0].errors[0]);
    }

    renderCustomErrors();
    renderCustomStagedList();
  }

  function selectStarterPack() {
    selectedCuratedSlugs.clear();
    for (const game of curatedGames) {
      if (game.starterPack) {
        selectedCuratedSlugs.add(game.slug);
      }
    }
    persistSelection();
    renderAllGrids();
    return getSelectedGamesForInstall();
  }

  function clearSelectionsAfterInstall() {
    selectedCuratedSlugs.clear();
    persistSelection();
    for (const game of customGames) {
      game.selected = false;
    }
    renderAllGrids();
    renderCustomStagedList();
    updateActionBar();
  }

  function refreshCardGames(nextState) {
    if (nextState instanceof Set || Array.isArray(nextState)) {
      const basenames = new Set();
      const normTitles = new Set();
      for (const item of nextState) {
        const s = String(item || '').trim();
        if (!s) continue;
        const base = s.split(/[\\/]/).pop().toLowerCase();
        basenames.add(base);
        const norm = normalizeGameKey(base);
        if (norm) normTitles.add(norm);
      }
      onCardState = {
        sha256s: new Set(),
        paths: new Set(),
        basenames,
        normTitles,
      };
    } else if (nextState && typeof nextState === 'object') {
      onCardState = {
        sha256s: new Set(nextState.sha256s || []),
        paths: new Set(nextState.paths || []),
        basenames: new Set(nextState.basenames || []),
        normTitles: new Set(nextState.normTitles || []),
      };
    } else {
      onCardState = {
        sha256s: new Set(),
        paths: new Set(),
        basenames: new Set(),
        normTitles: new Set(),
      };
    }

    renderAllGrids();
    renderCustomStagedList();
    updateActionBar();
  }

  // Event wiring
  if (el.searchInput) {
    el.searchInput.addEventListener('input', () => {
      searchQuery = el.searchInput.value || '';
      renderCuratedGrid();
    });
  }

  if (el.selectStarterBtn) {
    el.selectStarterBtn.addEventListener('click', () => {
      const sel = selectStarterPack();
      notify(`Selected Starter Pack (${sel.curated.length} free games).`);
    });
  }

  if (el.selectAllBtn) {
    el.selectAllBtn.addEventListener('click', () => {
      const visible = getFilteredCuratedGames();
      for (const game of visible) {
        selectedCuratedSlugs.add(game.slug);
      }
      persistSelection();
      renderAllGrids();
      notify(`Selected ${visible.length} free games.`);
    });
  }

  if (el.clearSelectionBtn) {
    el.clearSelectionBtn.addEventListener('click', () => {
      clearSelectionsAfterInstall();
      notify('Cleared game selection.');
    });
  }

  if (el.barClearBtn) {
    el.barClearBtn.addEventListener('click', () => {
      clearSelectionsAfterInstall();
      notify('Cleared game selection.');
    });
  }

  if (el.barInstallBtn) {
    el.barInstallBtn.addEventListener('click', async () => {
      const bundle = getSelectedGamesForInstall();
      if (bundle.totalCount === 0) return;
      if (typeof onRequestInstallBundle === 'function') {
        await onRequestInstallBundle(bundle);
      }
    });
  }

  if (el.customInput) {
    el.customInput.addEventListener('change', async () => {
      const files = el.customInput.files;
      await handleCustomFiles(files);
      el.customInput.value = '';
    });
  }

  if (el.customDropzone) {
    el.customDropzone.addEventListener('dragover', (e) => {
      e.preventDefault();
      el.customDropzone.classList.add('is-dragover');
    });
    el.customDropzone.addEventListener('dragleave', () => {
      el.customDropzone.classList.remove('is-dragover');
    });
    el.customDropzone.addEventListener('drop', async (e) => {
      e.preventDefault();
      el.customDropzone.classList.remove('is-dragover');
      if (e.dataTransfer?.files?.length) {
        await handleCustomFiles(e.dataTransfer.files);
      }
    });
  }

  window.addEventListener('storage', (e) => {
    if (e.key !== STORAGE_KEY) return;
    selectedCuratedSlugs.clear();
    const validSlugs = new Set(curatedGames.map((g) => g.slug));
    for (const s of loadStoredSelection()) {
      if (validSlugs.has(s)) selectedCuratedSlugs.add(s);
    }
    renderAllGrids();
  });

  // Load curated catalog JSON
  try {
    const res = await fetch('./data/homebrew-games.json');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const payload = await res.json();
    curatedGames = Array.isArray(payload?.games) ? payload.games : [];

    // Drop any stale slugs that are no longer in catalog.
    const validSlugs = new Set(curatedGames.map((g) => g.slug));
    let changed = false;
    for (const s of Array.from(selectedCuratedSlugs)) {
      if (!validSlugs.has(s)) {
        selectedCuratedSlugs.delete(s);
        changed = true;
      }
    }
    if (changed) persistSelection();
  } catch (err) {
    console.warn('Could not load ./data/homebrew-games.json:', err);
    if (el.resultsCount) {
      el.resultsCount.textContent = 'Could not load the free games catalog.';
    }
  }

  renderFilterChips();
  renderAllGrids();

  return {
    getSelectedGamesForInstall,
    clearSelectionsAfterInstall,
    refreshCardGames,
    selectStarterPack,
    updateActionBar,
  };
}
