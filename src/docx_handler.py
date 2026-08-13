import docx
from enum import Enum
from typing import List, Dict, Tuple, Any

class SegmentType(str, Enum):
    PARAGRAPH = "paragraph"
    TABLE_CELL = "table_cell"
    HEADER = "header"
    FOOTER = "footer"

class TextSegment:
    """
    Represents an extractable chunk of text from the document (e.g. a paragraph or table cell).
    Maintains a reference to the underlying python-docx object so changes can be made in-place.
    """
    def __init__(self, segment_type: SegmentType, text: str, location: Tuple[Any, ...], obj: docx.text.paragraph.Paragraph):
        """
        Args:
            segment_type: Category of segment (PARAGRAPH, TABLE_CELL, etc.)
            text: Current text string in this segment
            location: Unique coordinates identifier (e.g. (para_idx,) or (table_idx, row_idx, col_idx, para_idx))
            obj: Reference to the underlying docx Paragraph object.
        """
        self.segment_type = segment_type
        self.text = text
        self.location = location
        self.obj = obj  # Reference to the docx Paragraph object

class DocxHandler:
    """
    Orchestrates reading, run-level editing (preserves styles), and saving of Word (.docx) documents.
    """
    
    def __init__(self, file_path: str):
        """
        Initializes the document handler and loads the document in-memory.
        
        Args:
            file_path: Path to the input Word Document.
        """
        self.file_path = file_path
        self.doc = docx.Document(file_path)
        self.segments: List[TextSegment] = []
        self._extract_segments()

    def _extract_segments(self) -> None:
        """
        Walks the Word document structure (main text, table cells, headers, footers) 
        and populates the segments list.
        """
        self.segments = []
        
        # 1. Process main body paragraphs
        for i, p in enumerate(self.doc.paragraphs):
            # Safe handling of empty paragraphs (they are included with empty text)
            self.segments.append(
                TextSegment(SegmentType.PARAGRAPH, p.text, (i,), p)
            )

        # 2. Process table paragraphs
        for t_idx, table in enumerate(self.doc.tables):
            for r_idx, row in enumerate(table.rows):
                for c_idx, cell in enumerate(row.cells):
                    for p_idx, p in enumerate(cell.paragraphs):
                        loc = (t_idx, r_idx, c_idx, p_idx)
                        self.segments.append(
                            TextSegment(SegmentType.TABLE_CELL, p.text, loc, p)
                        )

        # 3. Process headers and footers (across all document sections)
        for s_idx, section in enumerate(self.doc.sections):
            # Header paragraphs and header tables
            if section.header:
                for p_idx, p in enumerate(section.header.paragraphs):
                    loc = (s_idx, "header", p_idx)
                    self.segments.append(
                        TextSegment(SegmentType.HEADER, p.text, loc, p)
                    )
                for t_idx, table in enumerate(section.header.tables):
                    for r_idx, row in enumerate(table.rows):
                        for c_idx, cell in enumerate(row.cells):
                            for p_idx, p in enumerate(cell.paragraphs):
                                loc = (s_idx, "header_table", t_idx, r_idx, c_idx, p_idx)
                                self.segments.append(
                                    TextSegment(SegmentType.HEADER, p.text, loc, p)
                                )

            # Footer paragraphs and footer tables
            if section.footer:
                for p_idx, p in enumerate(section.footer.paragraphs):
                    loc = (s_idx, "footer", p_idx)
                    self.segments.append(
                        TextSegment(SegmentType.FOOTER, p.text, loc, p)
                    )
                for t_idx, table in enumerate(section.footer.tables):
                    for r_idx, row in enumerate(table.rows):
                        for c_idx, cell in enumerate(row.cells):
                            for p_idx, p in enumerate(cell.paragraphs):
                                loc = (s_idx, "footer_table", t_idx, r_idx, c_idx, p_idx)
                                self.segments.append(
                                    TextSegment(SegmentType.FOOTER, p.text, loc, p)
                                )

    def apply_replacement_to_segment(self, segment: TextSegment, replacements: List[Dict[str, Any]]) -> bool:
        """
        Applies a list of PII replacements to a specific TextSegment, preserving style runs.
        Each replacement dict contains:
            {
                "start": int,      # Character offset start
                "end": int,        # Character offset end
                "new_text": str    # Replacement value
            }
            
        Returns:
            bool: True if paragraph structure was modified, False otherwise.
        """
        if not replacements:
            return False

        # HOW FORMATTING PRESERVATION WORKS:
        # A docx Paragraph contains multiple Run objects, which store pieces of text 
        # that share identical styling (e.g. bold, italics, font size, hyperlinks).
        # Modifying paragraph.text directly deletes all child Runs, resetting format styles.
        #
        # To preserve formatting:
        # 1. We process replacements from right to left (descending starting char offset) 
        #    so edits on the right do not shift indices of pending replacements on the left.
        # 2. For each replacement, we compute the cumulative character bounds [start, end] 
        #    of all Runs in the paragraph to locate which Runs intersect the target replacement.
        # 3. If a replacement is contained within a single Run, we slice that run's text 
        #    and insert the replacement inside it, keeping its styling fully intact.
        # 4. If a replacement spans multiple runs (e.g., bold name "Kushal" in Run 0, 
        #    italicized surname "Hegde" in Run 1), we:
        #      - Append the synthetic replacement to the starting Run (so it inherits its format).
        #      - Clear all intermediate runs to empty strings.
        #      - Truncate the overlapping start of the last run to preserve the post-PII styling.
        
        # Sort replacements by start index descending to prevent index shifting
        sorted_reps = sorted(replacements, key=lambda x: x["start"], reverse=True)
        p = segment.obj
        modified = False

        for rep in sorted_reps:
            start = rep["start"]
            end = rep["end"]
            new_text = rep["new_text"]

            # Compute character ranges for every run dynamically (lengths change during loop edits)
            run_ranges = []
            current_idx = 0
            for run in p.runs:
                run_len = len(run.text)
                run_ranges.append((current_idx, current_idx + run_len, run))
                current_idx += run_len

            # Bound correction (safety check)
            if current_idx < end:
                end = min(end, current_idx)
                if start >= end:
                    continue

            # Identify which runs contain the start and end offsets
            start_run_idx = -1
            end_run_idx = -1

            for idx, (r_start, r_end, run) in enumerate(run_ranges):
                if r_start <= start < r_end:
                    start_run_idx = idx
                if r_start < end <= r_end or (end == r_start == start):
                    end_run_idx = idx
                if end_run_idx == -1 and idx == len(run_ranges) - 1 and end >= r_end:
                    end_run_idx = idx

            # Fallback: if we cannot map spans to runs cleanly, replace at the paragraph text level
            if start_run_idx == -1 or end_run_idx == -1:
                p.text = p.text[:start] + new_text + p.text[end:]
                modified = True
                continue

            # Get the matching run bounds
            start_run_bounds = run_ranges[start_run_idx]
            end_run_bounds = run_ranges[end_run_idx]

            # Calculate relative offsets within the target runs
            p_start_offset = start - start_run_bounds[0]
            p_end_offset = end - end_run_bounds[0]

            if start_run_idx == end_run_idx:
                # Scenario A: Replacement falls entirely inside a single run
                run = start_run_bounds[2]
                run.text = run.text[:p_start_offset] + new_text + run.text[p_end_offset:]
            else:
                # Scenario B: Replacement spans multiple runs
                first_run = start_run_bounds[2]
                last_run = end_run_bounds[2]

                first_run.text = first_run.text[:p_start_offset] + new_text
                
                # Clear all text in intermediate runs
                for idx in range(start_run_idx + 1, end_run_idx):
                    run_ranges[idx][2].text = ""

                # Suffix truncate the last run
                last_run.text = last_run.text[p_end_offset:]

            modified = True

        # Synchronize text in segment cache
        if modified:
            segment.text = p.text

        return modified

    def save(self, output_path: str) -> None:
        """
        Saves the document to the designated output path without modifying the source.
        Automatically creates parent directories if they do not exist.
        
        Args:
            output_path: Destination path for the redacted document.
        """
        import os
        output_dir = os.path.dirname(output_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
        self.doc.save(output_path)
