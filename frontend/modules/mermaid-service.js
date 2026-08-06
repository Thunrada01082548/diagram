export async function loadMermaid() {
  let mermaid;
  try {
    mermaid = (await import("/static/vendor/mermaid.esm.min.mjs")).default;
  } catch (localError) {
    console.warn("Local Mermaid not found, falling back to pinned CDN", localError);
    mermaid = (await import("https://cdn.jsdelivr.net/npm/mermaid@11.16.0/dist/mermaid.esm.min.mjs")).default;
  }

  mermaid.initialize({
    startOnLoad: false,
    securityLevel: "strict",
    theme: "dark",
    flowchart: {
      htmlLabels: false,
      curve: "basis",
      useMaxWidth: false,
    },
  });
  return mermaid;
}

export function normalizeMermaidError(error) {
  const message = error instanceof Error ? error.message : String(error);
  return message.replace(/\s+/g, " ").trim();
}

export async function validateAndRenderMermaid({ mermaid, code, canvas, emptyState, stageView }) {
  stageView.set("syntax", "running", "กำลังเรียก mermaid.parse() จริงใน browser");
  try {
    await mermaid.parse(code);
    stageView.set("syntax", "success", "Mermaid syntax ผ่าน mermaid.parse()");
  } catch (error) {
    const message = normalizeMermaidError(error);
    stageView.set("syntax", "failed", "Mermaid syntax ไม่ผ่าน", [message]);
    stageView.showError("Mermaid syntax validation ล้มเหลว จึงไม่บันทึก version", [message]);
    throw error;
  }

  stageView.set("render", "running", "กำลัง render SVG");
  try {
    await renderMermaid({ mermaid, code, canvas, emptyState, idPrefix: "diagram" });
    stageView.set("render", "success", "Render SVG สำเร็จ");
  } catch (error) {
    const message = normalizeMermaidError(error);
    stageView.set("render", "failed", "Render ไม่สำเร็จ", [message]);
    stageView.showError("Render ล้มเหลว จึงไม่บันทึก version", [message]);
    throw error;
  }
}

export async function renderMermaid({ mermaid, code, canvas, emptyState, idPrefix = "diagram" }) {
  const renderId = `${idPrefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
  const { svg, bindFunctions } = await mermaid.render(renderId, code);
  canvas.innerHTML = svg;
  bindFunctions?.(canvas);
  canvas.classList.remove("hidden");
  emptyState.classList.add("hidden");
}
