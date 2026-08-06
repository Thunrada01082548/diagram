import { STAGES } from "./config.js";

export function createStageView(els) {
  function hideError() {
    els.errorBox.classList.add("hidden");
    els.errorBox.textContent = "";
  }

  function showError(message, errors = []) {
    els.errorBox.classList.remove("hidden");
    els.errorBox.textContent = [message, ...errors.map((item) => `• ${item}`)].filter(Boolean).join("\n");
  }

  function initialize() {
    els.stageList.replaceChildren();
    for (const [key, name] of STAGES) {
      const item = document.createElement("div");
      item.className = "stage-item pending";
      item.dataset.stage = key;

      const dot = document.createElement("span");
      dot.className = "stage-dot";
      const title = document.createElement("span");
      title.className = "stage-name";
      title.textContent = name;
      const message = document.createElement("span");
      message.className = "stage-message";
      message.textContent = "รอดำเนินการ";

      item.append(dot, title, message);
      els.stageList.append(item);
    }
    hideError();
  }

  function set(stage, status, message, errors = [], actions = []) {
    const item = els.stageList.querySelector(`[data-stage="${stage}"]`);
    if (!item) return;
    item.className = `stage-item ${status}`;
    const extras = [];
    if (actions?.length) extras.push(`แก้ไข: ${actions.join("; ")}`);
    if (errors?.length) extras.push(`ข้อผิดพลาด: ${errors.join("; ")}`);
    item.querySelector(".stage-message").textContent = [message || "", ...extras].filter(Boolean).join(" — ");
  }

  return { initialize, set, showError, hideError };
}
