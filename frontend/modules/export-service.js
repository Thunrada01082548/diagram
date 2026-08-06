export function downloadText(filename, content, type) {
  downloadBlob(filename, new Blob([content], { type }));
}

export function downloadBlob(filename, blob) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

export function getRenderedSvgElement(canvas) {
  const svg = canvas.querySelector("svg");
  if (!svg) throw new Error("ยังไม่มี diagram ให้บันทึกเป็นรูปภาพ");
  return svg;
}

export function serializeSvgWithSize(svgEl, { flattenForeignObjects = false } = {}) {
  const clone = svgEl.cloneNode(true);
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  if (!clone.getAttribute("xmlns:xlink")) {
    clone.setAttribute("xmlns:xlink", "http://www.w3.org/1999/xlink");
  }

  if (flattenForeignObjects) flattenForeignObjectLabels(clone);

  const { width, height } = resolveSvgSize(svgEl);
  clone.setAttribute("width", String(width));
  clone.setAttribute("height", String(height));

  return {
    svgText: new XMLSerializer().serializeToString(clone),
    width,
    height,
  };
}

export async function svgElementToPngBlob(svgEl, scale = 2) {
  const { svgText, width, height } = serializeSvgWithSize(svgEl, { flattenForeignObjects: true });
  try {
    return await rasterizeViaImage(svgText, width, height, scale);
  } catch {
    try {
      return await rasterizeViaCanvg(svgText, width, height, scale);
    } catch {
      throw new Error(
        "Export PNG ไม่สำเร็จในเบราว์เซอร์นี้ (ลองบันทึกรูปภาพ .svg แทน หรือลอง refresh หน้าแบบ hard refresh)",
      );
    }
  }
}

function flattenForeignObjectLabels(svgClone) {
  svgClone.querySelectorAll("foreignObject").forEach((foreignObject) => {
    const x = Number.parseFloat(foreignObject.getAttribute("x")) || 0;
    const y = Number.parseFloat(foreignObject.getAttribute("y")) || 0;
    const width = Number.parseFloat(foreignObject.getAttribute("width")) || 0;
    const height = Number.parseFloat(foreignObject.getAttribute("height")) || 0;

    const textElement = document.createElementNS("http://www.w3.org/2000/svg", "text");
    textElement.setAttribute("x", String(x + width / 2));
    textElement.setAttribute("y", String(y + height / 2));
    textElement.setAttribute("text-anchor", "middle");
    textElement.setAttribute("dominant-baseline", "middle");
    textElement.setAttribute("font-family", "trebuchet ms, verdana, arial, sans-serif");
    textElement.setAttribute("font-size", String(Math.max(10, Math.min(16, height * 0.5 || 14))));
    textElement.setAttribute("fill", "#1f2430");
    textElement.textContent = (foreignObject.textContent || "").trim();
    foreignObject.replaceWith(textElement);
  });
}

function resolveSvgSize(svgEl) {
  let width = Number.parseFloat(svgEl.getAttribute("width"));
  let height = Number.parseFloat(svgEl.getAttribute("height"));
  if ((!width || !height) && svgEl.viewBox?.baseVal) {
    width = width || svgEl.viewBox.baseVal.width;
    height = height || svgEl.viewBox.baseVal.height;
  }
  if (!width || !height) {
    const box = svgEl.getBBox();
    width = width || box.width;
    height = height || box.height;
  }
  return { width, height };
}

let canvgModulePromise = null;
function loadCanvg() {
  if (!canvgModulePromise) {
    canvgModulePromise = import("https://cdn.jsdelivr.net/npm/canvg@4/+esm").catch((error) => {
      canvgModulePromise = null;
      throw error;
    });
  }
  return canvgModulePromise;
}

async function rasterizeViaImage(svgText, width, height, scale) {
  const svgBlob = new Blob([svgText], { type: "image/svg+xml;charset=utf-8" });
  const svgUrl = URL.createObjectURL(svgBlob);
  try {
    const image = await new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => reject(new Error("แปลง SVG เป็นรูปภาพไม่สำเร็จ"));
      img.src = svgUrl;
    });

    const canvas = createCanvas(width, height, scale);
    const context = canvas.getContext("2d");
    fillWhite(context, canvas);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    return canvasToPngBlob(canvas, "tainted");
  } finally {
    URL.revokeObjectURL(svgUrl);
  }
}

async function rasterizeViaCanvg(svgText, width, height, scale) {
  const { Canvg } = await loadCanvg();
  const canvas = createCanvas(width, height, scale);
  const context = canvas.getContext("2d");
  fillWhite(context, canvas);
  context.scale(scale, scale);
  const renderer = await Canvg.from(context, svgText);
  await renderer.render();
  return canvasToPngBlob(canvas, "Export PNG ไม่สำเร็จ");
}

function createCanvas(width, height, scale) {
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(width * scale));
  canvas.height = Math.max(1, Math.round(height * scale));
  return canvas;
}

function fillWhite(context, canvas) {
  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, canvas.width, canvas.height);
}

function canvasToPngBlob(canvas, errorMessage) {
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error(errorMessage))), "image/png");
  });
}
