// Interactions purement visuelles : copie d'une reponse, menu sur petit ecran.
document.addEventListener("click", async (event) => {
  const copy = event.target.closest(".md-copy");
  if (copy) {
    const answer = copy.closest(".md-a");
    const sources = [...answer.querySelectorAll(".md-src summary")]
      .map((s) => "- " + [...s.children].map((c) => c.textContent).filter(Boolean).join(", "));
    const text = [answer.querySelector("header")?.innerText, answer.querySelector(".md-body")?.innerText,
      sources.length ? "Sources\n" + sources.join("\n") : ""].filter(Boolean).join("\n\n");
    const label = copy.dataset.label || (copy.dataset.label = copy.textContent);
    try { await navigator.clipboard.writeText(text); copy.textContent = "✓ OK"; }
    catch { copy.textContent = "Ctrl+C"; }
    setTimeout(() => { copy.textContent = label; }, 1600);
    return;
  }
  const menu = event.target.closest(".md-menu");
  const open = document.body.classList.contains("md-open");
  if (menu || (open && (event.target.closest("#md-new") || !event.target.closest("#md-side")))) {
    document.body.classList.toggle("md-open", menu ? !open : false);
    document.querySelector(".md-menu")?.setAttribute("aria-expanded", String(menu ? !open : false));
  }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") document.body.classList.remove("md-open");
});
document.documentElement.lang = "fr";

// Dictee : clic pour parler, clic pour terminer ; le texte est relu avant l'envoi.
const MIC_ICON = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>';
const STOP_ICON = '<svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>';
let recorder = null;

function micState(state, hint) {
  const button = document.querySelector(".md-mic");
  const area = document.querySelector("#md-composer textarea");
  if (button) {
    button.dataset.state = state;
    button.disabled = state === "busy";
    button.innerHTML = state === "rec" ? STOP_ICON : MIC_ICON;
    button.title = button.ariaLabel = state === "rec" ? "Terminer la dictée" : "Dicter";
  }
  if (area) area.placeholder = hint || "Code, composant ou symptôme";
}

function addText(text) {
  const area = document.querySelector("#md-composer textarea");
  if (!area) return;
  area.value = [area.value.trim(), text].filter(Boolean).join(" ");
  area.dispatchEvent(new Event("input", { bubbles: true }));
  area.focus();
}

async function dictate() {
  if (recorder) { recorder.stop(); return; }
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
  catch { micState("idle", "Micro refusé : autorisez-le dans le navigateur"); return; }
  const chunks = [];
  const current = recorder = new MediaRecorder(stream);
  const limit = setTimeout(() => current.state === "recording" && current.stop(), 60000);
  current.ondataavailable = (event) => chunks.push(event.data);
  current.onstop = async () => {
    clearTimeout(limit);
    stream.getTracks().forEach((track) => track.stop());
    recorder = null;
    micState("busy", "Transcription…");
    try {
      const type = current.mimeType || "audio/webm";
      const reply = await fetch("/md-transcribe", { method: "POST", headers: { "Content-Type": type }, body: new Blob(chunks, { type }) });
      if (!reply.ok) throw new Error(reply.status);
      const { text } = await reply.json();
      micState("idle", text ? "" : "Rien entendu, réessayez");
      if (text) addText(text);
    } catch { micState("idle", "Transcription impossible, réessayez"); }
  };
  current.start();
  micState("rec", "Parlez, puis cliquez pour terminer");
}

function placeMic() {
  const send = document.querySelector("#md-composer .submit-button");
  if (!send || send.parentElement.querySelector(".md-mic")) return;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "md-mic";
  button.addEventListener("click", dictate);
  send.before(button);
  micState(recorder ? "rec" : "idle");
}
new MutationObserver(placeMic).observe(document.documentElement, { childList: true, subtree: true });
placeMic();
