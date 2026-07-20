/* AegisRAG frontend — SSE streaming client (no frameworks, no deps). */

const chat = document.getElementById("chat");
const form = document.getElementById("ask-form");
const input = document.getElementById("query");
const sendBtn = document.getElementById("send");

/* ---------- status bar ---------- */
async function loadStatus() {
  try {
    const r = await fetch("/api/status");
    const s = await r.json();
    document.getElementById("pill-model").textContent = `model: ${s.chat_model}`;
    document.getElementById("pill-kb").textContent =
      `kb: ${s.documents} docs / ${s.chunks} chunks`;
  } catch {
    document.getElementById("pill-model").textContent = "model: offline";
  }
}
loadStatus();

/* ---------- helpers ---------- */
function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function addUserMessage(text) {
  const wrapper = el("div", "message user");
  wrapper.appendChild(el("div", "bubble", text));
  chat.appendChild(wrapper);
  chat.scrollTop = chat.scrollHeight;
}

function addAssistantShell() {
  const wrapper = el("div", "message assistant");
  const bubble = el("div", "bubble");
  const answer = el("div", "answer");
  const cursor = el("span", "cursor", "▍");
  answer.appendChild(cursor);
  bubble.appendChild(answer);
  wrapper.appendChild(bubble);
  chat.appendChild(wrapper);
  chat.scrollTop = chat.scrollHeight;
  return { bubble, answer, cursor };
}

function renderSources(bubble, data) {
  const meta = el("div", "meta");
  meta.appendChild(el("div", "meta-title", "Sources (hybrid retrieval)"));
  if (!data.sources.length) {
    meta.appendChild(el("div", null, "No sufficiently relevant passages found."));
  }
  for (const s of data.sources) {
    const row = el("div", "source");
    row.appendChild(el("span", "n", `[${s.n}]`));
    const path = el("span", "path");
    path.innerHTML = `${s.source} <small>› ${s.section}</small>`;
    row.appendChild(path);
    if (s.matched_bm25) row.appendChild(el("span", "tag", "BM25"));
    const bar = el("span", "simbar");
    const fill = el("i");
    fill.style.width = `${Math.max(4, Math.round(s.cosine * 100))}%`;
    bar.appendChild(fill);
    row.appendChild(bar);
    row.appendChild(el("span", "tag", s.cosine.toFixed(2)));
    meta.appendChild(row);
  }
  const badge = el("span", `badge ${data.confidence}`,
    `confidence: ${data.confidence}` +
    (data.top_similarity ? ` (${data.top_similarity})` : ""));
  meta.appendChild(badge);
  bubble.appendChild(meta);
}

function renderGuard(bubble, data) {
  const meta = el("div", "meta");
  meta.appendChild(el("div", "meta-title", "AegisGuard"));
  if (data.status === "clean") {
    meta.appendChild(el("span", "badge guard-clean", "✓ context clean"));
  } else if (data.status === "blocked") {
    meta.appendChild(el("span", "badge guard-alert", "⛔ query blocked"));
    for (const f of data.findings || []) {
      const q = el("div", "quarantine");
      q.innerHTML = `<code>${f.category}</code> — “${f.excerpt}”`;
      meta.appendChild(q);
    }
  } else if (data.status === "quarantined") {
    meta.appendChild(el("span", "badge guard-alert",
      `⚠ ${data.quarantined.length} chunk(s) quarantined`));
    for (const item of data.quarantined) {
      const q = el("div", "quarantine");
      const cats = item.findings.map(f => f.category).join(", ");
      q.innerHTML =
        `<strong>${item.source}</strong> › ${item.section}<br>` +
        `<code>${cats}</code> — excluded from model context`;
      meta.appendChild(q);
    }
  }
  bubble.appendChild(meta);
}

/* ---------- voice input (on-device STT via Foundry Local) ---------- */
const micBtn = document.getElementById("mic");
const mic = { active: false, ws: null, ctx: null, stream: null, node: null,
              committed: "" };

function floatTo16BitPCM(float32) {
  const out = new Int16Array(float32.length);
  for (let i = 0; i < float32.length; i++) {
    const s = Math.max(-1, Math.min(1, float32[i]));
    out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  return out.buffer;
}

async function startMic() {
  mic.committed = input.value ? input.value.replace(/\s*$/, " ") : "";
  mic.ws = new WebSocket(`ws://${location.host}/api/transcribe`);

  mic.ws.onmessage = (msg) => {
    const data = JSON.parse(msg.data);
    if (data.error) {
      input.placeholder = data.error;
      stopMic();
      return;
    }
    if (data.is_final) {
      if (data.text) mic.committed += data.text.trim() + " ";
      input.value = mic.committed;
    } else {
      input.value = mic.committed + data.text;
    }
  };
  mic.ws.onclose = () => { if (mic.active) stopMic(); };

  await new Promise((resolve, reject) => {
    mic.ws.onopen = resolve;
    mic.ws.onerror = reject;
  });

  mic.stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
  });
  mic.ctx = new AudioContext({ sampleRate: 16000 });
  const source = mic.ctx.createMediaStreamSource(mic.stream);
  mic.node = mic.ctx.createScriptProcessor(4096, 1, 1);
  mic.node.onaudioprocess = (e) => {
    if (mic.ws && mic.ws.readyState === WebSocket.OPEN) {
      mic.ws.send(floatTo16BitPCM(e.inputBuffer.getChannelData(0)));
    }
  };
  const mute = mic.ctx.createGain();
  mute.gain.value = 0;                 // keep the graph alive, no feedback
  source.connect(mic.node);
  mic.node.connect(mute);
  mute.connect(mic.ctx.destination);

  mic.active = true;
  micBtn.classList.add("recording");
  micBtn.textContent = "■";
}

function stopMic() {
  mic.active = false;
  micBtn.classList.remove("recording");
  micBtn.textContent = "🎙";
  if (mic.node) { mic.node.disconnect(); mic.node = null; }
  if (mic.ctx) { mic.ctx.close(); mic.ctx = null; }
  if (mic.stream) {
    mic.stream.getTracks().forEach((t) => t.stop());
    mic.stream = null;
  }
  if (mic.ws) {
    if (mic.ws.readyState === WebSocket.OPEN) mic.ws.close();
    mic.ws = null;
  }
  input.focus();
}

micBtn.addEventListener("click", async () => {
  if (mic.active) { stopMic(); return; }
  micBtn.disabled = true;
  try {
    await startMic();               // first use downloads the STT model
  } catch (err) {
    input.placeholder = `Mic unavailable: ${err.message || err}`;
  } finally {
    micBtn.disabled = false;
  }
});

/* ---------- main ask flow ---------- */
form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const query = input.value.trim();
  if (!query) return;

  addUserMessage(query);
  input.value = "";
  sendBtn.disabled = true;

  const { bubble, answer, cursor } = addAssistantShell();
  let textNode = document.createTextNode("");
  answer.insertBefore(textNode, cursor);

  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      let idx;
      while ((idx = buffer.indexOf("\n\n")) >= 0) {
        const raw = buffer.slice(0, idx).trim();
        buffer = buffer.slice(idx + 2);
        if (!raw.startsWith("data:")) continue;
        const event = JSON.parse(raw.slice(5));

        if (event.type === "token") {
          textNode.data += event.content;
        } else if (event.type === "sources") {
          renderSources(bubble, event);
        } else if (event.type === "guard") {
          renderGuard(bubble, event);
        } else if (event.type === "done") {
          bubble.appendChild(el("div", "timing",
            `${event.verdict} · ${event.elapsed_ms} ms · on-device`));
        }
        chat.scrollTop = chat.scrollHeight;
      }
    }
  } catch (err) {
    textNode.data = `Connection error: ${err.message}`;
  } finally {
    cursor.remove();
    sendBtn.disabled = false;
    input.focus();
  }
});
