# AI Thumbnail Studio

## Phase 1: Analysis

**BMAD Role:** `bmad-agent-analyst`

## Problem Statement

Creating YouTube thumbnails manually is time-intensive, inconsistent, and hard to scale. Creators often bounce between image sourcing, design tools, typography decisions, and export settings before they get a thumbnail that feels clickable. Small teams and solo creators especially struggle to maintain a recognizable visual identity while shipping quickly across multiple channels and content formats.

## Target Users

| User Segment | Needs | Pain Points |
| --- | --- | --- |
| Solo YouTubers | Fast, polished thumbnails without using complex design tools | Limited design bandwidth, inconsistent branding |
| Content creators | Multiple thumbnail variants per video | Slow iteration and weak A/B testing workflow |
| Media teams | Repeatable style systems across channels | Manual review loops, fragmented handoffs |

## Primary Use Cases

1. Generate a thumbnail from a text prompt such as "high-energy tech review with a glowing laptop and dramatic blue lighting".
2. Generate a thumbnail from a sketch or reference image to preserve composition or subject placement.
3. Select a preset style like `gaming`, `tech`, `fitness`, `kids`, or `social` to keep output visually aligned with channel identity.
4. Overlay bold headline text while preserving subject visibility and thumbnail readability at small sizes.
5. Produce multiple variations for creator review and click-through testing.

## Functional Requirements

| ID | Requirement |
| --- | --- |
| FR-1 | Generate thumbnails from a text prompt |
| FR-2 | Generate thumbnails from a sketch or image input using ControlNet |
| FR-3 | Support style selection for `gaming`, `tech`, `fitness`, `kids`, and `social` |
| FR-4 | Optimize user prompts before generation |
| FR-5 | Add bold, readable text overlays |
| FR-6 | Export final outputs as JPG at `1280x720` |
| FR-7 | Save generated outputs to `/outputs/thumbnails/` |
| FR-8 | Offer downloadable output artifacts from the UI |
| FR-9 | Generate multiple thumbnail variations in one request |
| FR-10 | Support automatic style detection from the prompt |
| FR-11 | Apply post-processing for contrast, readability, and presentation quality |

## Non-Functional Requirements

| Category | Requirement |
| --- | --- |
| Performance | Generate thumbnails quickly enough for interactive creative iteration |
| Usability | Provide a clean local UI that avoids design-tool complexity |
| Deployability | Run locally on creator workstations with CPU or GPU support |
| Maintainability | Keep backend services modular and testable |
| Reliability | Validate inputs and guarantee consistent output dimensions and format |
| Privacy | Keep prompts and uploads local by default |

## Constraints

- Must rely on open-source or locally hosted model components
- Must support both CPU-only and GPU-accelerated execution paths
- Must run without cloud dependence for the core workflow
- Must produce JPG-only outputs at the final export stage
- Must maintain a production-friendly modular architecture

## AI-Based Solution

AI Thumbnail Studio solves the manual thumbnail bottleneck by combining:

1. An LLM prompt optimizer to transform short creator instructions into richer generation prompts.
2. Stable Diffusion XL for high-quality visual generation.
3. ControlNet to preserve user-provided sketch composition or structural cues.
4. A post-processing pipeline that enforces YouTube thumbnail conventions such as high contrast, visible subjects, negative space for copy, and final export sizing.
5. A lightweight local UI plus API stack so creators can iterate rapidly without leaving their machine.

## Success Criteria

- A creator can move from idea to exportable thumbnail in a few minutes.
- The subject remains readable at thumbnail size.
- The output is stylistically consistent with the chosen preset.
- The exported file is always JPG and always `1280x720`.
