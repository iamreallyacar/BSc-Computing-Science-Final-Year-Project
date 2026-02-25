# Automated Evaluation of LLM Outputs

BSc (Hons) Computing Science Final Year Project by Yang Tang.

## Project Overview
This project develops an automated "LLM-as-judge" framework to evaluate Large Language Model (LLM) generated customer support responses against quality metrics grounded in customer satisfaction literature.

## Project Structure

The repository is organized into the following main directories:

*   **`Dissertation/`**: Contains the LaTeX source files, chapters, and the compiled PDF of the research report.
    *   To compile: `cd Dissertation && ./compile.sh`
*   **`Implementation/`**: The core technical realization of the project.
    *   `Backend/`: Python/FastAPI/SQLModel backend and evaluation pipeline.
    *   `Frontend/`: React/TypeScript (Vite) dashboard for result visualization.
    *   `Output/`: Generated evaluation results (CSV/JSON).
    *   `Scripts/`: Automation and server startup scripts.
    *   `venv/`: Python virtual environment.
*   **`Feasibility/`**: Prototype study conducted to validate the core concepts.
*   **`Resources/`**: Research papers, style guides, and other supporting materials.

## Status
For the current status of the project, see [progress.md](./progress.md).
For the restructuring plan and future steps, see [plan.md](./plan.md).

## Getting Started

### Prerequisites
- Python 3.12+
- Node.js & npm (for frontend)
- Ollama (running Llama 3.1:8b)
- TeX Live (for dissertation compilation)

### Quick Start
1.  **Backend:**
    ```bash
    cd Implementation/Backend
    # Activate venv and run main pipeline
    source ../venv/bin/activate
    python -m main
    ```
2.  **Frontend:**
    ```bash
    cd Implementation/Frontend
    npm install
    npm run dev
    ```
3.  **Dissertation:**
    ```bash
    cd Dissertation
    ./compile.sh
    ```
