import YAML from 'yaml';
import type { Presentation, Slide, PresentationConfig } from '../types/slides.js';
import { buildFrontmatter, buildSlideFrontmatter } from './frontmatter.js';
import { inferLayout } from './layouts.js';

/**
 * Slide separator in Slidev format
 */
const SLIDE_SEPARATOR = '\n---\n';

/**
 * Get slide frontmatter options
 */
function getSlideOptions(slide: Slide): Record<string, unknown> {
  const slideOptions: Record<string, unknown> = {};

  if (slide.layout && slide.layout !== 'default') {
    slideOptions.layout = slide.layout;
  }
  if (slide.class) {
    slideOptions.class = slide.class;
  }
  if (slide.transition) {
    slideOptions.transition = slide.transition;
  }
  if (slide.clicks !== undefined) {
    slideOptions.clicks = slide.clicks;
  }
  if (slide.image) {
    slideOptions.image = slide.image;
  }
  if (slide.backgroundImage) {
    slideOptions.background = slide.backgroundImage;
  }

  // Add any custom properties
  for (const [key, value] of Object.entries(slide)) {
    if (!['layout', 'title', 'content', 'notes', 'class', 'clicks', 'transition', 'image', 'backgroundImage'].includes(key)) {
      slideOptions[key] = value;
    }
  }

  return slideOptions;
}

/**
 * Build a single slide's markdown (without separator - caller handles that)
 */
function buildSlideMarkdown(slide: Slide, includeStartingSeparator: boolean = true): string {
  const parts: string[] = [];
  const slideOptions = getSlideOptions(slide);
  const hasFrontmatter = Object.keys(slideOptions).length > 0;

  if (hasFrontmatter) {
    // For slides with frontmatter, the --- serves as the separator
    const yaml = YAML.stringify(slideOptions, { indent: 2 });
    if (includeStartingSeparator) {
      parts.push(`---\n${yaml}---`);
    } else {
      parts.push(`${yaml}---`);
    }
    parts.push('');
  }

  // Add slide content
  parts.push(slide.content);

  // Add speaker notes if present
  if (slide.notes) {
    parts.push('');
    parts.push('<!--');
    parts.push(slide.notes);
    parts.push('-->');
  }

  return parts.join('\n');
}

/**
 * Generate complete Slidev markdown from presentation object
 */
export function generateSlidevMarkdown(presentation: Presentation): string {
  const parts: string[] = [];

  // Process slides
  for (let i = 0; i < presentation.slides.length; i++) {
    const slide = presentation.slides[i];

    // Infer layout if not specified
    if (!slide.layout) {
      slide.layout = inferLayout(slide);
    }

    if (i === 0) {
      // First slide: merge its properties into global frontmatter
      const firstSlideConfig = { ...presentation.config };
      if (slide.layout && slide.layout !== 'default') {
        firstSlideConfig.layout = slide.layout;
      }
      if (slide.class) {
        firstSlideConfig.class = slide.class;
      }
      parts.push(buildFrontmatter(firstSlideConfig));
      parts.push('');
      parts.push(slide.content);
      if (slide.notes) {
        parts.push('');
        parts.push('<!--');
        parts.push(slide.notes);
        parts.push('-->');
      }
    } else {
      // Subsequent slides
      const slideOptions = getSlideOptions(slide);
      const hasFrontmatter = Object.keys(slideOptions).length > 0;

      if (hasFrontmatter) {
        // Slide with frontmatter: the --- is part of the frontmatter block
        parts.push('\n');
        parts.push(buildSlideMarkdown(slide, true));
      } else {
        // Slide without frontmatter: just separator + content
        parts.push(SLIDE_SEPARATOR);
        parts.push(slide.content);
        if (slide.notes) {
          parts.push('');
          parts.push('<!--');
          parts.push(slide.notes);
          parts.push('-->');
        }
      }
    }
  }

  return parts.join('\n');
}

/**
 * Create a basic presentation structure
 */
export function createPresentation(
  config: Partial<PresentationConfig> = {},
  slides: Slide[] = []
): Presentation {
  return {
    config: {
      theme: 'seriph',
      title: 'Presentation',
      ...config,
    },
    slides,
  };
}

/**
 * Parse raw markdown content into slides (for round-trip editing)
 */
export function parseMarkdownToSlides(markdown: string): Presentation {
  const slides: Slide[] = [];
  let config: PresentationConfig = {};

  // Split by slide separator
  const parts = markdown.split(/\n---\n/);

  for (let i = 0; i < parts.length; i++) {
    const part = parts[i].trim();

    if (i === 0 && part.startsWith('---')) {
      // Parse global frontmatter
      const frontmatterMatch = part.match(/^---\n([\s\S]*?)\n---/);
      if (frontmatterMatch) {
        try {
          config = YAML.parse(frontmatterMatch[1]) || {};
        } catch {
          // Ignore parse errors
        }
        // Get content after frontmatter
        const contentAfter = part.slice(frontmatterMatch[0].length).trim();
        if (contentAfter) {
          slides.push({ content: contentAfter });
        }
      } else {
        slides.push({ content: part });
      }
    } else if (part) {
      // Parse slide with optional frontmatter
      let slideContent = part;
      let slideOptions: Record<string, unknown> = {};

      if (part.startsWith('---')) {
        const frontmatterMatch = part.match(/^---\n([\s\S]*?)\n---/);
        if (frontmatterMatch) {
          try {
            slideOptions = YAML.parse(frontmatterMatch[1]) || {};
          } catch {
            // Ignore parse errors
          }
          slideContent = part.slice(frontmatterMatch[0].length).trim();
        }
      }

      slides.push({
        ...slideOptions,
        content: slideContent,
      } as Slide);
    }
  }

  return { config, slides };
}
