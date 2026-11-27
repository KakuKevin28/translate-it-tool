// 工具栏弹层：显示上一次的结果和最近记录，让「点了没反应」变成看得见的失败原因。

const els = {
  last: document.getElementById("last"),
  history: document.getElementById("history")
};

init();

async function init() {
  const { lastResult, history = [] } = await chrome.storage.local.get(["lastResult", "history"]);
  renderLast(lastResult);
  renderHistory(history);
}

function renderLast(result) {
  if (!result) {
    els.last.innerHTML = '<div class="card empty">还没有执行过。选中一段中文再右键试试。</div>';
    return;
  }
  const card = document.createElement("div");
  card.className = "card";

  if (result.ok) {
    const name = document.createElement("div");
    name.className = "name";
    name.textContent = result.name;
    card.appendChild(name);

    const button = document.createElement("button");
    button.textContent = "再复制一次";
    button.addEventListener("click", async () => {
      await copy(result.name);
      button.textContent = "已复制";
      setTimeout(() => (button.textContent = "再复制一次"), 1200);
    });
    card.appendChild(button);
  } else {
    const err = document.createElement("div");
    err.className = "err";
    err.textContent = result.error || "未知错误";
    card.appendChild(err);
  }

  const meta = document.createElement("div");
  meta.className = "meta";
  meta.innerHTML = `原文：<b></b> · ${formatTime(result.at)}`;
  meta.querySelector("b").textContent = result.source || "（空）";
  card.appendChild(meta);

  els.last.replaceChildren(card);
}

function renderHistory(history) {
  if (!history.length) return;
  const items = history.slice(0, 8).map((item) => {
    const li = document.createElement("li");
    const left = document.createElement("span");
    left.textContent = item.source;
    left.title = item.source;
    const right = document.createElement("span");
    right.textContent = item.name;
    right.title = "点击复制";
    right.style.cursor = "pointer";
    right.addEventListener("click", () => copy(item.name));
    li.append(left, right);
    return li;
  });
  els.history.replaceChildren(...items);
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
  } catch (err) {
    const area = document.createElement("textarea");
    area.value = text;
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  }
}

function formatTime(at) {
  if (!at) return "";
  const d = new Date(at);
  const pad = (n) => String(n).padStart(2, "0");
  return `${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}