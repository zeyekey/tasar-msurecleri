// Shared script for the demo site. Server data is rendered with textContent only
// (never innerHTML). Nothing the user enters about the document is stored; only the
// display preference (text size, contrast) is kept in this browser.
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);

  function el(tag, props = {}, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else n.setAttribute(k, v);
    }
    for (const k of kids) if (k) n.append(typeof k === "string" ? document.createTextNode(k) : k);
    return n;
  }
  const postJson = (path, body) =>
    fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];
  const DAYS = ["Pazar", "Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi"];
  // The browser shows <input type="date"> in its own locale (e.g. 07/13/2026). Echo the
  // chosen day in Turkish words under each field so day and month cannot be confused.
  function echoDates() {
    for (const id of ["event_date", "issue_date", "read_date"]) {
      const input = $(id), out = $(id + "_echo");
      if (!input || !out) continue;
      if (!input.value || input.disabled) { out.textContent = ""; continue; }
      const [y, m, d] = input.value.split("-").map(Number);
      const wd = new Date(Date.UTC(y, m - 1, d)).getUTCDay();
      out.textContent = `Seçtiğiniz tarih: ${d} ${MONTHS[m - 1]} ${y}, ${DAYS[wd]}`;
    }
  }
  document.addEventListener("input", (e) => { if (e.target.type === "date") echoDates(); });
  document.addEventListener("change", (e) => { if (e.target.type === "date" || e.target.id === "no_event") echoDates(); });
  // "2026-12-22" -> "22 Aralık 2026": read naturally instead of digit by digit.
  const spokenDate = (isoDate) => {
    const [y, m, d] = isoDate.split("-").map(Number);
    return `${d} ${MONTHS[m - 1]} ${y}`;
  };
  const iso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);

  // ?today=YYYY-MM-DD and ?demo are carried to the other page, so switching pages during a
  // usability test or a presentation keeps the fixed date and the presenter panel.
  const params = new URLSearchParams(location.search);
  const kept = new URLSearchParams();
  if (/^\d{4}-\d{2}-\d{2}$/.test(params.get("today") || "")) kept.set("today", params.get("today"));
  if (params.has("demo")) kept.set("demo", "");
  const keptQuery = kept.toString().replace(/=(&|$)/g, "$1");
  const local = (path) => (keptQuery ? `${path}?${keptQuery}` : path);
  for (const a of document.querySelectorAll('a[href^="/"]')) a.setAttribute("href", local(a.getAttribute("href")));

  // ================================================= reading preferences (FOG-02)
  const SIZES = [["m", "Normal", "1.1rem"], ["l", "Büyük", "1.45rem"], ["xl", "Çok büyük", "1.8rem"]];
  const AGE_TO_SIZE = { "18-39": "m", "40-59": "l", "60+": "xl", none: "m" };
  const prefs = (() => {
    try { return { size: "m", contrast: false, ...JSON.parse(localStorage.getItem("prefs") || "{}") }; }
    catch { return { size: "m", contrast: false }; }
  })();
  function applyPrefs() {
    // Text size is set on <html> because every rem size is relative to the root font size.
    document.documentElement.classList.remove("size-l", "size-xl");
    if (prefs.size !== "m") document.documentElement.classList.add("size-" + prefs.size);
    document.body.classList.toggle("contrast", !!prefs.contrast);
    try { localStorage.setItem("prefs", JSON.stringify(prefs)); } catch { /* storage unavailable */ }
  }
  applyPrefs();

  // ================================================= read-aloud voice (FG-13)
  // Browser voices may run on the device or use an online service.
  const hasSpeech = "speechSynthesis" in window;
  function turkishVoices() {
    if (!hasSpeech) return [];
    return speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase().startsWith("tr"));
  }
  function voiceScore(v) {
    const n = v.name.toLowerCase();
    return (n.includes("natural") ? 100 : 0) + (n.includes("online") ? 40 : 0)
      + (n.includes("google") ? 30 : 0) + (v.localService ? 0 : 10);
  }
  function bestVoice() {
    const voices = turkishVoices();
    const chosen = voices.find((v) => v.name === prefs.voice);
    if (chosen) return chosen;
    return voices.sort((a, b) => voiceScore(b) - voiceScore(a))[0] || null;
  }
  function speak(text) {
    if (!hasSpeech || !text) return;
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    const v = bestVoice();
    if (v) u.voice = v;
    u.lang = "tr-TR";
    u.rate = prefs.rate || 0.9;
    u.pitch = 1;
    speechSynthesis.speak(u);
  }

  function buildPrefs(slot) {
    if (!slot) return;
    // Age range: optional, only used here to suggest a text size. Never sent or stored.
    const age = el("fieldset", {}, el("legend", { text: "Yaş aralığınız (isteğe bağlı)" }),
      el("p", { class: "hint", text: "Yalnızca yazı boyutu önermek için soruyoruz. Kaydedilmez, gönderilmez." }));
    const ageRow = el("div", { class: "choices row4" });
    for (const [val, label] of [["18-39", "18–39"], ["40-59", "40–59"], ["60+", "60 ve üzeri"], ["none", "Söylemek istemiyorum"]]) {
      const input = el("input", { type: "radio", name: "age", value: val });
      input.addEventListener("change", () => { prefs.size = AGE_TO_SIZE[val]; syncSize(); applyPrefs(); });
      ageRow.append(el("label", { class: "choice center" }, input, el("span", { text: label })));
    }
    age.append(ageRow);

    const size = el("fieldset", {}, el("legend", { text: "Yazı boyutu" }));
    const sizeRow = el("div", { class: "choices row3" });
    for (const [val, label, px] of SIZES) {
      const input = el("input", { type: "radio", name: "size", value: val });
      input.addEventListener("change", () => { prefs.size = val; applyPrefs(); });
      sizeRow.append(el("label", { class: "choice center" }, input,
        el("span", { class: "sample", style: `font-size:${px}`, text: "Aa" }), el("span", { text: label })));
    }
    size.append(sizeRow);

    const contrastInput = el("input", { type: "checkbox", id: "contrast" });
    contrastInput.checked = !!prefs.contrast;
    contrastInput.addEventListener("change", () => { prefs.contrast = contrastInput.checked; applyPrefs(); });
    const contrast = el("label", { class: "check" }, contrastInput, el("span", { text: "Yüksek kontrast (siyah zemin, sarı yazı)" }));

    const voice = el("details", { class: "more" }, el("summary", { text: "Sesli okuma ayarı" }));
    const voiceBody = el("div");
    voice.append(voiceBody);
    if (!hasSpeech) {
      voiceBody.append(el("p", { class: "hint", text: "Tarayıcınız sesli okumayı desteklemiyor." }));
    } else {
      const select = el("select", { id: "voice", class: "select" });
      const rate = el("select", { id: "rate", class: "select" });
      for (const [val, label] of [["0.8", "Yavaş"], ["0.9", "Normal"], ["1.05", "Hızlı"]]) {
        const o = el("option", { value: val, text: label });
        if (Number(val) === (prefs.rate || 0.9)) o.selected = true;
        rate.append(o);
      }
      const fill = () => {
        const voices = turkishVoices().sort((a, b) => voiceScore(b) - voiceScore(a));
        const current = bestVoice();
        select.replaceChildren(...voices.map((v) => {
          const o = el("option", { value: v.name, text: v.name.replace(/^Microsoft /, "") });
          if (current && v.name === current.name) o.selected = true;
          return o;
        }));
        if (!voices.length) select.append(el("option", { value: "", text: "Türkçe ses bulunamadı" }));
      };
      fill();
      speechSynthesis.addEventListener("voiceschanged", fill);
      select.addEventListener("change", () => { prefs.voice = select.value; applyPrefs(); });
      rate.addEventListener("change", () => { prefs.rate = Number(rate.value); applyPrefs(); });
      const test = el("button", { class: "btn secondary", type: "button", text: "Dinle" });
      test.onclick = () => speak("Merhaba. Belgenizdeki süreyi birlikte bulalım. Son gün, yirmi iki Aralık.");
      voiceBody.append(
        el("p", { class: "hint", text: "Bazı sesler metni çevrim içi bir hizmete gönderebilir. Demo için kurgusal belge kullanın." }),
        el("div", { class: "voice-row" },
          el("label", { class: "sr", for: "voice", text: "Ses" }), select,
          el("label", { class: "sr", for: "rate", text: "Hız" }), rate, test));
    }

    slot.replaceChildren(age, size, contrast, voice);
    function syncSize() { sizeRow.querySelectorAll("input").forEach((i) => { i.checked = i.value === prefs.size; }); }
    syncSize();
  }
  buildPrefs($("prefs-slot"));

  // ================================================= legal aid contact (FG-12)
  function aidContact(aid) {
    const box = el("div");
    box.append(el("p", {}, el("b", { text: aid.name })));
    if (aid.location) box.append(el("p", {}, el("b", { text: "Büro yeri: " }), aid.location));
    if (aid.address) box.append(el("p", {}, el("b", { text: "Baro adresi: " }), aid.address));
    if (aid.phone) box.append(el("p", {}, el("b", { text: "Büro telefonu: " }),
      el("a", { href: "tel:" + aid.phone.replace(/\s/g, ""), text: aid.phone })));
    if (aid.email) box.append(el("p", {}, el("b", { text: "Büro e-postası: " }),
      el("a", { href: "mailto:" + aid.email, text: aid.email })));
    if (aid.url) box.append(el("p", {}, el("a", { href: aid.url, target: "_blank", rel: "noopener", text: "Baronun Adli Yardım Bürosu sayfası" })));
    return box;
  }
  if ($("aid-contact")) {
    fetch("/api/legal-aid").then((r) => r.json())
      .then((aid) => $("aid-contact").replaceChildren(aid.name ? aidContact(aid) : el("p", { text: "Bilgi bulunamadı." })))
      .catch(() => $("aid-contact").replaceChildren(el("p", { text: "Bilgiler yüklenemedi." })));
  }

  // Legal aid page: header button opens the preference card.
  const prefsCard = $("prefs-card");
  if (prefsCard) {
    $("open-prefs").onclick = () => { prefsCard.hidden = false; prefsCard.scrollIntoView({ behavior: "smooth" }); };
    $("close-prefs").onclick = () => { prefsCard.hidden = true; };
  }

  // ================================================= calculator page
  const form = $("step2");
  if (!form) return;

  function show(step) {
    for (const n of [1, 2, 3]) {
      $("step" + n).hidden = n !== step;
      $("s" + n).classList.toggle("on", n === step);
      $("s" + n).classList.toggle("done", n < step);
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  $("open-prefs").onclick = () => show(1);
  $("go2").onclick = () => show(2);
  $("back1").onclick = () => show(1);
  $("edit").onclick = () => show(2);
  $("restart").onclick = () => { resetForm(); show(2); };

  const methodText = {
    STANDARD: ["Belge size hangi gün teslim edildi?", "Size veya evdeki birine verildiği gün."],
    ELECTRONIC: ["Belge e-Tebligat adresinize hangi gün geldi?", "Geldiği gün; açtığınız gün değil."],
    DOOR_AFFIX: ["İhbarname kapıya hangi gün yapıştırıldı?", "İhbarnamede yazan gün; muhtardan aldığınız gün değil."],
    UNKNOWN: ["Hangi tarihte?", "Belgenin nasıl ulaştığı belli değilse son gün hesaplanmaz."],
  };
  let extractionIssue = null;
  let documentPeriodDays = null;
  let aiAnswer = null;
  let revision = 0;
  let pendingUpload = null;

  function invalidateConfirmation() {
    revision++;
    if ($("confirmed").checked) $("review-changes").hidden = false;
    $("confirmed").checked = false;
    yearReconfirmed = sameDayConfirmed = false;
    isExample = false;
  }

  function updateMethod() {
    const m = form.notification_method.value;
    const [label, hint] = methodText[m] || ["Hangi tarihte?", "Önce belgenin nasıl ulaştığını seçin."];
    $("event_label").textContent = label;
    $("event_hint").textContent = hint;
    $("read_wrap").hidden = m !== "ELECTRONIC";
    // SG-UYR-06: only a court judgment can be final or heard during the judicial recess.
    $("excluded-civil-wrap").hidden = form.document_type.value !== "CIVIL_JUDGMENT";
  }
  // A confirmed date belongs to a particular service method. A switch from
  // delivery to electronic arrival (or vice versa) must not reuse that date.
  form.addEventListener("input", (e) => {
    if (e.target.type === "date") invalidateConfirmation();
  });
  form.addEventListener("change", (e) => {
    const t = e.target;
    if (t.id === "confirmed") {
      $("review-changes").hidden = true;
      revision++;
      return;
    }
    if (t.id === "ocr-consent" || t.id === "ai-consent" || t.id === "doc-file") return;
    invalidateConfirmation();
    if (t.name === "notification_method") {
      $("event_date").value = $("read_date").value = "";
      $("src_event_date").hidden = $("src_read_date").hidden = true;
      $("no_event").checked = $("event_date").disabled = false;
      updateMethod();
      echoDates();
    }
    if (t.name === "document_type") updateMethod();
    if (t.id === "no_event") $("event_date").disabled = t.checked;
  });
  $("today").addEventListener("input", () => {
    invalidateConfirmation();
    if (!$("step3").hidden) show(2);
  });
  function resetForm() {
    if (pendingUpload) pendingUpload.abort();
    pendingUpload = null;
    $("calculate").disabled = false;
    revision++;
    yearReconfirmed = sameDayConfirmed = false;
    extractionIssue = documentPeriodDays = null;
    $("review-changes").hidden = true;
    form.reset();
    $("doc-file").disabled = true;
    $("clear-upload").hidden = true;
    $("file-label").setAttribute("aria-disabled", "true");
    form.querySelector("details.more").open = false;
    $("event_date").disabled = false;
    isExample = false;
    clearSources();
    updateMethod();
    echoDates();
  }

  // ?today=YYYY-MM-DD fixes "today" without the presenter panel, so the usability test can
  // use fixed fictional documents on any day.
  $("today").value = kept.get("today") || iso(new Date());
  let yearReconfirmed = false;
  let sameDayConfirmed = false;
  let isExample = false;

  function payload() {
    return {
      document_type: form.document_type.value || "UNKNOWN",
      notification_method: form.notification_method.value || "UNKNOWN",
      event_date: $("no_event").checked ? null : ($("event_date").value || null),
      issue_date: $("issue_date").value || null,
      read_date: $("read_wrap").hidden ? null : ($("read_date").value || null),
      user_confirmed: $("confirmed").checked,
      extraction_issue: extractionIssue,
      document_period_days: documentPeriodDays,
      year_reconfirmed: yearReconfirmed,
      same_day_confirmed: sameDayConfirmed,
      irregular_notification_suspected: $("irregular").checked,
      user_asks_strategy: $("strategy").checked,
      excluded_civil_case: form.document_type.value === "CIVIL_JUDGMENT" && $("excluded-civil").checked,
      today: $("today").value || null,
    };
  }

  async function calculate() {
    if (pendingUpload) return;
    const requestRevision = ++revision;
    try {
      const res = await postJson("/api/calculate", payload());
      const data = await res.json();
      if (requestRevision !== revision) return;
      if (res.ok) render(data); else renderMessage("NEEDS_INPUT", "Bir sorun oluştu", data.error || "İstek işlenemedi.");
    } catch {
      if (requestRevision !== revision) return;
      renderMessage("NEEDS_INPUT", "Sunucuya ulaşılamadı", "Uygulamanın çalıştığından emin olun.");
    }
    show(3);
  }
  form.addEventListener("submit", (e) => { e.preventDefault(); calculate(); });

  // ------------------------------------------------- example case (fictional)
  // A general payment order delivered the day before "today": always gives a working result.
  // "today" is left as it is, so a date fixed with ?today= or the presenter panel survives.
  function loadExample() {
    resetForm();
    const yesterday = new Date(($("today").value || iso(new Date())) + "T12:00:00");
    yesterday.setDate(yesterday.getDate() - 1);
    form.document_type.value = "GENERAL_PAYMENT_ORDER";
    form.notification_method.value = "STANDARD";
    updateMethod();
    $("event_date").value = iso(yesterday);
    echoDates();
    $("confirmed").checked = true;
    isExample = true;
    calculate();
  }
  for (const slotId of ["example-1", "example-2"]) {
    const slot = $(slotId);
    if (slot) slot.onclick = loadExample;
  }

  // ------------------------------------------------- document upload (OCR)
  // The file is sent once to /api/extract, read in memory on the server and discarded.
  // The answer only pre-fills the form: the user still checks every field and ticks the
  // confirmation before anything is calculated (FG-07).
  const DOC_LABELS = {
    GENERAL_PAYMENT_ORDER: "Ödeme emri", BILL_PAYMENT_ORDER: "Kambiyo ödeme emri",
    CIVIL_JUDGMENT: "Mahkeme kararı", OUT_OF_SCOPE: "Başka bir belge", UNKNOWN: "Belirlenemedi",
  };
  const METHOD_LABELS = { STANDARD: "Elden teslim", ELECTRONIC: "e-Tebligat", DOOR_AFFIX: "Kapıya yapıştırma" };
  const SRC_IDS = ["src_document_type", "src_notification_method", "src_event_date", "src_issue_date", "src_read_date"];
  const trDate = (isoDate) => isoDate.split("-").reverse().join(".");

  function clearSources() {
    for (const id of SRC_IDS) { const n = $(id); if (n) { n.hidden = true; n.replaceChildren(); } }
    const st = $("upload-status"); if (st) st.replaceChildren();
    $("ai-box").hidden = true;
    $("ai-box").replaceChildren();
    aiAnswer = null;
  }
  function showSource(id, cand, shown) {
    const n = $(id);
    if (!n || !cand) return;
    n.hidden = false;
    n.className = "from-doc" + (cand.certain ? "" : " uncertain");
    n.replaceChildren(
      el("b", { text: cand.certain ? "Belgeden okundu: " : "Emin olamadık, lütfen kontrol edin: " }),
      shown ? `${shown} · ` : "",
      cand.source_line ? el("q", { text: cand.source_line }) : "");
  }
  function uploadStatus(kind, ...parts) {
    $("upload-status").className = "upload-status " + kind;
    $("upload-status").replaceChildren(...parts.map((p) => (typeof p === "string" ? el("p", { text: p }) : p)));
  }

  // Plain-language text from the language model. It is only shown: no form field and no
  // calculation uses it (SG-SÜR-01). Step 2 says that it is ready; the result page shows it.
  function showExplanation(ai) {
    if (!ai) return;
    aiAnswer = ai.status === "ok" ? ai : null;
    const box = $("ai-box");
    box.hidden = false;
    box.className = "note info";
    box.replaceChildren(el("p", { text: aiAnswer
      ? "Sade açıklama hazır. Bilgileri onaylayınca sonuç sayfasında göreceksiniz."
      : "Sade açıklama hazırlanamadı. Bu, bilgilerinizi ve son gün hesabını etkilemez." }));
  }
  function explanationCard() {
    return el("section", { class: "ai-card", "aria-label": "Belge ne diyor? Yapay zekâ açıklaması" },
      el("h3", {}, "Belge ne diyor? ", el("span", { class: "ai-tag", text: "Yapay zekâ açıklaması" })),
      el("p", { class: "ai-text", text: aiAnswer.explanation }),
      el("p", { class: "ai-source" }, "Belgedeki dayanak: ", el("q", { text: aiAnswer.source_sentence })),
      el("p", { class: "hint", text: "Bu açıklama hata içerebilir; belgenizle karşılaştırın. Son günü yapay zekâ hesaplamaz." }));
  }

  function applyExtraction(x) {
    resetForm();
    $("clear-upload").hidden = false;
    extractionIssue = x.extraction_issue || null;
    documentPeriodDays = x.document_period_days ?? null;
    if (x.document_type && x.document_type.value !== "UNKNOWN") form.document_type.value = x.document_type.value;
    if (x.notification_method) form.notification_method.value = x.notification_method.value;
    updateMethod();
    if (x.event_date?.certain) $("event_date").value = x.event_date.value;
    if (x.issue_date) $("issue_date").value = x.issue_date.value;
    if (x.read_date) $("read_date").value = x.read_date.value;
    if (x.read_date) form.querySelector("details.more").open = true;
    echoDates();

    if (x.document_type) showSource("src_document_type", x.document_type, DOC_LABELS[x.document_type.value]);
    if (x.notification_method) showSource("src_notification_method", x.notification_method, METHOD_LABELS[x.notification_method.value]);
    if (x.event_date) showSource("src_event_date", x.event_date, trDate(x.event_date.value));
    if (x.issue_date) showSource("src_issue_date", x.issue_date, trDate(x.issue_date.value));
    if (x.read_date) showSource("src_read_date", x.read_date, trDate(x.read_date.value));

    showExplanation(x.ai);
    if (extractionIssue) {
      uploadStatus("warn", extractionIssue === "OUT_OF_SCOPE"
        ? "Bu belge desteklenen türlerin dışında. Son gün hesaplanmayacak."
        : "Belgede birbiriyle çelişen bilgiler bulundu. Son gün hesaplanmayacak.",
        "Belgeyi bir avukatla kontrol edin veya daha net bir kopya yükleyin.");
      return;
    }
    const notes = [];
    if (x.unreadable.length) {
      uploadStatus("warn", "Fotoğraf yeterince net okunamadı. Daha aydınlık bir yerde, belgeyi düz tutarak yeniden çekin ya da bilgileri aşağıya kendiniz girin.");
      return;
    }
    if (x.period_expression) notes.push(el("p", {}, "Belgede yazan süre: ", el("q", { text: x.period_expression.source_line })));
    if (x.event_date && !x.event_date.certain) notes.push("Tarih güvenilir biçimde okunamadı. Belgenizde kontrol ederek kendiniz girin.");
    if (!x.event_date) notes.push("Belgede tebliğ tarihi bulunamadı. Düzenleme tarihi süreyi başlatmaz; tebliğ tarihini biliyorsanız aşağıya girin.");
    if (x.unlabeled_dates.length) {
      notes.push(`Belgede ne olduğu belli olmayan tarihler de var (${x.unlabeled_dates.map((c) => trDate(c.value)).join(", ")}); bunları otomatik kullanmadık.`);
    }
    notes.push("Lütfen aşağıdaki her alanı belgenizle karşılaştırın ve onay kutusunu işaretleyin.");
    uploadStatus(x.event_date?.certain ? "ok" : "warn", el("p", {}, el("b", { text: "Belge okundu. " }), x.text_source === "pdf_text" ? "PDF metninden alındı." : "Fotoğraftan okundu."), ...notes);
  }

  async function uploadDocument(file) {
    if (!file || !$("ocr-consent").checked) return;
    // resetForm() clears the boxes, so read the second consent first.
    const ai = !$("ai-wrap").hidden && $("ai-consent").checked ? "&ai=1" : "";
    // Discard stale fields before reading another document, even if it fails.
    resetForm();
    if (file.size > 10 * 1024 * 1024) { uploadStatus("warn", "Dosya 10 MB'tan büyük. Daha küçük bir fotoğraf deneyin."); return; }
    const controller = new AbortController();
    pendingUpload = controller;
    const uploadRevision = revision;
    $("calculate").disabled = true;
    uploadStatus("busy", "Belge okunuyor…");
    try {
      const res = await fetch("/api/extract?consent=1" + ai, { method: "POST", signal: controller.signal, body: file, headers: { "Content-Type": "application/octet-stream" } });
      const data = await res.json().catch(() => ({}));
      if (controller.signal.aborted) return;
      if (uploadRevision !== revision) {
        uploadStatus("warn", "Elle girdiğiniz bilgileri koruduk. Yükleme sonucunu kullanmak için belgeyi tekrar seçin.");
        return;
      }
      pendingUpload = null;
      if (res.ok) applyExtraction(data);
      else if (res.status === 501) uploadStatus("warn", "Bu dosya için fotoğraf okuma desteği gerekiyor. Metni seçilebilen bir PDF yükleyin veya bilgileri elle girin.");
      else if (res.status === 415) uploadStatus("warn", "Bu dosya türü okunamıyor. JPEG, PNG veya PDF yükleyin.");
      else if (res.status === 413) uploadStatus("warn", "Dosya 10 MB'tan büyük.");
      else if (res.status === 429) uploadStatus("warn", "Kısa sürede çok fazla belge yüklendi. Birkaç dakika sonra tekrar deneyin.");
      else uploadStatus("warn", "Belge okunamadı. Bilgileri aşağıya kendiniz girebilirsiniz.");
    } catch {
      if (!controller.signal.aborted) uploadStatus("warn", "Sunucuya ulaşılamadı.");
    } finally {
      if (pendingUpload === controller) pendingUpload = null;
      $("calculate").disabled = !!pendingUpload;
    }
  }

  if ($("upload-box")) {
    fetch("/api/ocr-status").then((r) => r.json()).then((st) => {
      $("upload-box").hidden = !st.available && !st.pdf_text;
      $("ai-wrap").hidden = !st.ai;
      $("ai-consent-text").textContent = "Sade açıklama da istiyorum (isteğe bağlı). Belgenin türünü ve süresini anlatan satırların, "
        + (st.ai_local ? "bu bilgisayarda çalışan dil modeline verilmesini" : "tarih ve numaralar gizlenerek dış bir yapay zekâ servisine gönderilmesini")
        + " kabul ediyorum.";
      if (!st.available && st.pdf_text) {
        $("doc-file").accept = "application/pdf";
        $("upload-label").textContent = "Metin içeren PDF seç";
        $("upload-hint").textContent = "Fotoğraf okuma kapalı. Metni seçilebilen bir PDF yükleyebilir veya bilgileri elle girebilirsiniz. Yalnızca ilk üç sayfa okunur. Kurgusal bir örnek kullanın.";
      }
    }).catch(() => {});
    $("clear-upload").onclick = () => {
      resetForm();
      form.querySelector('input[name="document_type"]').focus();
    };
    $("ocr-consent").addEventListener("change", (e) => {
      $("doc-file").disabled = !e.target.checked;
      $("file-label").setAttribute("aria-disabled", String(!e.target.checked));
    });
    $("doc-file").addEventListener("change", (e) => uploadDocument(e.target.files[0]));
  }

  // ------------------------------------------------- rendering
  const titles = {
    OK: "Son gün",
    NEEDS_INPUT: "Hesap için bilgi eksik",
    NEW_IMAGE_REQUIRED: "Belge okunamadı",
    REFER: "Bu durumda son gün göstermiyoruz",
  };
  const methodLabel = { STANDARD: "elden teslim", ELECTRONIC: "e-Tebligat", DOOR_AFFIX: "kapıya yapıştırma" };
  let speech = "";

  function speakButton() {
    const b = el("button", { class: "btn secondary", type: "button", text: "Sesli oku" });
    if (!hasSpeech) { b.disabled = true; return b; }
    b.onclick = () => speak(speech);
    return b;
  }

  const heads = {
    OK: ["✓", "Son gün hesaplandı"],
    NEEDS_INPUT: ["!", "Hesap için bilgi eksik"],
    NEW_IMAGE_REQUIRED: ["!", "Belge okunamadı"],
    REFER: ["i", "Bu durumda son gün gösterilmiyor"],
  };

  function frame(status, title, dot) {
    const box = $("result");
    box.className = "st-" + status;
    const body = el("div", { class: "result-body" });
    box.replaceChildren(
      el("div", { class: "status-head" }, el("span", { class: "dot", text: dot, "aria-hidden": "true" }),
        el("h2", { text: title + (isExample ? " · kurgusal örnek" : "") })),
      body);
    return { box, body };
  }

  function render(d) {
    const [dot, title] = d.urgent_notice ? ["!", "Son gün hesaplandı · süre çok az"] : heads[d.status] || ["?", d.status];
    const { box, body } = frame(d.status, title, dot);

    if (d.status === "OK") {
      // Urgency colour, always paired with text so it does not rely on colour alone (WCAG 1.4.1).
      const [level, label] = d.days_left >= 7 ? ["green", "Zamanınız var"]
        : d.days_left >= 3 ? ["yellow", "Süre yaklaşıyor"] : ["red", "Süre çok az"];
      box.classList.add("urgency-" + level);
      if (d.urgent_notice) {
        body.append(el("p", { class: "note urgent", role: "alert" }, el("b", { text: "Acil: " }), d.urgent_notice + " ",
          el("a", { href: local("/adli-yardim"), text: "Nasıl başvurulur?" })));
      }
      body.append(
        el("p", { class: "lead", style: "margin-bottom:8px", text: d.message }),
        el("div", { class: "hint", text: "İşlem için son gün" }),
        el("div", { class: "deadline" },
          el("span", { class: "big-date", text: d.last_day.tr }),
          el("span", { class: "days" }, el("span", { class: "urgency-pill", text: label }),
            d.days_left === 0 ? "Bugün" : `${d.days_left} gün kaldı`)),
      );
      if (aiAnswer) body.append(explanationCard());
      const table = el("table", { class: "kv" });
      const rows = [
        ["Fiziksel başvuru", d.office_deadline],
        ["Elektronik başvuru", d.electronic_deadline],
        ["Başvuru yeri", d.rule.authority],
        ["Esas alınan tebliğ", `${d.notification_date.tr} · ${methodLabel[form.notification_method.value] || ""}`],
        ["Dayanak", `${d.rule.legal_basis} · ${d.rule.code} · kural sürümü ${d.rule.version}`],
      ];
      for (const [k, v] of rows) table.append(el("tr", {}, el("th", { scope: "row", text: k }), el("td", { text: v })));
      body.append(table);
      if (d.adjustments.length) {
        const ul = el("ul", { class: "notes" });
        d.adjustments.forEach((a) => ul.append(el("li", { text: a })));
        body.append(ul);
      }
      body.append(el("p", { class: "note warn" }, el("b", { text: "Önemli: " }), d.warning));
      const ics = el("button", { class: "btn green", type: "button", text: "📅 Takvime ekle (.ics)" });
      ics.onclick = downloadIcs;
      body.append(el("div", { class: "buttons" }, ics, speakButton()));
      if (d.legal_aid?.phone) {
        const phone = d.legal_aid.phone;
        body.append(el("p", { class: "note info" },
          el("b", { text: d.legal_aid.name + " " }),
          el("a", { href: "tel:" + phone.replace(/\s/g, ""), text: phone }), " · ",
          el("a", { href: local("/adli-yardim"), text: "Nasıl başvurulur?" })));
      }
      speech = `Son gün ${spokenDate(d.last_day.iso)}. ${d.urgent_notice || d.days_left + " gün kaldı."} ${d.rule.action}. `
        + (d.reasons.includes("HALF_DAY_LAST_DAY") ? "Son gün yarım gün. Adliye ve icra dairesine saat on üçe kadar başvurulabilir. " : "")
        + `Başvuru yeri: ${d.rule.authority}. ${d.warning.replace(/\((\d{2})\.(\d{2})\.(\d{4})\)/g, (m, dd, mm, yy) => spokenDate(`${yy}-${mm}-${dd}`))}`;
    } else {
      body.append(el("p", { style: "margin-top:0", text: d.message }));
      if (aiAnswer) body.append(explanationCard());
      if (d.reasons.includes("SUSPICIOUS_YEAR")) {
        const b = el("button", { class: "btn", type: "button", text: "Yıl doğru, devam et" });
        b.onclick = () => { yearReconfirmed = true; calculate(); };
        body.append(el("div", { class: "buttons" }, b));
      }
      if (d.reasons.includes("SAME_AS_ISSUE_DATE")) {
        const b = el("button", { class: "btn", type: "button", text: "Evet, o gün ulaştı" });
        b.onclick = () => { sameDayConfirmed = true; calculate(); };
        body.append(el("div", { class: "buttons" }, b));
      }
      body.append(el("p", { class: "note info" }, "Avukat tutamıyorsanız baronun Adli Yardım Bürosu ücretsiz destek sağlayabilir. ",
        el("a", { href: local("/adli-yardim"), text: "Nasıl başvurulur?" })));
      body.append(el("div", { class: "buttons" }, speakButton()));
      speech = d.message;
    }
    body.append(el("p", { class: "trace", style: "margin:16px 0 0", text: "Gerekçe kodları: " + d.reasons.join(", ") }));
  }

  function renderMessage(status, title, msg) {
    const { body } = frame(status, title, "!");
    body.append(el("p", { style: "margin-top:0", text: msg }));
  }

  async function downloadIcs() {
    const res = await postJson("/api/ics", payload());
    if (!res.ok) { renderMessage("NEEDS_INPUT", "Hatırlatıcı oluşturulamadı", "Önce geçerli bir son gün hesaplayın."); return; }
    const blob = await res.blob();
    const name = (res.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || "son-gun.ics";
    const a = el("a", { href: URL.createObjectURL(blob), download: name });
    document.body.append(a); a.click(); a.remove();
  }

  // ================================================= presenter tools (?demo)
  if (params.has("demo")) {
    $("demo").hidden = false;
    const scenarios = [
      ["Genel haciz · 1 Aralık", { doc: "GENERAL_PAYMENT_ORDER", m: "STANDARD", ev: "2026-12-01", today: "2026-12-02" }],
      ["Kambiyo · 1 Aralık", { doc: "BILL_PAYMENT_ORDER", m: "STANDARD", ev: "2026-12-01", today: "2026-12-02" }],
      ["T-01 Ödeme emri", { doc: "GENERAL_PAYMENT_ORDER", m: "STANDARD", ev: "2026-12-07", today: "2026-12-08" }],
      ["T-05 e-Tebligat", { doc: "GENERAL_PAYMENT_ORDER", m: "ELECTRONIC", ev: "2026-12-01", rd: "2026-12-03", today: "2026-12-02" }],
      ["T-07 İstinaf + adli tatil", { doc: "CIVIL_JUDGMENT", m: "STANDARD", ev: "2026-07-13", today: "2026-07-14" }],
      ["T-03 Kambiyo + yılbaşı", { doc: "BILL_PAYMENT_ORDER", m: "DOOR_AFFIX", ev: "2026-12-27", today: "2026-12-28" }],
      ["T-21 Tebliğ tarihi yok", { doc: "GENERAL_PAYMENT_ORDER", m: "STANDARD", ev: null, iss: "2026-12-02", today: "2026-12-16" }],
      ["T-30 Süre geçmiş", { doc: "GENERAL_PAYMENT_ORDER", m: "STANDARD", ev: "2026-12-01", today: "2026-12-16" }],
      ["T-26 Kapsam dışı", { doc: "OUT_OF_SCOPE", m: "STANDARD", ev: "2026-12-07", today: "2026-12-08" }],
    ];
    for (const [label, s] of scenarios) {
      const b = el("button", { type: "button", text: label });
      b.onclick = () => {
        resetForm();
        form.document_type.value = s.doc;
        form.notification_method.value = s.m;
        updateMethod();
        $("no_event").checked = !s.ev; $("event_date").disabled = !s.ev;
        $("event_date").value = s.ev || "";
        $("issue_date").value = s.iss || "";
        $("read_date").value = s.rd || "";
        echoDates();
        form.querySelector("details.more").open = !!s.rd;
        $("today").value = s.today;
        show(2);
      };
      $("scenarios").append(b);
    }
  }
})();
