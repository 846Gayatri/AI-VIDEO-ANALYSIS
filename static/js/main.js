/**
 * main.js — AI Video Analysis System
 * Handles: upload, progress polling, chat Q&A, timestamps, toasts
 */

'use strict';

// ── Toast Notifications ────────────────────────────────────────────────────
function showToast(message, type = 'info', duration = 4000) {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const icons = { success: '✓', error: '✗', info: 'ℹ' };
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span>${icons[type] || 'ℹ'}</span> ${message}`;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.transition = 'opacity 0.3s, transform 0.3s';
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(20px)';
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

// ── Utility ────────────────────────────────────────────────────────────────
function parseTimestamp(ts) {
  /** Convert "M:SS" or "H:MM:SS" to seconds */
  if (!ts) return null;
  const parts = ts.split(':').map(Number);
  if (parts.length === 2) return parts[0] * 60 + parts[1];
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
  return null;
}

function seekVideo(timestamp) {
  /** Seek the video player to a timestamp string */
  const player = document.getElementById('video-player');
  if (!player) return;
  const secs = parseTimestamp(timestamp);
  if (secs !== null) {
    player.currentTime = secs;
    player.scrollIntoView({ behavior: 'smooth', block: 'center' });
    showToast(`Jumped to ${timestamp}`, 'success', 2500);
  }
}

function autoResizeTextarea(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 120) + 'px';
}

// ── Question Type Badge ────────────────────────────────────────────────────
function getTypeBadgeHTML(qtype) {
  const types = {
    summary:   { icon: '📋', label: 'Summary',   color: 'hsl(252,90%,75%)', bg: 'hsla(252,90%,68%,0.15)' },
    content:   { icon: '💬', label: 'Content',   color: 'hsl(192,90%,60%)', bg: 'hsla(192,90%,55%,0.15)' },
    visual:    { icon: '👁️', label: 'Visual',    color: 'hsl(280,80%,72%)', bg: 'hsla(280,80%,65%,0.15)' },
    timestamp: { icon: '⏱️', label: 'Timestamp', color: 'hsl(40,95%,65%)',  bg: 'hsla(40,95%,58%,0.15)'  },
  };
  const t = types[qtype] || types.content;
  return `<span class="answer-type-badge" style="background:${t.bg};color:${t.color};">
    ${t.icon} ${t.label}
  </span>`;
}

// ── Add message to chat ────────────────────────────────────────────────────
function appendMessage(question, answer, qtype, timestamp) {
  const container = document.getElementById('chat-messages');
  if (!container) return;

  // Remove empty state
  const empty = document.getElementById('chat-empty');
  if (empty) empty.remove();

  const timestampHTML = timestamp
    ? `<div><span class="timestamp-link" onclick="seekVideo('${timestamp}')">⏱ Jump to ${timestamp}</span></div>`
    : '';

  const row = document.createElement('div');
  row.className = 'message-row';
  row.innerHTML = `
    <div class="message-question">
      <div class="bubble">${escapeHtml(question)}</div>
    </div>
    <div class="message-answer">
      <div class="answer-meta">${getTypeBadgeHTML(qtype)}</div>
      <div class="answer-bubble">${formatAnswer(answer)}</div>
      ${timestampHTML}
    </div>`;

  container.appendChild(row);
  container.scrollTop = container.scrollHeight;
}

function escapeHtml(str) {
  const d = document.createElement('div');
  d.textContent = str;
  return d.innerHTML;
}

function formatAnswer(text) {
  /** Basic markdown: bold, line breaks */
  return escapeHtml(text)
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\[(\d+:\d{2}(?::\d{2})?)\]/g,
      '<span class="timestamp-link" onclick="seekVideo(\'$1\')">⏱ $1</span>')
    .replace(/\n/g, '<br>');
}

function showTypingIndicator() {
  const container = document.getElementById('chat-messages');
  if (!container) return;
  const ind = document.createElement('div');
  ind.id = 'typing-indicator';
  ind.className = 'message-answer';
  ind.innerHTML = `<div class="typing-indicator">
    <div class="typing-dot"></div>
    <div class="typing-dot"></div>
    <div class="typing-dot"></div>
  </div>`;
  container.appendChild(ind);
  container.scrollTop = container.scrollHeight;
}

function removeTypingIndicator() {
  const ind = document.getElementById('typing-indicator');
  if (ind) ind.remove();
}

function fillQuestion(text) {
  const input = document.getElementById('chat-input');
  if (input) {
    input.value = text;
    autoResizeTextarea(input);
    input.focus();
  }
}

// ── Send Question ──────────────────────────────────────────────────────────
async function sendQuestion() {
  const input = document.getElementById('chat-input');
  const sendBtn = document.getElementById('chat-send-btn');
  if (!input || !sendBtn) return;

  const question = input.value.trim();
  if (!question) return;

  const videoId = document.body.dataset.videoId;
  if (!videoId) return;

  // Optimistically show question
  appendMessage(question, '', 'content', null);

  input.value = '';
  autoResizeTextarea(input);
  sendBtn.disabled = true;
  input.disabled = true;

  showTypingIndicator();

  try {
    const resp = await fetch(`/ask/${videoId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    });

    const data = await resp.json();
    removeTypingIndicator();

    if (!resp.ok) {
      showToast(data.error || 'Failed to get answer', 'error');
      // Remove the optimistic question bubble
      const rows = document.querySelectorAll('.message-row');
      if (rows.length) rows[rows.length - 1].remove();
      return;
    }

    // Replace empty answer bubble
    const rows = document.querySelectorAll('.message-row');
    const lastRow = rows[rows.length - 1];
    if (lastRow) {
      const answerDiv = lastRow.querySelector('.message-answer');
      if (answerDiv) {
        const tsHTML = data.timestamp
          ? `<div><span class="timestamp-link" onclick="seekVideo('${data.timestamp}')">⏱ Jump to ${data.timestamp}</span></div>`
          : '';
        answerDiv.innerHTML = `
          <div class="answer-meta">${getTypeBadgeHTML(data.question_type)}</div>
          <div class="answer-bubble">${formatAnswer(data.answer)}</div>
          ${tsHTML}`;
      }
    }

  } catch (err) {
    removeTypingIndicator();
    showToast('Network error. Please try again.', 'error');
    console.error(err);
  } finally {
    sendBtn.disabled = false;
    input.disabled = false;
    input.focus();
  }
}

// ── Progress Polling ───────────────────────────────────────────────────────
const STEP_ORDER = [
  'extracting_audio', 'transcribing', 'summarizing',
  'extracting_frames', 'ready'
];

function updateProgressUI(status, progress, label, stepContainer = null) {
  // Update progress bar
  const bar = document.getElementById('progress-bar') ||
               document.getElementById('overlay-progress-bar');
  if (bar) bar.style.width = Math.max(progress, 0) + '%';

  // Update label
  const lbl = document.getElementById('progress-label') ||
               document.getElementById('overlay-progress-label');
  if (lbl) lbl.textContent = label;

  // Update pct display (index page only)
  const pct = document.getElementById('progress-pct');
  if (pct && progress >= 0) pct.textContent = progress + '%';

  // Update step indicators
  const steps = (stepContainer || document).querySelectorAll('[data-step]');
  const currentIdx = STEP_ORDER.indexOf(status);

  steps.forEach(step => {
    const s = step.dataset.step;
    const idx = STEP_ORDER.indexOf(s);
    step.classList.remove('active', 'done');
    if (idx < currentIdx) step.classList.add('done');
    else if (idx === currentIdx) step.classList.add('active');
  });
}

function pollStatus(videoId, onComplete, onError, stepContainer = null) {
  const interval = setInterval(async () => {
    try {
      const resp = await fetch(`/status/${videoId}`);
      if (!resp.ok) throw new Error('Status fetch failed');
      const data = await resp.json();

      updateProgressUI(data.status, data.progress, data.label, stepContainer);

      if (data.status === 'ready') {
        clearInterval(interval);
        if (onComplete) onComplete(data);
      } else if (data.status === 'error') {
        clearInterval(interval);
        if (onError) onError(data);
      }
    } catch (e) {
      console.warn('[Poll] Error:', e);
    }
  }, 2000);

  return interval;
}

// ── Regenerate Summary ─────────────────────────────────────────────────────
async function regenerateSummary(videoId) {
  const btn = document.getElementById('regen-btn');
  if (btn) {
    btn.disabled = true;
    btn.textContent = 'Generating...';
  }

  showToast('Generating AI summary... this may take 10-20 seconds', 'info', 8000);

  try {
    const resp = await fetch(`/regenerate/${videoId}`, { method: 'POST' });
    const data = await resp.json();

    if (!resp.ok) {
      showToast(data.error || 'Failed to generate summary', 'error');
      if (btn) { btn.disabled = false; btn.textContent = '✨ Generate Summary Now'; }
      return;
    }

    // Live-update the summary panel without page reload
    const missingDiv = document.getElementById('summary-missing');
    const summaryBody = document.getElementById('summary-body');
    if (missingDiv && summaryBody) {
      missingDiv.remove();
      const p = document.createElement('p');
      p.id = 'summary-text';
      p.className = 'summary-text';
      p.textContent = data.summary;
      summaryBody.appendChild(p);
    }

    // Show topics card
    if (data.key_topics && data.key_topics.length) {
      const topicsCard = document.getElementById('topics-card');
      const topicsList = document.getElementById('topics-list');
      if (topicsCard && topicsList) {
        topicsList.innerHTML = data.key_topics
          .map(t => `<span class="topic-chip">${t}</span>`).join('');
        topicsCard.style.display = '';
      }
    }

    // Show entities card
    if (data.key_entities && data.key_entities.length) {
      const entCard = document.getElementById('entities-card');
      const entList = document.getElementById('entities-list');
      if (entCard && entList) {
        entList.innerHTML = data.key_entities
          .map(e => `<span class="entity-chip">${e}</span>`).join('');
        entCard.style.display = '';
      }
    }

    showToast('Summary generated successfully!', 'success');
  } catch (err) {
    showToast('Network error. Please try again.', 'error');
    if (btn) { btn.disabled = false; btn.textContent = '✨ Generate Summary Now'; }
    console.error(err);
  }
}

// ── Delete Video ───────────────────────────────────────────────────────────
async function deleteVideo(videoId) {
  if (!confirm('Delete this video and all its analysis data?')) return;
  try {
    const resp = await fetch(`/delete/${videoId}`, { method: 'DELETE' });
    if (resp.ok) {
      showToast('Video deleted', 'success');
      setTimeout(() => { window.location.href = '/'; }, 1000);
    } else {
      showToast('Failed to delete video', 'error');
    }
  } catch (e) {
    showToast('Network error', 'error');
  }
}

// ── INDEX PAGE INIT ────────────────────────────────────────────────────────
function initUploadPage() {
  const zone = document.getElementById('upload-zone');
  const fileInput = document.getElementById('file-input');
  const progressCard = document.getElementById('upload-progress-card');

  if (!zone || !fileInput) return;

  // Click to open file picker
  zone.addEventListener('click', () => fileInput.click());

  // Drag & Drop
  zone.addEventListener('dragover', e => {
    e.preventDefault();
    zone.classList.add('drag-over');
  });
  zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
  zone.addEventListener('drop', e => {
    e.preventDefault();
    zone.classList.remove('drag-over');
    const file = e.dataTransfer.files[0];
    if (file) handleFileUpload(file);
  });

  fileInput.addEventListener('change', () => {
    if (fileInput.files[0]) handleFileUpload(fileInput.files[0]);
  });

  async function handleFileUpload(file) {
    // Validate extension
    const ext = file.name.split('.').pop().toLowerCase();
    const allowed = ['mp4', 'mov', 'avi', 'mkv', 'webm', 'm4v'];
    if (!allowed.includes(ext)) {
      showToast(`Unsupported format: .${ext}`, 'error');
      return;
    }

    // Show progress card
    document.getElementById('progress-filename').textContent = file.name;
    progressCard.classList.add('visible');
    zone.style.opacity = '0.5';
    zone.style.pointerEvents = 'none';

    updateProgressUI('queued', 0, 'Uploading…');

    const formData = new FormData();
    formData.append('video', file);

    try {
      const resp = await fetch('/upload', { method: 'POST', body: formData });
      const data = await resp.json();

      if (!resp.ok) {
        showToast(data.error || 'Upload failed', 'error');
        progressCard.classList.remove('visible');
        zone.style.opacity = '';
        zone.style.pointerEvents = '';
        return;
      }

      showToast('Upload complete! Processing started…', 'success');
      updateProgressUI(data.status, 5, 'Starting pipeline…');

      // Poll until complete
      pollStatus(
        data.video_id,
        () => {
          showToast('✨ Analysis complete! Redirecting…', 'success');
          setTimeout(() => {
            window.location.href = `/analysis/${data.video_id}`;
          }, 1200);
        },
        (d) => {
          showToast('Processing failed: ' + (d.error || 'Unknown error'), 'error');
          progressCard.classList.remove('visible');
          zone.style.opacity = '';
          zone.style.pointerEvents = '';
        }
      );

    } catch (err) {
      showToast('Upload failed. Check your connection.', 'error');
      console.error(err);
      progressCard.classList.remove('visible');
      zone.style.opacity = '';
      zone.style.pointerEvents = '';
    }
  }
}

// ── ANALYSIS PAGE INIT ────────────────────────────────────────────────────
function initAnalysisPage() {
  const videoId   = document.body.dataset.videoId;
  const status    = document.body.dataset.videoStatus;
  const readyVal  = document.body.dataset.statusReady;
  const errorVal  = document.body.dataset.statusError;

  // Auto-resize chat input
  const chatInput = document.getElementById('chat-input');
  if (chatInput) {
    chatInput.addEventListener('input', () => autoResizeTextarea(chatInput));
    chatInput.addEventListener('keydown', e => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendQuestion();
      }
    });
  }

  // Scroll chat to bottom
  const chatMsgs = document.getElementById('chat-messages');
  if (chatMsgs) chatMsgs.scrollTop = chatMsgs.scrollHeight;

  // If still processing, poll for status and flip to analysis content when done
  if (status !== readyVal && status !== errorVal) {
    const overlay = document.getElementById('processing-overlay');
    const content = document.getElementById('analysis-content');

    pollStatus(
      videoId,
      () => {
        // Flip view
        if (overlay) overlay.classList.remove('visible');
        if (content) content.style.display = '';
        showToast('✨ Analysis complete!', 'success');
      },
      (d) => {
        if (overlay) {
          overlay.innerHTML = `
            <div style="font-size:60px">❌</div>
            <div>
              <h2 style="color:var(--accent-red);font-size:22px;margin-bottom:8px;">Processing Failed</h2>
              <p style="color:var(--text-secondary);max-width:480px;text-align:center;">
                ${d.error || 'An unexpected error occurred.'}
              </p>
            </div>
            <a href="/" class="btn btn-primary">← Back to Upload</a>`;
          overlay.classList.add('visible');
        }
        showToast('Processing failed', 'error');
      }
    );
  }
}

// Expose globally (called from onclick in HTML)
window.seekVideo        = seekVideo;
window.fillQuestion     = fillQuestion;
window.sendQuestion     = sendQuestion;
window.deleteVideo      = deleteVideo;
window.regenerateSummary = regenerateSummary;
