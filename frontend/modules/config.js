export const STORAGE_KEY = "text-to-diagram-state-v1";
export const MAX_HISTORY = 50;
export const STAGES = [
  ["preprocess", "Preprocess"],
  ["llm", "LLM"],
  ["validate", "Validate"],
  ["repair", "Repair"],
  ["mermaid", "Mermaid Gen"],
  ["render", "Render"],
];
