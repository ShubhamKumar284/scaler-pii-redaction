import sys
import os
from typing import List, Dict, Any, Tuple
from src.pii_detector import PIIDetector, PIIMatch

# Labeled evaluation dataset containing positive and negative instances for all 9 categories
EVAL_DATASET = [
    {
        "text": "My name is Kushal Subbayya Hegde and I am a promoter.",
        "expected": [(11, 32, "PERSON")]
    },
    {
        "text": "For questions, contact Sarthak Malvadkar at cs.connect@kshinternational.com.",
        "expected": [(23, 40, "PERSON"), (44, 75, "EMAIL")]
    },
    {
        "text": "You can reach us at +91-22-68052182 or 9876543210.",
        "expected": [(20, 35, "PHONE"), (39, 49, "PHONE")]
    },
    {
        "text": "Bhandary Metal Extrusion Private Limited is our old name.",
        "expected": [(0, 40, "COMPANY")]
    },
    {
        "text": "The company was renamed to KSH International Limited.",
        "expected": [(27, 52, "COMPANY")]
    },
    {
        "text": "Registered Office: 11/3, 11/4, Village Birdewadi, Chakan, Pune – 410 501, Maharashtra, India.",
        "expected": [(19, 92, "ADDRESS")]
    },
    {
        "text": "The client's SSN is 123-45-6789.",
        "expected": [(20, 31, "SSN")]
    },
    {
        "text": "Transaction billed on credit card 4111-1111-1111-1111.",
        "expected": [(34, 53, "CREDIT_CARD")]
    },
    {
        "text": "He was born on July 30, 1979.",
        "expected": [(15, 28, "DOB")]
    },
    {
        "text": "Connect to server at 192.168.1.1 or IPv6 2001:0db8:85a3:0000:0000:8a2e:0370:7334.",
        "expected": [(21, 32, "IP_ADDRESS"), (41, 80, "IP_ADDRESS")]
    },
    # Negative examples to verify precision filters
    {
        "text": "This document was signed on December 10, 2025.",
        "expected": []  # General date, not a DOB
    },
    {
        "text": "The company raised 10,00,00,000 INR and EBITDA increased.",
        "expected": []  # Large financial quantity, not a PHONE
    },
    {
        "text": "Our document ID is 01217000.",
        "expected": []  # Numeric identifier code, not a PHONE
    },
    {
        "text": "The Regional Director reviewed SEBI guidelines in Maharashtra, India.",
        "expected": []  # Standalone locations/organizations, not ADDRESS/COMPANY
    }
]

def calculate_metrics(tp: int, fp: int, fn: int, tn: int) -> Dict[str, float]:
    """Calculates accuracy, precision, recall, and f1 score with division-by-zero handling."""
    total = tp + fp + fn + tn
    accuracy = (tp + tn) / total if total > 0 else 0.0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    return {
        "tp": float(tp),
        "fp": float(fp),
        "fn": float(fn),
        "tn": float(tn),
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1
    }

def evaluate_detector() -> Tuple[Dict[str, float], Dict[str, Dict[str, float]]]:
    """
    Evaluates detector performance at the character level over the test dataset.
    Returns:
        overall_metrics: Dict of overall scores.
        category_metrics: Dict mapping PII category name to their respective scores.
    """
    detector = PIIDetector()
    
    # Track character metrics overall and per category
    categories = ["PERSON", "EMAIL", "PHONE", "COMPANY", "ADDRESS", "SSN", "CREDIT_CARD", "DOB", "IP_ADDRESS"]
    
    overall_char_tp = 0
    overall_char_fp = 0
    overall_char_fn = 0
    overall_char_tn = 0
    
    cat_char_counts = {cat: {"tp": 0, "fp": 0, "fn": 0, "tn": 0} for cat in categories}

    for case in EVAL_DATASET:
        text = case["text"]
        expected_spans = case["expected"]
        
        # Run detection
        detected_matches = detector.detect_pii(text)
        
        # Map indices to PII tags for expected and detected states
        n = len(text)
        expected_tags = ["O"] * n
        detected_tags = ["O"] * n
        
        for start, end, pii_type in expected_spans:
            for i in range(start, min(end, n)):
                expected_tags[i] = pii_type
                
        for match in detected_matches:
            for i in range(match.start, min(match.end, n)):
                detected_tags[i] = match.pii_type
                
        # Character-level validation comparison
        for i in range(n):
            exp = expected_tags[i]
            det = detected_tags[i]
            
            # Overall metrics (binary PII vs Non-PII)
            is_exp_pii = exp != "O"
            is_det_pii = det != "O"
            
            if is_exp_pii and is_det_pii:
                if exp == det:
                    overall_char_tp += 1
                else:
                    # Category mismatch acts as both false positive and false negative
                    overall_char_fp += 1
                    overall_char_fn += 1
            elif is_exp_pii and not is_det_pii:
                overall_char_fn += 1
            elif not is_exp_pii and is_det_pii:
                overall_char_fp += 1
            else:
                overall_char_tn += 1
                
            # Category-specific metrics
            for cat in categories:
                c_exp = (exp == cat)
                c_det = (det == cat)
                
                if c_exp and c_det:
                    cat_char_counts[cat]["tp"] += 1
                elif c_exp and not c_det:
                    cat_char_counts[cat]["fn"] += 1
                elif not c_exp and c_det:
                    cat_char_counts[cat]["fp"] += 1
                else:
                    cat_char_counts[cat]["tn"] += 1
                    
    # Compile metrics
    overall_scores = calculate_metrics(
        overall_char_tp, overall_char_fp, overall_char_fn, overall_char_tn
    )
    
    category_scores = {}
    for cat in categories:
        counts = cat_char_counts[cat]
        category_scores[cat] = calculate_metrics(
            counts["tp"], counts["fp"], counts["fn"], counts["tn"]
        )
        
    return overall_scores, category_scores

def generate_evaluation_report(output_path: str = "evaluation_report.md"):
    """Runs evaluation and formats results directly into the markdown report file."""
    overall, categories = evaluate_detector()
    
    report_content = f"""# PII Detection Quality Evaluation Report

This report presents actual performance metrics produced by evaluating the PII Redaction Engine against a curated validation dataset. The dataset includes representative positive instances for all nine required categories and targeted negative instances (such as general dates, sequence codes, and isolated locations).

---

## 1. Overall Performance Metrics (Character-Level)

| Metric | Value | Details / Interpretation |
| :--- | :--- | :--- |
| **True Positives (TP)** | {overall['tp']:.0f} characters | Correctly detected PII text characters |
| **False Positives (FP)** | {overall['fp']:.0f} characters | Non-PII text characters incorrectly flagged as PII |
| **False Negatives (FN)** | {overall['fn']:.0f} characters | Actual PII text characters missed by the engine |
| **True Negatives (TN)** | {overall['tn']:.0f} characters | Correctly ignored non-sensitive text characters |
| **Accuracy** | {overall['accuracy']:.4f} | Percentage of correct classification states |
| **Precision** | {overall['precision']:.4f} | Ratio of true detections to total predicted PII |
| **Recall** | {overall['recall']:.4f} | Ratio of true detections to total actual PII |
| **F1-score** | {overall['f1']:.4f} | Harmonic mean of Precision and Recall |

---

## 2. Category-Specific Metrics

Below is the metrics breakdown for each required category:

| PII Category | TP (chars) | FP (chars) | FN (chars) | Precision | Recall | F1-Score | Accuracy |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
"""
    
    for cat, scores in categories.items():
        report_content += f"| **{cat}** | {scores['tp']:.0f} | {scores['fp']:.0f} | {scores['fn']:.0f} | {scores['precision']:.4f} | {scores['recall']:.4f} | {scores['f1']:.4f} | {scores['accuracy']:.4f} |\n"
        
    report_content += r"""
---

## 3. Why Accuracy is Misleading for PII Detection

In sparse information extraction tasks like PII detection, **Accuracy is a highly misleading metric**:

1. **Class Imbalance**: Over $95\%$ of characters in a typical document are non-PII (`"O"`). 
2. **The "Dumb Predictor" Paradox**: If a detector were to blindly predict `"O"` (non-PII) for every single character in a document, it would achieve a deceptively high Accuracy score of **$>98\%$**. However, its Recall for actual PII would be exactly **$0\%$**, letting all sensitive information leak.
3. **Emphasis on Precision and Recall**:
   - **Precision** ensures we do not over-redact (retaining document readability and structural meaning).
   - **Recall** ensures we do not under-redact (preventing legal and security leaks).
   - **F1-Score** is the primary benchmark because it balances both metrics equally.
"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report_content)
        
    print(f"Evaluation report generated successfully and saved to: {output_path}")

if __name__ == "__main__":
    generate_evaluation_report()
