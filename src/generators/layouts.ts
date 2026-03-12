import type { Slide, SlideLayout } from '../types/slides.js';

/**
 * Layout template generators for different slide types
 */

/**
 * Generate a cover/title slide
 */
export function coverSlide(title: string, subtitle?: string): Slide {
  let content = `# ${title}`;
  if (subtitle) {
    content += `\n\n${subtitle}`;
  }
  return {
    layout: 'cover',
    content,
  };
}

/**
 * Generate a section divider slide
 */
export function sectionSlide(title: string): Slide {
  return {
    layout: 'section',
    content: `# ${title}`,
  };
}

/**
 * Generate a centered content slide
 */
export function centerSlide(content: string): Slide {
  return {
    layout: 'center',
    content,
  };
}

/**
 * Generate a default content slide with title
 */
export function contentSlide(title: string, bullets: string[]): Slide {
  const bulletContent = bullets.map((b) => `- ${b}`).join('\n');
  return {
    layout: 'default',
    content: `# ${title}\n\n${bulletContent}`,
  };
}

/**
 * Generate a two-column slide
 */
export function twoColsSlide(
  title: string,
  leftContent: string,
  rightContent: string
): Slide {
  return {
    layout: 'two-cols',
    content: `# ${title}\n\n::left::\n\n${leftContent}\n\n::right::\n\n${rightContent}`,
  };
}

/**
 * Generate a code slide
 */
export function codeSlide(
  title: string,
  code: string,
  language: string = 'typescript'
): Slide {
  return {
    layout: 'default',
    content: `# ${title}\n\n\`\`\`${language}\n${code}\n\`\`\``,
  };
}

/**
 * Generate an image slide
 */
export function imageSlide(
  title: string,
  imagePath: string,
  description?: string
): Slide {
  let content = `# ${title}\n\n![${description || title}](${imagePath})`;
  if (description) {
    content += `\n\n${description}`;
  }
  return {
    layout: 'image',
    image: imagePath,
    content,
  };
}

/**
 * Generate a quote slide
 */
export function quoteSlide(quote: string, author?: string): Slide {
  let content = `> ${quote}`;
  if (author) {
    content += `\n\n— ${author}`;
  }
  return {
    layout: 'quote',
    content,
  };
}

/**
 * Generate a fact/statistic slide
 */
export function factSlide(fact: string, description?: string): Slide {
  let content = `# ${fact}`;
  if (description) {
    content += `\n\n${description}`;
  }
  return {
    layout: 'fact',
    content,
  };
}

/**
 * Generate an end/thank you slide
 */
export function endSlide(message: string = 'Thank You!'): Slide {
  return {
    layout: 'end',
    content: `# ${message}`,
  };
}

/**
 * Get appropriate layout based on content type
 */
export function inferLayout(slide: Partial<Slide>): SlideLayout {
  const content = slide.content || '';

  // Check for code blocks
  if (content.includes('```')) {
    return 'default';
  }

  // Check for two-column markers
  if (content.includes('::left::') || content.includes('::right::')) {
    return 'two-cols';
  }

  // Check for images
  if (content.includes('![') || slide.image) {
    return 'image';
  }

  // Check for quotes
  if (content.startsWith('>')) {
    return 'quote';
  }

  // Default layout
  return slide.layout || 'default';
}
