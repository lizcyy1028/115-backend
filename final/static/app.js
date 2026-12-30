// 所有來自伺服器的文字都用 textContent 放進畫面，不當成 HTML，避免 XSS。
const $ = (id) => document.getElementById(id);
const STATUS = {
  queued: ["等待中", "wait"], running: ["執行中", "wait"],
  finished: ["已結束", "good"], failed: ["失敗", "bad"],
};
const REASONS = {
  no_tool_calls: "模型不再要求工具，直接回答",
  dry_run: "已列出預計動作，沒有執行工具",
  max_steps: "到達步數上限，任務沒有完成",
  model_error: "呼叫模型失敗",
  timeout: "等待模型逾時",
  server_restarted: "伺服器在執行途中重新啟動",
  crashed: "程式發生錯誤，請用請求編號查 log",
};
let token = sessionStorage.getItem("token"); // 關閉分頁就消失
let selected = null; // 目前查看的任務編號
let shown = ""; // 畫面上的內容版本；沒有變化就不重畫
let timer = null;

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children.filter((child) => child !== null && child !== undefined));
  return node;
}

function showMessage(text) {
  $("message").textContent = text;
  $("message").hidden = !text;
}

async function api(path, body) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(path, { method: body ? "POST" : "GET", headers, body: body && JSON.stringify(body) });
  } catch {
    throw new Error("連不上伺服器，請確認服務還在執行。");
  }
  const data = await response.json().catch(() => ({}));
  if (response.ok) return data;
  if (response.status === 401 && token) {
    logout();
    throw new Error("登入已失效，請重新登入。");
  }
  const detail = Array.isArray(data.detail)
    ? data.detail.map((item) => `${item.loc.at(-1)}：${item.msg}`).join("；")
    : data.detail;
  throw new Error(`${detail || "發生錯誤"}（HTTP ${response.status}）`);
}

// ---- 登入 ----
function logout() {
  token = null;
  sessionStorage.removeItem("token");
  clearTimeout(timer);
  selected = null;
  shown = "";
  $("runs").replaceChildren();
  $("detail").replaceChildren();
  $("account").hidden = $("app-view").hidden = true;
  $("login-view").hidden = false;
}

async function enter() {
  const user = await api("/me");
  $("who").textContent = user.role === "admin" ? `${user.username}（管理員）` : user.username;
  $("login-view").hidden = true;
  $("account").hidden = $("app-view").hidden = false;
  renderEmpty();
  await refresh();
}

$("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const account = { username: form.username.value, password: form.password.value };
  showMessage("");
  try {
    if (event.submitter?.value === "register") await api("/register", account);
    token = (await api("/login", account)).access_token;
    sessionStorage.setItem("token", token);
    form.reset();
    await enter();
  } catch (error) {
    showMessage(error.message);
  }
});

$("logout").addEventListener("click", () => { logout(); showMessage(""); });

// ---- 送出任務 ----
for (const button of document.querySelectorAll("[data-task]")) {
  button.addEventListener("click", () => { $("run-form").task.value = button.dataset.task; });
}

$("run-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const submit = event.submitter;
  submit.disabled = true; // 避免連按兩次送出兩個任務
  showMessage("");
  try {
    const run = await api("/runs", { task: form.task.value, dry_run: form.dry_run.checked });
    selected = run.id;
    form.reset();
    await refresh();
  } catch (error) {
    showMessage(error.message);
  } finally {
    submit.disabled = false;
  }
});

// ---- 更新畫面：有任務在跑時，每秒查一次 ----
async function refresh() {
  clearTimeout(timer);
  const owner = token;
  try {
    const runs = await api("/runs");
    const wanted = selected;
    const run = wanted ? await api(`/runs/${wanted}`) : null;
    if (token !== owner) return; // 等待期間已經登出或換人
    renderList(runs);
    if (run && wanted === selected) renderRun(run);
    if (runs.some((item) => item.status === "queued" || item.status === "running")) {
      clearTimeout(timer);
      timer = setTimeout(refresh, 1000);
    }
  } catch (error) {
    showMessage(error.message);
  }
}

function state(run) {
  const [label, className] = STATUS[run.status];
  return element("span", `state ${className}`, label);
}

function renderList(runs) {
  const items = runs.map((run) => {
    const time = new Date(run.created_at).toLocaleString("zh-TW", { dateStyle: "short", timeStyle: "short" });
    const button = element("button", "", element("span", "task", run.task),
      element("span", "meta", state(run), ` · #${run.id} · ${run.username} · ${time}`));
    button.type = "button";
    button.setAttribute("aria-current", run.id === selected);
    button.addEventListener("click", () => { selected = run.id; showMessage(""); refresh(); });
    return element("li", "", button);
  });
  const focused = [...$("runs").querySelectorAll("button")].indexOf(document.activeElement);
  $("runs").replaceChildren(...(items.length ? items : [element("li", "empty", "還沒有任務。")]));
  if (focused >= 0) $("runs").querySelectorAll("button")[focused]?.focus();
}

function renderEmpty() {
  shown = "";
  $("detail").replaceChildren(element("h2", "", "執行過程"),
    element("p", "empty", "送出一個任務，或從清單選一個，就能看到模型每一步做了什麼。"));
}

function row(label, ...content) {
  return element("div", "row", element("span", "", label), element("span", "", ...content));
}

function more(title, value) {
  return element("details", "", element("summary", "", title),
    element("pre", "", typeof value === "string" ? value : JSON.stringify(value, null, 2)));
}

function renderEvent({ event, data }) {
  if (event === "model_request") {
    return [row("Request", `${data.method} ${data.url}`),
      row("", `共 ${data.message_count} 筆訊息`, more("這一步新增的訊息", data.new_messages))];
  }
  if (event === "model_response") {
    const names = data.tool_calls.map((call) => call.function.name).join("、") || "無，直接回答";
    return [row("Response", `status ${data.status} · ${data.seconds} 秒 · 要求的工具：${names}`)];
  }
  if (event === "tool_result") {
    const { ok, result, error } = data.output;
    const status = result?.status_code ? `，status ${result.status_code}` : "";
    const outcome = ok ? element("span", "good", `成功${status}`)
      : element("span", "bad", `失敗：${error.type}，${error.message}`);
    return [row("工具", element("code", "", `${data.tool} ${data.input}`)),
      row("", outcome, more("回填給模型的結果", data.output))];
  }
  if (event === "dry_run") {
    const plan = data.plan === "would_execute" ? element("span", "good", "會執行")
      : element("span", "bad", `會被拒絕：${data.output.error.message}`);
    return [row("預計", element("code", "", `${data.tool} ${data.input}`), " → ", plan)];
  }
  if (event === "stop") {
    const detail = data.message ? `（status ${data.status ?? "無"}：${data.message}）` : "";
    return [row("停止", element("code", "", data.reason), ` ${REASONS[data.reason] || ""}${detail}`)];
  }
  return [];
}

function renderRun(run) {
  const version = `${run.id}:${run.status}:${run.events.length}`;
  if (version === shown) return; // 沒有新內容就不重畫，展開的區塊才不會被收起來
  shown = version;
  const steps = new Map();
  for (const event of run.events) {
    if (event.step === 0) continue;
    if (!steps.has(event.step)) steps.set(event.step, []);
    steps.get(event.step).push(...renderEvent(event));
  }
  const list = element("ol", "steps", ...[...steps].map(([step, rows]) =>
    element("li", "", element("h3", "", `第 ${step} 步`), ...rows)));
  const reason = run.stop_reason ? ` · ${REASONS[run.stop_reason] || run.stop_reason}` : "";
  $("detail").replaceChildren(...[
    element("h2", "", `任務 #${run.id}${run.dry_run ? "（dry-run）" : ""}`),
    element("p", "", run.task),
    element("p", "meta", state(run), `${reason} · 請求編號 ${run.request_id}`),
    run.answer ? element("div", "answer", run.answer) : null,
    list,
  ].filter(Boolean));
}

if (token) enter().catch((error) => { logout(); showMessage(error.message); });
else logout();
