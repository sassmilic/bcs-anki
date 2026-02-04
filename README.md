# BCS-Anki Flashcard Generator

A command-line tool that generates Anki flashcards for Bosnian/Croatian/Serbian (BCS) vocabulary learning. Given a list of words, it creates:

1. **Cloze definition cards** - Word definitions with grammatical information
2. **Cloze sentence cards** - Three example sentences showing different word forms
3. **Image cards** - Visual representations for better retention

## Features

- **Automatic ijekavian dialect conversion** - Ekavian input is converted to ijekavian
- **Smart image selection** - Uses stock photos for concrete objects, AI-generated images for abstract concepts
- **Progress tracking** - Resume interrupted processing sessions
- **Configurable** - API keys, output paths, and generation parameters via config file

## Installation

```bash
# Clone the repository
git clone https://github.com/your-repo/bcs-anki.git
cd bcs-anki

# Install with pip
pip install -e .

# Or install with development dependencies
pip install -e ".[dev]"
```

## Quick Start

1. **Set up your API key:**

   ```bash
   export OPENAI_API_KEY="your-api-key"
   ```

2. **Create a words file** (`words.txt`):

   ```
   zanesenjak
   postupati
   jabuka
   na vrh jezika
   ```

3. **Generate flashcards:**

   ```bash
   bcs-anki generate words.txt -o output.csv
   ```

4. **Copy images to Anki and import the CSV:**

   ```bash
   bcs-anki copy-media --from ./temp_images --to ~/Anki2/User/collection.media
   ```

## Commands

### `generate`

Generate flashcards from a word list:

```bash
bcs-anki generate words.txt [OPTIONS]

Options:
  -o, --output PATH      Output CSV file path
  -c, --config PATH      Path to config file
  --anki-media PATH      Path to Anki media folder
  -r, --resume           Resume from checkpoint
  --fresh                Start fresh, ignore checkpoint
  -v, --verbose          Verbose output
  --dry-run              Preview without API calls
```

### `copy-media`

Copy generated images to Anki's media folder:

```bash
bcs-anki copy-media --from ./temp_images --to /path/to/Anki2/User/collection.media
```

### `status`

Check processing progress:

```bash
bcs-anki status words.txt
```

### `validate`

Validate a generated CSV file:

```bash
bcs-anki validate output.csv
```

### `init-config`

Create a default configuration file:

```bash
bcs-anki init-config -o config.yaml
```

## Configuration

Create a `config.yaml` file or use environment variables:

```yaml
# API Configuration
# openai_api_key: "sk-..."  # Or use OPENAI_API_KEY env var
image_generation_model: "dall-e-3"
image_size: "1024x1024"

# Stock Image API (optional)
stock_image_api: "unsplash"  # unsplash, pexels, or pixabay
# stock_image_api_key: "..."  # Or use UNSPLASH_API_KEY env var

# Paths
output_folder: "./output"
temp_image_folder: "./temp_images"
log_file: "./processing.log"

# Processing
rate_limit_delay_seconds: 2
tags: "bcs naski"

# LLM for text generation
llm_model: "gpt-4o"
```

### Environment Variables

- `OPENAI_API_KEY` - OpenAI API key (required)
- `UNSPLASH_API_KEY` - Unsplash API key (optional, for stock images)
- `PEXELS_API_KEY` - Pexels API key (optional)
- `PIXABAY_API_KEY` - Pixabay API key (optional)

## Output Format

### CSV File

The generated CSV is formatted for direct Anki import:

```
#separator:Tab
#html:true
#notetype column:1
#tags column:4
Cloze	{{c1::zanesenjak}} (imenica, muški rod)<br>– osoba koja je snažno zanesena...		bcs naski
Cloze	1. U kriznim situacijama treba {{c1::postupati}} smireno...<br>2. ...		bcs naski
Basic (and reversed card)	<img src="zanesenjak_a3f2b1.png">	zanesenjak	bcs naski
```

### Card Types

**Cloze Definition:**
```
{{c1::word}} (part of speech, grammatical info)
– definition in BCS ijekavian dialect
```

**Cloze Sentences:**
```
1. Sentence with {{c1::word_form_1}}
2. Sentence with {{c1::word_form_2}}
3. Sentence with {{c1::word_form_3}}
```

**Image Card (Basic and Reversed):**
- Front: Image
- Back: Word in canonical form

## Importing to Anki

1. Copy all images from `temp_images/` to your Anki media folder
2. In Anki, go to **File → Import**
3. Select the generated CSV file
4. Anki will automatically detect the format from the header comments

## Development

### Running Tests

```bash
pytest
```

### Code Quality

```bash
# Linting
ruff check src tests

# Type checking
mypy src
```

## License

MIT License
