// Renders the soundless mode button faces to PNG files in ../icons.
//
// Each face is the whole content of one button: an icon, with a word label under it on
// toolbar buttons. The mouse icons are drawn here: a white mouse outline with the button
// in use filled in amber. The other icons come from Phosphor Icons (MIT licence), bold
// weight. Each face is laid out on a 120 px square and rendered at 128 px and 256 px with a
// transparent background, in Playwright's Chromium. The Phosphor licence is copied next to
// the PNG files.
//
// Run from this folder: npm install, then npm run render-icons.
// This is a .js file because Talon runs every .py file under the user folder.

import { copyFile, mkdir, readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const TOOLS_DIR = path.dirname(fileURLToPath(import.meta.url));
const ICONS_DIR = path.join(TOOLS_DIR, "..", "icons");
const PHOSPHOR_DIR = path.join(TOOLS_DIR, "node_modules", "@phosphor-icons", "core");
const LAYOUT_SIZE = 120;
const SIZES = [128, 256];
const SHADE_COLOR = "#ffb020";
const FONT = "Helvetica, Arial, sans-serif";

// Each entry describes one button face.
// icon is a Phosphor icon name, or mouse is the mouse button to fill: left, right or middle.
// badge is drawn in the bottom-right corner of the icon: a count such as 2× or a key cap.
// label is the word label under the icon. The launch button has no label.
const FACES = [
  { button: "launch", icon: "crosshair" },
  { button: "zoom", icon: "magnifying-glass-plus", label: "Zoom" },
  { button: "left", mouse: "left", label: "Left click" },
  { button: "right", mouse: "right", label: "Right click" },
  { button: "middle", mouse: "middle", label: "Middle click" },
  { button: "double", mouse: "left", badge: { count: "2×" }, label: "Double click" },
  { button: "triple", mouse: "left", badge: { count: "3×" }, label: "Triple click" },
  { button: "cmd", mouse: "left", badge: { key: "⌘" }, label: "⌘ click" },
  { button: "shift", mouse: "left", badge: { key: "⇧" }, label: "Shift click" },
  { button: "ctrl", mouse: "left", badge: { key: "ctrl" }, label: "Ctrl click" },
  { button: "drag_start", icon: "hand-grabbing", label: "Drag from" },
  { button: "drag_end", icon: "hand-palm", label: "Drag to" },
  { button: "back", icon: "arrow-u-up-left", label: "Back" },
  { button: "cancel", icon: "x", label: "Cancel" },
];

// The shaded part of the mouse for each button, clipped to the mouse body.
const MOUSE_SHADES = {
  left: `<rect x="56" y="16" width="72" height="100" fill="${SHADE_COLOR}" clip-path="url(#body)"/>`,
  right: `<rect x="128" y="16" width="72" height="100" fill="${SHADE_COLOR}" clip-path="url(#body)"/>`,
  middle: `<rect x="110" y="34" width="36" height="64" rx="18" fill="${SHADE_COLOR}"/>`,
};

// The line between the left and right buttons. The middle-click mouse leaves a gap for the wheel.
const FULL_DIVIDER = `<line x1="128" y1="16" x2="128" y2="116" stroke="currentColor" stroke-width="14"/>`;
const WHEEL_DIVIDER = `
  <line x1="128" y1="16" x2="128" y2="30" stroke="currentColor" stroke-width="14"/>
  <line x1="128" y1="102" x2="128" y2="116" stroke="currentColor" stroke-width="14"/>`;

function mouseSvg(part) {
  const divider = part === "middle" ? WHEEL_DIVIDER : FULL_DIVIDER;
  return `
    <svg viewBox="0 0 256 256" style="width:100%;height:100%">
      <defs><clipPath id="body"><rect x="56" y="16" width="144" height="224" rx="72"/></clipPath></defs>
      ${MOUSE_SHADES[part]}
      <line x1="56" y1="116" x2="200" y2="116" stroke="currentColor" stroke-width="14"/>
      ${divider}
      <rect x="56" y="16" width="144" height="224" rx="72" fill="none" stroke="currentColor" stroke-width="16"/>
    </svg>`;
}

async function phosphorSvg(icon) {
  const svgPath = path.join(PHOSPHOR_DIR, "assets", "bold", `${icon}-bold.svg`);
  return readFile(svgPath, "utf8");
}

async function iconSvg(face) {
  if (face.mouse) {
    return mouseSvg(face.mouse);
  }

  return phosphorSvg(face.icon);
}

function badgeHtml(badge) {
  if (badge.count) {
    return `<div style="font:800 26px/1 ${FONT}">${badge.count}</div>`;
  }

  return `<div style="font:700 17px/1 ${FONT};color:#202020;background:white;border-radius:5px;padding:4px 5px;min-width:16px;text-align:center">${badge.key}</div>`;
}

function withBadge(svg, badge) {
  if (!badge) {
    return svg;
  }

  return `
    <div style="position:relative;width:100%;height:100%">
      <div style="position:absolute;left:0;top:0;width:78%;height:78%">${svg}</div>
      <div style="position:absolute;right:0;bottom:0">${badgeHtml(badge)}</div>
    </div>`;
}

function contentHtml(icon, label) {
  if (!label) {
    return `<div style="width:60%;height:60%">${icon}</div>`;
  }

  return `
    <div style="display:flex;flex-direction:column;align-items:center;gap:6px">
      <div style="width:62px;height:62px">${icon}</div>
      <div style="font:700 15px/1.1 ${FONT};text-align:center">${label}</div>
    </div>`;
}

async function faceHtml(face) {
  const icon = withBadge(await iconSvg(face), face.badge);
  return `
    <html><body style="margin:0;background:transparent">
      <div id="face" style="width:${LAYOUT_SIZE}px;height:${LAYOUT_SIZE}px;color:white;display:flex;align-items:center;justify-content:center">
        ${contentHtml(icon, face.label)}
      </div>
    </body></html>`;
}

async function renderFace(page, face, size) {
  await page.setContent(await faceHtml(face));
  const outputPath = path.join(ICONS_DIR, `${face.button}-${size}.png`);
  await page.locator("#face").screenshot({ path: outputPath, omitBackground: true });
  console.log(`Wrote ${path.relative(TOOLS_DIR, outputPath)}`);
}

async function renderSize(browser, size) {
  const page = await browser.newPage({ deviceScaleFactor: size / LAYOUT_SIZE });
  for (const face of FACES) {
    await renderFace(page, face, size);
  }

  await page.close();
}

async function renderAllFaces() {
  await mkdir(ICONS_DIR, { recursive: true });
  const browser = await chromium.launch();
  for (const size of SIZES) {
    await renderSize(browser, size);
  }

  await browser.close();
  await copyFile(path.join(PHOSPHOR_DIR, "LICENSE"), path.join(ICONS_DIR, "LICENSE-phosphor-icons"));
}

await renderAllFaces();
