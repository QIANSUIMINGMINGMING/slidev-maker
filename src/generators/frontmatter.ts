import YAML from 'yaml';
import type { PresentationConfig } from '../types/slides.js';

/**
 * Default presentation configuration
 */
export const defaultConfig: PresentationConfig = {
  theme: 'seriph',
  title: 'Presentation',
  class: 'text-center',
  drawings: {
    persist: false,
  },
  transition: 'slide-left',
  mdc: true,
};

/**
 * Build YAML frontmatter for presentation
 */
export function buildFrontmatter(config: Partial<PresentationConfig> = {}): string {
  const mergedConfig = { ...defaultConfig, ...config };
  const yaml = YAML.stringify(mergedConfig, { indent: 2 });
  return `---\n${yaml}---`;
}

/**
 * Build slide-level frontmatter
 */
export function buildSlideFrontmatter(options: Record<string, unknown>): string {
  if (Object.keys(options).length === 0) {
    return '';
  }
  const yaml = YAML.stringify(options, { indent: 2 });
  return `---\n${yaml}---`;
}
