import pytest
import re
import tempfile
import os
import docx
from src.pii_detector import PIIDetector, is_valid_luhn
from src.docx_handler import DocxHandler
from src.replacement_generator import ReplacementGenerator

# 1. Standard PII
def test_standard_pii():
    detector = PIIDetector()
    text = "His email is john.doe@example.com."
    matches = detector.detect_pii(text)
    assert len(matches) == 1
    assert matches[0].pii_type == "EMAIL"
    assert matches[0].matched_text == "john.doe@example.com"

# 2. PII with punctuation
def test_pii_with_punctuation():
    detector = PIIDetector()
    text = "We contacted Rajesh Hegde, who was very helpful."
    matches = detector.detect_pii(text)
    names = [m.matched_text for m in matches if m.pii_type == "PERSON"]
    assert any("Rajesh Hegde" in name for name in names)

# 3. PII with different capitalization
def test_pii_with_different_capitalization():
    detector = PIIDetector()
    # Test UPPERCASE and Title Case Person Names
    text = "Both KUSHAL HEGDE and Sarthak Malvadkar attended."
    matches = detector.detect_pii(text)
    names = [m.matched_text for m in matches if m.pii_type == "PERSON"]
    assert "KUSHAL HEGDE" in names
    assert "Sarthak Malvadkar" in names

# 4. Phone numbers with different formats
def test_phone_formats():
    detector = PIIDetector()
    formats = [
        "+91-9876543210",
        "9876543210",
        "+91 98765 43210",
        "022-68052182",
        "+1-555-555-0199"
    ]
    for fmt in formats:
        text = f"Contact me at {fmt}."
        matches = detector.detect_phone(text)
        assert len(matches) == 1
        assert matches[0].matched_text == fmt

# 5. Emails with subdomains
def test_emails_with_subdomains():
    detector = PIIDetector()
    text = "Send reports to audit.team@uk.kshinternational.com or contact@kshinternational.com."
    matches = detector.detect_email(text)
    emails = [m.matched_text for m in matches]
    assert "audit.team@uk.kshinternational.com" in emails
    assert "contact@kshinternational.com" in emails

# 6. Credit cards with spaces
def test_credit_cards_with_spaces():
    detector = PIIDetector()
    text = "My card number is 4111 1111 1111 1111."
    matches = detector.detect_credit_card(text)
    assert len(matches) == 1
    assert matches[0].matched_text == "4111 1111 1111 1111"

# 7. Credit cards with hyphens
def test_credit_cards_with_hyphens():
    detector = PIIDetector()
    text = "My card number is 4111-1111-1111-1111."
    matches = detector.detect_credit_card(text)
    assert len(matches) == 1
    assert matches[0].matched_text == "4111-1111-1111-1111"

# 8. Invalid credit card numbers
def test_invalid_credit_cards():
    detector = PIIDetector()
    # Fails Luhn check
    text = "My card number is 4111-1111-1111-1112."
    matches = detector.detect_credit_card(text)
    assert len(matches) == 0

# 9. Valid IPv4 addresses
def test_valid_ipv4_addresses():
    detector = PIIDetector()
    text = "Connect at 192.168.1.1 or 127.0.0.1."
    matches = detector.detect_ip_address(text)
    ips = [m.matched_text for m in matches]
    assert "192.168.1.1" in ips
    assert "127.0.0.1" in ips

# 10. Invalid IPv4 addresses
def test_invalid_ipv4_addresses():
    detector = PIIDetector()
    # Octet range exceeded
    text = "Avoid IP 256.100.10.1 or 192.999.1.1."
    matches = detector.detect_ip_address(text)
    assert len(matches) == 0

# 11. Dates that are DOBs
def test_dates_that_are_dobs():
    detector = PIIDetector()
    text = "His date of birth is July 30, 1979."
    matches = detector.detect_dob(text)
    assert len(matches) == 1
    assert matches[0].matched_text == "July 30, 1979"

# 12. Dates that are ordinary document dates
def test_dates_that_are_ordinary_dates():
    detector = PIIDetector()
    text = "The Prospectus was dated December 10, 2025."
    matches = detector.detect_dob(text)
    assert len(matches) == 0

# 13. Person names
def test_person_names():
    detector = PIIDetector()
    text = "Promoters include Kushal Subbayya Hegde and Sarthak Malvadkar."
    doc = detector.nlp(text)
    matches = detector.detect_person(text, doc)
    names = [m.matched_text for m in matches]
    assert "Kushal Subbayya Hegde" in names
    assert "Sarthak Malvadkar" in names

# 14. Company names
def test_company_names():
    detector = PIIDetector()
    text = "Renamed from Bhandary Metal Extrusion Private Limited to KSH International Limited."
    doc = detector.nlp(text)
    matches = detector.detect_company(text, doc)
    companies = [m.matched_text for m in matches]
    assert "Bhandary Metal Extrusion Private Limited" in companies
    assert "KSH International Limited" in companies

# 15. Indian addresses
def test_indian_addresses():
    detector = PIIDetector()
    text = "Office: 11/3, Village Birdewadi, Chakan Taluka - Khed, Pune – 410 501, Maharashtra, India."
    doc = detector.nlp(text)
    matches = detector.detect_address(text, doc)
    addresses = [m.matched_text for m in matches]
    assert any("Village Birdewadi" in a and "Pune" in a for a in addresses)

# 16. Non-PII financial numbers
def test_non_pii_financial_numbers():
    detector = PIIDetector()
    # Large rounded integers or quantities should not be mistaken for PHONE
    text = "EBITDA was 10,00,00,000 INR and profits rose by 50,00,000."
    matches = detector.detect_phone(text)
    assert len(matches) == 0

# 17. Legal terminology
def test_legal_terminology():
    detector = PIIDetector()
    # Regulatory abbreviations should be whitelisted/ignored
    text = "SEBI and RoC requirements are detailed in the Companies Act."
    matches = detector.detect_pii(text)
    texts = [m.matched_text for m in matches]
    assert "SEBI" not in texts
    assert "RoC" not in texts
    assert "Companies Act" not in texts

# 18. Repeated entities
def test_repeated_entities():
    generator = ReplacementGenerator(seed=42)
    # Repeated entity mapping must be identical
    rep1 = generator.generate_replacement("PERSON", "Sarthak Malvadkar")
    rep2 = generator.generate_replacement("PERSON", "Sarthak Malvadkar")
    assert rep1 == rep2

# 19. PII appearing inside tables
def test_pii_inside_tables():
    # Construct a mock document containing a Table cell with PII
    doc = docx.Document()
    table = doc.add_table(rows=1, cols=1)
    cell = table.cell(0, 0)
    cell.paragraphs[0].text = "Promoter is Kushal Subbayya Hegde."
    
    # Save, reload and redact
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = os.path.join(temp_dir, "temp_table.docx")
        doc.save(temp_path)
        
        handler = DocxHandler(temp_path)
        detector = PIIDetector()
        generator = ReplacementGenerator()
        
        # Redact the segment
        for segment in handler.segments:
            matches = detector.detect_pii(segment.text)
            if matches:
                reps = []
                for m in matches:
                    synthetic = generator.generate_replacement(m.pii_type, m.matched_text)
                    reps.append({"start": m.start, "end": m.end, "new_text": synthetic})
                handler.apply_replacement_to_segment(segment, reps)
                
        # Check in memory
        redacted_text = handler.segments[0].text
        assert "Kushal Subbayya Hegde" not in redacted_text
        assert "Promoter is" in redacted_text

# 20. PII appearing across DOCX runs
def test_pii_across_docx_runs():
    # Construct a paragraph where PII is split across styled runs
    doc = docx.Document()
    p = doc.add_paragraph()
    r1 = p.add_run("Representative: ")
    r2 = p.add_run("Sarthak ")
    r2.bold = True
    r3 = p.add_run("Malvadkar")
    r3.italic = True
    
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = os.path.join(temp_dir, "temp_runs.docx")
        doc.save(temp_path)
        
        handler = DocxHandler(temp_path)
        detector = PIIDetector()
        generator = ReplacementGenerator(seed=99)
        
        # Run detection and redaction
        for segment in handler.segments:
            if "Sarthak" in segment.text:
                matches = detector.detect_pii(segment.text)
                assert len(matches) == 1
                assert matches[0].matched_text == "Sarthak Malvadkar"
                
                reps = [{"start": matches[0].start, "end": matches[0].end, "new_text": "Kritika Brar"}]
                handler.apply_replacement_to_segment(segment, reps)
            
        # Re-save and load back to check styles
        output_path = os.path.join(temp_dir, "output_runs.docx")
        handler.save(output_path)
        
        new_doc = docx.Document(output_path)
        new_p = new_doc.paragraphs[0]
        
        # Sarthak Malvadkar should be replaced, and formatting runs split check:
        # First run remains unchanged: "Representative: "
        assert new_p.runs[0].text == "Representative: "
        # Second run should inherit starting run bold properties: "Kritika Brar"
        assert "Kritika" in new_p.runs[1].text
        assert new_p.runs[1].bold is True
        # Third run (italic) should be suffix-truncated (cleared)
        assert new_p.runs[2].text == ""
