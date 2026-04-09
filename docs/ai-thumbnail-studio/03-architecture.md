# AI Thumbnail Studio

## Phase 3: Architecture

**BMAD Role:** `bmad-agent-architect` with `bmad-create-architecture`

## Architecture Goals

- Production-grade modularity
- Local-first deployment
- Pluggable model services
- Clear separation between orchestration, generation, and presentation

## High-Level Architecture

```mermaid
flowchart LR
    UI[Streamlit UI] --> API[FastAPI Backend]
    API --> ORCH[Thumbnail Orchestrator]
    ORCH --> STYLE[Style Mapping Service]
    ORCH --> OLLAMA[Ollama Prompt Optimizer]
    ORCH --> GEN[SDXL Generation Service]
    ORCH --> CTRL[ControlNet Conditioning]
    ORCH --> POST[Post-processing Service]
    ORCH --> TEXT[Text Overlay Service]
    POST --> STORE[Local Output Storage]
    TEXT --> STORE
    STORE --> UI
```

## Multi-Model Pipeline

### LLM Layer

- Runtime: Ollama
- Candidate local models: `llama3.1`, `mistral`
- Responsibility: prompt optimization, optional overlay headline derivation, structured prompt enrichment

### Image Generation Layer

- Runtime: Diffusers
- Primary model: Stable Diffusion XL
- Responsibility: thumbnail image generation from text prompts

### Structural Guidance Layer

- Runtime: ControlNet
- Responsibility: preserve layout or rough composition from uploaded sketches or reference images

## Backend Design

### FastAPI Responsibilities

- request validation
- route handling
- service orchestration
- output exposure
- error handling and health checks

### Modular Backend Structure

```text
app/
  services/
    ollama_service.py
    style_service.py
    generation_service.py
    postprocess_service.py
    overlay_service.py
    thumbnail_service.py
  routes/
    thumbnails.py
  utils/
    device.py
    file_utils.py
    image_ops.py
  schemas/
    thumbnail.py
```

## UI Design

- Frontend: Streamlit
- Responsibilities:
  - prompt entry
  - image upload or sketch input
  - style selection
  - variation count
  - output preview
  - JPG download

## Data Flow

```mermaid
sequenceDiagram
    participant User
    participant UI as Streamlit UI
    participant API as FastAPI
    participant Orchestrator
    participant Ollama
    participant SDXL
    participant ControlNet
    participant Output

    User->>UI: Enter prompt or upload sketch
    UI->>API: Submit generation request
    API->>Orchestrator: Validate and route request
    Orchestrator->>Ollama: Optimize prompt
    alt Text mode
        Orchestrator->>SDXL: Generate image variations
    else Image mode
        Orchestrator->>ControlNet: Prepare structural conditioning
        Orchestrator->>SDXL: Generate controlled variations
    end
    Orchestrator->>Output: Post-process, overlay text, export JPG
    Output-->>API: Return saved asset metadata
    API-->>UI: Send result payload
    UI-->>User: Preview and download thumbnails
```

## Scalability Considerations

- Keep services stateless except for lazy model caches
- Isolate model loading behind generation services so workers can scale independently later
- Use environment-based configuration for model swaps and device selection
- Preserve a mock mode for smoke tests and local CI without heavy model downloads
- Mount output storage separately so it can move to shared storage if multi-user deployment is needed

## Deployment Shape

### Local Single-Node Mode

- Streamlit on one port
- FastAPI on one port
- Ollama on localhost
- Diffusion models loaded locally with CPU or GPU acceleration

### Future Scale-Up Path

- Split UI and API containers
- Move generation workers behind a job queue
- Persist outputs in object storage
- Add request throttling and observability around the generation pipeline
