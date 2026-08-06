import { MAX_HISTORY } from "./config.js";
import { clone } from "./state.js";

export function addHistoryVersion(store, result, context) {
  const state = store.value;
  const lastNumber = state.history.reduce((max, item) => Math.max(max, item.number || 0), 0);
  const item = {
    id: crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`,
    number: lastNumber + 1,
    createdAt: new Date().toISOString(),
    action: context.action,
    note: context.note || "",
    graph: clone(result.graph),
    mermaid: result.mermaid,
    meta: result.meta || {
      node_count: result.graph.nodes.length,
      edge_count: result.graph.edges.length,
    },
  };

  state.history.push(item);
  if (state.history.length > MAX_HISTORY) state.history = state.history.slice(-MAX_HISTORY);
  state.currentVersionId = item.id;
  store.save();
  return item;
}

export function renderHistory({ container, state, busy, onRestore }) {
  container.replaceChildren();
  if (!state.history.length) {
    const empty = document.createElement("div");
    empty.className = "history-empty";
    empty.textContent = "ยังไม่มี version ที่บันทึก";
    container.append(empty);
    return;
  }

  [...state.history].reverse().forEach((item) => {
    const card = document.createElement("article");
    card.className = `history-item ${item.id === state.currentVersionId ? "current" : ""}`;

    const top = document.createElement("div");
    top.className = "history-top";
    const version = document.createElement("span");
    version.className = "history-version";
    version.textContent = `Version ${item.number}`;
    const action = document.createElement("span");
    action.className = "history-action";
    action.textContent = actionLabel(item.action);
    top.append(version, action);

    const meta = document.createElement("p");
    meta.className = "history-meta";
    const date = new Date(item.createdAt).toLocaleString("th-TH");
    const nodeCount = item.meta?.node_count ?? item.graph.nodes.length;
    const edgeCount = item.meta?.edge_count ?? item.graph.edges.length;
    meta.textContent = `${date}\n${nodeCount} nodes • ${edgeCount} edges${item.note ? `\n${item.note}` : ""}`;

    const restore = document.createElement("button");
    restore.className = "history-restore";
    restore.textContent = item.id === state.currentVersionId ? "Version ปัจจุบัน" : "ย้อนกลับเป็น version นี้";
    restore.disabled = busy || item.id === state.currentVersionId;
    restore.addEventListener("click", () => onRestore(item));

    card.append(top, meta, restore);
    container.append(card);
  });
}

function actionLabel(action) {
  return ({ generate: "สร้างใหม่", edit: "แก้ไข", restore: "Restore", undo: "Undo" })[action] || action;
}
