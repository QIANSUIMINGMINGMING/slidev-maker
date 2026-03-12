import type { OutlineItem, ParsedOutline, Slide } from '../types/slides.js';
import { contentSlide, coverSlide, sectionSlide, endSlide } from '../generators/layouts.js';

/**
 * Parse indentation level from a line
 */
function getIndentLevel(line: string): number {
  const match = line.match(/^(\s*)/);
  if (!match) return 0;

  const indent = match[1];
  // Count tabs as 1 level, spaces as 1 level per 2-4 spaces
  const tabs = (indent.match(/\t/g) || []).length;
  const spaces = indent.replace(/\t/g, '').length;

  return tabs + Math.floor(spaces / 2);
}

/**
 * Remove bullet markers and clean text
 */
function cleanBulletText(text: string): string {
  return text
    .replace(/^[\s]*[-*+]\s*/, '') // Remove bullet markers
    .replace(/^\d+\.\s*/, '') // Remove numbered list markers
    .trim();
}

/**
 * Parse a text outline into structured data
 */
export function parseOutline(text: string): ParsedOutline {
  const lines = text.split('\n').filter((line) => line.trim());
  const items: OutlineItem[] = [];
  const stack: OutlineItem[] = [];

  let title: string | undefined;

  for (const line of lines) {
    const trimmed = line.trim();

    // Skip empty lines
    if (!trimmed) continue;

    // Check for title (first line or markdown heading)
    if (!title && (lines.indexOf(line) === 0 || trimmed.startsWith('#'))) {
      title = trimmed.replace(/^#+\s*/, '');
      continue;
    }

    const level = getIndentLevel(line);
    const text = cleanBulletText(trimmed);

    const item: OutlineItem = {
      level,
      text,
      children: [],
    };

    // Find parent based on indentation
    while (stack.length > 0 && stack[stack.length - 1].level >= level) {
      stack.pop();
    }

    if (stack.length === 0) {
      // Top-level item
      items.push(item);
    } else {
      // Add as child of last item in stack
      stack[stack.length - 1].children.push(item);
    }

    stack.push(item);
  }

  return { title, items };
}

/**
 * Convert parsed outline to slides
 * Each top-level item becomes a slide, children become bullets
 */
export function outlineToSlides(outline: ParsedOutline): Slide[] {
  const slides: Slide[] = [];

  // Create title slide if we have a title
  if (outline.title) {
    slides.push(coverSlide(outline.title));
  }

  // Convert each top-level item to a slide
  for (const item of outline.items) {
    if (item.children.length === 0) {
      // Item without children becomes a section slide
      slides.push(sectionSlide(item.text));
    } else {
      // Item with children becomes a content slide
      const bullets = flattenChildren(item.children);
      slides.push(contentSlide(item.text, bullets));
    }
  }

  // Add end slide
  slides.push(endSlide());

  return slides;
}

/**
 * Flatten nested children into bullet points with indentation
 */
function flattenChildren(items: OutlineItem[], depth: number = 0): string[] {
  const bullets: string[] = [];

  for (const item of items) {
    const indent = '  '.repeat(depth);
    bullets.push(`${indent}${item.text}`);

    if (item.children.length > 0) {
      bullets.push(...flattenChildren(item.children, depth + 1));
    }
  }

  return bullets;
}

/**
 * Parse outline file content and generate slides
 */
export function parseOutlineFile(content: string): Slide[] {
  const outline = parseOutline(content);
  return outlineToSlides(outline);
}
