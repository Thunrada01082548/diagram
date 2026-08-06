import { STORAGE_KEY } from "./config.js";

export function freshState() {
  return { currentGraph: null, currentMermaid: "", currentVersionId: null, history: [] };
}

export function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

export function createStateStore() {
  let state = loadState();

  return {
    get value() {
      return state;
    },
    save() {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    },
    reset() {
      state = freshState();
      this.save();
      return state;
    },
  };
}

function loadState() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    if (!parsed || !Array.isArray(parsed.history)) return freshState();
    return { ...freshState(), ...parsed };
  } catch {
    return freshState();
  }
}
