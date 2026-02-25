# Discrepancies between Code and Main.tex

1. **Missing Statistics Report (JSON)**
    * **Document (Sec 3.15.3):** States that a "statistics report file (JSON format)" is generated containing metric-level statistics (mean, median, std dev), overall statistics, and correlation analysis.
    * **Code:** Currently only exports the raw evaluation results to CSV. No JSON statistics report is generated.

2. **Architecture: Database vs. File**
    * **Document (Sec 3.15 / FR-6):** Implies a file-based workflow where results are aggregated into a file at the end.
    * **Code:** Uses a robust SQLite database (`evaluation.db`) for incremental storage and persistence, which is a superior approach but not explicitly detailed in the current architecture description.

3. **Question ID Format**
    * **Document (Table 3.4):** Shows simple IDs like "001", "002".
    * **Code:** Uses 8-character UUID substrings (e.g., `1c9fbefb`).

4. **Manual Input (FR-10)**
    * **Document:** Lists a "Could" requirement for users to manually input questions.
    * **Code:** No CLI option or interface for manual question entry exists; it strictly processes the context files.
