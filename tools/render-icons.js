// Renders the soundless mode toolbar icons to white PNG files in ../icons.
//
// The icons come from Phosphor Icons (MIT licence), bold weight. Each icon is
// rendered at 64 px and 128 px with a transparent background, in Playwright's
// Chromium. The Phosphor licence is copied next to the PNG files.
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
const SIZES = [64, 128];

// Each entry maps a toolbar button id to its Phosphor icon.
// A badge is drawn in the bottom-right corner, with the icon shrunk into the top-left corner.
const ICONS = [
  { button: "launch", icon: "crosshair" },
  { button: "zoom", icon: "magnifying-glass-plus" },
  { button: "left", icon: "mouse-left-click" },
  { button: "right", icon: "mouse-right-click" },
  { button: "middle", icon: "mouse-middle-click" },
  { button: "double", icon: "cursor-click", badge: "2×" },
  { button: "triple", icon: "cursor-click", badge: "3×" },
  { button: "cmd", icon: "command" },
  { button: "shift", icon: "arrow-fat-up" },
  { button: "ctrl", icon: "control" },
  { button: "drag_start", icon: "hand-grabbing" },
  { button: "drag_end", icon: "hand-palm" },
  { button: "back", icon: "arrow-u-up-left" },
  { button: "cancel", icon: "x-circle" },
];

async function readIconSvg(icon) {
  const svgPath = path.join(PHOSPHOR_DIR, "assets", "bold", `${icon}-bold.svg`);
  return readFile(svgPath, "utf8");
}

function plainIconHtml(svg, size) {
  return `
    <div id="icon" style="width:${size}px;height:${size}px;color:white">
      <div style="width:100%;height:100%">${svg}</div>
    </div>`;
}

function badgedIconHtml(svg, size, badge) {
  const iconSize = Math.round(size * 0.72);
  const fontSize = Math.round(size * 0.42);
  return `
    <div id="icon" style="position:relative;width:${size}px;height:${size}px;color:white">
      <div style="position:absolute;left:0;top:0;width:${iconSize}px;height:${iconSize}px">${svg}</div>
      <div style="position:absolute;right:0;bottom:0;font:800 ${fontSize}px/1 Helvetica, Arial, sans-serif">${badge}</div>
    </div>`;
}

function iconHtml(svg, size, badge) {
  const body = badge ? badgedIconHtml(svg, size, badge) : plainIconHtml(svg, size);
  return `<html><body style="margin:0;background:transparent">${body}</body></html>`;
}

async function renderIcon(page, entry, size) {
  const svg = await readIconSvg(entry.icon);
  await page.setContent(iconHtml(svg, size, entry.badge));
  const outputPath = path.join(ICONS_DIR, `${entry.button}-${size}.png`);
  await page.locator("#icon").screenshot({ path: outputPath, omitBackground: true });
  console.log(`Wrote ${path.relative(TOOLS_DIR, outputPath)}`);
}

async function renderAllIcons() {
  await mkdir(ICONS_DIR, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ deviceScaleFactor: 1 });

  for (const entry of ICONS) {
    for (const size of SIZES) {
      await renderIcon(page, entry, size);
    }
  }

  await browser.close();
  await copyFile(path.join(PHOSPHOR_DIR, "LICENSE"), path.join(ICONS_DIR, "LICENSE-phosphor-icons"));
}

await renderAllIcons();
