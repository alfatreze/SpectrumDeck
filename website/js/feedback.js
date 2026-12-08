import { CONFIG } from '../config.js';

const MAX_ISSUE_URL_LEN = 7000;

const CATEGORIES = {
  bug: {
    prefix: '[Bug]',
    labels: ['bug', 'triage'],
    fields: [
      {
        id: 'fb-dyn-hardware',
        name: 'hardware',
        label: 'Hardware Setup',
        type: 'select',
        required: true,
        options: ['Pocket Handheld', 'Analogue Dock', 'Both'],
      },
      {
        id: 'fb-dyn-model',
        name: 'model',
        label: 'Spectrum Model',
        type: 'select',
        required: true,
        options: ['128K', '48K', '+2A', '+3', 'Pentagon', 'N/A'],
      },
      {
        id: 'fb-dyn-repro',
        name: 'repro',
        label: 'Steps to Reproduce',
        type: 'textarea',
        required: true,
        minlength: 6,
        rows: 2,
        placeholder: '1. Launch core  2. Load file  3. Observe behavior...',
      },
    ],
  },
  feature: {
    prefix: '[Feature]',
    labels: ['enhancement', 'triage'],
    fields: [
      {
        id: 'fb-dyn-area',
        name: 'area',
        label: 'Area',
        type: 'select',
        required: true,
        options: ['Launcher & Menus', 'Core & Compatibility', 'Screen or Audio FX', 'Pocket Sync', 'Controls'],
      },
      {
        id: 'fb-dyn-problem',
        name: 'problem',
        label: 'Problem It Solves',
        type: 'textarea',
        required: true,
        minlength: 6,
        rows: 2,
        placeholder: 'Describe the friction or workflow gap this would solve...',
      },
    ],
  },
  controls: {
    prefix: '[Controls]',
    labels: ['controls', 'game-mapping'],
    fields: [
      {
        id: 'fb-dyn-game',
        name: 'game',
        label: 'Exact Game Title & Filename',
        type: 'text',
        required: true,
        minlength: 2,
        placeholder: 'e.g. Manic Miner (1983)(Bug-Byte).tap',
      },
      {
        id: 'fb-dyn-mapping',
        name: 'mapping',
        label: 'Missing or Suggested Button Mapping',
        type: 'textarea',
        required: true,
        minlength: 5,
        rows: 2,
        placeholder: 'e.g. A -> Space (Jump), D-Pad -> Q/A/O/P, Y -> 1 (Start)',
      },
    ],
  },
  fx: {
    prefix: '[FX]',
    labels: ['enhancement', 'fx'],
    fields: [
      {
        id: 'fb-dyn-pipeline',
        name: 'pipeline',
        label: 'FX Pipeline',
        type: 'select',
        required: true,
        options: ['Screen Filters', 'Audio Presets', 'Dock & Display'],
      },
      {
        id: 'fb-dyn-preset',
        name: 'preset',
        label: 'Inspiration or Target Preset',
        type: 'text',
        required: true,
        minlength: 2,
        placeholder: 'e.g. Sony PVM-14M2U aperture grille or 48K internal speaker',
      },
    ],
  },
  compat: {
    prefix: '[Compat]',
    labels: ['compatibility', 'triage'],
    fields: [
      {
        id: 'fb-dyn-compat-game',
        name: 'compatGame',
        label: 'Exact Game Title',
        type: 'text',
        required: true,
        minlength: 2,
        placeholder: 'e.g. Chase H.Q.',
      },
      {
        id: 'fb-dyn-format',
        name: 'format',
        label: 'File Format',
        type: 'select',
        required: true,
        options: ['.tap', '.tzx', '.z80', '.sna'],
      },
      {
        id: 'fb-dyn-machine-speed',
        name: 'machineSpeed',
        label: 'Machine & CPU Speed',
        type: 'select',
        required: true,
        options: [
          '128K · Original',
          '128K · Turbo',
          '48K · Original',
          '48K · Turbo',
          '+2A / +3 · Original',
          'Pentagon · Original',
          'Pentagon · Turbo',
        ],
      },
      {
        id: 'fb-dyn-symptom',
        name: 'symptom',
        label: 'Symptom',
        type: 'select',
        required: true,
        options: ['Boot fail', 'Crash', 'Wrong Border/Timing', 'Audio Glitch'],
      },
    ],
  },
};

function createAnnouncer() {
  let el = document.getElementById('fb-aria-announcer');
  if (!el) {
    el = document.createElement('div');
    el.id = 'fb-aria-announcer';
    el.setAttribute('aria-live', 'polite');
    el.className = 'visually-hidden';
    Object.assign(el.style, {
      position: 'absolute',
      clipPath: 'inset(50%)',
      overflow: 'hidden',
      width: '1px',
      height: '1px',
      margin: '-1px',
      padding: '0',
      border: '0',
      whiteSpace: 'nowrap',
    });
    document.body.append(el);
  }
  return el;
}

function getValidationText(field) {
  const v = field.validity;
  if (v.valid) return '';
  if (v.valueMissing) return 'Error: This field is required.';
  if (v.tooShort) {
    return `Error: Enter at least ${field.minLength} characters (currently ${field.value.length}).`;
  }
  return `Error: ${field.validationMessage || 'Please check this value.'}`;
}

export function initFeedback({ toast } = {}) {
  const form = document.getElementById('feedback-form');
  if (!form) return;

  const titleInput = document.getElementById('fb-title');
  const categoryFieldsWrap = document.getElementById('fb-category-fields');
  const detailsInput = document.getElementById('fb-details');
  const labelsPreview = document.getElementById('fb-labels-preview');
  const markdownCode = document.getElementById('fb-markdown-code');
  const copyBtn = document.getElementById('fb-copy-btn');
  const categoryInputs = Array.from(form.querySelectorAll('input[name="issue-category"]'));

  const notify = (msg) => {
    if (typeof toast === 'function') toast(msg);
  };

  // Use a single page-level polite live region to avoid duplicate or premature announcements.
  for (const staticErr of form.querySelectorAll('.field-error[aria-live]')) {
    staticErr.removeAttribute('aria-live');
  }

  const announcer = createAnnouncer();
  let announceTimer = null;
  let announcedField = null;

  const supportsUserInvalid =
    typeof CSS !== 'undefined' && typeof CSS.supports === 'function' && CSS.supports('selector(:user-invalid)');
  const dirtyState = new WeakMap();
  const flagged = new WeakSet();
  const announced = new WeakSet();

  function linkError(field, shown) {
    const errorId = field.dataset?.error;
    if (!errorId) return;
    const ids = (field.getAttribute('aria-describedby') || '')
      .split(/\s+/)
      .filter((id) => id && id !== errorId);
    if (shown) ids.push(errorId);
    if (ids.length) {
      field.setAttribute('aria-describedby', ids.join(' '));
    } else {
      field.removeAttribute('aria-describedby');
    }

    const errorEl = document.getElementById(errorId);
    if (errorEl) {
      errorEl.textContent = shown ? getValidationText(field) : '';
    }
  }

  function announceError(field) {
    const errorId = field.dataset?.error;
    const errorEl = errorId ? document.getElementById(errorId) : null;
    if (!errorEl || !errorEl.textContent) return;
    const labelText = field.labels?.[0]?.textContent?.trim() || '';
    const msg = labelText ? `${labelText}: ${errorEl.textContent}` : errorEl.textContent;
    clearTimeout(announceTimer);
    announcer.textContent = '';
    announcedField = field;
    announceTimer = setTimeout(() => {
      announcer.textContent = msg;
    }, 500);
  }

  function isFieldInteractedInvalid(field) {
    if (supportsUserInvalid) {
      try {
        return field.matches(':user-invalid');
      } catch {
        // Fall through to WeakMap state.
      }
    }
    const state = dirtyState.get(field);
    return !!(state && state.hasInteracted && state.hasBlurred && !field.validity.valid);
  }

  function syncFieldValidation(field, { announce = false, forceShow = false } = {}) {
    if (!field?.matches?.('input, select, textarea') || field.type === 'radio') return;

    if (forceShow) {
      dirtyState.set(field, { hasInteracted: true, hasBlurred: true });
    }

    const invalid = forceShow ? !field.validity.valid : isFieldInteractedInvalid(field);

    if (!supportsUserInvalid) {
      const state = dirtyState.get(field);
      const engaged = !!(state && state.hasInteracted && state.hasBlurred);
      field.classList.toggle('user-invalid-fallback', engaged && !field.validity.valid);
      field.classList.toggle('user-valid-fallback', engaged && field.validity.valid);
    }

    if (invalid) {
      field.setAttribute('aria-invalid', 'true');
      linkError(field, true);
      flagged.add(field);
      if (announce && !announced.has(field)) {
        announceError(field);
        announced.add(field);
      }
    } else if (flagged.has(field) || field.getAttribute('aria-invalid') !== 'true') {
      field.setAttribute('aria-invalid', 'false');
      linkError(field, false);
      flagged.delete(field);
      announced.delete(field);
      if (announcedField === field) {
        clearTimeout(announceTimer);
        announcer.textContent = '';
      }
    }
  }

  function initFieldAria(root = form) {
    for (const field of root.querySelectorAll('input, select, textarea')) {
      if (field.type === 'radio') continue;
      field.setAttribute('aria-invalid', 'false');
      linkError(field, false);
    }
  }

  function selectedCategoryKey() {
    const checked = categoryInputs.find((r) => r.checked);
    return checked?.value && CATEGORIES[checked.value] ? checked.value : 'bug';
  }

  function renderCategoryFields() {
    if (!categoryFieldsWrap) return;
    const cat = CATEGORIES[selectedCategoryKey()];
    categoryFieldsWrap.replaceChildren();

    for (const def of cat.fields) {
      const fieldWrap = document.createElement('div');
      fieldWrap.className = 'form-field';

      const label = document.createElement('label');
      label.htmlFor = def.id;
      label.textContent = def.label;

      const errorId = `${def.id}-error`;
      let control;

      if (def.type === 'select') {
        control = document.createElement('select');
        for (const optVal of def.options) {
          const opt = document.createElement('option');
          opt.value = optVal;
          opt.textContent = optVal;
          control.append(opt);
        }
      } else if (def.type === 'textarea') {
        control = document.createElement('textarea');
        control.rows = def.rows || 3;
        if (def.placeholder) control.placeholder = def.placeholder;
        if (def.minlength) control.minLength = def.minlength;
      } else {
        control = document.createElement('input');
        control.type = def.type || 'text';
        if (def.placeholder) control.placeholder = def.placeholder;
        if (def.minlength) control.minLength = def.minlength;
      }

      control.id = def.id;
      control.name = def.name;
      if (def.required) control.required = true;
      control.dataset.error = errorId;

      const errorDiv = document.createElement('div');
      errorDiv.id = errorId;
      errorDiv.className = 'field-error';

      fieldWrap.append(label, control, errorDiv);
      categoryFieldsWrap.append(fieldWrap);
    }

    initFieldAria(categoryFieldsWrap);
  }

  function renderLabelsPreview() {
    if (!labelsPreview) return;
    const cat = CATEGORIES[selectedCategoryKey()];
    labelsPreview.replaceChildren();
    for (const labelName of cat.labels) {
      const pill = document.createElement('span');
      pill.className = 'badge badge-cyan';
      pill.textContent = labelName;
      labelsPreview.append(pill);
    }
  }

  function buildIssuePayload() {
    const key = selectedCategoryKey();
    const cat = CATEGORIES[key];
    const rawTitle = (titleInput?.value || '').trim();
    const fullTitle = rawTitle
      ? rawTitle.startsWith('[')
        ? rawTitle
        : `${cat.prefix} ${rawTitle}`
      : `${cat.prefix} (Untitled report)`;

    const lines = [`### Category: ${cat.prefix.replace(/^\[|\]$/g, '')}`, ''];

    if (categoryFieldsWrap) {
      for (const def of cat.fields) {
        const control = document.getElementById(def.id);
        const val = (control?.value || '').trim() || '_Not provided_';
        lines.push(`- **${def.label}:** ${val}`);
      }
    }

    const details = (detailsInput?.value || '').trim() || '_No additional notes provided._';
    lines.push('', '### Details & Notes', '', details);
    lines.push('', '---', `_Submitted via SpectrumDeck web feedback form (${key})_`);

    return {
      title: fullTitle,
      labels: cat.labels,
      body: lines.join('\n'),
    };
  }

  function updateMarkdownPreview() {
    renderLabelsPreview();
    if (!markdownCode) return;
    const payload = buildIssuePayload();
    markdownCode.textContent = `# ${payload.title}\nLabels: ${payload.labels.join(', ')}\n\n${payload.body}`;
  }

  function buildIssueUrl(payload) {
    const makeUrl = (bodyText) => {
      const params = new URLSearchParams({
        title: payload.title,
        labels: payload.labels.join(','),
        body: bodyText,
      });
      return `${CONFIG.githubNewIssueUrl}?${params.toString()}`;
    };

    let url = makeUrl(payload.body);
    let truncated = false;
    if (url.length > MAX_ISSUE_URL_LEN) {
      truncated = true;
      const notice = '\n\n> _(Report exceeded URL limit — full Markdown copied to clipboard; please paste here.)_';
      let cut = Math.min(payload.body.length, 2500);
      while (cut > 200) {
        const candidate = makeUrl(`${payload.body.slice(0, cut)}…${notice}`);
        if (candidate.length <= MAX_ISSUE_URL_LEN) {
          url = candidate;
          break;
        }
        cut = Math.floor(cut * 0.75);
      }
      if (url.length > MAX_ISSUE_URL_LEN) {
        url = makeUrl(notice.trim());
      }
    }
    return { url, truncated };
  }

  // ---------- Event listeners ----------
  form.addEventListener(
    'blur',
    (e) => {
      const target = e.target;
      if (!target?.matches?.('input, select, textarea') || target.type === 'radio') return;
      const state = dirtyState.get(target) || { hasInteracted: false, hasBlurred: false };
      state.hasBlurred = true;
      dirtyState.set(target, state);
      syncFieldValidation(target, { announce: true });
    },
    true,
  );

  form.addEventListener('input', (e) => {
    const target = e.target;
    if (target?.matches?.('input, select, textarea') && target.type !== 'radio') {
      const state = dirtyState.get(target) || { hasInteracted: false, hasBlurred: false };
      state.hasInteracted = true;
      dirtyState.set(target, state);
      if (target.hasAttribute('aria-invalid')) {
        syncFieldValidation(target, { announce: false });
      }
    }
    updateMarkdownPreview();
  });

  form.addEventListener(
    'change',
    (e) => {
      const target = e.target;
      if (target?.name === 'issue-category') {
        renderCategoryFields();
        updateMarkdownPreview();
        return;
      }
      if (target?.matches?.('input, select, textarea') && target.type !== 'radio') {
        const state = dirtyState.get(target) || { hasInteracted: false, hasBlurred: false };
        state.hasInteracted = true;
        dirtyState.set(target, state);
        syncFieldValidation(target, { announce: true });
      }
      updateMarkdownPreview();
    },
    true,
  );

  form.addEventListener(
    'invalid',
    (e) => {
      e.preventDefault();
      announced.add(e.target);
      syncFieldValidation(e.target, { announce: false, forceShow: true });
    },
    true,
  );

  form.addEventListener('submit', async (e) => {
    e.preventDefault();

    const fields = Array.from(form.querySelectorAll('input, select, textarea')).filter(
      (el) => el.type !== 'radio',
    );
    let firstInvalid = null;

    for (const field of fields) {
      if (!field.checkValidity()) {
        syncFieldValidation(field, { announce: false, forceShow: true });
        if (!firstInvalid) firstInvalid = field;
      } else {
        syncFieldValidation(field, { announce: false });
      }
    }

    if (firstInvalid) {
      firstInvalid.focus();
      announceError(firstInvalid);
      notify('Please fix the highlighted fields before opening GitHub.');
      return;
    }

    const payload = buildIssuePayload();
    const { url, truncated } = buildIssueUrl(payload);
    if (truncated && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(payload.body).catch(() => {});
      notify('Full Markdown copied to clipboard (URL truncated for GitHub).');
    }

    window.open(url, '_blank', 'noopener,noreferrer');
  });

  if (copyBtn) {
    copyBtn.addEventListener('click', async () => {
      const payload = buildIssuePayload();
      const text = `# ${payload.title}\n\n${payload.body}`;
      try {
        await navigator.clipboard.writeText(text);
        notify('Issue Markdown copied to clipboard.');
      } catch {
        notify('Could not access clipboard — copy directly from the preview below.');
      }
    });
  }

  // Initial setup
  initFieldAria(form);
  renderCategoryFields();
  updateMarkdownPreview();
}
