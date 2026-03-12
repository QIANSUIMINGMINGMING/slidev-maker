import YAML from 'yaml';
import type { Presentation, Slide, PresentationConfig } from '../types/slides.js';

/**
 * JSON input format for slides
 */
interface JsonSlideInput {
  type?: string;  // Alias for layout
  layout?: string;
  title?: string;
  content?: string;
  bullets?: string[];
  code?: {
    language?: string;
    content: string;
  };
  image?: string;
  notes?: string;
  [key: string]: unknown;
}

interface JsonPresentationInput {
  config?: Partial<PresentationConfig>;
  slides: JsonSlideInput[];
}

/**
 * Convert JSON slide input to Slide object
 */
function convertJsonSlide(input: JsonSlideInput): Slide {
  let content = '';

  // Build content from various input types
  if (input.title) {
    content += `# ${input.title}\n\n`;
  }

  if (input.content) {
    content += input.content;
  }

  if (input.bullets && input.bullets.length > 0) {
    content += input.bullets.map((b) => `- ${b}`).join('\n');
  }

  if (input.code) {
    const lang = input.code.language || 'typescript';
    content += `\n\n\`\`\`${lang}\n${input.code.content}\n\`\`\``;
  }

  // Create slide object
  const slide: Slide = {
    content: content.trim(),
  };

  // Copy over standard properties
  // Support both 'type' and 'layout' - convert 'type' to 'layout'
  const layout = input.layout || input.type;
  if (layout) slide.layout = layout as Slide['layout'];
  if (input.image) slide.image = input.image;
  if (input.notes) slide.notes = input.notes;

  // Copy any additional properties (excluding type since we converted it)
  for (const [key, value] of Object.entries(input)) {
    if (!['layout', 'type', 'title', 'content', 'bullets', 'code', 'image', 'notes'].includes(key)) {
      (slide as Record<string, unknown>)[key] = value;
    }
  }

  return slide;
}

/**
 * Parse JSON input into presentation
 */
export function parseJsonInput(content: string): Presentation {
  const input = JSON.parse(content) as JsonPresentationInput;

  return {
    config: input.config || {},
    slides: input.slides.map(convertJsonSlide),
  };
}

/**
 * Parse YAML input into presentation
 */
export function parseYamlInput(content: string): Presentation {
  const input = YAML.parse(content) as JsonPresentationInput;

  return {
    config: input.config || {},
    slides: input.slides.map(convertJsonSlide),
  };
}

/**
 * Detect format and parse accordingly
 */
export function parseStructuredInput(content: string, filename?: string): Presentation {
  // Try to detect format from filename
  if (filename) {
    if (filename.endsWith('.json')) {
      return parseJsonInput(content);
    }
    if (filename.endsWith('.yaml') || filename.endsWith('.yml')) {
      return parseYamlInput(content);
    }
  }

  // Try to detect format from content
  const trimmed = content.trim();

  if (trimmed.startsWith('{') || trimmed.startsWith('[')) {
    return parseJsonInput(content);
  }

  // Assume YAML
  return parseYamlInput(content);
}
