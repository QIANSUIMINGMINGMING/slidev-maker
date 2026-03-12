import { getIconData, iconToSVG, iconToHTML } from '@iconify/utils';
import type { IconifyJSON } from '@iconify/types';
import { readFileSync } from 'fs';
import { createRequire } from 'module';

const require = createRequire(import.meta.url);

// Cache for loaded icon sets
const iconSetCache = new Map<string, IconifyJSON>();

// Map of prefix to package name
const ICON_PACKAGES: Record<string, string> = {
  mdi: '@iconify-json/mdi',
  logos: '@iconify-json/logos',
  carbon: '@iconify-json/carbon',
  tabler: '@iconify-json/tabler',
};

/**
 * Load an icon set by prefix
 */
function loadIconSet(prefix: string): IconifyJSON | null {
  if (iconSetCache.has(prefix)) {
    return iconSetCache.get(prefix)!;
  }

  const packageName = ICON_PACKAGES[prefix];
  if (!packageName) {
    console.warn(`Unknown icon prefix: ${prefix}. Available: ${Object.keys(ICON_PACKAGES).join(', ')}`);
    return null;
  }

  try {
    const iconSetPath = require.resolve(`${packageName}/icons.json`);
    const iconSet = JSON.parse(readFileSync(iconSetPath, 'utf-8')) as IconifyJSON;
    iconSetCache.set(prefix, iconSet);
    return iconSet;
  } catch (error) {
    console.warn(`Failed to load icon set ${packageName}:`, error);
    return null;
  }
}

/**
 * Parse icon name into prefix and name
 * e.g., "mdi:database" -> { prefix: "mdi", name: "database" }
 */
function parseIconName(iconName: string): { prefix: string; name: string } | null {
  const parts = iconName.split(':');
  if (parts.length !== 2) {
    console.warn(`Invalid icon name format: ${iconName}. Use "prefix:name" (e.g., "mdi:database")`);
    return null;
  }
  return { prefix: parts[0], name: parts[1] };
}

/**
 * Get icon SVG string
 * @param iconName - Icon name in "prefix:name" format (e.g., "mdi:database")
 * @param options - Optional width, height, and color
 * @returns SVG string or null if icon not found
 */
export function getIconSvg(
  iconName: string,
  options: { width?: number; height?: number; color?: string } = {}
): string | null {
  const parsed = parseIconName(iconName);
  if (!parsed) return null;

  const iconSet = loadIconSet(parsed.prefix);
  if (!iconSet) return null;

  const iconData = getIconData(iconSet, parsed.name);
  if (!iconData) {
    console.warn(`Icon not found: ${iconName}`);
    return null;
  }

  const { width = 24, height = 24, color } = options;

  // Convert to SVG
  const renderData = iconToSVG(iconData, {
    height,
    width,
  });

  // Build SVG attributes
  const svgAttribs: Record<string, string> = {
    xmlns: 'http://www.w3.org/2000/svg',
    width: String(renderData.attributes.width),
    height: String(renderData.attributes.height),
    viewBox: renderData.attributes.viewBox,
  };

  // Add color if specified
  let body = renderData.body;
  if (color) {
    svgAttribs.fill = color;
    // Replace currentColor with specified color
    body = body.replace(/currentColor/g, color);
  }

  // Build SVG string
  const attribsStr = Object.entries(svgAttribs)
    .map(([key, value]) => `${key}="${value}"`)
    .join(' ');

  return `<svg ${attribsStr}>${body}</svg>`;
}

/**
 * Get raw SVG body (without <svg> wrapper) for embedding
 * @param iconName - Icon name in "prefix:name" format
 * @param color - Optional color to apply
 * @returns SVG body string or null
 */
export function getIconBody(
  iconName: string,
  color?: string
): { body: string; width: number; height: number } | null {
  const parsed = parseIconName(iconName);
  if (!parsed) return null;

  const iconSet = loadIconSet(parsed.prefix);
  if (!iconSet) return null;

  const iconData = getIconData(iconSet, parsed.name);
  if (!iconData) {
    console.warn(`Icon not found: ${iconName}`);
    return null;
  }

  const renderData = iconToSVG(iconData);
  let body = renderData.body;

  if (color) {
    body = body.replace(/currentColor/g, color);
  }

  return {
    body,
    width: iconData.width || 24,
    height: iconData.height || 24,
  };
}

/**
 * Embed an icon at a specific position in an SVG
 * Returns a <g> element with the icon transformed to position
 * @param iconName - Icon name in "prefix:name" format
 * @param x - X position
 * @param y - Y position
 * @param size - Icon size (applied to both width and height)
 * @param color - Optional color
 * @returns SVG <g> element string or empty string if icon not found
 */
export function embedIcon(
  iconName: string,
  x: number,
  y: number,
  size: number = 24,
  color?: string
): string {
  const iconInfo = getIconBody(iconName, color);
  if (!iconInfo) return '';

  const { body, width, height } = iconInfo;
  const scale = size / Math.max(width, height);

  // Center the icon at the specified position
  const offsetX = (size - width * scale) / 2;
  const offsetY = (size - height * scale) / 2;

  return `<g transform="translate(${x + offsetX}, ${y + offsetY}) scale(${scale})">
  ${body}
</g>`;
}

/**
 * Create a box with an icon and label
 * @param x - X position
 * @param y - Y position
 * @param width - Box width
 * @param height - Box height
 * @param iconName - Icon name in "prefix:name" format
 * @param label - Text label
 * @param options - Optional styling
 * @returns SVG group element string
 */
export function iconBox(
  x: number,
  y: number,
  width: number,
  height: number,
  iconName: string,
  label: string,
  options: {
    fill?: string;
    stroke?: string;
    iconColor?: string;
    iconSize?: number;
  } = {}
): string {
  const {
    fill = '#E3F2FD',
    stroke = '#1976D2',
    iconColor = '#1976D2',
    iconSize = 32,
  } = options;

  // Position icon at top-center of box
  const iconX = x + (width - iconSize) / 2;
  const iconY = y + 12;

  // Position label below icon
  const labelY = iconY + iconSize + 20;

  const icon = embedIcon(iconName, iconX, iconY, iconSize, iconColor);

  return `<g>
  <rect x="${x}" y="${y}" width="${width}" height="${height}" fill="${fill}" stroke="${stroke}" stroke-width="2" rx="8"/>
  ${icon}
  <text x="${x + width / 2}" y="${labelY}" text-anchor="middle" font-family="Arial, sans-serif" font-size="14" fill="#212121">${label}</text>
</g>`;
}

/**
 * List available icons in a set (for debugging/discovery)
 * @param prefix - Icon set prefix (e.g., "mdi")
 * @param search - Optional search string to filter icons
 * @param limit - Maximum number of icons to return
 * @returns Array of icon names
 */
export function listIcons(prefix: string, search?: string, limit: number = 50): string[] {
  const iconSet = loadIconSet(prefix);
  if (!iconSet || !iconSet.icons) return [];

  let icons = Object.keys(iconSet.icons);

  if (search) {
    const searchLower = search.toLowerCase();
    icons = icons.filter((name) => name.toLowerCase().includes(searchLower));
  }

  return icons.slice(0, limit).map((name) => `${prefix}:${name}`);
}

/**
 * Get available icon prefixes
 */
export function getAvailablePrefixes(): string[] {
  return Object.keys(ICON_PACKAGES);
}
