/**
 * AI Provider interface for slide generation
 */

export interface TextContent {
  type: 'text';
  text: string;
}

export interface ImageContent {
  type: 'image_url';
  image_url: {
    url: string; // Can be data:image/png;base64,... or a URL
  };
}

export type MessageContent = string | (TextContent | ImageContent)[];

export interface Message {
  role: 'system' | 'user' | 'assistant';
  content: MessageContent;
}

export interface CompletionOptions {
  model?: string;
  temperature?: number;
  maxTokens?: number;
}

export interface AIProvider {
  /**
   * Generate a completion from messages
   */
  complete(messages: Message[], options?: CompletionOptions): Promise<string>;

  /**
   * Check if the provider is configured and available
   */
  isAvailable(): boolean;
}

/**
 * Default model configurations
 */
export const DEFAULT_MODELS = {
  openrouter: 'google/gemini-2.0-flash-001',
  vision: 'anthropic/claude-sonnet-4', // Use Claude for vision tasks
  fallback: 'google/gemini-2.0-flash-001',
};
