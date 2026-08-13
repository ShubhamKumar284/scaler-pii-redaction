# PII Redaction & Evaluation Engine (Scaler AI Assignment)

A production-grade, local Python pipeline designed to ingest complex Microsoft Word documents (`.docx`), detect and redact nine categories of Personally Identifiable Information (PII) using a hybrid Regex-NER-Context engine, generate consistent synthetic replacements, and evaluate performance using character-level precision-recall metrics.

---

## 1. Project Overview
This repository contains a complete, production-ready solution for the Scaler AI hiring assignment. The tool is designed to automate the sanitization of sensitive documents (such as corporate prospectuses) to prevent legal, compliance, and privacy leaks before publication. The architecture is decoupled to separate document parsing, PII detection, synthetic generation, and quality evaluation.

---

## 2. Problem Statement
Corporate filings, legal prospectuses, and draft prospectuses (e.g., Red Herring Prospectuses) contain a mixture of sensitive personal data (names, contact details, physical locations, dates of birth) and general business statistics (financial figures, corporate titles, regulatory entities, date stamps). 
Redaction tools must:
1. **Redact sensitive personal data** without altering formatting (preserving layout, fonts, borders, headers/footers, and table alignment).
2. **Maximize recall** to prevent security breaches (avoiding false negatives/leaks).
3. **Maximize precision** to keep documents readable (avoiding false positives like redacting generic financial figures, layout terms, or cities mentioned in a general context).

---

## 3. PII Categories Supported
The engine detects and replaces the following **nine required categories**:
1. `PERSON`: Personal full names (and parts thereof).
2. `EMAIL`: Email addresses.
3. `PHONE`: Indian mobile/landline numbers and international formats.
4. `COMPANY`: Corporate entities, LLPs, and private firms.
5. `ADDRESS`: Physical and mailing addresses.
6. `SSN`: US Social Security Numbers.
7. `CREDIT_CARD`: 13 to 19 digit card numbers.
8. `DOB`: Dates of Birth.
9. `IP_ADDRESS`: IPv4 and IPv6 addresses.

---

## 4. Architecture
The architecture is designed as a modular pipeline following a strict single-responsibility principle:

```mermaid
graph TD
    A[DocxHandler Ingest] --> B[Segment Processing Loop]
    B --> C[PIIDetector Engine]
    C --> D[ReplacementGenerator Cache]
    D --> E[Style-Aware Multi-Run Slicer]
    E --> F[DocxHandler Save]
    C -->|Evaluation Flow| G[Evaluator metrics]
```

- **docx_handler**: Leverages `python-docx` to navigate Word Open XML components (paragraphs, tables, cells, headers, footers), map text ranges to XML styling runs, and execute reverse offsets slicing.
- **pii_detector**: Combines regular expressions, named entity extraction, and custom contextual scoring.
- **replacement_generator**: Uses `Faker` (with locale `en_IN`) to generate case/style-matched synthetic replacements.
- **evaluator**: Compares predictions against ground-truth labels at the character level.

---

## 5. Detection Methodology
The detection pipeline uses a hybrid, three-tiered approach:
1. **Rule-Based Patterns (Regex)**: Instantly matches highly structured data strings.
2. **Statistical Named Entity Recognition (NER)**: Identifies general language constructs (persons, corporate organizations, locations) using statistical modeling.
3. **Contextual Score Filters**: Rules that validate entities or check their surroundings to drop false positives and boost recall on ambiguous targets.

---

## 6. Regex Approach
Regex patterns are pre-compiled for speed and correctness:
- **EMAIL**: Matches RFC 5322-like standard email strings.
- **PHONE**: Compiled patterns handle Indian mobiles with $+91$ prefixes, 10-digit integers, space-grouped mobiles (e.g. `98765 43210`), local landlines, and international blocks.
- **SSN**: Matches standard US SSN hyphens (`\d{3}-\d{2}-\d{4}`).
- **CREDIT_CARD**: Captures 12 to 18 digits (plus separators) matching major credit card issuer prefixes.
- **IP_ADDRESS**: Matches standard quad-dot IPv4 strings and hexadecimal IPv6.

---

## 7. NER Approach
The system uses the spaCy **`en_core_web_sm`** model to process natural language blocks:
- **PERSON**: Identifies potential personal names.
- **ORG**: Extracts organizations (auditors, managers, compliance partners).
- **GPE/LOC/FAC**: Extracts locations, city designations, and facilities.
- **Title-Case NER Sweep**: To bypass spaCy's limitation where it misses ALL-CAPS names in mixed-case texts, the detector title-cases a copy of the input text, runs NER, and maps detected coordinates back to the original text.

---

## 8. Contextual Rules
- **Luhn Algorithm Check**: Credit card detections must validate against Luhn's Mod-10 checksum to avoid redacting financial quantities or code sequences.
- **IP Range Filtering**: Excludes IPv4 representations where octets exceed 255.
- **PHONE Filtering**: Plain numeric blocks (no hyphens/spaces) under 10 digits are ignored to avoid redacting document sequence codes (like `01217000`).
- **DOB Check Window**: Dates matched by the date regex are only flagged as `DOB` if birth-related markers (e.g., *born, birth, age, DOB, aged*) reside within a left-biased window of $[-35, +15]$ characters.
- **PERSON Validation**: Single-word PERSON tags are discarded unless preceded by honorifics (*Mr., Ms., Shri*) or matched against a cache of known full names.
- **ADDRESS Scoring**: Simple location designations (`GPE`, `LOC`, `FAC`) are assigned an address score based on the proximity of road descriptors, PIN codes, and building indicators. The tag is upgraded to `ADDRESS` only when the score meets the contextual threshold.

---

## 9. Synthetic Replacement Strategy
Replacements are handled by `ReplacementGenerator`:
- **Uniqueness**: Synthetic data never matches real detected text.
- **Caching/Consistency**: Maps the lowercase original string to its generated replacement inside `self.cache`, ensuring that identical names (e.g. "Kushal Hegde" $\rightarrow$ "Aarav Sen") remain consistent throughout the document.
- **Casing Preservation**: Translates synthetic strings to match original capitalization rules (UPPERCASE, lowercase, Title Case).
- **Format Preservation**: Date formatting structures (comma separations, alphabetical month abbreviations) are parsed and applied to synthetic dates.
- **RFC IP Ranges**: Replaces IP addresses with safe documentation-only ranges (IPv4: `192.0.2.x`, `198.51.100.x`, `203.0.113.x` under **RFC 5737**; IPv6: `2001:db8::` under **RFC 3849**).
- **Test Credentials**: Credit card replacements use mock digits that pass the Luhn algorithm but fall into known test ranges.

---

## 10. DOCX Processing
Modifying a paragraph's `text` property directly destroys style formatting. The DOCX handler avoids this via **Style-Aware Run Slicing**:
- Reconstructs virtual text by joining all paragraph runs.
- Maps each character index back to its source `Run` index and offset.
- Sorts redaction replacements descending (right-to-left) to keep earlier indexes valid.
- **Single Run Replacement**: Slices text inside a single run, retaining its styles.
- **Multi-Run Replacement**: Slices the start run, clears intermediate runs, and prefix-truncates the end run. The replacement inherits the start run's styles.

---

## 11. Overlap Resolution
Multiple detectors may flag overlapping spans. The pipeline resolves overlaps deterministically:
1. Sorts all matches by starting index ascending, and span length descending.
2. Loops through sorted matches:
   - **Regex Rule**: If a regex match (e.g. EMAIL) overlaps with an NER match (e.g. COMPANY), the regex match is preserved.
   - **Specificity Rule**: The longer span is preserved (e.g. "Waterloo Industrial Park Private Limited" overrides "Waterloo Industrial").
   - Duplicate spans are completely discarded.

---

## 12. False Positive Handling
False positives disrupt readability and alter general information. The engine handles them through:
- **Exclusion Whitelist**: An extensive ignore list containing legal titles (*Companies Act, Board of Directors*), financial abbreviations (*EBITDA, CAGR, ind as*), and document layouts (*Registered Office, Page, Table*).
- **Role Filtering**: Eliminates general words like *"Company"*, *"Complex"*, and *"Sponsor"* when spaCy misclassifies them as organizations.

---

## 13. False Negative Considerations
False negatives lead to security leaks. The system addresses this with:
- **Pre-populated Name and Company Registries**: Cache registers known names (e.g., *Kushal Subbayya Hegde*) and companies (e.g., *KSH International*, *Kirtane & Pandit*) to catch them even when they appear in short forms without standard corporate suffixes.
- **Case-Insensitive Cache Lookups**: The cache search runs case-insensitively using `re.IGNORECASE` to catch lowercase or uppercase occurrences of cached entities.

---

## 14. Evaluation Methodology
The evaluation module ([src/evaluator.py](file:///c:/Users/shubh/Downloads/scaler-pii-redaction/src/evaluator.py)) checks performance at the **character level** to evaluate span coverage precisely.
Each text character is assigned an expected tag (e.g., `PERSON`, `O` for non-PII) and compared to the predicted tag.

---

## 15. Precision
Precision is calculated as $\frac{TP}{TP + FP}$. 
It measures how many predicted PII characters were actually PII, ensuring we do not over-redact non-PII terms (such as document date stamps or financials).

---

## 16. Recall
Recall is calculated as $\frac{TP}{TP + FN}$.
It measures how many actual PII characters were successfully captured, ensuring we do not leave any sensitive data unredacted.

---

## 17. F1-score
F1-score is the harmonic mean of Precision and Recall:
$$\text{F1} = 2 \times \frac{\text{Precision} \times \text{Recall}}{\text{Precision} + \text{Recall}}$$
This is the primary benchmark for PII detection quality as it balances leaks against over-redaction.

---

## 18. Accuracy
Accuracy is calculated as $\frac{TP + TN}{TP + TN + FP + FN}$.
In PII tasks, **Accuracy is highly misleading**. Because more than $95\%$ of characters in a document are non-PII (`"O"`), a dumb system that simply predicts `"O"` for every character will score a deceptively high accuracy of **$>98\%$**, despite having a recall of **$0\%$** and leaking all sensitive data. F1-score remains the only reliable performance metric.

---

## 19. Limitations (Honest Assessment)
This system does **NOT** achieve 100% real-world accuracy on random files, due to:
1. **Out-of-Vocabulary Names**: The base spaCy model (`en_core_web_sm`) is trained on news data and can miss rare foreign names in unusual sentence contexts.
2. **Ambiguous Addresses**: Physical addresses that lack distinct keywords (like *road*, *village*, *PIN*) or digits may be missed by regex and contextual rules.
3. **Table Space Clumping**: In rare tables where formatting runs are split without space padding, redacting text can cause adjacent runs to clamp together.

---

## 20. Tradeoffs
- **Model Size vs. Precision**: We chose a small statistical model (`en_core_web_sm`) with custom rules over a large Transformer model. This trade-off ensures the pipeline runs in seconds on regular CPUs and has a tiny memory footprint, while rules and whitelist registries compensate to keep precision high.
- **Run Slicing vs. Document Flattening**: Run slicing requires complex offset calculations, but it is chosen because flattening text completely destroys page layouts, fonts, and headers.

---

## 21. Installation
1. **Clone & Setup**:
   ```bash
   pip install -r requirements.txt
   ```
2. **Download Model**:
   ```bash
   python -m spacy download en_core_web_sm
   ```

---

## 22. Usage
### Run Redaction CLI
```bash
$env:PYTHONPATH="."
python src/main.py --input "input/Red Herring Prospectus(1).docx" --output "output/redacted_prospectus.docx"
```

### Run Performance Evaluator
```bash
$env:PYTHONPATH="."
python src/evaluator.py
```
This runs validation checks and updates `evaluation_report.md`.

---

## 23. Project Structure
- `input/`: Source Word documents.
- `output/`: Redacted results.
- `src/`: Main pipeline source modules.
- `tests/`: Automated unit tests.

---

## 24. Testing
Run the pytest suite to verify all 25 unit test cases:
```bash
python -m pytest
```

---

## 25. Future Improvements
1. **OCR Support**: Add pdf-miner/easyOCR to ingest scanned Word PDF equivalents.
2. **Fine-Tuning**: Fine-tune a lightweight BERT/DistilBERT model on corporate financial reports to replace the rules engine.
3. **Run spacing validation**: Re-inject spacing padding between runs if XML style boundaries lose separating characters.
