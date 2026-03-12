import type { AIProvider, Message, TextContent, ImageContent } from '../ai/provider.js';
import { DEFAULT_MODELS } from '../ai/provider.js';
import { embedIcon, iconBox as createIconBox } from './iconify.js';

/**
 * SVG generation options
 */
export interface SvgOptions {
  width?: number;
  height?: number;
  style?: 'minimal' | 'detailed' | 'academic';
  colorScheme?: 'default' | 'grayscale' | 'colorful';
}

/**
 * System prompt for SVG diagram generation
 */
const SVG_SYSTEM_PROMPT = `You are an expert SVG diagram generator. Your task is to create clean, professional SVG diagrams suitable for presentations and academic papers.

Guidelines for SVG generation:
1. Use a clean, minimal design with proper whitespace
2. Use consistent colors from a professional palette
3. Include proper arrowhead markers for directional flows
4. Use rounded rectangles (rx attribute) for boxes
5. Ensure text is readable with appropriate font sizes
6. Add proper spacing between elements
7. Use semantic grouping with <g> elements

Color palette to use:
- Background: #FFFFFF or #F5F5F5
- Primary boxes: #E3F2FD (light blue) with #1976D2 stroke
- Secondary boxes: #FFF3E0 (light orange) with #F57C00 stroke
- Accent boxes: #E8F5E9 (light green) with #388E3C stroke
- Arrows/lines: #424242
- Text: #212121
- Labels: #757575

SVG structure:
- Always include xmlns="http://www.w3.org/2000/svg"
- Define reusable markers in <defs>
- Use viewBox for scalability
- Keep coordinates precise

Output ONLY the SVG code, no markdown code blocks or explanations.`;

/**
 * Build user prompt for SVG generation
 */
function buildSvgPrompt(
  description: string,
  options: SvgOptions = {}
): string {
  const width = options.width || 1200;
  const height = options.height || 600;
  const style = options.style || 'minimal';
  const colorScheme = options.colorScheme || 'default';

  return `Create an SVG diagram with the following specifications:

Dimensions: ${width}x${height} pixels
Style: ${style}
Color scheme: ${colorScheme}

Diagram description:
${description}

Requirements:
- Output only valid SVG code
- Include arrowhead markers if there are connections
- Use proper text anchoring for labels
- Ensure all elements are within the viewBox
- Make it suitable for export to PDF`;
}

/**
 * Generate SVG diagram using AI
 */
export async function generateSvgDiagram(
  provider: AIProvider,
  description: string,
  options: SvgOptions = {}
): Promise<string> {
  const messages: Message[] = [
    { role: 'system', content: SVG_SYSTEM_PROMPT },
    { role: 'user', content: buildSvgPrompt(description, options) },
  ];

  const response = await provider.complete(messages, {
    temperature: 0.3, // Lower temperature for more consistent output
    maxTokens: 8192,
  });

  // Clean up response - extract SVG if wrapped in code blocks
  let svg = response.trim();

  // Remove markdown code blocks if present
  const svgMatch = svg.match(/```(?:svg|xml)?\s*([\s\S]*?)```/);
  if (svgMatch) {
    svg = svgMatch[1].trim();
  }

  // Validate it starts with <svg
  if (!svg.startsWith('<svg')) {
    // Try to find SVG in the response
    const svgStart = svg.indexOf('<svg');
    const svgEnd = svg.lastIndexOf('</svg>');
    if (svgStart !== -1 && svgEnd !== -1) {
      svg = svg.slice(svgStart, svgEnd + 6);
    } else {
      throw new Error('Generated content is not valid SVG');
    }
  }

  return svg;
}

/**
 * Generate SVG that matches a reference image
 */
export async function generateSvgFromReference(
  provider: AIProvider,
  description: string,
  referenceImageBase64: string,
  options: SvgOptions = {}
): Promise<string> {
  const width = options.width || 1200;
  const height = options.height || 600;

  const messages: Message[] = [
    { role: 'system', content: SVG_SYSTEM_PROMPT },
    {
      role: 'user',
      content: [
        {
          type: 'text',
          text: `Look at this reference image and recreate it as an SVG diagram.

Dimensions: ${width}x${height} pixels
Style: Clean and professional

Description of what to create:
${description}

Recreate this diagram as SVG code. Match the layout, positioning, and visual style as closely as possible. Output only the SVG code.`,
        },
        {
          type: 'image_url',
          image_url: {
            url: `data:image/png;base64,${referenceImageBase64}`,
          },
        },
      ] as unknown as string,
    },
  ];

  const response = await provider.complete(messages, {
    temperature: 0.2,
    maxTokens: 8192,
  });

  // Clean up and validate SVG
  let svg = response.trim();
  const svgMatch = svg.match(/```(?:svg|xml)?\s*([\s\S]*?)```/);
  if (svgMatch) {
    svg = svgMatch[1].trim();
  }

  if (!svg.startsWith('<svg')) {
    const svgStart = svg.indexOf('<svg');
    const svgEnd = svg.lastIndexOf('</svg>');
    if (svgStart !== -1 && svgEnd !== -1) {
      svg = svg.slice(svgStart, svgEnd + 6);
    } else {
      throw new Error('Generated content is not valid SVG');
    }
  }

  return svg;
}

/**
 * Common diagram templates
 */
export const DiagramTemplates = {
  /**
   * Simple box with label
   */
  box(x: number, y: number, width: number, height: number, label: string, fill = '#E3F2FD', stroke = '#1976D2'): string {
    return `<g>
  <rect x="${x}" y="${y}" width="${width}" height="${height}" fill="${fill}" stroke="${stroke}" stroke-width="2" rx="8"/>
  <text x="${x + width / 2}" y="${y + height / 2}" text-anchor="middle" dominant-baseline="middle" font-family="Arial, sans-serif" font-size="14" fill="#212121">${label}</text>
</g>`;
  },

  /**
   * Arrow between two points
   */
  arrow(x1: number, y1: number, x2: number, y2: number): string {
    return `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#424242" stroke-width="2" marker-end="url(#arrowhead)"/>`;
  },

  /**
   * Arrowhead marker definition
   */
  arrowheadDef(): string {
    return `<defs>
  <marker id="arrowhead" markerWidth="10" markerHeight="7" refX="10" refY="3.5" orient="auto">
    <polygon points="0 0, 10 3.5, 0 7" fill="#424242"/>
  </marker>
</defs>`;
  },

  /**
   * Create a basic architecture diagram SVG wrapper
   */
  wrapSvg(content: string, width = 1200, height = 600): string {
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}">
  <rect width="100%" height="100%" fill="#FFFFFF"/>
  ${this.arrowheadDef()}
  ${content}
</svg>`;
  },

  /**
   * Embed an Iconify icon at position
   * @param name - Icon name in "prefix:name" format (e.g., "mdi:database", "logos:kubernetes")
   * @param x - X position
   * @param y - Y position
   * @param size - Icon size (default: 24)
   * @param color - Icon color (default: currentColor)
   * @example icon('mdi:database', 100, 50, 48, '#1976D2')
   */
  icon(name: string, x: number, y: number, size: number = 24, color?: string): string {
    return embedIcon(name, x, y, size, color);
  },

  /**
   * Box with Iconify icon and label
   * @param x - X position
   * @param y - Y position
   * @param w - Box width
   * @param h - Box height
   * @param iconName - Icon name in "prefix:name" format
   * @param label - Text label
   * @param fill - Box fill color (default: light blue)
   * @param stroke - Box stroke color (default: blue)
   * @param iconColor - Icon color (default: stroke color)
   * @example iconBox(100, 50, 120, 80, 'mdi:server', 'Server')
   */
  iconBox(
    x: number,
    y: number,
    w: number,
    h: number,
    iconName: string,
    label: string,
    fill = '#E3F2FD',
    stroke = '#1976D2',
    iconColor?: string
  ): string {
    return createIconBox(x, y, w, h, iconName, label, {
      fill,
      stroke,
      iconColor: iconColor || stroke,
      iconSize: Math.min(32, h - 40),
    });
  },
};
