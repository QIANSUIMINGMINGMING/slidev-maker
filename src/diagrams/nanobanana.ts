import fs from 'fs/promises';
import path from 'path';

const OPENROUTER_API_URL = 'https://openrouter.ai/api/v1/chat/completions';

interface ImageConfig {
  image_size?: '2K' | '4K';
  aspect_ratio?: '1:1' | '16:9' | '9:16' | '4:3';
}

interface NanoBananaResponse {
  choices: {
    message: {
      content?: Array<{
        type: string;
        image_url?: { url: string };
      }>;
      images?: Array<{
        type: string;
        image_url?: { url: string };
      }>;
    };
  }[];
}

/**
 * Generate a reference image using NanoBanana (Gemini image model via OpenRouter)
 */
export async function generateReferenceImage(
  prompt: string,
  outputPath: string,
  options: ImageConfig = {}
): Promise<string> {
  const apiKey = process.env.OPENROUTER_API_KEY;
  if (!apiKey) {
    throw new Error('OPENROUTER_API_KEY environment variable not set');
  }

  const payload = {
    model: 'google/gemini-3-pro-image-preview',
    modalities: ['image', 'text'],
    messages: [{ role: 'user', content: prompt }],
    image_config: {
      image_size: options.image_size || '2K',
      aspect_ratio: options.aspect_ratio || '16:9',
    },
  };

  const response = await fetch(OPENROUTER_API_URL, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${apiKey}`,
      'HTTP-Referer': 'https://github.com/slidev-maker',
      'X-Title': 'Slidev Maker Diagram Generator',
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`NanoBanana API error: ${response.status} - ${errorText}`);
  }

  const data = (await response.json()) as NanoBananaResponse;
  const message = data.choices?.[0]?.message;

  let imageBase64: string | null = null;

  // Try new format: message.images
  if (message?.images) {
    for (const img of message.images) {
      if (img.type === 'image_url' && img.image_url?.url) {
        const dataUrl = img.image_url.url;
        const [, b64data] = dataUrl.split(',', 2);
        imageBase64 = b64data;
        break;
      }
    }
  }

  // Try old format: message.content
  if (!imageBase64 && Array.isArray(message?.content)) {
    for (const block of message.content) {
      if (block.type === 'image_url' && block.image_url?.url) {
        const dataUrl = block.image_url.url;
        const [, b64data] = dataUrl.split(',', 2);
        imageBase64 = b64data;
        break;
      }
    }
  }

  if (!imageBase64) {
    throw new Error('No image found in NanoBanana response');
  }

  // Save image
  const imageBytes = Buffer.from(imageBase64, 'base64');
  await fs.mkdir(path.dirname(outputPath), { recursive: true });
  await fs.writeFile(outputPath, imageBytes);

  return outputPath;
}

/**
 * Build a prompt for diagram generation
 */
export function buildDiagramPrompt(
  description: string,
  style: 'architecture' | 'flowchart' | 'sequence' | 'network' = 'architecture'
): string {
  const styleGuides: Record<string, string> = {
    architecture: `
Design a clean, professional architecture diagram with:
- White or light gray background
- Rectangular boxes for components with rounded corners
- Clear directional arrows showing data/control flow
- Consistent color palette (blues, grays, with accent colors for highlights)
- Modern sans-serif font labels
- Proper spacing and alignment
- No decorative elements, focus on clarity`,

    flowchart: `
Design a clean flowchart diagram with:
- White background
- Standard flowchart shapes (rectangles for process, diamonds for decisions, ovals for start/end)
- Clear directional arrows
- Consistent color coding
- Readable labels inside shapes
- Proper vertical or horizontal flow`,

    sequence: `
Design a sequence diagram with:
- White background
- Vertical lifelines for each participant
- Horizontal arrows for messages
- Clear labels on arrows
- Activation boxes on lifelines
- Proper spacing between participants`,

    network: `
Design a network topology diagram with:
- Light background
- Icons or boxes for network devices
- Lines showing connections
- Labels for devices and connections
- Logical grouping of related components`,
  };

  return `${styleGuides[style]}

Diagram to create:
${description}

Requirements:
- Keep it simple and readable
- Use consistent visual language
- Ensure all text is legible
- Export quality suitable for academic papers`;
}
