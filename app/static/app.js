// 화면 코드. 남이 쓴 글(공지·기사)을 그리므로 innerHTML을 쓰지 않고 textContent로만 넣는다.
const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
try { if (params.get("token")) sessionStorage.setItem("demoToken", params.get("token")); } catch (_) {}
const token = () => { try { return sessionStorage.getItem("demoToken") || ""; } catch (_) { return ""; } };

let state = null, night = null, cursor = 0, current = null, lastEntry = null, autoTimer = null, seq = 0;

async function api(path, opts = {}) {
  const res = await fetch(path, { ...opts, headers: { "Content-Type": "application/json", "X-Demo-Token": token(), ...(opts.headers || {}) } });
  if (!res.ok) throw new Error(`${res.status} ${(await res.text()).slice(0, 200)}`);
  return res.json();
}
function el(tag, text, cls) { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; }
function showError(msg) { const e = $("error"); e.textContent = msg; e.hidden = !msg; }

function renderTabs() {
  const tabs = $("tabs"); tabs.replaceChildren();
  state.profiles.forEach((p) => {
    const b = el("button", p.name); b.setAttribute("role", "tab");
    b.setAttribute("aria-selected", String(p.id === current));
    b.onclick = () => { current = p.id; renderTabs(); renderAlarm(); };
    tabs.append(b);
  });
}

function renderAlarm() {
  const box = $("alarm"); box.replaceChildren();
  const p = state.profiles.find((x) => x.id === current);
  const d = (lastEntry ? lastEntry.decisions : state.decisions)[current];
  const r = (lastEntry ? lastEntry.rule_decisions : state.rule_decisions)[current];
  if (!p || !d) { box.append(el("p", "이 경로의 열차를 시간표에서 찾지 못했어요.", "muted")); return; }
  box.append(el("div", "알람", "muted"));
  const w = el("div", d.wake, "wake"); if (d.shift_min > 0) w.classList.add("moved"); box.append(w);
  box.append(el("div", d.shift_min > 0 ? `평소 ${p.usual_wake}보다 ${d.shift_min}분 일찍` : `평소대로 ${p.usual_wake}`, "muted"));
  if (d.notice_only) box.append(el("div", "알람을 옮길 마감이 지나 알림만 보냅니다", "warn"));
  box.append(el("p", d.message, "msg"));
  const kv = el("dl", null, "kv");
  const add = (k, v) => { kv.append(el("dt", k), el("dd", v)); };
  add("내 열차", `${d.target.depart} ${d.target.depart_station} → ${d.target.arrive_station} ${d.target.arrive} (${d.target.train_no}${d.target.demo ? ", 시연용 시간표" : ""})`);
  add("지연 예측", `${d.prediction.delay_lo}~${d.prediction.delay_hi}분 → ${d.prediction.arrive_lo}~${d.prediction.arrive_hi} 도착`);
  if (d.recommended.train_no !== d.target.train_no) add("권하는 열차", `${d.recommended.depart} 출발`);
  add("도착 마감", p.arrive_by);
  box.append(kv);
  const basis = el("ul"); d.prediction.basis.forEach((b) => basis.append(el("li", b))); box.append(basis);
  if (r && r.wake !== d.wake) box.append(el("div", `키워드 규칙이었다면: 알람 ${r.wake} (${r.shift_min > 0 ? r.shift_min + "분 당김" : "평소대로"})`, "rule-line"));
}

function renderPanel(entry) {
  const box = $("panel"); box.replaceChildren();
  if (!entry) { box.append(el("p", "아래에서 밤을 고르고 [다음 글 ▶]을 누르세요.", "muted")); $("panel-ms").textContent = ""; return; }
  const x = entry.llm.extraction, rx = entry.rule.extraction, it = entry.item;
  $("panel-ms").textContent = `${(entry.llm.ms / 1000).toFixed(1)}초`;

  const s1 = el("div", null, "step"); s1.append(el("h3", "1 읽은 글"));
  s1.append(el("div", `${it.publisher || it.source_type} · ${it.published_at || "게시 시각 모름"} · 처리 ${entry.at.slice(11, 16)}`, "muted"));
  s1.append(el("div", it.title)); s1.append(el("div", it.text, "quote"));
  if (/^https?:\/\//.test(it.url || "")) { const a = el("a", "원문 보기"); a.href = it.url; a.target = "_blank"; a.rel = "noopener noreferrer"; s1.append(a); }
  box.append(s1);

  const s2 = el("div", null, "step");
  const h = el("h3", "2 알아낸 것 "); h.append(el("span", entry.llm.source === "llm" ? "LLM" : "규칙(LLM 없음)", `badge ${entry.llm.source === "llm" ? "llm" : "rule"}`)); s2.append(h);
  const kv = el("dl", null, "kv ai");
  const add = (k, v) => { kv.append(el("dt", k), el("dd", v)); };
  add("종류", `${entry.llm.type_ko} (${x.status})`); add("노선", x.lines.join(", ") || `${x.operator} 전체`);
  add("아침 영향", x.affects_next_morning); add("확신", x.confidence.toFixed(2));
  if (x.delay_min_in_text) add("글 속 지연", `${x.delay_min_in_text}분`);
  add("근거", x.evidence); add("요약", x.summary_ko);
  s2.append(kv);
  if (entry.llm.error) s2.append(el("div", `LLM 실패: ${entry.llm.error}`, "warn"));
  s2.append(el("div", `키워드 규칙이었다면: ${entry.rule.type_ko} (${rx.evidence ? "「" + rx.evidence + "」" : "키워드 없음"})`, "rule-cmp"));
  box.append(s2);

  const s3 = el("div", null, "step"); s3.append(el("h3", "3 사건 장부"));
  entry.changes.forEach((c) => s3.append(el("div", c))); box.append(s3);

  const s4 = el("div", null, "step"); s4.append(el("h3", "4 알람"));
  state.profiles.forEach((p) => {
    const d = entry.decisions[p.id], r = entry.rule_decisions[p.id]; if (!d) return;
    const line = el("div", `${p.name}: ${d.wake}${d.shift_min > 0 ? ` (${d.shift_min}분 일찍)` : ""}`);
    if (r && r.wake !== d.wake) line.append(el("span", `  · 규칙이었다면 ${r.wake}`, "rule-cmp"));
    s4.append(line);
  });
  box.append(s4);
}

function renderTimeline() {
  const ol = $("timeline"); ol.replaceChildren();
  if (!night) return;
  night.items.forEach((row, i) => {
    const li = el("li", `${row.at.slice(5, 16).replace("T", " ")} · ${row.item.publisher} · ${row.item.title}`);
    if (i < cursor) li.className = "done"; if (i === cursor - 1) li.className = "current";
    ol.append(li);
  });
  $("progress").textContent = `${cursor} / ${night.items.length}`;
  $("btn-next").disabled = cursor >= night.items.length;
}

async function loadNight(id) {
  night = id ? await api(`/api/nights/${encodeURIComponent(id)}`) : null;
  cursor = 0; lastEntry = null;
  if (id) state = await api(`/api/nights/${encodeURIComponent(id)}/start`, { method: "POST" });
  renderTimeline(); renderPanel(null); renderAlarm();
}

async function next() {
  if (!night || cursor >= night.items.length) { stopAuto(); return; }
  const mySeq = ++seq;
  $("btn-next").disabled = true;
  try {
    const entry = await api(`/api/nights/${encodeURIComponent(night.id)}/step/${cursor}`, { method: "POST" });
    if (mySeq !== seq) return; // 늦게 온 옛 응답이 화면을 덮지 않게
    cursor += 1; lastEntry = entry; showError("");
    renderPanel(entry); renderAlarm(); renderTimeline();
  } catch (e) { showError(`처리하지 못했어요: ${e.message}`); stopAuto(); }
  finally { $("btn-next").disabled = !night || cursor >= night.items.length; }
}

function stopAuto() { if (autoTimer) { clearInterval(autoTimer); autoTimer = null; $("btn-auto").textContent = "자동 재생"; } }

async function init() {
  try {
    state = await api("/api/state");
    current = state.profiles[0]?.id;
    const nights = await api("/api/nights");
    const sel = $("night"); sel.replaceChildren();
    if (!nights.length) sel.append(el("option", "재생 자료 없음"));
    nights.forEach((n) => { const o = el("option", `${n.title} (${n.count}건)`); o.value = n.id; sel.append(o); });
    renderTabs(); renderAlarm(); renderPanel(null);
    if (nights.length) await loadNight(nights[0].id);
  } catch (e) { showError(`서버에 연결하지 못했어요: ${e.message}`); }
}

$("night").onchange = (e) => { stopAuto(); loadNight(e.target.value).catch((err) => showError(err.message)); };
$("btn-start").onclick = () => { stopAuto(); loadNight($("night").value).catch((err) => showError(err.message)); };
$("btn-next").onclick = () => next();
$("btn-auto").onclick = () => {
  if (autoTimer) return stopAuto();
  $("btn-auto").textContent = "멈춤"; next(); autoTimer = setInterval(next, 6000);
};
$("btn-live").onclick = async () => {
  const text = $("live-text").value.trim(); if (text.length < 5) return showError("다섯 글자 이상 넣어 주세요");
  try {
    const entry = await api("/api/check-text", { method: "POST", body: JSON.stringify({ title: $("live-title").value, text }) });
    lastEntry = entry; showError(""); renderPanel(entry); renderAlarm();
  } catch (e) { showError(`판단하지 못했어요: ${e.message}`); }
};
init();
