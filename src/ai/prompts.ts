import type { AIProvider, Message } from './provider.js';
import type { GenerationOptions, Slide, Presentation } from '../types/slides.js';

/**
 * Parse time string to minutes
 */
function parseTimeToMinutes(time: string): number {
  const match = time.match(/^(\d+)(m|min|h|hr|hour)?$/i);
  if (!match) return 15; // Default 15 minutes

  const value = parseInt(match[1], 10);
  const unit = (match[2] || 'm').toLowerCase();

  if (unit.startsWith('h')) {
    return value * 60;
  }
  return value;
}

/**
 * Calculate optimal slide count based on time
 * Rule of thumb: 2-3 minutes per slide
 */
function calculateSlideCount(timeMinutes: number): number {
  // Approximately 2.5 minutes per slide
  const count = Math.round(timeMinutes / 2.5);
  // Minimum 3 slides (title, content, end), maximum reasonable limit
  return Math.max(3, Math.min(count, 50));
}

/**
 * System prompt for slide generation
 */
const SYSTEM_PROMPT = `You are an expert presentation designer. Your task is to create engaging, well-structured presentation slides.

Guidelines:
1. Each slide should have a clear, concise title
2. Use bullet points for content (3-5 per slide max)
3. Include variety: use different slide types (section dividers, code examples when relevant, key takeaways)
4. Keep text minimal - presentations are visual aids, not documents
5. End with a summary or call-to-action slide

Output format: Return a JSON array of slide objects with this structure:
{
  "slides": [
    {
      "type": "cover" | "section" | "content" | "code" | "quote" | "end",
      "title": "Slide Title",
      "bullets": ["Point 1", "Point 2"],
      "code": { "language": "typescript", "content": "code here" },
      "quote": { "text": "quote", "author": "author" },
      "notes": "Speaker notes (optional)"
    }
  ]
}

Only include fields relevant to the slide type.`;

/**
 * Build user prompt for topic-based generation
 */
function buildTopicPrompt(topic: string, options: GenerationOptions): string {
  const timeMinutes = options.time ? parseTimeToMinutes(options.time) : 15;
  const slideCount = options.slideCount || calculateSlideCount(timeMinutes);

  let prompt = `Create a presentation about: "${topic}"

Requirements:
- Number of slides: approximately ${slideCount} slides
- Presentation duration: ${timeMinutes} minutes
- Style: ${options.style || 'professional'}`;

  if (options.includeCode) {
    prompt += `\n- Include code examples where appropriate`;
  }

  if (options.language) {
    prompt += `\n- Present in ${options.language}`;
  }

  prompt += `\n
Create a well-structured presentation with:
1. A compelling title slide
2. An agenda/overview slide
3. Main content slides covering key points
4. Summary/takeaways slide
5. Thank you/Q&A slide

Return ONLY valid JSON.`;

  return prompt;
}

/**
 * Build prompt for expanding outline bullets
 */
function buildOutlineExpansionPrompt(outline: string): string {
  return `Expand this outline into detailed presentation slides:

${outline}

For each main point, create a slide with:
- A clear title
- 3-5 supporting bullet points
- Optional speaker notes

Return ONLY valid JSON in the specified format.`;
}

interface AISlide {
  type: 'cover' | 'section' | 'content' | 'code' | 'quote' | 'end';
  title?: string;
  subtitle?: string;
  bullets?: string[];
  code?: { language?: string; content: string };
  quote?: { text: string; author?: string };
  notes?: string;
}

interface AIResponse {
  slides: AISlide[];
}

/**
 * Convert AI response to Slide objects
 */
function convertAIResponseToSlides(response: AIResponse): Slide[] {
  return response.slides.map((aiSlide) => {
    let content = '';
    let layout: Slide['layout'] = 'default';

    switch (aiSlide.type) {
      case 'cover':
        layout = 'cover';
        content = `# ${aiSlide.title || 'Presentation'}`;
        if (aiSlide.subtitle) {
          content += `\n\n${aiSlide.subtitle}`;
        }
        break;

      case 'section':
        layout = 'section';
        content = `# ${aiSlide.title || ''}`;
        break;

      case 'content':
        content = `# ${aiSlide.title || ''}\n\n`;
        if (aiSlide.bullets) {
          content += aiSlide.bullets.map((b) => `- ${b}`).join('\n');
        }
        break;

      case 'code':
        content = `# ${aiSlide.title || ''}\n\n`;
        if (aiSlide.bullets) {
          content += aiSlide.bullets.map((b) => `- ${b}`).join('\n');
          content += '\n\n';
        }
        if (aiSlide.code) {
          const lang = aiSlide.code.language || 'typescript';
          content += `\`\`\`${lang}\n${aiSlide.code.content}\n\`\`\``;
        }
        break;

      case 'quote':
        layout = 'quote';
        if (aiSlide.quote) {
          content = `> ${aiSlide.quote.text}`;
          if (aiSlide.quote.author) {
            content += `\n\n— ${aiSlide.quote.author}`;
          }
        }
        break;

      case 'end':
        layout = 'end';
        content = `# ${aiSlide.title || 'Thank You!'}`;
        if (aiSlide.subtitle) {
          content += `\n\n${aiSlide.subtitle}`;
        }
        break;
    }

    const slide: Slide = {
      layout,
      content: content.trim(),
    };

    if (aiSlide.notes) {
      slide.notes = aiSlide.notes;
    }

    return slide;
  });
}

/**
 * Parse AI response JSON
 */
function parseAIResponse(responseText: string): AIResponse {
  // Try to extract JSON from the response
  let jsonStr = responseText.trim();

  // Remove markdown code blocks if present
  const codeBlockMatch = jsonStr.match(/```(?:json)?\s*([\s\S]*?)```/);
  if (codeBlockMatch) {
    jsonStr = codeBlockMatch[1].trim();
  }

  try {
    return JSON.parse(jsonStr);
  } catch {
    throw new Error(`Failed to parse AI response as JSON: ${responseText.substring(0, 200)}...`);
  }
}

/**
 * Generate slides from a topic using AI
 */
export async function generateFromTopic(
  provider: AIProvider,
  topic: string,
  options: GenerationOptions = {}
): Promise<Slide[]> {
  const messages: Message[] = [
    { role: 'system', content: SYSTEM_PROMPT },
    { role: 'user', content: buildTopicPrompt(topic, options) },
  ];

  const response = await provider.complete(messages, {
    temperature: 0.7,
    maxTokens: 8192,
  });

  const parsed = parseAIResponse(response);
  return convertAIResponseToSlides(parsed);
}

/**
 * Expand an outline into full slides using AI
 */
export async function expandOutline(
  provider: AIProvider,
  outline: string
): Promise<Slide[]> {
  const messages: Message[] = [
    { role: 'system', content: SYSTEM_PROMPT },
    { role: 'user', content: buildOutlineExpansionPrompt(outline) },
  ];

  const response = await provider.complete(messages, {
    temperature: 0.7,
    maxTokens: 8192,
  });

  const parsed = parseAIResponse(response);
  return convertAIResponseToSlides(parsed);
}

/**
 * Enhance existing slides with AI
 */
export async function enhanceSlides(
  provider: AIProvider,
  slides: Slide[]
): Promise<Slide[]> {
  const slideSummary = slides.map((s, i) => `Slide ${i + 1}: ${s.content.substring(0, 100)}...`).join('\n');

  const messages: Message[] = [
    { role: 'system', content: SYSTEM_PROMPT },
    {
      role: 'user',
      content: `Enhance these slides by improving titles, expanding bullet points, and adding speaker notes:\n\n${slideSummary}\n\nReturn the enhanced slides in JSON format.`,
    },
  ];

  const response = await provider.complete(messages, {
    temperature: 0.5,
    maxTokens: 8192,
  });

  const parsed = parseAIResponse(response);
  return convertAIResponseToSlides(parsed);
}
