export function createToast(element) {
  let timer = null;
  return function showToast(message) {
    clearTimeout(timer);
    element.textContent = message;
    element.classList.remove("hidden");
    timer = setTimeout(() => element.classList.add("hidden"), 2600);
  };
}

export function updateControls({ els, state, busy }) {
  const hasGraph = Boolean(state.currentGraph);
  els.generateButton.disabled = busy;
  els.editInstruction.disabled = busy || !hasGraph;
  els.editButton.disabled = busy || !hasGraph;
  els.undoButton.disabled = busy || state.history.length < 2;
  els.downloadMermaidButton.disabled = !hasGraph;
  els.downloadJsonButton.disabled = !hasGraph;
  const hasSvg = hasGraph && Boolean(els.diagramCanvas.querySelector("svg"));
  els.downloadSvgButton.disabled = !hasSvg;
  els.downloadPngButton.disabled = !hasSvg;
  document.body.style.cursor = busy ? "progress" : "";
}

export function switchTab(name) {
  document.querySelectorAll(".tab").forEach((button) => {
    button.classList.toggle("active", button.dataset.tab === name);
  });
  document.querySelectorAll(".tab-content").forEach((content) => content.classList.remove("active"));
  document.querySelector(`#${name}Tab`).classList.add("active");
}

export function clearDiagramView(els) {
  els.diagramCanvas.replaceChildren();
  els.diagramCanvas.classList.add("hidden");
  els.diagramEmpty.classList.remove("hidden");
  els.mermaidCode.textContent = "ยังไม่มี Mermaid code";
  els.graphJson.textContent = "ยังไม่มี Graph JSON";
}

export async function checkHealth(connectionBadge) {
  try {
    const response = await fetch("/health");
    if (!response.ok) throw new Error();
    const data = await response.json();
    connectionBadge.className = "badge success";
    connectionBadge.textContent = `${data.provider} • ${data.model}`;
  } catch {
    connectionBadge.className = "badge failed";
    connectionBadge.textContent = "backend ไม่พร้อม";
  }
}
