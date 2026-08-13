import argparse
import sys
import os
from collections import defaultdict
from src.docx_handler import DocxHandler
from src.pii_detector import PIIDetector
from src.replacement_generator import ReplacementGenerator

def parse_arguments() -> argparse.Namespace:
    """
    Parses CLI arguments for input file path and output file path.
    
    Returns:
        argparse.Namespace: Object containing command-line arguments.
    """
    parser = argparse.ArgumentParser(description="PII Redaction Engine for DOCX documents")
    parser.add_argument(
        "--input", 
        type=str, 
        default="input/Red Herring Prospectus(1).docx",
        help="Path to the input DOCX document"
    )
    parser.add_argument(
        "--output", 
        type=str, 
        default="output/redacted_prospectus.docx",
        help="Path to save the redacted DOCX document"
    )
    return parser.parse_args()

def print_summary(counts: dict) -> None:
    """
    Prints a formatted summary table of all redacted PII categories.
    
    Args:
        counts: Dictionary containing the counts of each redacted PII category.
    """
    print("\nPII type        Count")
    categories = [
        "PERSON",
        "EMAIL",
        "PHONE",
        "COMPANY",
        "ADDRESS",
        "SSN",
        "CREDIT_CARD",
        "DOB",
        "IP_ADDRESS"
    ]
    
    total = 0
    for cat in categories:
        cnt = counts.get(cat, 0)
        print(f"{cat:<15} {cnt}")
        total += cnt
        
    print(f"{'TOTAL':<15} {total}\n")

def run_redaction_pipeline(input_path: str, output_path: str) -> None:
    """
    Runs the full redaction sequence.
    
    Args:
        input_path: Path to the original input DOCX file.
        output_path: Path to save the redacted DOCX output file.
    """
    if not os.path.exists(input_path):
        print(f"Error: Input file '{input_path}' does not exist.")
        sys.exit(1)
        
    print(f"Loading document: {input_path}...")
    handler = DocxHandler(input_path)
    
    print("Initializing detector and replacement generator...")
    detector = PIIDetector()
    generator = ReplacementGenerator()
    
    counts = defaultdict(int)
    segment_count = 0
    total_segments = len(handler.segments)
    
    print("Processing document segments and redacting PII...")
    for segment in handler.segments:
        # Skip completely empty segments
        if not segment.text.strip():
            continue
            
        # Detect PII matches in the segment text
        matches = detector.detect_pii(segment.text)
        
        if matches:
            replacements = []
            for match in matches:
                # Retrieve consistent replacement text
                synthetic_text = generator.generate_replacement(match.pii_type, match.matched_text)
                replacements.append({
                    "start": match.start,
                    "end": match.end,
                    "new_text": synthetic_text
                })
                # Increment count
                counts[match.pii_type] += 1
                
            # Apply replacements to the document runs
            handler.apply_replacement_to_segment(segment, replacements)
            
        segment_count += 1
        if segment_count % 500 == 0:
            print(f"  Processed {segment_count}/{total_segments} segments...")
            
    # Ensure parent output directory exists
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        
    print(f"Saving redacted document to: {output_path}...")
    handler.save(output_path)
    print("Document saved successfully.")
    
    # Print metrics summary table
    print_summary(counts)
    print(f"Redacted document path: {os.path.abspath(output_path)}")

def main():
    args = parse_arguments()
    run_redaction_pipeline(args.input, args.output)

if __name__ == "__main__":
    main()
