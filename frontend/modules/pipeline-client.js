const POLL_INTERVAL_MS = 700;
const JOB_TIMEOUT_MS = 10 * 60 * 1000;

async function readError(response) {
  const body = await response.json().catch(() => ({}));
  const detail = body.detail || body.message || `HTTP ${response.status}`;
  if (typeof detail === "string") return detail;
  return JSON.stringify(detail);
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * Submit a job to the v1 API, poll its status, then return its final result.
 * onStage receives the same stage-shaped objects used by the previous NDJSON UI.
 */
export async function runJobPipeline(url, payload, onStage) {
  const created = await fetchJson(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!created.job_id) throw new Error("API ไม่ได้ส่ง job_id กลับมา");

  const jobId = created.job_id;
  const startedAt = Date.now();
  const seen = new Map();

  while (true) {
    if (Date.now() - startedAt > JOB_TIMEOUT_MS) {
      throw new Error(`job ${jobId} ใช้เวลานานเกินกำหนด`);
    }

    const status = await fetchJson(`/api/v1/jobs/${encodeURIComponent(jobId)}/status`);

    for (const stage of status.stages || []) {
      const signature = JSON.stringify(stage);
      if (seen.get(stage.stage) !== signature) {
        seen.set(stage.stage, signature);
        onStage?.(stage);
      }
    }

    if (status.state === "succeeded") {
      return fetchJson(`/api/v1/jobs/${encodeURIComponent(jobId)}/result`);
    }

    if (status.state === "failed") {
      const failure = status.error || {};
      const details = failure.errors || [];
      throw new Error([failure.message || "Pipeline ล้มเหลว", ...details].filter(Boolean).join(" — "));
    }

    await sleep(POLL_INTERVAL_MS);
  }
}
