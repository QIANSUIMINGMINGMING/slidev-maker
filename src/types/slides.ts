/**
 * Slide layout types supported by Slidev
 */
export type SlideLayout =
  | 'default'
  | 'cover'
  | 'center'
  | 'two-cols'
  | 'two-cols-header'
  | 'image'
  | 'image-left'
  | 'image-right'
  | 'section'
  | 'statement'
  | 'fact'
  | 'quote'
  | 'end';

/**
 * Frontmatter configuration for the presentation
 */
export interface PresentationConfig {
  theme?: string;
  title?: string;
  info?: string;
  author?: string;
  keywords?: string;
  class?: string;
  drawings?: {
    persist?: boolean;
  };
  transition?: string;
  mdc?: boolean;
  [key: string]: unknown;
}

/**
 * Individual slide definition
 */
export interface Slide {
  layout?: SlideLayout;
  title?: string;
  content: string;
  notes?: string;
  class?: string;
  clicks?: number;
  transition?: string;
  image?: string;
  backgroundImage?: string;
  [key: string]: unknown;
}

/**
 * Complete presentation structure
 */
export interface Presentation {
  config: PresentationConfig;
  slides: Slide[];
}

/**
 * Outline item from parsed text
 */
export interface OutlineItem {
  level: number;
  text: string;
  children: OutlineItem[];
}

/**
 * Parsed outline structure
 */
export interface ParsedOutline {
  title?: string;
  items: OutlineItem[];
}

/**
 * AI generation options
 */
export interface GenerationOptions {
  topic?: string;
  time?: string; // e.g., "15m", "30m", "1h"
  slideCount?: number;
  style?: 'professional' | 'casual' | 'academic';
  includeCode?: boolean;
  language?: string;
}

/**
 * CLI command options
 */
export interface GenerateCommandOptions {
  topic?: string;
  input?: string;
  time?: string;
  theme?: string;
  output?: string;
  slides?: number;
}

export interface ExportCommandOptions {
  format: 'pdf' | 'pptx' | 'png';
  output?: string;
  input?: string;
}

export interface PreviewCommandOptions {
  input?: string;
  port?: number;
}
