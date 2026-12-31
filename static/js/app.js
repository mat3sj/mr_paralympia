// "My day" (steppers and autosave), hover cards on the board and the stats chart, and the stats filters.
const decimalSeparator = document.documentElement.lang === 'cs' ? ',' : '.';
const parseNumber = (text) => Math.max(0, parseFloat(text.replace(',', '.')) || 0);
const formatNumber = (number) => String(Math.round(number * 10) / 10).replace('.', decimalSeparator);

// "Invite friends": the phone's own share sheet where there is one, else WhatsApp and copying the link.
if (navigator.share) document.documentElement.classList.add('can-share');
document.addEventListener('click', async (event) => {
  const button = event.target.closest('[data-share], [data-copy]');
  if (!button) return;
  const { shareUrl: url, shareText: text } = button.closest('.share').dataset;
  if ('share' in button.dataset) {
    try {
      await navigator.share({ title: 'Mr. Paralympia', text, url });
    } catch (error) {
      // Closing the share sheet rejects too, and needs nothing.
    }
    return;
  }
  try {
    await navigator.clipboard.writeText(`${text} ${url}`);
    const label = button.textContent;
    button.textContent = button.dataset.copiedText;
    setTimeout(() => { button.textContent = label; }, 2000);
  } catch (error) {
    window.prompt('', url);
  }
});

// New medals pop up on whichever page the player opens. Closing the window tells the server they were seen; until then
// it opens again.
(() => {
  const dialog = document.getElementById('new-medals');
  if (!dialog) return;
  dialog.addEventListener('close', () => {
    const body = new FormData(dialog.querySelector('form'));
    fetch(dialog.dataset.seenUrl, { method: 'POST', body, keepalive: true }).catch(() => {});  // next time, then
  });
  dialog.showModal();
})();

// The stats page's filters apply as soon as one changes.
document.addEventListener('change', (event) => {
  const form = event.target.closest('form[data-autosubmit]');
  if (form) form.requestSubmit();
});

// Picking users to email: the header's checkbox picks everyone shown, the button says how many are picked.
(() => {
  const form = document.getElementById('email-users');
  if (!form) return;
  const boxes = [...document.querySelectorAll('input[form=email-users]')];
  const pickAll = document.querySelector('[data-pick-all]');
  const button = form.querySelector('button');
  function update() {
    const count = boxes.filter((box) => box.checked).length;
    button.disabled = count === 0;
    form.querySelector('[data-picked-count]').textContent = count ? `(${count})` : '';
    pickAll.checked = count > 0 && count === boxes.length;
    pickAll.indeterminate = count > 0 && count < boxes.length;
  }
  pickAll.addEventListener('change', () => {
    for (const box of boxes) box.checked = pickAll.checked;
    update();
  });
  for (const box of boxes) box.addEventListener('change', update);
  window.addEventListener('pageshow', update);  // going back restores the checkboxes
  update();
})();

// The email editor. execCommand is deprecated, but every browser has it and nothing replaces it; whatever HTML it
// makes, the server keeps only a few plain tags (accounts/rich_text.py).
(() => {
  const editor = document.querySelector('[data-editor]');
  if (!editor) return;
  const form = editor.closest('form');
  const text = editor.querySelector('.editor-text');
  const buttons = [...editor.querySelectorAll('[data-command]')];
  const isHeading = () => document.queryCommandValue('formatBlock').toLowerCase() === 'h2';
  document.execCommand('defaultParagraphSeparator', false, 'p');
  document.execCommand('styleWithCSS', false, false);

  function showState() {
    for (const button of buttons) {
      const { command } = button.dataset;
      if (command === 'createLink') continue;
      const isOn = command === 'formatBlock' ? isHeading() : document.queryCommandState(command);
      button.setAttribute('aria-pressed', isOn);
    }
  }

  function addLink() {
    const selection = window.getSelection();
    const range = selection.rangeCount ? selection.getRangeAt(0).cloneRange() : null;
    let url = window.prompt(editor.dataset.linkPrompt, 'https://');
    if (!url || url.trim() === 'https://') return;
    url = url.trim();
    if (!/^(https?:\/\/|mailto:)/i.test(url)) url = url.includes('@') && !url.includes('/') ? `mailto:${url}` : `https://${url}`;
    text.focus();
    if (range && text.contains(range.commonAncestorContainer)) {
      selection.removeAllRanges();
      selection.addRange(range);
    }
    if (selection.isCollapsed) {
      const link = document.createElement('a');
      link.href = url;
      link.textContent = url.replace(/^mailto:/i, '');
      document.execCommand('insertHTML', false, link.outerHTML);
    } else {
      document.execCommand('createLink', false, url);
    }
  }

  for (const button of buttons) {
    button.addEventListener('mousedown', (event) => event.preventDefault());  // keeps the selection in the text
    button.addEventListener('click', () => {
      const { command } = button.dataset;
      if (command === 'createLink') {
        addLink();
      } else {
        text.focus();
        document.execCommand(command, false, command === 'formatBlock' ? (isHeading() ? 'p' : 'h2') : null);
      }
      showState();
    });
  }
  // Text from Word or a web page comes without its looks, which the email would not have either.
  text.addEventListener('paste', (event) => {
    event.preventDefault();
    document.execCommand('insertText', false, event.clipboardData.getData('text/plain'));
  });
  document.addEventListener('selectionchange', () => { if (document.activeElement === text) showState(); });

  form.addEventListener('submit', (event) => {
    if (form.dataset.isSending) {  // a second click must not send everything twice
      event.preventDefault();
      return;
    }
    const isTest = event.submitter?.name === 'test';
    if (!isTest && !window.confirm(form.dataset.confirm)) {
      event.preventDefault();
      return;
    }
    form.elements.body.value = text.innerHTML;
    form.dataset.isSending = '1';
  });
  window.addEventListener('pageshow', () => { delete form.dataset.isSending; });
})();

document.addEventListener('click', (event) => {
  const button = event.target.closest('[data-step]');
  if (!button) return;
  const input = button.parentElement.querySelector('input');
  input.value = formatNumber(Math.max(0, parseNumber(input.value) + parseFloat(button.dataset.step)));
  input.dispatchEvent(new Event('input', { bubbles: true }));
});

// Every change shows at once; the server hears about it in the background once the user pauses, one request at a
// time, so ten taps on + cost one request instead of ten and nobody waits for an answer.
(() => {
  const form = document.querySelector('form[data-autosave]');
  if (!form) return;
  const SAVE_AFTER_MS = 1000;
  const RETRY_AFTER_MS = 5000;
  const LEAVE_AFTER_MS = 3000;
  const sleep = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });
  const note = document.getElementById('day-sync');
  let edits = 0;  // bumped by every change
  let savedEdits = 0;  // the last change the server has
  let timer = null;
  let saving = null;
  const isDirty = () => edits !== savedEdits;

  // Mirrors the server's summary, which takes over again with its next answer.
  function showChange() {
    const card = document.getElementById('day-summary-card');
    const minimum = parseFloat(card.dataset.minimum);
    let total = 0;
    for (const input of form.querySelectorAll('input[data-points-per-unit]')) {
      const exact = parseNumber(input.value) * parseFloat(input.dataset.pointsPerUnit);
      const points = 'wholePoints' in input.dataset ? Math.floor(exact + 1e-9) : exact;
      input.closest('.exercise').querySelector('.points span').textContent = formatNumber(points);
      total += points;
    }
    const isDone = total >= minimum;
    document.getElementById('day-total').textContent = formatNumber(total);
    const pill = document.getElementById('day-pill');
    pill.className = `pill ${isDone ? 'ok' : card.dataset.missingClass}`;
    pill.textContent = (isDone ? card.dataset.doneText : card.dataset.missingText)
      .replace('{n}', formatNumber(Math.abs(total - minimum)));
    const bar = document.getElementById('day-bar');
    bar.classList.toggle('full', isDone);
    bar.style.width = `${Math.min(Math.floor(total * 100 / minimum), 100)}%`;
    const dot = document.querySelector('.chip.on .dot');
    if (dot) dot.className = `dot${isDone ? ' ok' : 'isToday' in card.dataset ? ' today' : ''}`;
  }

  function showServerParts(html) {
    const page = new DOMParser().parseFromString(html, 'text/html');
    for (const part of page.querySelectorAll('[data-server-part]')) {
      document.getElementById(part.id)?.replaceWith(part);
    }
  }

  async function sendUntilSaved() {
    while (isDirty()) {
      const sending = edits;
      try {
        const response = await fetch(form.action, {
          method: 'POST',
          body: new FormData(form),
          headers: { 'X-Autosave': '1' },
        });
        // A redirect means the session is gone and the sign-in page came back.
        if (!response.ok || response.redirected) throw new Error(`Autosave answered ${response.status}`);
        const html = await response.text();
        savedEdits = sending;
        note.hidden = true;
        // With newer changes on the way, this answer is already out of date and would only flicker.
        if (!isDirty()) showServerParts(html);
      } catch (error) {
        note.hidden = false;
        await sleep(RETRY_AFTER_MS);
      }
    }
  }

  function save() {
    clearTimeout(timer);
    saving ??= sendUntilSaved().finally(() => { saving = null; });
    return saving;
  }

  form.addEventListener('input', () => {
    edits += 1;
    showChange();
    clearTimeout(timer);
    timer = setTimeout(save, SAVE_AFTER_MS);
  });
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    save();
  });

  // A link waits for the save (a little, when offline); a closed tab or a phone switching apps hands it to the
  // browser, which delivers it even after the page is gone.
  document.addEventListener('click', (event) => {
    const link = event.target.closest('a[href]');
    const opensHere = !link?.target && event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey;
    if (!link || !opensHere || event.defaultPrevented || !isDirty()) return;
    event.preventDefault();
    Promise.race([save(), sleep(LEAVE_AFTER_MS)]).then(() => { window.location.href = link.href; });
  });
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden' && isDirty()) navigator.sendBeacon(form.action, new FormData(form));
  });
})();

(() => {
  const tip = document.getElementById('tip');
  if (!tip) return;
  let anchor = null;
  let hideTimer = null;
  // A tap also fires mouseover and focusin before click, so touch is handled by click alone.
  let pointerType = 'mouse';
  const target = (event) => event.target.closest('[data-tip]');

  function hide() { clearTimeout(hideTimer); tip.hidden = true; anchor = null; }
  // A card with medals waits a moment, so the pointer can get from the name onto it.
  function leave() {
    clearTimeout(hideTimer);
    if (tip.classList.contains('with-medals')) hideTimer = setTimeout(hide, 200); else hide();
  }
  function show(element) {
    clearTimeout(hideTimer);
    tip.innerHTML = element.querySelector('template.tip-content').innerHTML;
    const hasMedals = tip.querySelector('.tip-medals') !== null;
    tip.classList.toggle('with-medals', hasMedals);
    tip.hidden = false;
    anchor = element;
    const rect = element.getBoundingClientRect();
    const tipRect = tip.getBoundingClientRect();
    let x = rect.left + rect.width / 2 - tipRect.width / 2;
    let y = rect.bottom + 8;
    if (y + tipRect.height > innerHeight - 8) y = rect.top - tipRect.height - 8;
    // Beside the name, where the way to the medals doesn't lead over the names below.
    if (hasMedals && rect.right + tipRect.width + 8 < innerWidth) {
      x = rect.right;
      y = Math.min(rect.top - 8, innerHeight - tipRect.height - 8);
    }
    x = Math.max(8, Math.min(x, innerWidth - tipRect.width - 8));
    tip.style.left = x + 'px';
    tip.style.top = Math.max(8, y) + 'px';
  }

  function showMedal(image) {
    for (const other of tip.querySelectorAll('.tip-medals img')) other.classList.toggle('on', other === image);
    const title = document.createElement('h4');
    title.textContent = image.dataset.title;
    const reason = document.createElement('p');
    reason.textContent = image.dataset.reason;
    const joke = document.createElement('p');
    joke.className = 'hint';
    joke.textContent = image.dataset.joke;
    tip.querySelector('.tip-medal').replaceChildren(title, reason, joke);
  }

  document.addEventListener('pointerdown', (event) => { pointerType = event.pointerType; }, { capture: true });
  document.addEventListener('keydown', () => { pointerType = 'keyboard'; }, { capture: true });

  document.addEventListener('mouseover', (event) => {
    if (pointerType === 'touch') return;
    if (tip.contains(event.target)) {
      clearTimeout(hideTimer);
      const image = event.target.closest('.tip-medals img');
      if (image) showMedal(image);
      return;
    }
    const element = target(event);
    if (element && element === anchor) clearTimeout(hideTimer);
    if (element && element !== anchor) show(element);
  });
  document.addEventListener('mouseout', (event) => {
    const element = tip.contains(event.target) ? tip : target(event);
    if (element && !element.contains(event.relatedTarget)) leave();
  });
  document.addEventListener('focusin', (event) => {
    if (pointerType === 'touch') return;
    const element = target(event);
    if (element) show(element);
  });
  document.addEventListener('focusout', hide);
  document.addEventListener('click', (event) => {
    if (pointerType !== 'touch') return;
    const element = target(event);
    if (element?.href) return;  // a name opens the profile, which has all the card has
    const isShown = element === anchor && !tip.hidden;
    if (element && !isShown) show(element); else hide();
  });
  document.addEventListener('scroll', hide, { capture: true, passive: true });

  const scroller = document.querySelector('.table-scroll');
  if (scroller) scroller.scrollLeft = scroller.scrollWidth;
})();
