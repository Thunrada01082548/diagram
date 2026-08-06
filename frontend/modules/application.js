import { getElements } from "./dom.js";
import {
  downloadBlob,
  downloadText,
  getRenderedSvgElement,
  serializeSvgWithSize,
  svgElementToPngBlob,
} from "./export-service.js";
import { addHistoryVersion, renderHistory } from "./history.js";
import { loadMermaid, renderMermaid, validateAndRenderMermaid } from "./mermaid-service.js";
import { runJobPipeline } from "./pipeline-client.js";
import { clone, createStateStore } from "./state.js";
import { createStageView } from "./stage-view.js";
import { checkHealth, clearDiagramView, createToast, switchTab, updateControls } from "./ui.js";

export async function bootstrapApplication() {
  const els = getElements();
  const store = createStateStore();
  const stageView = createStageView(els);
  const showToast = createToast(els.toast);
  const mermaid = await loadMermaid();
  let busy = false;

  const refreshControls = () => updateControls({ els, state: store.value, busy });
  const refreshHistory = () => {
    renderHistory({
      container: els.historyList,
      state: store.value,
      busy,
      onRestore: (item) => restoreVersion(item),
    });
  };
  const setBusy = (value) => {
    busy = value;
    refreshControls();
    refreshHistory();
  };

  async function runPipeline(url, payload, context) {
    if (busy) return false;
    stageView.initialize();
    stageView.hideError();
    setBusy(true);

    let result = null;
    let streamError = null;

    try {
      result = await runJobPipeline(url, payload, (stage) => {
        stageView.set(stage.stage, stage.status, stage.message, stage.errors, stage.actions);
      });

      if (!result) throw new Error(streamError?.message || "Pipeline จบโดยไม่มีผลลัพธ์");
      await commitResult(result, context);
      return true;
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      stageView.showError("ดำเนินการไม่สำเร็จ", [message]);
      showToast("เกิดข้อผิดพลาด กรุณาดู Pipeline Status");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function commitResult(result, context) {
    await validateAndRenderMermaid({
      mermaid,
      code: result.mermaid,
      canvas: els.diagramCanvas,
      emptyState: els.diagramEmpty,
      stageView,
    });

    const state = store.value;
    state.currentGraph = clone(result.graph);
    state.currentMermaid = result.mermaid;
    els.mermaidCode.textContent = result.mermaid;
    els.graphJson.textContent = JSON.stringify(result.graph, null, 2);

    const version = addHistoryVersion(store, result, context);
    refreshHistory();
    refreshControls();
    showToast(`บันทึก Version ${version.number} สำเร็จ`);
  }

  async function restoreVersion(item, action = "restore") {
    return runPipeline(
      "/api/v1/graph/compile",
      { graph: clone(item.graph) },
      { action, note: `อ้างอิง Version ${item.number}` },
    );
  }

  async function restorePersistedView() {
    const state = store.value;
    if (!state.currentGraph || !state.currentMermaid) return;
    els.mermaidCode.textContent = state.currentMermaid;
    els.graphJson.textContent = JSON.stringify(state.currentGraph, null, 2);
    try {
      await mermaid.parse(state.currentMermaid);
      await renderMermaid({
        mermaid,
        code: state.currentMermaid,
        canvas: els.diagramCanvas,
        emptyState: els.diagramEmpty,
        idPrefix: "persisted",
      });
    } catch {
      state.currentGraph = null;
      state.currentMermaid = "";
      state.currentVersionId = null;
      store.save();
    }
    refreshControls();
  }

  function bindEvents() {
    els.sourceText.addEventListener("input", () => {
      els.sourceCounter.textContent = `${els.sourceText.value.length.toLocaleString("th-TH")} ตัวอักษร`;
    });

    els.generateButton.addEventListener("click", () => {
      const text = els.sourceText.value.trim();
      if (!text) return showToast("กรุณากรอกข้อความ workflow");
      return runPipeline("/api/v1/graph/generate", { text }, { action: "generate", note: text.slice(0, 120) });
    });

    els.editButton.addEventListener("click", async () => {
      const instruction = els.editInstruction.value.trim();
      if (!instruction) return showToast("กรุณากรอกคำสั่งแก้ไข");
      const success = await runPipeline(
        "/api/v1/graph/edit",
        { instruction, current_graph: store.value.currentGraph },
        { action: "edit", note: instruction.slice(0, 120) },
      );
      if (success) els.editInstruction.value = "";
    });

    els.undoButton.addEventListener("click", () => {
      if (store.value.history.length < 2) return;
      restoreVersion(store.value.history.at(-2), "undo");
    });

    els.clearLogButton.addEventListener("click", stageView.initialize);
    els.clearHistoryButton.addEventListener("click", () => {
      if (!confirm("ล้าง Graph ปัจจุบันและ version history ทั้งหมดหรือไม่?")) return;
      store.reset();
      clearDiagramView(els);
      refreshHistory();
      refreshControls();
      showToast("ล้าง history แล้ว");
    });

    document.querySelectorAll(".tab").forEach((button) => {
      button.addEventListener("click", () => switchTab(button.dataset.tab));
    });

    els.downloadMermaidButton.addEventListener("click", () => {
      downloadText("workflow.mmd", store.value.currentMermaid, "text/plain;charset=utf-8");
    });

    els.downloadJsonButton.addEventListener("click", () => {
      downloadText(
        "workflow.json",
        JSON.stringify(store.value.currentGraph, null, 2),
        "application/json;charset=utf-8",
      );
    });

    els.downloadSvgButton.addEventListener("click", () => {
      try {
        const { svgText } = serializeSvgWithSize(getRenderedSvgElement(els.diagramCanvas));
        downloadText("workflow.svg", svgText, "image/svg+xml;charset=utf-8");
      } catch (error) {
        showToast(error instanceof Error ? error.message : String(error));
      }
    });

    els.downloadPngButton.addEventListener("click", async () => {
      els.downloadPngButton.disabled = true;
      try {
        const blob = await svgElementToPngBlob(getRenderedSvgElement(els.diagramCanvas), 2);
        downloadBlob("workflow.png", blob);
      } catch (error) {
        showToast(error instanceof Error ? error.message : String(error));
      } finally {
        refreshControls();
      }
    });
  }

  bindEvents();
  stageView.initialize();
  refreshHistory();
  refreshControls();
  checkHealth(els.connectionBadge);
  await restorePersistedView();
}
