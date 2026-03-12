import type { AIProvider, Message, CompletionOptions } from './provider.js';
import { DEFAULT_MODELS } from './provider.js';

const OPENROUTER_API_URL = 'https://openrouter.ai/api/v1/chat/completions';

interface OpenRouterResponse {
  choices: {
    message: {
      content: string;
    };
  }[];
  error?: {
    message: string;
  };
}

/**
 * OpenRouter AI Provider
 */
export class OpenRouterProvider implements AIProvider {
  private apiKey: string;
  private defaultModel: string;

  constructor(apiKey?: string, defaultModel?: string) {
    this.apiKey = apiKey || process.env.OPENROUTER_API_KEY || '';
    this.defaultModel = defaultModel || DEFAULT_MODELS.openrouter;
  }

  isAvailable(): boolean {
    return !!this.apiKey;
  }

  async complete(messages: Message[], options: CompletionOptions = {}): Promise<string> {
    if (!this.isAvailable()) {
      throw new Error(
        'OpenRouter API key not configured. Set OPENROUTER_API_KEY environment variable.'
      );
    }

    const model = options.model || this.defaultModel;
    const temperature = options.temperature ?? 0.7;
    const maxTokens = options.maxTokens ?? 4096;

    const response = await fetch(OPENROUTER_API_URL, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${this.apiKey}`,
        'HTTP-Referer': 'https://github.com/slidev-maker',
        'X-Title': 'Slidev Maker',
      },
      body: JSON.stringify({
        model,
        messages,
        temperature,
        max_tokens: maxTokens,
      }),
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`OpenRouter API error: ${response.status} - ${errorText}`);
    }

    const data = (await response.json()) as OpenRouterResponse;

    if (data.error) {
      throw new Error(`OpenRouter error: ${data.error.message}`);
    }

    if (!data.choices || data.choices.length === 0) {
      throw new Error('No response from OpenRouter');
    }

    return data.choices[0].message.content;
  }
}

/**
 * Create a configured OpenRouter provider
 */
export function createOpenRouterProvider(
  apiKey?: string,
  model?: string
): OpenRouterProvider {
  return new OpenRouterProvider(apiKey, model);
}
