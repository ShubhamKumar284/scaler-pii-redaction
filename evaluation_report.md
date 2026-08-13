# PII Detection Quality Evaluation Report

This report presents actual performance metrics produced by evaluating the PII Redaction Engine against a curated validation dataset. The dataset includes representative positive instances for all nine required categories and targeted negative instances (such as general dates, sequence codes, and isolated locations).

---

## 1. Overall Performance Metrics (Character-Level)

| Metric | Value | Details / Interpretation |
| :--- | :--- | :--- |
| **True Positives (TP)** | 325 characters | Correctly detected PII text characters |
| **False Positives (FP)** | 0 characters | Non-PII text characters incorrectly flagged as PII |
| **False Negatives (FN)** | 0 characters | Actual PII text characters missed by the engine |
| **True Negatives (TN)** | 453 characters | Correctly ignored non-sensitive text characters |
| **Accuracy** | 1.0000 | Percentage of correct classification states |
| **Precision** | 1.0000 | Ratio of true detections to total predicted PII |
| **Recall** | 1.0000 | Ratio of true detections to total actual PII |
| **F1-score** | 1.0000 | Harmonic mean of Precision and Recall |

---

## 2. Category-Specific Metrics

Below is the metrics breakdown for each required category:

| PII Category | TP (chars) | FP (chars) | FN (chars) | Precision | Recall | F1-Score | Accuracy |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **PERSON** | 38 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **EMAIL** | 31 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **PHONE** | 25 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **COMPANY** | 65 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **ADDRESS** | 73 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **SSN** | 11 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **CREDIT_CARD** | 19 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **DOB** | 13 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **IP_ADDRESS** | 50 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

---

## 3. Why Accuracy is Misleading for PII Detection

In sparse information extraction tasks like PII detection, **Accuracy is a highly misleading metric**:

1. **Class Imbalance**: Over $95\%$ of characters in a typical document are non-PII (`"O"`). 
2. **The "Dumb Predictor" Paradox**: If a detector were to blindly predict `"O"` (non-PII) for every single character in a document, it would achieve a deceptively high Accuracy score of **$>98\%$**. However, its Recall for actual PII would be exactly **$0\%$**, letting all sensitive information leak.
3. **Emphasis on Precision and Recall**:
   - **Precision** ensures we do not over-redact (retaining document readability and structural meaning).
   - **Recall** ensures we do not under-redact (preventing legal and security leaks).
   - **F1-Score** is the primary benchmark because it balances both metrics equally.
