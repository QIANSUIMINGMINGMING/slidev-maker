import { Command } from 'commander';
import fs from 'fs/promises';
import path from 'path';
import { spawn } from 'child_process';
import chalk from 'chalk';
import ora from 'ora';

import type {
  GenerateCommandOptions,
  ExportCommandOptions,
  PreviewCommandOptions,
  Slide,
  PresentationConfig,
} from '../types/slides.js';
import { generateSlidevMarkdown, createPresentation } from '../generators/markdown.js';
import { parseOutlineFile } from '../parsers/outline.js';
import { parseStructuredInput } from '../parsers/json.js';
import { createOpenRouterProvider } from '../ai/openrouter.js';
import { generateFromTopic, expandOutline } from '../ai/prompts.js';
import { coverSlide, contentSlide, endSlide } from '../generators/layouts.js';
import {
  generateReferenceImage,
  buildDiagramPrompt,
  generateSvgDiagram,
  generateSvgFromReference,
} from '../diagrams/index.js';

const DEFAULT_OUTPUT_DIR = './output';
const DEFAULT_SLIDES_FILE = 'slides.md';

/**
 * Diagram command options
 */
interface DiagramCommandOptions {
  description: string;
  style?: 'architecture' | 'flowchart' | 'sequence' | 'network';
  output?: string;
  reference?: boolean;
  width?: number;
  height?: number;
  slide?: boolean;
  title?: string;
}

/**
 * Ensure output directory exists
 */
async function ensureOutputDir(outputPath: string): Promise<void> {
  const dir = path.dirname(outputPath);
  await fs.mkdir(dir, { recursive: true });
}

/**
 * Detect input file type
 */
function detectInputType(filename: string): 'outline' | 'json' | 'yaml' | 'markdown' {
  const ext = path.extname(filename).toLowerCase();
  switch (ext) {
    case '.json':
      return 'json';
    case '.yaml':
    case '.yml':
      return 'yaml';
    case '.md':
      return 'markdown';
    default:
      return 'outline';
  }
}

/**
 * Generate slides from input file
 */
async function generateFromFile(inputPath: string): Promise<Slide[]> {
  const content = await fs.readFile(inputPath, 'utf-8');
  const inputType = detectInputType(inputPath);

  switch (inputType) {
    case 'json':
    case 'yaml': {
      const presentation = parseStructuredInput(content, inputPath);
      return presentation.slides;
    }
    case 'outline':
    default:
      return parseOutlineFile(content);
  }
}

/**
 * Create fallback slides when AI is not available
 */
function createFallbackSlides(topic: string): Slide[] {
  return [
    coverSlide(topic, 'Generated Presentation'),
    contentSlide('Overview', [
      'Introduction to the topic',
      'Key concepts',
      'Main points',
      'Conclusion',
    ]),
    contentSlide('Key Points', [
      'Add your first point here',
      'Add your second point here',
      'Add your third point here',
    ]),
    endSlide('Thank You!'),
  ];
}

/**
 * Generate command handler
 */
export async function handleGenerate(options: GenerateCommandOptions): Promise<void> {
  const spinner = ora('Generating slides...').start();

  try {
    let slides: Slide[] = [];
    let config: PresentationConfig = {
      theme: options.theme || 'seriph',
    };

    if (options.input) {
      // Generate from input file
      spinner.text = `Reading input file: ${options.input}`;
      slides = await generateFromFile(options.input);
    } else if (options.topic) {
      // Generate from topic using AI
      const provider = createOpenRouterProvider();

      if (provider.isAvailable()) {
        spinner.text = `Generating slides for: "${options.topic}"`;
        slides = await generateFromTopic(provider, options.topic, {
          time: options.time,
          slideCount: options.slides,
        });
      } else {
        spinner.warn('OpenRouter API key not found, generating basic template');
        slides = createFallbackSlides(options.topic);
      }

      config.title = options.topic;
    } else {
      spinner.fail('No input provided. Use --topic or --input');
      process.exit(1);
    }

    // Generate markdown
    spinner.text = 'Generating Slidev markdown...';
    const presentation = createPresentation(config, slides);
    const markdown = generateSlidevMarkdown(presentation);

    // Write output
    const outputDir = options.output || DEFAULT_OUTPUT_DIR;
    const outputPath = path.join(outputDir, DEFAULT_SLIDES_FILE);
    await ensureOutputDir(outputPath);
    await fs.writeFile(outputPath, markdown, 'utf-8');

    spinner.succeed(`Generated ${slides.length} slides: ${chalk.green(outputPath)}`);
    console.log(`\nTo preview: ${chalk.cyan(`npx slidev ${outputPath}`)}`);
  } catch (error) {
    spinner.fail(`Generation failed: ${error instanceof Error ? error.message : error}`);
    process.exit(1);
  }
}

/**
 * Export command handler
 */
export async function handleExport(options: ExportCommandOptions): Promise<void> {
  const spinner = ora('Exporting presentation...').start();

  try {
    const inputPath = options.input || path.join(DEFAULT_OUTPUT_DIR, DEFAULT_SLIDES_FILE);
    const outputPath = options.output || `presentation.${options.format}`;

    // Check if input file exists
    try {
      await fs.access(inputPath);
    } catch {
      spinner.fail(`Input file not found: ${inputPath}`);
      process.exit(1);
    }

    spinner.text = `Exporting to ${options.format}...`;

    // Build Slidev export command
    const args = ['slidev', 'export', inputPath];

    switch (options.format) {
      case 'pdf':
        args.push('--format', 'pdf');
        break;
      case 'pptx':
        args.push('--format', 'pptx');
        break;
      case 'png':
        args.push('--format', 'png');
        break;
    }

    args.push('--output', outputPath);

    // Run Slidev export
    const child = spawn('npx', args, {
      stdio: 'pipe',
      shell: true,
    });

    let stderr = '';
    child.stderr?.on('data', (data) => {
      stderr += data.toString();
    });

    await new Promise<void>((resolve, reject) => {
      child.on('close', (code) => {
        if (code === 0) {
          resolve();
        } else {
          reject(new Error(stderr || `Export failed with code ${code}`));
        }
      });
      child.on('error', reject);
    });

    spinner.succeed(`Exported to: ${chalk.green(outputPath)}`);
  } catch (error) {
    spinner.fail(`Export failed: ${error instanceof Error ? error.message : error}`);
    process.exit(1);
  }
}

/**
 * Preview command handler
 */
export async function handlePreview(options: PreviewCommandOptions): Promise<void> {
  const inputPath = options.input || path.join(DEFAULT_OUTPUT_DIR, DEFAULT_SLIDES_FILE);

  // Check if input file exists
  try {
    await fs.access(inputPath);
  } catch {
    console.error(chalk.red(`File not found: ${inputPath}`));
    console.log(`Run ${chalk.cyan('slidev-maker generate')} first to create slides.`);
    process.exit(1);
  }

  console.log(chalk.green(`Starting Slidev dev server for: ${inputPath}`));
  console.log(chalk.gray('Press Ctrl+C to stop\n'));

  // Build Slidev dev command
  const args = ['slidev', inputPath];

  if (options.port) {
    args.push('--port', options.port.toString());
  }

  // Run Slidev dev server
  const child = spawn('npx', args, {
    stdio: 'inherit',
    shell: true,
  });

  // Handle process exit
  process.on('SIGINT', () => {
    child.kill('SIGINT');
    process.exit(0);
  });

  child.on('error', (error) => {
    console.error(chalk.red(`Failed to start preview: ${error.message}`));
    process.exit(1);
  });
}

/**
 * Diagram command handler
 */
export async function handleDiagram(options: DiagramCommandOptions): Promise<void> {
  const spinner = ora('Generating diagram...').start();

  try {
    const outputDir = DEFAULT_OUTPUT_DIR;
    const svgFilename = options.output || 'diagram.svg';
    const svgPath = path.join(outputDir, svgFilename);

    await fs.mkdir(outputDir, { recursive: true });

    const provider = createOpenRouterProvider();
    if (!provider.isAvailable()) {
      spinner.fail('OpenRouter API key not configured. Set OPENROUTER_API_KEY environment variable.');
      process.exit(1);
    }

    let svg: string;

    if (options.reference) {
      // Step 1: Generate reference image with NanoBanana
      spinner.text = 'Generating reference image with NanoBanana...';
      const refImagePath = path.join(outputDir, 'diagram_reference.png');
      const diagramPrompt = buildDiagramPrompt(options.description, options.style || 'architecture');

      await generateReferenceImage(diagramPrompt, refImagePath, {
        image_size: '2K',
        aspect_ratio: '16:9',
      });

      spinner.text = 'Reference image generated. Creating SVG from reference...';

      // Step 2: Read reference image and generate SVG
      const imageBuffer = await fs.readFile(refImagePath);
      const imageBase64 = imageBuffer.toString('base64');

      svg = await generateSvgFromReference(provider, options.description, imageBase64, {
        width: options.width || 1200,
        height: options.height || 600,
      });

      console.log(chalk.gray(`\nReference image saved: ${refImagePath}`));
    } else {
      // Direct SVG generation without reference
      spinner.text = 'Generating SVG diagram...';
      svg = await generateSvgDiagram(provider, options.description, {
        width: options.width || 1200,
        height: options.height || 600,
        style: 'minimal',
      });
    }

    // Save SVG
    await fs.writeFile(svgPath, svg, 'utf-8');

    spinner.succeed(`Diagram saved: ${chalk.green(svgPath)}`);

    // Generate slide with embedded diagram if requested
    if (options.slide) {
      const slideTitle = options.title || 'Architecture Diagram';
      const slidePath = path.join(outputDir, 'diagram-slide.md');

      // Create a slide with the SVG embedded inline
      const slideContent = `---
theme: seriph
title: ${slideTitle}
layout: center
---

# ${slideTitle}

<div class="flex justify-center">

${svg}

</div>

<!--
${options.description}
-->
`;

      await fs.writeFile(slidePath, slideContent, 'utf-8');
      console.log(`\nSlide created: ${chalk.green(slidePath)}`);
      console.log(`Preview with: ${chalk.cyan(`npx slidev ${slidePath} --remote`)}`);
    } else {
      console.log(`\nTo convert to PDF: ${chalk.cyan(`inkscape ${svgPath} --export-type=pdf`)}`);
      console.log(`To add to slides manually:`);
      console.log(chalk.cyan(`  ![Diagram](./${svgFilename})`));
      console.log(`Or embed inline SVG in your slides.md`);
    }
  } catch (error) {
    spinner.fail(`Diagram generation failed: ${error instanceof Error ? error.message : error}`);
    process.exit(1);
  }
}

/**
 * Create CLI program
 */
export function createProgram(): Command {
  const program = new Command();

  program
    .name('slidev-maker')
    .description('CLI tool for automatically generating Slidev presentations')
    .version('1.0.0');

  // Generate command
  program
    .command('generate')
    .description('Generate a Slidev presentation')
    .option('-t, --topic <topic>', 'Topic for AI-generated slides')
    .option('-i, --input <file>', 'Input file (outline, JSON, or YAML)')
    .option('--time <duration>', 'Presentation duration (e.g., 15m, 30m, 1h)')
    .option('--theme <theme>', 'Slidev theme to use', 'seriph')
    .option('-o, --output <dir>', 'Output directory', DEFAULT_OUTPUT_DIR)
    .option('-s, --slides <count>', 'Target number of slides', parseInt)
    .action(handleGenerate);

  // Export command
  program
    .command('export')
    .description('Export presentation to PDF, PPTX, or PNG')
    .requiredOption('-f, --format <format>', 'Export format (pdf, pptx, png)')
    .option('-i, --input <file>', 'Input slides.md file')
    .option('-o, --output <file>', 'Output file path')
    .action(handleExport);

  // Preview command
  program
    .command('preview')
    .description('Start Slidev dev server to preview presentation')
    .option('-i, --input <file>', 'Input slides.md file')
    .option('-p, --port <port>', 'Port for dev server', parseInt)
    .action(handlePreview);

  // Diagram command
  program
    .command('diagram')
    .description('Generate SVG diagram for slides')
    .requiredOption('-d, --description <text>', 'Description of the diagram to create')
    .option('-s, --style <style>', 'Diagram style (architecture, flowchart, sequence, network)', 'architecture')
    .option('-o, --output <file>', 'Output filename', 'diagram.svg')
    .option('-r, --reference', 'Generate reference image first with NanoBanana')
    .option('-w, --width <pixels>', 'SVG width', parseInt)
    .option('--height <pixels>', 'SVG height', parseInt)
    .option('--slide', 'Also generate a Slidev slide with the diagram')
    .option('-t, --title <title>', 'Title for the diagram slide')
    .action(handleDiagram);

  return program;
}
