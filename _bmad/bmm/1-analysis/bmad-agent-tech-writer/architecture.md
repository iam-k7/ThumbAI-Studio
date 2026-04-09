# System Architecture - AI Thumbnail Studio

## Overview

The system follows a modular AI pipeline:

User Input → Prompt Engine → Image Generation → Post-processing → Output

## Components

### 1. Prompt Engine

* Uses Ollama (Llama3/Mistral)
* Converts user input into structured prompts

### 2. Image Generation

* Stable Diffusion XL (Diffusers)
* ControlNet for sketch/image guidance

### 3. Post-processing

* Resize to 1280x720
* Enhance contrast and brightness
* Convert PNG → JPG

### 4. Text Overlay

* PIL ImageDraw
* Add bold title text with shadow

### 5. Backend

* FastAPI
* Handles API requests

### 6. UI

* Streamlit
* User interaction layer

## Data Flow

1. User inputs prompt or image
2. Prompt is structured
3. Image generated using SDXL
4. Image enhanced and formatted
5. Output displayed and downloadable

## Scalability

* Modular services
* Can integrate with cloud or OTT pipelines

## Conclusion

Architecture is designed for real-world AI media systems with scalability and modularity.
