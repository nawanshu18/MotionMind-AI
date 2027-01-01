# MotionMind AI – Project Instructions

## Project Objective
Build an independent AI-powered video production platform that converts text prompts into complete videos through automated script generation, scene planning, visual generation, audio generation and video composition.

## Technology Stack
- Frontend: React, Vite, Tailwind CSS
- Backend: Python, FastAPI
- LLM: Ollama with suitable local models
- Video Generation: Wan and compatible alternatives
- Image Generation: Stable Diffusion
- Workflow: ComfyUI
- Audio: Piper TTS
- Video Processing: FFmpeg and Remotion
- Database: SQLite
- Version Control: Git and GitHub

## Core Workflow
Prompt → Research → Proposal → Script → Scene Planning → Asset Generation → Audio → Editing → Composition → Quality Check → Final MP4.

## Development Rules
1. Use modular architecture.
2. Prefer free and open-source tools.
3. Do not introduce paid API dependencies.
4. Do not hardcode credentials or API keys.
5. Use structured JSON between modules.
6. Handle errors and failed generation stages.
7. Keep generated videos and model weights outside Git.
8. Write reusable, documented code.
9. Do not claim a feature works without testing it.
10. Preserve existing project functionality when making changes.

## Team Responsibilities
- Tanuja: Frontend.
- Mukta: AI prompt processing and scene planning.
- Vaibhav: AI video and image generation.
- Jayesh: Video processing and audio.
- Nawanshu: Backend, architecture and integration.

## Main Goal
Build a functional end-to-end video production platform, not just a demonstration dashboard.